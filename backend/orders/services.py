"""Order state changes used by the orders, payments and sellers apps."""
import logging
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.db.models.functions import Greatest
from django.utils import timezone
from django.utils.html import escape

from inventory.models import Inventory, InventoryLog
from payments.models import Payment, SellerPayout
from sellers.models import Seller
from users.email_utils import (
    dispatch_order_confirmation_email,
    dispatch_seller_new_order_email,
)

from .models import Notification, Order

logger = logging.getLogger(__name__)

CANCELLABLE_STATUSES = ('pending', 'payment_confirmed')
CLOSED_STATUSES = ('cancelled', 'refunded', 'returned')


def notify(user, notification_type, title, message, order=None):
    Notification.objects.create(
        user=user, notification_type=notification_type,
        title=title, message=message, related_order=order,
    )


def send_new_order_emails(order):
    """Confirmation to the buyer plus one 'new order' email per seller."""
    items = list(order.items.select_related('seller__user'))
    lines = [f'{i.quantity}x {escape(i.product_name)} (₹{i.unit_price})' for i in items]
    if order.expected_delivery:
        lines.append(f"<br><b>Expected Delivery:</b> {order.expected_delivery.strftime('%d %B %Y')}")
    buyer_name = order.user.first_name or order.user.username
    dispatch_order_confirmation_email(
        user_email=order.user.email,
        first_name=buyer_name,
        order_id=order.order_number,
        order_total=f'₹{order.total_price}',
        items_summary='<br>'.join(lines),
    )

    address = (
        f'{order.shipping_name}, {order.shipping_address_line1}, {order.shipping_city}, '
        f'{order.shipping_state} {order.shipping_pincode}'
    )
    by_seller = {}
    for item in items:
        if item.seller:
            by_seller.setdefault(item.seller, []).append(item)
    for seller, seller_items in by_seller.items():
        dispatch_seller_new_order_email(
            seller_email=seller.user.email,
            seller_store_name=seller.store_name,
            buyer_name=buyer_name,
            order_id=order.order_number,
            items_summary='<br>'.join(f'{i.quantity}x {escape(i.product_name)}' for i in seller_items),
            shipping_address=address,
        )


def _seller_totals(order):
    totals = {}
    for item in order.items.all():
        if item.seller_id:
            amount, quantity = totals.get(item.seller_id, (Decimal('0'), 0))
            totals[item.seller_id] = (amount + item.subtotal, quantity + item.quantity)
    return totals


def _create_payouts(payment, order):
    """Create SellerPayout records for each order item (idempotent)."""
    for item in order.items.select_related('seller'):
        if not item.seller:
            continue
        gross = item.subtotal
        commission = round(gross * item.seller.commission_rate / 100, 2)
        SellerPayout.objects.get_or_create(
            payment=payment,
            order_item=item,
            defaults={
                'seller': item.seller,
                'gross_amount': gross,
                'platform_commission': commission,
                'seller_amount': gross - commission,
                'payout_status': 'pending',
            },
        )


@transaction.atomic
def mark_order_paid(order_id, *, gateway_payment_id='', gateway_signature='') -> Order:
    """
    The single place where an order becomes paid (Razorpay verify, webhook, cash
    collected, demo). Safe to call twice: the second call changes nothing.
    """
    order = Order.objects.select_for_update(of=('self',)).select_related('user').get(pk=order_id)

    payment = Payment.objects.select_for_update().filter(order=order).first()
    if payment and payment.status != 'completed':
        payment.status = 'completed'
        payment.completed_at = timezone.now()
        payment.failure_reason = ''
        if gateway_payment_id:
            payment.gateway_payment_id = gateway_payment_id
        if gateway_signature:
            payment.gateway_signature = gateway_signature
        payment.save()

    if order.payment_status == 'completed':
        return order

    order.payment_status = 'completed'
    if order.order_status == 'pending':
        order.order_status = 'payment_confirmed'
    order.save(update_fields=['payment_status', 'order_status', 'updated_at'])

    if order.order_status in CLOSED_STATUSES:
        # Money arrived after cancellation: record it, but do not credit the sellers.
        logger.warning('Order %s was paid after being %s; refund needed.', order.order_number, order.order_status)
        return order

    for seller_id, (amount, quantity) in _seller_totals(order).items():
        Seller.objects.filter(pk=seller_id).update(
            total_sales=F('total_sales') + amount,
            products_sold=F('products_sold') + quantity,
        )
    if payment:
        _create_payouts(payment, order)

    notify(
        order.user, 'payment_success', 'Payment Successful!',
        f'Payment for Order #{order.order_number} has been received.', order=order,
    )
    if order.payment_method != 'cod':  # COD buyers got this email when ordering
        transaction.on_commit(lambda: send_new_order_emails(order))
    return order


@transaction.atomic
def cancel_order(order_id, *, performed_by, log_reason, allowed_statuses) -> Order | None:
    """Cancel and restock. Returns None when the order is not in an allowed status."""
    order = Order.objects.select_for_update(of=('self',)).select_related('user').get(pk=order_id)
    if order.order_status not in allowed_statuses:
        return None

    order.order_status = 'cancelled'
    order.save(update_fields=['order_status', 'updated_at'])

    for item in order.items.select_related('variant'):
        if item.variant:
            Inventory.objects.filter(variant=item.variant).update(
                quantity_available=F('quantity_available') + item.quantity
            )
            InventoryLog.objects.create(
                variant=item.variant, change_quantity=item.quantity, reason=log_reason,
                reference_order=order, performed_by=performed_by,
            )

    if order.payment_status == 'completed':
        for seller_id, (amount, quantity) in _seller_totals(order).items():
            Seller.objects.filter(pk=seller_id).update(
                total_sales=Greatest(F('total_sales') - amount, Decimal('0')),
                products_sold=Greatest(F('products_sold') - quantity, 0),
            )
        SellerPayout.objects.filter(
            payment__order=order, payout_status='pending',
        ).update(payout_status='on_hold')
    return order
