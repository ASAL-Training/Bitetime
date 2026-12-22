"""
Production settings.

SECRET_KEY, ALLOWED_HOSTS and DATABASE_URL must be set in the environment.
"""

from .base import *  # noqa: F401,F403
from .base import REST_FRAMEWORK, SPECTACULAR_SETTINGS

DEBUG = False

# Only JSON in production, no browsable API.
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [
    "rest_framework.renderers.JSONRenderer",
]

# API docs only for staff in production: log in at /admin/ first, then open /api/docs/.
SPECTACULAR_SETTINGS = {
    **SPECTACULAR_SETTINGS,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.IsAdminUser"],
    "SERVE_AUTHENTICATION": ["rest_framework.authentication.SessionAuthentication"],
}

# HTTPS and cookie security
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
