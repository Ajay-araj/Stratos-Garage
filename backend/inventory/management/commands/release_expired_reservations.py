"""Release expired cart reservations: python manage.py release_expired_reservations [--dry-run]"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from inventory.models import StockReservation
from inventory.services import release_expired_reservations


class Command(BaseCommand):
    help = 'Release expired stock reservations and sync quantity_reserved.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Only report what would be released.')

    def handle(self, *args, **options):
        if options['dry_run']:
            count = StockReservation.objects.filter(
                is_released=False, expires_at__lte=timezone.now(),
            ).count()
            self.stdout.write(self.style.WARNING(f'[DRY RUN] Would release {count} expired reservation(s).'))
            return
        released = release_expired_reservations()
        self.stdout.write(self.style.SUCCESS(f'Released {released} expired reservation(s).'))
