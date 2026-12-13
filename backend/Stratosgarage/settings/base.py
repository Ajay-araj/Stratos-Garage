"""
Django settings for Stratosgarage project — Production-grade.
"""

from pathlib import Path
from datetime import timedelta
import dj_database_url
from decouple import config


def split_csv(value: str, default: str):
    raw = value if value else default
    return [item.strip() for item in raw.split(',') if item and item.strip()]


BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = config('SECRET_KEY', default='django-insecure-dev-key-change-in-production')
DEBUG = config('DEBUG', default=True, cast=bool)
ALLOWED_HOSTS = split_csv(config('ALLOWED_HOSTS', default='localhost,127.0.0.1'), 'localhost,127.0.0.1')

# Render injects the public hostname of the service; accept it automatically.
RENDER_EXTERNAL_HOSTNAME = config('RENDER_EXTERNAL_HOSTNAME', default='')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_filters',
    'drf_spectacular',
    'django_celery_beat',
    # Local apps
    'users',
    'sellers',
    'products',
    'inventory',
    'orders',
    'payments',
    'wishlist',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'Stratosgarage.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'Stratosgarage.wsgi.application'

# ── Database ───────────────────────────────────────────────────────────────────
# Hosted databases (Neon, Render, Supabase...) give one DATABASE_URL.
# Local / docker-compose setups can keep using the separate DB_* variables.
DATABASE_URL = config('DATABASE_URL', default='')
if DATABASE_URL:
    DATABASES = {
        'default': dj_database_url.parse(DATABASE_URL, conn_max_age=60, conn_health_checks=True)
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': config('DB_NAME', default='stratogarage_db'),
            'USER': config('DB_USER', default='postgres'),
            'PASSWORD': config('DB_PASSWORD', default='0000'),
            'HOST': config('DB_HOST', default='127.0.0.1'),
            'PORT': config('DB_PORT', default='5432'),
            'CONN_MAX_AGE': 60,
            'CONN_HEALTH_CHECKS': True,
        }
    }

AUTH_USER_MODEL = 'users.User'

AUTHENTICATION_BACKENDS = [
    'users.backends.EmailAuthBackend',   # primary: email + password
    'django.contrib.auth.backends.ModelBackend',  # fallback: username (admin, etc.)
]

# ── Auth Password Validators ───────────────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ── REST Framework ─────────────────────────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    # Explicitly declare parsers — prevents 'Unsupported media type' errors
    # when the renderer-only setting inadvertently limits DRF's parser selection.
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
        'rest_framework.parsers.MultiPartParser',
        'rest_framework.parsers.FormParser',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_PAGINATION_CLASS': 'Stratosgarage.pagination.StandardResultsPagination',
    'PAGE_SIZE': 12,
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '2000/hour',
        'user': '5000/hour',
        'login': '10/minute',
        'contact': '5/hour',
    },
    'EXCEPTION_HANDLER': 'Stratosgarage.exceptions.custom_exception_handler',
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

# ── JWT ────────────────────────────────────────────────────────────────────────
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# ── CORS ───────────────────────────────────────────────────────────────────────
def split_origins(value: str, default: str):
    # A trailing slash makes django-cors-headers refuse to start, so strip it.
    return [origin.rstrip('/') for origin in split_csv(value, default)]


FRONTEND_URL = config('FRONTEND_URL', default='http://localhost:3000').rstrip('/')

CORS_ALLOWED_ORIGINS = split_origins(
    config('CORS_ALLOWED_ORIGINS', default=''),
    'http://localhost:3000,http://localhost:5173',
)
if FRONTEND_URL not in CORS_ALLOWED_ORIGINS:
    CORS_ALLOWED_ORIGINS.append(FRONTEND_URL)
# Optional, e.g. ^https://stratos-garage-.*\.vercel\.app$ for Vercel preview builds
CORS_ALLOWED_ORIGIN_REGEXES = split_csv(config('CORS_ALLOWED_ORIGIN_REGEXES', default=''), '')
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = split_origins(config('CSRF_TRUSTED_ORIGINS', default=''), '') or list(CORS_ALLOWED_ORIGINS)
if RENDER_EXTERNAL_HOSTNAME:
    CSRF_TRUSTED_ORIGINS.append(f'https://{RENDER_EXTERNAL_HOSTNAME}')

