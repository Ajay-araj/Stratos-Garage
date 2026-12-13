import logging
import uuid
from datetime import timedelta

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import F
from django.db.models.functions import Greatest
from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone

from .models import Cart, CartItem, Order, OrderItem, Notification, Shipment
from .serializers import (
    CartSerializer, CartItemSerializer, OrderSerializer,
    ShippingAddressSerializer, NotificationSerializer, ShipmentSerializer,
)
from products.models import Product, ProductVariant, Coupon
from inventory.models import Inventory, InventoryLog, StockReservation
from inventory.services import release_expired_reservations, release_reserved_stock
from payments.models import Payment
from users.email_utils import dispatch_order_status_email
from .services import (
    CANCELLABLE_STATUSES, CLOSED_STATUSES, cancel_order, mark_order_paid,
    notify as _notify, send_new_order_emails,
)

logger = logging.getLogger(__name__)

CART_RESERVATION_MINUTES = 30


def _release_cart_item_reservations(cart_item):
    """Release all active reservations for a cart item; decrement inventory.quantity_reserved."""
    reservations = StockReservation.objects.filter(
        cart_item=cart_item,
        is_released=False,
    )
    total_released = sum(r.quantity_reserved for r in reservations)
    if total_released:
        reservations.update(is_released=True)
        release_reserved_stock(cart_item.variant_id, total_released)


# ─── Cart ─────────────────────────────────────────────────────────────────────

class CartView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        cart_qs = Cart.objects.prefetch_related(
            'items__variant__product__images',
            'items__variant__inventory',
            'items__variant__attributes__attribute_type',
            'coupon',
        ).get(pk=cart.pk)
        return Response(CartSerializer(cart_qs, context={'request': request}).data)


