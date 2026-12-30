"""
Settings shared by every environment.

dev.py and prod.py import everything from here and only override what differs.
Values that change per machine or are secret come from the .env file.
"""

from datetime import timedelta
from pathlib import Path

import environ

from config.huey import new_connection

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])


# Applications

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework.authtoken",
    "drf_spectacular",
    "corsheaders",
    "huey.contrib.djhuey",
]

LOCAL_APPS = [
    "apps.core",
    "apps.users",
    "apps.menu",
    "apps.orders",
    "apps.media",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS


MIDDLEWARE = [
    "apps.core.middleware.RequestLogMiddleware",  # first, so it times the whole request
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",  # must be above CommonMiddleware
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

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

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


# Database: PostgreSQL, read from DATABASE_URL, e.g. postgres://user:pass@host:5432/name

DATABASES = {
    "default": env.db("DATABASE_URL"),
}


# Custom user model. Set from day one: changing it later is very painful.

AUTH_USER_MODEL = "users.User"

# How long a login token stays valid. After that the client must log in again.
TOKEN_TTL = timedelta(hours=env.int("TOKEN_TTL_HOURS", default=24))

# Tables in the restaurant are numbered 1 to TABLE_COUNT.
TABLE_COUNT = env.int("TABLE_COUNT", default=20)

# Password of the waiter and chef accounts made by `manage.py seed_data` (development only).
SEED_STAFF_PASSWORD = env("SEED_STAFF_PASSWORD", default="")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# Internationalization

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


# Static files

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"


# Uploaded files (used through services/storage.py).
# Local media/ folder by default; set USE_S3=True to store them in an S3 bucket instead.

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

USE_S3 = env.bool("USE_S3", default=False)

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

if USE_S3:
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("AWS_STORAGE_BUCKET_NAME"),
            "access_key": env("AWS_ACCESS_KEY_ID"),
            "secret_key": env("AWS_SECRET_ACCESS_KEY"),
            "region_name": env("AWS_S3_REGION_NAME", default="") or None,
            # Only for S3-compatible services (MinIO, Cloudflare R2, ...). Empty = Amazon S3.
            "endpoint_url": env("AWS_S3_ENDPOINT_URL", default="") or None,
            # "path" for services that need it (Supabase). Empty = let boto3 decide.
            "addressing_style": env("AWS_S3_ADDRESSING_STYLE", default="") or None,
            "file_overwrite": False,
            # Modern request signing; Supabase and R2 reject the old v2 signed URLs.
            "signature_version": "s3v4",
            # Private bucket: URLs are signed and expire after an hour.
            "querystring_auth": True,
            "querystring_expire": 3600,
        },
    }

# Large files (videos and PDFs, see apps/media). They always go straight from the browser to
# this private S3 bucket, also when USE_S3 is False. Same account as above, separate bucket.

LARGE_FILES_S3 = {
    "bucket_name": env("LARGE_FILES_BUCKET_NAME", default=""),
    "access_key": env("AWS_ACCESS_KEY_ID", default=""),
    "secret_key": env("AWS_SECRET_ACCESS_KEY", default=""),
    "region_name": env("AWS_S3_REGION_NAME", default=""),
    "endpoint_url": env("AWS_S3_ENDPOINT_URL", default=""),
    "addressing_style": env("AWS_S3_ADDRESSING_STYLE", default=""),
}

# How long an upload link works.
UPLOAD_LINK_TTL = timedelta(minutes=env.int("UPLOAD_LINK_TTL_MINUTES", default=15))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Django REST Framework: every endpoint needs a logged-in user unless a view says otherwise.

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        # DRF's token login, plus an expiry check (TOKEN_TTL below)
        "apps.users.authentication.ExpiringTokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 10,
    # Rate limits: protects login/register from brute force. Tune per project.
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", default="100/hour"),
        "user": env("THROTTLE_USER", default="1000/hour"),
    },
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Every error uses the same JSON shape, see apps/core/exceptions.py
    "EXCEPTION_HANDLER": "apps.core.exceptions.custom_exception_handler",
}


# API docs (drf-spectacular): /api/docs/ (Swagger UI), /api/redoc/, /api/schema/

SPECTACULAR_SETTINGS = {
    "TITLE": "BiteTime API",
    "DESCRIPTION": "Authenticate with the header `Authorization: Token <your token>`.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v[0-9]+",
}


# CORS: which frontends (other domains) may call this API from the browser.
# e.g. CORS_ALLOWED_ORIGINS=http://localhost:3000,https://app.example.com

CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])


# Background jobs (Huey). The API saves a job in PostgreSQL and the worker runs it:
#   python manage.py run_huey
# The jobs are in the tasks.py file of each app.

HUEY = {
    "huey_class": "huey.PostgresHuey",
    "name": "bitetime",
    "immediate": False,  # use the worker in development too
    "results": False,  # our jobs return nothing useful, so don't store results
    "create_tables": False,  # created once with: python manage.py create_huey_tables
    "connection": {"connection": new_connection},
    # Threads, because Huey's process workers don't run on Windows.
    "consumer": {"workers": 2, "worker_type": "thread"},
}


# Emails. By default they are printed in the worker's console instead of being sent.
# Real sending: EMAIL_URL=smtp+tls://user:password@smtp.example.com:587

globals().update(env.email_url("EMAIL_URL", default="consolemail://"))
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="BiteTime <no-reply@bitetime.local>")


# Logging: everything goes to the console as JSON, one object per line.
# "bitetime.requests" = every request, "bitetime.orders" = orders placed and status changes.

LOG_LEVEL = env("LOG_LEVEL", default="INFO")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "apps.core.log_format.JsonFormatter"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "json"},
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
        # Our own request log already has these lines; keep only real errors.
        "django.request": {"level": "ERROR"},
        "django.server": {"level": "ERROR"},
        # The worker: when it starts and stops, and failed jobs. Not every single job.
        "huey": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "huey.consumer": {"level": LOG_LEVEL},
        "huey.consumer.Scheduler": {"level": "WARNING"},  # else a line every minute
    },
}
