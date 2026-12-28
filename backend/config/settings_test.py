from .settings import *  # noqa

SECRET_KEY = "test-only-insecure-key-with-sufficient-length-for-hs256"
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CRON_TOKEN = "test-token"
DEMO_MODE = True
SECURE_SSL_REDIRECT = False
