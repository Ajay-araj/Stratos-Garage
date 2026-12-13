"""Stock helpers shared by the API, the management command and Celery."""
from django.db import transaction
from django.db.models import F, Sum
from django.db.models.functions import Greatest
from django.utils import timezone

from .models import Inventory, StockReservation


def release_reserved_stock(variant_id, quantity):
    """Lower quantity_reserved, never going below zero."""
    if quantity:
        Inventory.objects.filter(variant_id=variant_id).update(
            quantity_reserved=Greatest(F('quantity_reserved') - quantity, 0)
        )


def release_expired_reservations(variant_ids=None) -> int:
    """
    Give stock held by expired cart reservations back.

    Called before every stock check, so the shop stays correct even when no Celery
    worker or cron job is running.
    """
    expired = StockReservation.objects.filter(is_released=False, expires_at__lte=timezone.now())
    if variant_ids is not None:
        expired = expired.filter(variant_id__in=variant_ids)

    released = 0
    for variant_id in sorted(set(expired.values_list('variant_id', flat=True))):
        with transaction.atomic():
            # Same lock order as cart/checkout (inventory first) to avoid deadlocks.
            Inventory.objects.select_for_update().filter(variant_id=variant_id).first()
            rows = expired.filter(variant_id=variant_id)
            total = rows.aggregate(total=Sum('quantity_reserved'))['total'] or 0
            released += rows.update(is_released=True)
            release_reserved_stock(variant_id, total)
    return released
