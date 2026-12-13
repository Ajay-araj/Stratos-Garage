"""
One-time repair for old orders that were packed/shipped/delivered while payment_status
stayed 'pending'.

    python fix_pending_payments.py --dry-run   # default: only list them
    python fix_pending_payments.py --apply     # mark them as paid
"""
import argparse
import os


def get_default_settings_module():
    return 'Stratosgarage.settings.production'


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--dry-run', action='store_true', help='List the orders without changing them.')
    mode.add_argument('--apply', action='store_true', help='Mark the listed orders as paid.')
    return parser


def main():
    args = build_parser().parse_args()
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', get_default_settings_module())

    import django
    django.setup()
    from orders.models import Order
    from orders.services import mark_order_paid

    orders = list(Order.objects.filter(
        payment_status='pending',
        order_status__in=['payment_confirmed', 'packed', 'shipped', 'out_for_delivery', 'delivered'],
    ).exclude(payment_method='cod'))
    print(f'Found {len(orders)} order(s) with a mismatched payment status.')
    for order in orders:
        print(f'  #{order.order_number} | {order.order_status} | {order.total_price}')
        if args.apply:
            mark_order_paid(order.pk)
    print('Done.' if args.apply else 'Nothing changed. Re-run with --apply to fix them.')


if __name__ == '__main__':
    main()
