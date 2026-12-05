from .settings import *  # noqa

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CRON_TOKEN = "test-token"
DEMO_MODE = True
SECURE_SSL_REDIRECT = False
