"""Periodic Celery tasks for Stratos Garage (email tasks live in users/tasks.py)."""
import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task
def release_expired_reservations_task():
    """Release expired stock reservations (runs every 5 min via Celery beat)."""
    from inventory.services import release_expired_reservations

    released = release_expired_reservations()
    if released:
        logger.info('[celery] Released %s expired reservations.', released)
    return {'released': released}
