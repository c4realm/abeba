import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")  # dev | staging | production
DEBUG = os.getenv("DEBUG", "1") == "1"
DEMO_MODE = os.getenv("DEMO_MODE", "0") == "1"

# S5 demo guard: refuse to boot unsafe combinations.
if ENVIRONMENT == "production" and (DEBUG or DEMO_MODE):
    raise ImproperlyConfigured("DEBUG and DEMO_MODE must be off in production")
if DEBUG and ENVIRONMENT != "dev":
    raise ImproperlyConfigured("DEBUG=1 is only allowed with ENVIRONMENT=dev")

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    if ENVIRONMENT != "dev":
        raise ImproperlyConfigured("SECRET_KEY is required")
    SECRET_KEY = "dev-only-insecure-key"

ALLOWED_HOSTS = [h for h in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h]
CRON_TOKEN = os.getenv("CRON_TOKEN", "")
ADMIN_ENABLED = ENVIRONMENT == "dev"

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "apps.core", "apps.accounts", "apps.groups", "apps.cycles", "apps.money", "apps.audit",
]
# Dev-only Django /admin/: never installed in staging/production so superusers cannot
# bypass Charter rules, append-only ledger/audit constraints, or audit hash chaining.

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]

if ADMIN_ENABLED:
    INSTALLED_APPS = [
        "django.contrib.admin",
        "django.contrib.sessions",
        "django.contrib.messages",
        "django.contrib.staticfiles",
        *INSTALLED_APPS,
    ]
    MIDDLEWARE = [
        "django.middleware.security.SecurityMiddleware",
        "whitenoise.middleware.WhiteNoiseMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.middleware.common.CommonMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
    ]
    TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [],
            "APP_DIRS": True,
            "OPTIONS": {
                "context_processors": [
                    "django.template.context_processors.request",
                    "django.contrib.auth.context_processors.auth",
                    "django.contrib.messages.context_processors.messages",
                ],
            },
        },
    ]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.User"

DATABASES = {"default": dj_database_url.config(
    default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=60)}

# S3: throttle counters in a shared store, never process memory. Run `createcachetable`.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.db.DatabaseCache",
                      "LOCATION": "throttle_cache"}}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_THROTTLE_RATES": {"auth": "10/min", "pay": "20/min"},
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}
# Refresh tokens are issued and rotated in an HttpOnly cookie (abeba_refresh).
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

LANGUAGE_CODE = "en"
TIME_ZONE = "Africa/Addis_Ababa"
USE_TZ = True
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend" if DEBUG else "django.core.mail.backends.smtp.EmailBackend",
)
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "noreply@abeba.local")
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = 1_000_000  # S8: 1 MB body cap

if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# Annual platform service commission (distinct from the Charter 2% early-recipient premium).
PLATFORM_ANNUAL_COMMISSION_RATE = os.getenv("PLATFORM_ANNUAL_COMMISSION_RATE", "0.02")
PLATFORM_ANNUAL_COMMISSION_ENABLED = os.getenv("PLATFORM_ANNUAL_COMMISSION_ENABLED", "false").lower() == "true"

# Payment provider adapters (backend-only config; empty values report "not_configured").
TELEBIRR_ENABLED = os.getenv("TELEBIRR_ENABLED", "false").lower() == "true"
TELEBIRR_ENV = os.getenv("TELEBIRR_ENV", "sandbox")
TELEBIRR_BASE_URL = os.getenv("TELEBIRR_BASE_URL", "")
TELEBIRR_APP_ID = os.getenv("TELEBIRR_APP_ID", "")
TELEBIRR_APP_SECRET = os.getenv("TELEBIRR_APP_SECRET", "")
TELEBIRR_MERCHANT_CODE = os.getenv("TELEBIRR_MERCHANT_CODE", "")
TELEBIRR_WEBHOOK_SECRET = os.getenv("TELEBIRR_WEBHOOK_SECRET", "")

CBE_BIRR_ENABLED = os.getenv("CBE_BIRR_ENABLED", "false").lower() == "true"
CBE_BIRR_ENV = os.getenv("CBE_BIRR_ENV", "sandbox")
CBE_BIRR_GATEWAY_URL = os.getenv("CBE_BIRR_GATEWAY_URL", "")
CBE_BIRR_MERCHANT_ID = os.getenv("CBE_BIRR_MERCHANT_ID", "")
CBE_BIRR_API_KEY = os.getenv("CBE_BIRR_API_KEY", "")
CBE_BIRR_WEBHOOK_SECRET = os.getenv("CBE_BIRR_WEBHOOK_SECRET", "")

EBIRR_ENABLED = os.getenv("EBIRR_ENABLED", "false").lower() == "true"
EBIRR_ENV = os.getenv("EBIRR_ENV", "sandbox")
EBIRR_BASE_URL = os.getenv("EBIRR_BASE_URL", "")
EBIRR_API_KEY = os.getenv("EBIRR_API_KEY", "")
EBIRR_MERCHANT_ID = os.getenv("EBIRR_MERCHANT_ID", "")
EBIRR_WEBHOOK_SECRET = os.getenv("EBIRR_WEBHOOK_SECRET", "")

# Fayda eSignet OpenID Connect configuration (backend-only).
FAYDA_ENABLED = os.getenv("FAYDA_ENABLED", "false").lower() == "true"
FAYDA_ENV = os.getenv("FAYDA_ENV", "sandbox")
FAYDA_ISSUER = os.getenv("FAYDA_ISSUER", "")
FAYDA_CLIENT_ID = os.getenv("FAYDA_CLIENT_ID", "")
FAYDA_REDIRECT_URI = os.getenv("FAYDA_REDIRECT_URI", "")
FAYDA_AUTHORIZATION_ENDPOINT = os.getenv("FAYDA_AUTHORIZATION_ENDPOINT", "")
FAYDA_TOKEN_ENDPOINT = os.getenv("FAYDA_TOKEN_ENDPOINT", "")
FAYDA_JWKS_URI = os.getenv("FAYDA_JWKS_URI", "")
FAYDA_SIMULATION_ALLOWED = (
    ENVIRONMENT != "production"
    and os.getenv("FAYDA_SIMULATION_ALLOWED", "false").lower() == "true"
)

# Addis AI in-app assistant (backend-only API key; never exposed to clients).
ADDIS_AI_BASE_URL = os.getenv("ADDIS_AI_BASE_URL", "")
ADDIS_API_KEY = os.getenv("ADDIS_API_KEY", "")
ADDIS_AI_TIMEOUT_SECONDS = int(os.getenv("ADDIS_AI_TIMEOUT_SECONDS", "20"))
