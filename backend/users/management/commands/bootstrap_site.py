"""
Prepare a freshly deployed database. Runs on every container start and is safe to repeat.

  * creates the categories linked from the website (without them sellers cannot add products)
  * creates an admin when ADMIN_EMAIL and ADMIN_PASSWORD are set and that user does not exist
  * adds demo products when SEED_DEMO_PRODUCTS=True (or --demo) and the shop has no products
"""
from decimal import Decimal
from pathlib import Path

from decouple import config
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction

from inventory.models import Inventory
from products.models import Category, Product, ProductImage, ProductVariant
from sellers.models import Seller

CATEGORIES = [
    ('Motorcycles', 'motorcycles'),
    ('Riding Gear', 'riding-gear'),
    ('Performance Parts', 'performance-parts'),
    ('Racing Collection', 'racing-collection'),
]

DEMO_PRODUCTS = [
    ('Pro Track Leather Race Suit', 'racing-collection', 42999, 'racing-suit.jpg',
     'One-piece leather race suit with external shoulder and knee protection.'),
    ('GP Short Slip-On Exhaust', 'performance-parts', 18999, 'sc-exhaust.jpg',
     'Compact matte-black slip-on silencer with clamp and spring kit.'),
    ('Titanium Full Exhaust System', 'performance-parts', 89999, 'full-system.jpg',
     'Full header-to-muffler system for less weight and a deeper sound.'),
    ('Armoured Motocross Gloves', 'riding-gear', 1499, 'ktm-gloves.jpg',
     'Breathable full-finger gloves with hard knuckle protection.'),
    ('Carbon Tip Slip-On Exhaust', 'performance-parts', 24999, 'akra-slip-on.webp',
     'Hexagonal slip-on silencer with a carbon-look end cap.'),
    ('Dual Sport Adventure Helmet', 'riding-gear', 12499, 'adventure-helmet.jpg',
     'Peaked adventure helmet with a wide visor for road and trail.'),
    ('Air Mesh Riding Jacket', 'riding-gear', 8999, 'air-jacket.jpg',
     'Ventilated mesh jacket with armour and high-visibility panels.'),
    ('Universal Carbon Silencer Kit', 'performance-parts', 6999, 'carbon-silencer.jpg',
     'Universal silencer with welding adapter, clamp, springs and strap.'),
]

IMAGE_DIR = Path(settings.BASE_DIR) / 'products' / 'seed_images'


class Command(BaseCommand):
    help = 'Create categories, the admin account and (optionally) demo products.'

    def add_arguments(self, parser):
        parser.add_argument('--demo', action='store_true', help='Also add the demo products.')

    def handle(self, *args, **options):
        for order, (name, slug) in enumerate(CATEGORIES):
            Category.objects.get_or_create(slug=slug, defaults={'name': name, 'sort_order': order})

        self._create_admin()
        if options['demo'] or config('SEED_DEMO_PRODUCTS', default=False, cast=bool):
            self._create_demo_products()
        self.stdout.write(self.style.SUCCESS('Site bootstrap complete.'))

    def _create_admin(self):
        email = config('ADMIN_EMAIL', default='').strip().lower()
        password = config('ADMIN_PASSWORD', default='')
        if not (email and password):
            return
        User = get_user_model()
        if User.objects.filter(email__iexact=email).exists():
            return  # never reset the password of an existing account
        username = 'admin'
        while User.objects.filter(username=username).exists():
            username += '1'
        User.objects.create_superuser(username=username, email=email, password=password)
        self.stdout.write(f'Created admin account "{username}".')

    def _create_demo_products(self):
        if Product.objects.exists():
            return
        User = get_user_model()
        user, created = User.objects.get_or_create(
            username='stratos_official',
            defaults={'email': 'store@stratosgarage.example', 'role': 'seller', 'is_email_verified': True},
        )
        if created:
            user.set_unusable_password()
            user.save()
        seller, _ = Seller.objects.get_or_create(
            user=user,
            defaults={'store_name': 'Stratos Official', 'is_verified': True, 'verification_status': 'approved'},
        )
        for name, category, price, image, description in DEMO_PRODUCTS:
            with transaction.atomic():
                product = Product.objects.create(
                    seller=seller, category=Category.objects.get(slug=category), name=name,
                    description=description, short_description=description, base_price=Decimal(price),
                )
                variant = ProductVariant.objects.create(
                    product=product, sku=f'DEMO-{product.pk:04d}', price=product.base_price,
                )
                Inventory.objects.create(variant=variant, quantity_available=25)
                with open(IMAGE_DIR / image, 'rb') as fh:
                    ProductImage.objects.create(
                        product=product, image=File(fh, name=image), alt_text=name, is_primary=True,
                    )
        self.stdout.write(f'Added {len(DEMO_PRODUCTS)} demo products.')
