"""
Django settings for Hoagy House Chicago.
"""

import importlib.util
from pathlib import Path
import os
import sys
from datetime import timedelta
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from .env
load_dotenv(BASE_DIR / '.env')

# Add apps folder to Python path
sys.path.insert(0, str(BASE_DIR / 'apps'))

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'django-insecure-dev-key')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = ['*'] if DEBUG else [
    host.strip() for host in os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if host.strip()
]

# Application definition
INSTALLED_APPS = [
    # Jazzmin must precede django.contrib.admin
    'jazzmin',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    
    # Third-party apps
    'rest_framework',
    'rest_framework.authtoken',
    'rest_framework_simplejwt',
    'corsheaders',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'allauth.socialaccount.providers.google',
    'dj_rest_auth',
    'dj_rest_auth.registration',
    
    # Local apps
    'authentication',
    'catalog',
    'cart',
    'orders',
    'payments',
    'content',
    'loyalty',
]

SITE_ID = 1

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',  # Must be at the very top for CORS
    'django.middleware.security.SecurityMiddleware',
    *(
        ['whitenoise.middleware.WhiteNoiseMiddleware']
        if importlib.util.find_spec('whitenoise')
        else []
    ),
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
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

WSGI_APPLICATION = 'config.wsgi.application'

# Database
# Using SQLite for development; swaps to PostgreSQL automatically if DATABASE_URL is configured
DATABASE_URL = os.getenv('DATABASE_URL', '')
if DATABASE_URL.startswith('postgres'):
    from urllib.parse import urlparse
    parsed = urlparse(DATABASE_URL)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': parsed.path.lstrip('/'),
            'USER': parsed.username or '',
            'PASSWORD': parsed.password or '',
            'HOST': parsed.hostname or 'localhost',
            'PORT': str(parsed.port or '5432'),
            'CONN_MAX_AGE': 60,
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Production Security Hardening (active when DEBUG=False)
if not DEBUG:
    SECURE_SSL_REDIRECT = os.getenv('SECURE_SSL_REDIRECT', 'True') == 'True'
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# Custom User Model
AUTH_USER_MODEL = 'authentication.CustomUser'

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'America/Chicago'
USE_I18N = True
USE_TZ = True

# Static & Media files
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Django REST Framework Settings
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'authentication.jwt_auth.SafeJWTAuthentication',
        'authentication.jwt_auth.CsrfExemptSessionAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '120/min',
        'user': '300/min',
        'payment': '15/min',
    },
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 24,
    'COERCE_DECIMAL_TO_STRING': False,
}

# SimpleJWT Settings
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(days=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': False,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# dj-rest-auth Settings
REST_AUTH = {
    'USE_JWT': True,
    'JWT_AUTH_COOKIE': None,
    'JWT_AUTH_REFRESH_COOKIE': None,
    'JWT_AUTH_HTTPONLY': False,
}

# AllAuth Settings
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'password1*', 'password2*']
ACCOUNT_EMAIL_VERIFICATION = 'none'
SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'SCOPE': ['profile', 'email'],
        'AUTH_PARAMS': {'access_type': 'online'},
        'OAUTH_PKCE_ENABLED': True,
    }
}
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin-allow-popups"
ALLOW_MOCK_AUTH = False

# CORS & CSRF Trusted Origins configuration
CORS_ALLOWED_ORIGINS = [
    origin.strip() for origin in os.getenv(
        'CORS_ALLOWED_ORIGINS',
        'http://localhost:5173,http://127.0.0.1:5173,http://localhost:5175,http://127.0.0.1:5175'
    ).split(',') if origin.strip()
]
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = list({
    *CORS_ALLOWED_ORIGINS,
    *[
        origin.strip() for origin in os.getenv(
            'CSRF_TRUSTED_ORIGINS',
            'http://localhost:5173,http://127.0.0.1:5173,http://localhost:5175,http://127.0.0.1:5175,https://hoagyhousechicago.com'
        ).split(',') if origin.strip()
    ],
})

# Clover Sandbox Configuration
CLOVER_ENV = os.getenv('CLOVER_ENV', 'sandbox')
CLOVER_MERCHANT_ID = os.getenv('CLOVER_MERCHANT_ID', 'RBTV5BG94XV61')
CLOVER_PUBLIC_KEY = os.getenv('CLOVER_PUBLIC_KEY', '8413e581bb78a13a73d02bd22a079a7d')
CLOVER_PRIVATE_TOKEN = os.getenv('CLOVER_PRIVATE_TOKEN', '3c62af5f-1e50-bbb9-b847-6143347aad79')
CLOVER_PLATFORM_API_URL = os.getenv('CLOVER_PLATFORM_API_URL', 'https://apisandbox.dev.clover.com')
CLOVER_ECOMMERCE_API_URL = os.getenv('CLOVER_ECOMMERCE_API_URL', 'https://scl-sandbox.dev.clover.com')
CLOVER_IFRAME_SDK_URL = os.getenv('CLOVER_IFRAME_SDK_URL', 'https://checkout.sandbox.dev.clover.com/sdk.js')
CLOVER_WEBHOOK_SECRET = os.getenv('CLOVER_WEBHOOK_SECRET', '')
FRONTEND_PUBLIC_HTTPS_URL = os.getenv('FRONTEND_PUBLIC_HTTPS_URL', '').rstrip('/')
ALLOW_MOCK_PAYMENTS = os.getenv('ALLOW_MOCK_PAYMENTS', 'False').lower() == 'true'