class CartAddView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        variant_id = request.data.get('variant_id')
        product_id = request.data.get('product_id')
        
        try:
            quantity = int(request.data.get('quantity', 1))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid quantity.'}, status=status.HTTP_400_BAD_REQUEST)

        if not variant_id and not product_id:
            return Response({'error': 'variant_id or product_id is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if quantity < 1:
            return Response({'error': 'Quantity must be at least 1.'}, status=status.HTTP_400_BAD_REQUEST)

        if variant_id:
            variant = get_object_or_404(
                ProductVariant, pk=variant_id, is_active=True, product__is_active=True,
            )
        else:
            product = get_object_or_404(Product, pk=product_id, is_active=True)
            variant = product.variants.filter(is_active=True).first()
            if not variant:
                return Response({'error': 'No variants available for this product.'}, status=status.HTTP_400_BAD_REQUEST)

        release_expired_reservations([variant.pk])
        with transaction.atomic():
            inventory = Inventory.objects.select_for_update().filter(variant=variant).first()
            if not inventory:
                return Response({'error': 'Inventory record not found for this variant.'}, status=status.HTTP_400_BAD_REQUEST)

            cart, _ = Cart.objects.get_or_create(user=request.user)
            existing_item = CartItem.objects.filter(cart=cart, variant=variant).first()
            existing_qty = existing_item.quantity if existing_item else 0

            # Find existing active reservation for this user/cart/variant
            existing_reservation = None
            existing_reserved_qty = 0
            if existing_item:
                existing_reservation = StockReservation.objects.select_for_update().filter(
                    cart_item=existing_item,
                    is_released=False,
                    expires_at__gt=timezone.now(),
                ).first()
                existing_reserved_qty = existing_reservation.quantity_reserved if existing_reservation else 0

            desired_total_qty = existing_qty + quantity
            # Effective available = physical stock minus OTHER users' reservations
            effective_available = inventory.quantity_available - inventory.quantity_reserved + existing_reserved_qty

            if effective_available < desired_total_qty:
                return Response(
                    {'error': f'Only {effective_available} units available.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            expires_at = timezone.now() + timedelta(minutes=CART_RESERVATION_MINUTES)

            if existing_item:
                existing_item.quantity = desired_total_qty
                existing_item.save(update_fields=['quantity'])
                item = existing_item

                if existing_reservation:
                    qty_diff = desired_total_qty - existing_reserved_qty
                    existing_reservation.quantity_reserved = desired_total_qty
                    existing_reservation.expires_at = expires_at
                    existing_reservation.save(update_fields=['quantity_reserved', 'expires_at'])
                    Inventory.objects.filter(pk=inventory.pk).update(
                        quantity_reserved=F('quantity_reserved') + qty_diff
                    )
                else:
                    # Previous reservation expired — create fresh one
                    StockReservation.objects.create(
                        variant=variant, cart_item=item,
                        quantity_reserved=desired_total_qty, expires_at=expires_at,
                    )
                    Inventory.objects.filter(pk=inventory.pk).update(
                        quantity_reserved=F('quantity_reserved') + desired_total_qty
                    )
            else:
                item = CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)
                StockReservation.objects.create(
                    variant=variant, cart_item=item,
                    quantity_reserved=quantity, expires_at=expires_at,
                )
                Inventory.objects.filter(pk=inventory.pk).update(
                    quantity_reserved=F('quantity_reserved') + quantity
                )

        return Response(CartItemSerializer(item, context={'request': request}).data, status=status.HTTP_200_OK)


class CartItemUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        cart = get_object_or_404(Cart, user=request.user)
        item = get_object_or_404(CartItem, pk=pk, cart=cart)
        try:
            quantity = int(request.data.get('quantity', item.quantity))
        except (ValueError, TypeError):
            return Response({'error': 'Invalid quantity.'}, status=status.HTTP_400_BAD_REQUEST)

        if quantity < 1:
            return Response({'error': 'Quantity must be at least 1.'}, status=status.HTTP_400_BAD_REQUEST)

        release_expired_reservations([item.variant_id])
        with transaction.atomic():
            inventory = Inventory.objects.select_for_update().filter(variant=item.variant).first()
            if not inventory:
                return Response({'error': 'Inventory not found.'}, status=status.HTTP_400_BAD_REQUEST)

            existing_reservation = StockReservation.objects.select_for_update().filter(
                cart_item=item, is_released=False, expires_at__gt=timezone.now()
            ).first()
            existing_reserved_qty = existing_reservation.quantity_reserved if existing_reservation else 0

            effective_available = inventory.quantity_available - inventory.quantity_reserved + existing_reserved_qty
            if effective_available < quantity:
                return Response(
                    {'error': f'Only {effective_available} units available.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            qty_diff = quantity - existing_reserved_qty
            expires_at = timezone.now() + timedelta(minutes=CART_RESERVATION_MINUTES)

            if existing_reservation:
                existing_reservation.quantity_reserved = quantity
                existing_reservation.expires_at = expires_at
                existing_reservation.save(update_fields=['quantity_reserved', 'expires_at'])
            else:
                StockReservation.objects.create(
                    variant=item.variant, cart_item=item,
                    quantity_reserved=quantity, expires_at=expires_at,
                )

            Inventory.objects.filter(pk=inventory.pk).update(
                quantity_reserved=F('quantity_reserved') + qty_diff
            )
            item.quantity = quantity
            item.save(update_fields=['quantity'])

        return Response(CartItemSerializer(item, context={'request': request}).data)

    def delete(self, request, pk):
        cart = get_object_or_404(Cart, user=request.user)
        item = get_object_or_404(CartItem, pk=pk, cart=cart)
        with transaction.atomic():
            _release_cart_item_reservations(item)
            item.delete()
        # 200 OK with body — 204 must carry no body (RFC 7231)
        return Response({'message': 'Item removed from cart.'}, status=status.HTTP_200_OK)


class CartClearView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        with transaction.atomic():
            for item in cart.items.select_related('variant').all():
                _release_cart_item_reservations(item)
            cart.items.all().delete()
        return Response({'message': 'Cart cleared.'})


class CartApplyCouponView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = str(request.data.get('code') or '').strip().upper()
        cart, _ = Cart.objects.get_or_create(user=request.user)

        if not code:
            cart.coupon = None
            cart.save(update_fields=['coupon'])
            return Response({'message': 'Coupon removed.'})

        coupon = get_object_or_404(Coupon, code=code)
        valid, msg = coupon.is_valid()
        if not valid:
            return Response({'error': msg}, status=status.HTTP_400_BAD_REQUEST)

        used_times = Order.objects.filter(
            user=request.user, coupon=coupon,
        ).exclude(order_status='cancelled').count()
        if used_times >= coupon.per_user_limit:
            return Response({'error': 'You have already used this coupon.'}, status=status.HTTP_400_BAD_REQUEST)

        cart.coupon = coupon
        if cart.items.exists() and cart.discount_amount <= 0:
            return Response(
                {'error': 'This coupon does not apply to the items in your cart.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        cart.save(update_fields=['coupon'])
        return Response({'message': f"Coupon '{code}' applied.", 'discount': str(cart.discount_amount)})


# ─── Orders ───────────────────────────────────────────────────────────────────

class PlaceOrderView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        shipping_serializer = ShippingAddressSerializer(data=request.data)
        shipping_serializer.is_valid(raise_exception=True)

        payment_method = str(request.data.get('payment_method') or 'razorpay').lower()
        if payment_method not in dict(Order.PAYMENT_METHODS):
            return Response({'error': 'Invalid payment method.'}, status=status.HTTP_400_BAD_REQUEST)

        cart = get_object_or_404(Cart, user=request.user)
        release_expired_reservations(list(cart.items.values_list('variant_id', flat=True)))

        with transaction.atomic():
            # Locking the cart makes a double-clicked "Place order" wait, then find it empty.
            cart = Cart.objects.select_for_update().get(pk=cart.pk)
            items = list(
                cart.items
                .select_related('variant__product__seller')
                .prefetch_related('variant__product__images', 'variant__attributes__attribute_type')
            )
            if not items:
                return Response({'error': 'Your cart is empty.'}, status=status.HTTP_400_BAD_REQUEST)

            inventories = {
                inv.variant_id: inv
                for inv in Inventory.objects.select_for_update()
                .filter(variant_id__in=[item.variant_id for item in items]).order_by('variant_id')
            }
            # Stock this buyer already holds through their own cart.
            own_reserved = {}
            for res in StockReservation.objects.filter(cart_item__in=items, is_released=False):
                own_reserved[res.variant_id] = own_reserved.get(res.variant_id, 0) + res.quantity_reserved

            for item in items:
                name = item.variant.product.name
                if not (item.variant.is_active and item.variant.product.is_active):
                    return Response(
                        {'error': f"'{name}' is no longer available. Please remove it from your cart."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                inv = inventories.get(item.variant_id)
                sellable = 0
                if inv:
                    others = max(inv.quantity_reserved - own_reserved.get(item.variant_id, 0), 0)
                    sellable = max(inv.quantity_available - others, 0)
                if sellable < item.quantity:
                    return Response(
                        {'error': f"Only {sellable} units of '{name}' available."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            discount = cart.discount_amount
            coupon = cart.coupon if discount else None
            order = Order.objects.create(
                user=request.user,
                coupon=coupon,
                coupon_code=coupon.code if coupon else '',
                coupon_discount=discount,
                subtotal=cart.subtotal,
                total_price=cart.total,
                payment_method=payment_method,
                expected_delivery=timezone.localdate() + timedelta(days=5),
                **shipping_serializer.validated_data,
            )

            for item in items:
                product = item.variant.product
                images = list(product.images.all())
                primary = next((img for img in images if img.is_primary), None) or (images[0] if images else None)
                image_url = request.build_absolute_uri(primary.image.url) if primary and primary.image else ''

                OrderItem.objects.create(
                    order=order,
                    variant=item.variant,
                    seller=product.seller,
                    product_name=product.name,
                    variant_sku=item.variant.sku,
                    variant_description=', '.join(
                        f"{va.attribute_type.display_name}: {va.value}"
                        for va in item.variant.attributes.all()
                    )[:500],
                    product_image=image_url if len(image_url) <= 500 else '',
                    quantity=item.quantity,
                    unit_price=item.variant.price,
                )
                Inventory.objects.filter(variant_id=item.variant_id).update(
                    quantity_available=F('quantity_available') - item.quantity,
                    quantity_reserved=Greatest(
                        F('quantity_reserved') - own_reserved.get(item.variant_id, 0), 0,
                    ),
                )
                InventoryLog.objects.create(
                    variant=item.variant, change_quantity=-item.quantity, reason='purchase',
                    reference_order=order, performed_by=request.user,
                )

            StockReservation.objects.filter(cart_item__in=items, is_released=False).update(is_released=True)

            if coupon:
                Coupon.objects.filter(pk=coupon.pk).update(times_used=F('times_used') + 1)

            if payment_method == 'cod':
                Payment.objects.create(
                    order=order, user=request.user, payment_gateway='cod', payment_method='cod',
                    gateway_order_id=f'COD_{uuid.uuid4().hex[:12].upper()}',
                    amount=order.total_price, status='pending',
                )

            cart.items.all().delete()
            cart.coupon = None
            cart.save(update_fields=['coupon'])

            _notify(
                request.user, 'order_placed',
                f"Order #{order.order_number} Placed!",
                f"Your order has been placed successfully. Total: ₹{order.total_price}",
                order=order,
            )

        logger.info('Order %s placed by user %s', order.order_number, request.user.pk)
        if payment_method == 'cod':  # online orders are confirmed by email once paid
            send_new_order_emails(order)
        return Response(
            {
                'success': True,
                'message': 'Order Placed Successfully',
                'order': OrderSerializer(order).data,
            },
            status=status.HTTP_201_CREATED,
        )


class OrderListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        orders = (
            Order.objects
            .filter(user=request.user)
            .prefetch_related('items', 'shipment')
            .order_by('-created_at')
        )
        return Response(OrderSerializer(orders, many=True).data)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_number):
        order = get_object_or_404(
            Order.objects.prefetch_related('items', 'shipment'),
            order_number=order_number,
            user=request.user,
        )
        return Response(OrderSerializer(order).data)


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_number):
        order = get_object_or_404(Order, order_number=order_number, user=request.user)
        order = cancel_order(
            order.pk, performed_by=request.user, log_reason='return',
            allowed_statuses=CANCELLABLE_STATUSES,
        )
        if order is None:
            return Response(
                {'error': 'Only pending or confirmed orders can be cancelled.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        _notify(
            request.user, 'order_cancelled',
            f"Order #{order.order_number} Cancelled",
            "Your order has been cancelled and stock restored.",
            order=order,
        )
        dispatch_order_status_email(
            user_email=request.user.email,
            first_name=request.user.first_name or request.user.username,
            order_id=order.order_number,
            status='cancelled',
            message='Your order has been cancelled successfully. Any applicable refund will be processed soon.',
        )
        return Response({'message': 'Order cancelled.', 'order': OrderSerializer(order).data})


class ReturnRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_number):
        order = get_object_or_404(Order, order_number=order_number, user=request.user)
        if order.order_status != 'delivered':
            return Response(
                {'error': 'Only delivered orders can be returned.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reason = str(request.data.get('reason') or '').strip()
        if not reason:
            return Response({'error': 'Return reason is required.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            order.order_status = 'return_requested'
            order.save(update_fields=['order_status', 'updated_at'])
            order.items.all().update(return_status='requested', return_reason=reason)

        return Response({'message': 'Return request submitted.', 'order': OrderSerializer(order).data})


# ─── Seller Orders ──────────────────────────────────────────────────────────────

class SellerOrderListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if getattr(request.user, 'role', '') != 'seller' or not hasattr(request.user, 'seller_profile'):
            return Response({'error': 'Permission denied.'}, status=status.HTTP_403_FORBIDDEN)
        
        orders = (
            Order.objects
            .filter(items__seller=request.user.seller_profile)
            .distinct()
            .prefetch_related('items', 'shipment')
            .order_by('-created_at')
        )
        return Response(OrderSerializer(orders, many=True).data)


class SellerOrderStatusView(APIView):
    """PATCH — a seller moves an order forward, or cancels it before it ships."""
    permission_classes = [IsAuthenticated]

    FLOW = ['pending', 'payment_confirmed', 'packed', 'shipped', 'out_for_delivery', 'delivered']
    MESSAGES = {
        'packed': 'Your order is packed and ready to be shipped.',
        'shipped': 'Your order is on the way.',
        'out_for_delivery': 'Your order is out for delivery.',
        'delivered': 'Your order has been delivered. Enjoy your ride!',
        'cancelled': 'Your order has been cancelled by the seller.',
    }

    @staticmethod
    def _bad(message):
        return Response({'error': message}, status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, order_number):
        if getattr(request.user, 'role', '') != 'seller' or not hasattr(request.user, 'seller_profile'):
            return Response({'error': 'Permission denied.'}, status=status.HTTP_403_FORBIDDEN)

        order = Order.objects.filter(
            order_number=order_number, items__seller=request.user.seller_profile,
        ).distinct().first()
        if not order:
            return Response({'error': 'Not found'}, status=status.HTTP_404_NOT_FOUND)

        new_status = request.data.get('status')
        if new_status == 'cancelled':
            order = cancel_order(
                order.pk, performed_by=request.user, log_reason='manual_adjustment',
                allowed_statuses=(*CANCELLABLE_STATUSES, 'packed'),
            )
            if order is None:
                return self._bad('This order can no longer be cancelled.')
        elif new_status not in self.FLOW:
            return self._bad('Invalid status')
        else:
            if order.order_status not in self.FLOW:
                return self._bad(f'This order is {order.get_order_status_display().lower()} and cannot be updated.')
            if self.FLOW.index(new_status) <= self.FLOW.index(order.order_status):
                return self._bad('An order can only move forward.')

            is_cod = order.payment_method == 'cod'
            if order.payment_status != 'completed' and not is_cod:
                return self._bad('The buyer has not paid for this order yet.')

            order.order_status = new_status
            order.save(update_fields=['order_status', 'updated_at'])
            # Cash is collected on delivery (or earlier, if the seller confirms it).
            if is_cod and new_status in ('payment_confirmed', 'delivered'):
                order = mark_order_paid(order.pk)

        message = self.MESSAGES.get(new_status)
        if message:
            label = new_status.replace('_', ' ')
            _notify(
                order.user, f'order_{new_status}', f"Order #{order.order_number} {label.title()}",
                message, order=order,
            )
            dispatch_order_status_email(
                user_email=order.user.email,
                first_name=order.user.first_name or order.user.username,
                order_id=order.order_number,
                status=label,
                message=message,
            )
        return Response(OrderSerializer(order).data)


# ─── Shipment ─────────────────────────────────────────────────────────────────

class ShipmentUpdateView(APIView):
    """PATCH /api/orders/<order_number>/shipment/ — Seller creates/updates shipment."""
    permission_classes = [IsAuthenticated]

    def patch(self, request, order_number):
        order = get_object_or_404(
            Order.objects
            .select_related('user')
            .prefetch_related('items__seller'),
            order_number=order_number,
        )

        is_admin = request.user.is_staff or request.user.role == 'admin'
        is_seller_owner = (
            request.user.role == 'seller'
            and hasattr(request.user, 'seller_profile')
            and order.items.filter(seller=request.user.seller_profile).exists()
        )

        if not (is_admin or is_seller_owner):
            return Response({'error': 'Permission denied.'}, status=status.HTTP_403_FORBIDDEN)

        if order.order_status in CLOSED_STATUSES:
            return Response(
                {'error': f'This order is {order.get_order_status_display().lower()}.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_cod = order.payment_method == 'cod'
        if (request.data.get('status') in ('in_transit', 'out_for_delivery', 'delivered')
                and order.payment_status != 'completed' and not is_cod):
            return Response(
                {'error': 'The buyer has not paid for this order yet.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # tracking_number is required (and unique) when the shipment is first created.
        shipment = Shipment.objects.filter(order=order).first()
        serializer = ShipmentSerializer(shipment, data=request.data, partial=shipment is not None)
        if serializer.is_valid():
            shipment = serializer.save(order=order)

            if shipment.status == 'delivered' and order.order_status != 'delivered':
                order.order_status = 'delivered'
                order.save(update_fields=['order_status', 'updated_at'])
                if is_cod:
                    mark_order_paid(order.pk)
                _notify(
                    order.user, 'order_delivered',
                    f"Order #{order.order_number} Delivered!",
                    "Your order has been delivered. Enjoy your ride!",
                    order=order,
                )
            elif shipment.status == 'in_transit' and order.order_status in CANCELLABLE_STATUSES + ('packed',):
                order.order_status = 'shipped'
                order.save(update_fields=['order_status', 'updated_at'])
                _notify(
                    order.user, 'order_shipped',
                    f"Order #{order.order_number} Shipped!",
                    f"Tracking: {shipment.tracking_number} via {shipment.get_carrier_display()}",
                    order=order,
                )
            return Response(ShipmentSerializer(shipment).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ─── Notifications ────────────────────────────────────────────────────────────

class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = (
            request.user.notifications
            .select_related('related_order')
            .order_by('-created_at')[:50]
        )
        return Response(NotificationSerializer(notifications, many=True).data)


class NotificationMarkReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notif = get_object_or_404(Notification, pk=pk, user=request.user)
        notif.is_read = True
        notif.save(update_fields=['is_read'])
        return Response({'message': 'Marked as read.'})


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = request.user.notifications.filter(is_read=False).update(is_read=True)
        return Response({'message': f"{updated} notification(s) marked as read."})


# ─── Demo Payment ─────────────────────────────────────────────────────────────

class MarkOrderPaidView(APIView):
    """
    POST /api/orders/<order_number>/mark-paid/ — simulated payment for demos.

    Disabled unless DEMO_PAYMENTS is on, which is impossible once Razorpay keys are set.
    Only the buyer can use it, and only for their own order.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, order_number):
        if not settings.DEMO_PAYMENTS:
            return Response({'error': 'Demo payments are disabled.'}, status=status.HTTP_403_FORBIDDEN)
        order = get_object_or_404(Order, order_number=order_number, user=request.user)
        if order.payment_method == 'cod' or order.order_status in CLOSED_STATUSES:
            return Response({'error': 'This order cannot be paid online.'}, status=status.HTTP_400_BAD_REQUEST)
        mark_order_paid(order.pk)
        return Response({'message': 'Order marked as paid successfully'})


class OrderInvoiceView(APIView):
    """GET /api/orders/<order_number>/invoice/ — Generate PDF Invoice."""
    permission_classes = [IsAuthenticated]

    def get(self, request, order_number):
        order = get_object_or_404(Order.objects.prefetch_related('items__seller'), order_number=order_number, user=request.user)
        if order.payment_status != 'completed':
            return Response({'error': 'Invoice is only available for paid orders.'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib import colors
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet
            from xml.sax.saxutils import escape
        except ImportError:
            return Response({'error': 'PDF generation library not installed.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="Invoice_{order.order_number}.pdf"'
        
        doc = SimpleDocTemplate(response, pagesize=letter)
        elements = []
        styles = getSampleStyleSheet()
        
        elements.append(Paragraph(f"<b>INVOICE - STRATOS GARAGE</b>", styles['Title']))
        elements.append(Spacer(1, 12))
        
        elements.append(Paragraph(f"<b>Order ID:</b> {order.order_number}", styles['Normal']))
        elements.append(Paragraph(f"<b>Date:</b> {order.created_at.strftime('%Y-%m-%d')}", styles['Normal']))
        elements.append(Paragraph(f"<b>Payment Status:</b> {order.get_payment_status_display()}", styles['Normal']))
        elements.append(Paragraph(f"<b>Expected Delivery:</b> {order.expected_delivery.strftime('%Y-%m-%d') if order.expected_delivery else 'TBA'}", styles['Normal']))
        elements.append(Spacer(1, 12))
        
        buyer_info = f"<b>Buyer:</b><br/>Name: {escape(order.shipping_name)}<br/>Phone: {escape(order.shipping_phone)}<br/>Address: {escape(order.shipping_address_line1)}, {escape(order.shipping_city)}, {escape(order.shipping_state)} {escape(order.shipping_pincode)}"
        elements.append(Paragraph(buyer_info, styles['Normal']))
        elements.append(Spacer(1, 12))
        
        sellers = list({item.seller.store_name for item in order.items.all() if item.seller})
        seller_info = f"<b>Seller(s):</b> {escape(', '.join(sellers))}"
        elements.append(Paragraph(seller_info, styles['Normal']))
        elements.append(Spacer(1, 12))
        
        data = [['Item', 'Qty', 'Unit Price', 'Subtotal']]
        for item in order.items.all():
            data.append([Paragraph(escape(item.product_name), styles['Normal']), str(item.quantity), f"INR {item.unit_price}", f"INR {item.subtotal}"])
            
        data.append(['', '', 'Subtotal', f"INR {order.subtotal}"])
        data.append(['', '', 'Shipping', "INR 0.00"])
        if order.coupon_discount > 0:
            data.append(['', '', 'Discount', f"-INR {order.coupon_discount}"])
        data.append(['', '', 'Total', f"INR {order.total_price}"])
        
        table = Table(data, colWidths=[250, 50, 100, 100])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(table)
        
        doc.build(elements)
        return response
