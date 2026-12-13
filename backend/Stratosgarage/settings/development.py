from .base import *

DEBUG = True
ALLOWED_HOSTS = ['*']

# Plain http on localhost
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False

# Simulated payments are on by default locally until real Razorpay keys are added.
DEMO_PAYMENTS = config('DEMO_PAYMENTS', default=True, cast=bool) and not RAZORPAY_ENABLED