# Business Rules
CHICAGO_RESTAURANT_TAX_RATE = float(os.getenv('CHICAGO_RESTAURANT_TAX_RATE', '0.1025'))
LOCAL_DELIVERY_RADIUS_MILES = float(os.getenv('LOCAL_DELIVERY_RADIUS_MILES', '3.0'))
LOCAL_DELIVERY_FEE = float(os.getenv('LOCAL_DELIVERY_FEE', '3.99'))

# Geocoding & Driving Distance Providers (Hybrid: optional Google/Geoapify + free US Census/Nominatim/OSRM)
ENABLE_LIVE_GEOCODING = os.getenv('ENABLE_LIVE_GEOCODING', 'False' if 'test' in sys.argv else 'True').lower() == 'true'
GOOGLE_MAPS_API_KEY = os.getenv('GOOGLE_MAPS_API_KEY', '')
GEOAPIFY_API_KEY = os.getenv('GEOAPIFY_API_KEY', '')

# -----------------------------------------------------------------------------
# Jazzmin Admin Theme Configuration (Hoagy House Chicago Dark Theme)
# -----------------------------------------------------------------------------
JAZZMIN_SETTINGS = {
    "site_title": "Hoagy House Admin",
    "site_header": "Hoagy House Chicago",
    "site_brand": "HOAGY HOUSE",
    "site_logo_classes": "img-circle",
    "welcome_sign": "Welcome to Hoagy House Kitchen & Management Console",
    "copyright": "Hoagy House Chicago",
    "search_model": ["catalog.Product", "orders.ApplicationOrder", "authentication.CustomUser"],
    "user_avatar": None,

    # Top Menu Links
    "topmenu_links": [
        {"name": "Home", "url": "admin:index", "permissions": ["auth.view_user"]},
        {"name": "Live Kitchen Orders", "url": "admin:orders_applicationorder_changelist"},
        {"name": "Menu Catalog", "url": "admin:catalog_product_changelist"},
    ],

    # Navigation bar styling
    "show_sidebar": True,
    "navigation_expanded": True,
    "hide_apps": [],
    "hide_models": [],

    # Custom Icons
    "icons": {
        "auth": "fas fa-users-cog",
        "authentication.CustomUser": "fas fa-user",
        "authentication.SavedAddress": "fas fa-map-marker-alt",
        "catalog.Category": "fas fa-layer-group",
        "catalog.Product": "fas fa-hamburger",
        "catalog.ModifierGroup": "fas fa-list-ul",
        "catalog.ModifierOption": "fas fa-pepper-hot",
        "cart.Cart": "fas fa-shopping-cart",
        "orders.ApplicationOrder": "fas fa-receipt",
        "orders.PickupOrderProxy": "fas fa-shopping-bag",
        "orders.DeliveryOrderProxy": "fas fa-shipping-fast",
        "orders.ApplicationOrderItem": "fas fa-utensils",
        "payments.PaymentAttempt": "fas fa-credit-card",
        "content.DealCategory": "fas fa-tags",
        "content.DealItem": "fas fa-percentage",
        "loyalty.LoyaltySettings": "fas fa-sliders-h",
        "loyalty.LoyaltyReward": "fas fa-gift",
        "loyalty.CustomerLoyaltyAccount": "fas fa-award",
        "loyalty.LoyaltyTransaction": "fas fa-history",
    },

    "default_icon_parents": "fas fa-chevron-circle-right",
    "default_icon_children": "fas fa-circle",
    "changeform_format": "horizontal_tabs",
    "custom_css": "admin/css/hoagy_admin.css",
}

JAZZMIN_UI_TWEAKS = {
    "navbar_small_text": False,
    "footer_small_text": False,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": False,
    "accent": "accent-light",
    "navbar": "navbar-dark",
    "no_navbar_border": False,
    "navbar_fixed": True,
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar": "sidebar-dark-primary",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_child_indent": True,
    "sidebar_nav_compact_style": False,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_flat_style": True,
    "theme": "darkly",
    "default_theme_mode": "dark",
    "button_classes": {
        "primary": "btn-warning",
        "secondary": "btn-secondary",
        "info": "btn-info",
        "warning": "btn-warning",
        "danger": "btn-danger",
        "success": "btn-success"
    }
}