# ── Razorpay (populate in .env) ────────────────────────────────────────────────
RAZORPAY_KEY_ID = config('RAZORPAY_KEY_ID', default='')
RAZORPAY_KEY_SECRET = config('RAZORPAY_KEY_SECRET', default='')
RAZORPAY_WEBHOOK_SECRET = config('RAZORPAY_WEBHOOK_SECRET', default='')
RAZORPAY_ENABLED = bool(RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET)
# Simulated online payment (no money moves). Never active together with real Razorpay keys.
DEMO_PAYMENTS = config('DEMO_PAYMENTS', default=False, cast=bool) and not RAZORPAY_ENABLED

# ── Internationalization ───────────────────────────────────────────────────────
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

# ── Static & Media ─────────────────────────────────────────────────────────────
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Uploaded images go to Cloudinary when CLOUDINARY_URL is set. Without it they are
# kept on the local disk, which free hosts wipe on every restart/deploy.
CLOUDINARY_URL = config('CLOUDINARY_URL', default='')
CLOUDINARY_FOLDER = config('CLOUDINARY_FOLDER', default='stratos-garage')
STORAGES = {
    'default': {
        'BACKEND': (
            'Stratosgarage.storage.CloudinaryMediaStorage' if CLOUDINARY_URL
            else 'django.core.files.storage.FileSystemStorage'
        ),
    },
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── Security Headers (enforced when DEBUG=False) ─────────────────────────────────────────
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
# HTTPS redirects, HSTS and secure cookies are switched on in settings/production.py

# ── Email ─────────────────────────────────────────────────────────────────────
# Priority: explicit EMAIL_BACKEND > Brevo HTTP API > SMTP (Gmail) > console.
# Brevo works over HTTPS, so it also works on hosts that block SMTP ports.
BREVO_API_KEY = config('BREVO_API_KEY', default='')
EMAIL_HOST = config('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
EMAIL_TIMEOUT = 10  # seconds — prevent SMTP hangs from blocking workers

if BREVO_API_KEY:
    _default_email_backend = 'Stratosgarage.email_backend.BrevoEmailBackend'
elif EMAIL_HOST_USER and EMAIL_HOST_PASSWORD:
    _default_email_backend = 'django.core.mail.backends.smtp.EmailBackend'
else:
    _default_email_backend = 'django.core.mail.backends.console.EmailBackend'
EMAIL_BACKEND = config('EMAIL_BACKEND', default='') or _default_email_backend
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default='') or (
    f'Stratos Garage <{EMAIL_HOST_USER or "noreply@stratosgarage.com"}>'
)
CONTACT_EMAIL = config('CONTACT_EMAIL', default='stratosgarage.dev@gmail.com')

# ── Redis & Celery (both optional) ────────────────────────────────────────────
# Only set USE_CELERY=True when a Celery worker is really running; otherwise queued
# emails would never be sent. When False, emails go out from a background thread.
REDIS_URL = config('REDIS_URL', default='')
USE_CELERY = config('USE_CELERY', default=False, cast=bool) and bool(REDIS_URL)

if REDIS_URL:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': REDIS_URL,
        }
    }
else:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}

CELERY_BROKER_URL = REDIS_URL or 'memory://'
CELERY_RESULT_BACKEND = REDIS_URL or None
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300          # 5 min hard limit
CELERY_TASK_SOFT_TIME_LIMIT = 240     # 4 min soft limit
CELERY_BEAT_SCHEDULE = {
    'release-expired-reservations': {
        'task': 'Stratosgarage.tasks.release_expired_reservations_task',
        'schedule': 300,  # every 5 minutes
    },
    'cleanup-unverified-accounts': {
        'task': 'users.tasks.cleanup_unverified_accounts_task',
        'schedule': 21600,  # every 6 hours
    },
}

# ── drf-spectacular (Swagger/OpenAPI) ────────────────────────────────────────
SPECTACULAR_SETTINGS = {
    'TITLE': 'Stratos Garage API',
    'DESCRIPTION': 'Production-grade REST API for Stratos Garage motorcycle e-commerce platform.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,
    'SORT_OPERATIONS': False,
    'ENUM_GENERATE_CHOICE_DESCRIPTION': False,
}

# ── Logging ─────────────────────────────────────────────────────────────────────────────
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{levelname}] {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '[{levelname}] {asctime} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
    'loggers': {
        'users': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
        'Stratosgarage': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
        'django': {
            'handlers': ['console'],
            'level': config('DJANGO_LOG_LEVEL', default='INFO'),
            'propagate': False,
        },
        'django.security': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        'payments': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'orders': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        'inventory': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
