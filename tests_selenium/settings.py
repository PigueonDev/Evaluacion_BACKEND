"""Configuración aislada para el servidor HTTP de pruebas."""

import os
from secrets import token_urlsafe

os.environ["DB_ENGINE"] = "sqlite"
os.environ["DEBUG"] = "False"
os.environ["HTTPS"] = "False"
os.environ["SECRET_KEY"] = token_urlsafe(48)

from laserena.settings import *  # noqa: E402,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
MEDIA_ROOT = os.environ["SGR_SELENIUM_MEDIA"]
MEDIA_X_ACCEL = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
