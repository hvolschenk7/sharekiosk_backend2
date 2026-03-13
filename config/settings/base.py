"""
Base settings to build other settings files upon.
"""

import os
from decimal import Decimal
from distutils.util import strtobool

from wtfix.conf import settings as wtfix_settings

import redis
from dotenv import load_dotenv
from pathlib import Path  # python3 only
from datetime import timezone
from celery.schedules import crontab

ROOT_DIR = Path(__file__).parents[
    2
]  # (sharekiosk_backend/config/settings/base.py - 2 = sharekiosk_backend/)

APPS_DIR = Path(ROOT_DIR) / "sharekiosk_backend"

env_path = Path(ROOT_DIR) / ".env"
load_dotenv(dotenv_path=env_path)

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#debug
DEBUG = bool(strtobool(os.getenv("DJANGO_DEBUG", "False")))
# Local time zone. Choices are
# http://en.wikipedia.org/wiki/List_of_tz_zones_by_name
# though not all of them may be available with every OS.
# In Windows, this must be set to your system time zone.
TIME_ZONE = "Africa/Johannesburg"
# https://docs.djangoproject.com/en/dev/ref/settings/#language-code
LANGUAGE_CODE = "en-us"
# https://docs.djangoproject.com/en/dev/ref/settings/#site-id
SITE_ID = 1
# https://docs.djangoproject.com/en/dev/ref/settings/#use-i18n
USE_I18N = True
# https://docs.djangoproject.com/en/dev/ref/settings/#use-l10n
USE_L10N = True
# https://docs.djangoproject.com/en/dev/ref/settings/#use-tz
USE_TZ = True
# https://docs.djangoproject.com/en/dev/ref/settings/#locale-paths
LOCALE_PATHS = [Path(ROOT_DIR) / "locale"]

# DATABASES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#databases
# Use pgbouncer for connection pools - https://pgbouncer.github.io/usage.html
DATABASES = {
    "default": {
        "NAME": os.getenv("DATABASE_NAME", "sharekiosk_backend"),
        "USER": os.getenv("DATABASE_USER"),
        "PASSWORD": os.getenv("DATABASE_PASSWORD"),
        "HOST": os.getenv("DATABASE_HOST", "127.0.0.1"),
        "PORT": os.getenv("DATABASE_PORT", "6432"),
    }
}
DATABASES["default"]["ATOMIC_REQUESTS"] = True
# https://docs.djangoproject.com/en/2.1/ref/databases/#transaction-pooling-and-server-side-cursors
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
# https://django-tenants.readthedocs.io/en/latest/install.html#basic-settings
DATABASES["default"]["ENGINE"] = "django_tenants.postgresql_backend"

conn_max_age = os.getenv(
    "CONN_MAX_AGE", None
)  # Use persistent DB connections (controlled by pgbouncer)
if conn_max_age is not None:
    conn_max_age = int(conn_max_age)

DATABASES["default"]["CONN_MAX_AGE"] = conn_max_age  # noqa F405

# https://django-tenants.readthedocs.io/en/latest/install.html#basic-settings
DATABASE_ROUTERS = ("django_tenants.routers.TenantSyncRouter",)

# SECURITY
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-browser-xss-filter
SECURE_BROWSER_XSS_FILTER = True
# https://docs.djangoproject.com/en/dev/ref/settings/#x-frame-options
X_FRAME_OPTIONS = "DENY"

# CACHEOPS
# ------------------------------------------------------------------------------
CACHEOPS_ENABLED = "True"
CACHEOPS_SERIALIZER = 'dill'
CACHEOPS = {
    # Cache all models in all apps for 5 minutes by default
    '*.*': {'ops': 'all', 'timeout': 60 * 5},

    # Specific exclusions
    'migrations.*': { 'ops': (), 'timeout': 0},
    'django_dramatiq.Task': None,
    'django_celery_results.TaskResult': None,
    'django_celery_results.ChordCounter': None,
    'django_celery_results.GroupResult': None,
    'django_celery_beat.*': None,
    'django_apscheduler.DjangoJob': None,
}

# REDIS
# ------------------------------------------------------------------------------
# https://github.com/andymccurdy/redis-py
# Redis LRU application cache
REDIS_CACHE_URI = os.getenv("REDIS_CACHE_URI")
REDIS_CACHE = redis.Redis.from_url(REDIS_CACHE_URI)

# Redis task processing queue (key expiration disabled)
REDIS_TASK_QUEUE_URI = os.getenv("REDIS_TASK_QUEUE_URI")
REDIS_TASK_QUEUE = redis.Redis.from_url(REDIS_TASK_QUEUE_URI)


# CACHES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#caches
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_CACHE_URI,
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            # Mimicing memcache behavior.
            # http://niwinz.github.io/django-redis/latest/#_memcached_exceptions_behavior
            "IGNORE_EXCEPTIONS": True,
        },
        # https://django-tenants.readthedocs.io/en/latest/install.html#caching
        "KEY_FUNCTION": "django_tenants.cache.make_key",
        "REVERSE_KEY_FUNCTION": "django_tenants.cache.reverse_key",
    }
}

# URLS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#root-urlconf
ROOT_URLCONF = "config.urls"
# https://docs.djangoproject.com/en/dev/ref/settings/#wsgi-application
WSGI_APPLICATION = "config.wsgi.application"

# APPS
# ------------------------------------------------------------------------------
# https://django-tenants.readthedocs.io/en/latest/install.html#configure-tenant-and-shared-applications
SHARED_APPS = (
    "django_dramatiq",
    "django_celery_results",
    "django_celery_beat",  # For dynamic task scheduling
    "django_tenants",  # Mandatory
    "sharekiosk_backend.brokers",  # The app that the tenant model resides in
    # Django apps
    # -------------------------------------------------------------------------
    # https://github.com/Corvia/django-tenant-users#basic-settings
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.sites",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",  # Handy template tags
    "dal",  # This, and the below dal_select2, needs to appear before django.contrib.admin
    "dal_select2",  # See: https://django-autocomplete-light.readthedocs.io/en/master/install.html#configuration
    "django.contrib.admin",
    # 3rd party apps
    # -------------------------------------------------------------------------
    "crispy_forms",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "rest_framework",
    "rest_framework.authtoken",
    "django_countries",
    "phonenumber_field",
    "django_tables2",
    "admin_honeypot",
    "django_comments",
    "explorer",
    "chartjs",
    "django_apscheduler",
    "django_filters",
    "cacheops",
    "mathfilters",
    "simple_history",
    # Local apps
    # -------------------------------------------------------------------------
    "sharekiosk_backend.taskapp",
    "sharekiosk_backend.core",
    "sharekiosk_backend.dashboards",
    "sharekiosk_backend.clickatell",
    "sharekiosk_backend.users",
    "sharekiosk_backend.clients",
    "sharekiosk_backend.comments",
    "sharekiosk_backend.registry",
    "sharekiosk_backend.fees",
    "sharekiosk_backend.market",
    "sharekiosk_backend.encumbrances",
    "sharekiosk_backend.prelist"
)

TENANT_APPS = (
    # Django apps
    # -------------------------------------------------------------------------
    # "django.contrib.contenttypes",  # <-- Should never be in TENANT_APPS. See: https://github.com/tomturner/django-tenants/issues/232#issuecomment-457869485
    "django.contrib.admin",
    # 3rd party apps
    # -------------------------------------------------------------------------
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "rest_framework.authtoken",
    "django_comments",
    "explorer",
    # Local apps
    # -------------------------------------------------------------------------
    "sharekiosk_backend.users",
    "sharekiosk_backend.clients",
    "sharekiosk_backend.comments",
    "sharekiosk_backend.registry",
    "sharekiosk_backend.fees",
    "sharekiosk_backend.market",
    "sharekiosk_backend.encumbrances",
)
# https://docs.djangoproject.com/en/dev/ref/settings/#installed-apps
INSTALLED_APPS = list(SHARED_APPS) + [
    app for app in TENANT_APPS if app not in SHARED_APPS
]

TENANT_MODEL = "brokers.Broker"
TENANT_DOMAIN_MODEL = "brokers.Domain"

# https://django-contrib-comments.readthedocs.io/en/latest/custom.html#customizing-the-comments-framework
COMMENTS_APP = "sharekiosk_backend.comments"

# MIGRATIONS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#migration-modules
MIGRATION_MODULES = {"sites": "sharekiosk_backend.contrib.sites.migrations"}

# AUTHENTICATION
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#authentication-backends
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#auth-user-model
AUTH_USER_MODEL = "users.User"
# https://docs.djangoproject.com/en/dev/ref/settings/#login-redirect-url
LOGIN_REDIRECT_URL = "users:redirect"
# https://docs.djangoproject.com/en/dev/ref/settings/#login-url
LOGIN_URL = "account_login"

# PASSWORDS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#password-hashers
PASSWORD_HASHERS = [
    # https://docs.djangoproject.com/en/dev/topics/auth/passwords/#using-argon2-with-django
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.BCryptPasswordHasher",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#auth-password-validators
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# MIDDLEWARE
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#middleware
MIDDLEWARE = [
    "django_tenants.middleware.main.TenantMainMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "sundial.middleware.TimezoneMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_currentuser.middleware.ThreadLocalUserMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
]

# STATIC
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#static-root
# https://django-tenants.readthedocs.io/en/latest/static.html#static-files-aware-tenant
STATIC_ROOT = str(ROOT_DIR / "staticfiles")
# https://docs.djangoproject.com/en/dev/ref/settings/#static-url
STATIC_URL = "/static/"
# https://docs.djangoproject.com/en/dev/ref/contrib/staticfiles/#std:setting-STATICFILES_DIRS
STATICFILES_DIRS = [str(APPS_DIR / "static")]

MULTITENANT_STATICFILES_DIRS = [str(APPS_DIR / "tenants/%s/static")]

# https://docs.djangoproject.com/en/dev/ref/contrib/staticfiles/#staticfiles-finders
STATICFILES_FINDERS = [
    # https://django-tenants.readthedocs.io/en/latest/static.html#static-files-finders-aware-tenant
    "django_tenants.staticfiles.finders.TenantFileSystemFinder",  # Must be first
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]
STATICFILES_STORAGE = "django_tenants.staticfiles.storage.TenantStaticFilesStorage"
DEFAULT_FILE_STORAGE = "django_tenants.files.storage.TenantFileSystemStorage"

# MEDIA
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#media-root
# https://django-tenants.readthedocs.io/en/latest/static.html#media-files-aware-tenant
MEDIA_ROOT = str(APPS_DIR / "media")
# https://docs.djangoproject.com/en/dev/ref/settings/#media-url
MEDIA_URL = "/media/"

# https://github.com/moggers87/django-sendfile2
SENDFILE_BACKEND = "django_sendfile.backends.development"

SENDFILE_ROOT = MEDIA_ROOT
SENDFILE_URL = "/protected_media"

# TEMPLATES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#templates
TEMPLATES = [
    {
        # https://docs.djangoproject.com/en/dev/ref/settings/#std:setting-TEMPLATES-BACKEND
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # https://docs.djangoproject.com/en/dev/ref/settings/#template-dirs
        "DIRS": [str(APPS_DIR / "templates")],
        "OPTIONS": {
            # https://docs.djangoproject.com/en/dev/ref/settings/#template-debug
            "debug": DEBUG,
            # https://docs.djangoproject.com/en/dev/ref/settings/#template-loaders
            # https://docs.djangoproject.com/en/dev/ref/templates/api/#loader-types
            # https://django-tenants.readthedocs.io/en/latest/templates.html?highlight=templates#multitenant-aware-filesystem-template-loader
            "loaders": [
                "django_tenants.template.loaders.filesystem.Loader",
                "django.template.loaders.filesystem.Loader",
                "django.template.loaders.app_directories.Loader",
            ],
            # https://docs.djangoproject.com/en/dev/ref/settings/#template-context-processors
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.i18n",
                "django.template.context_processors.media",
                "django.template.context_processors.static",
                "django.template.context_processors.tz",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

# https://django-tenants.readthedocs.io/en/latest/templates.html?highlight=templates#specializing-templates-based-on-tenants
MULTITENANT_TEMPLATE_DIRS = [str(APPS_DIR / "tenants/%s/templates")]

# http://django-crispy-forms.readthedocs.io/en/latest/install.html#template-packs
CRISPY_TEMPLATE_PACK = "bootstrap4"

# FIXTURES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#fixture-dirs
FIXTURE_DIRS = (str(APPS_DIR / "fixtures"),)

# EMAIL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#email-backend
EMAIL_BACKEND = os.getenv(
    "DJANGO_EMAIL_BACKEND",
    "sharekiosk_backend.core.mail.backends.smtp.RecipientFilterEmailBackend",
)
# https://docs.djangoproject.com/en/2.2/ref/settings/#email-timeout
EMAIL_TIMEOUT = 5

# This setting can be used to prevent clients from receiving unintended emails from pre-production systems.
# Valid config values are:
#   1. 'staff': only send email if a user with the same email address exists with the `is_staff` check enabled
#   2. 'all': deliver emails to any valid email address, including ALL client accounts
EMAIL_ALLOWLIST = os.getenv("EMAIL_ALLOWLIST", "staff")

# ADMIN
# ------------------------------------------------------------------------------
# Django Admin URL.
ADMIN_URL = "django-admin/"
# https://docs.djangoproject.com/en/dev/ref/settings/#admins
ADMINS = [("John Cass", "john.cass@atrade.co.za")]
# https://docs.djangoproject.com/en/dev/ref/settings/#managers
MANAGERS = ADMINS

# LOGGING
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#logging
# See https://docs.djangoproject.com/en/dev/topics/logging for
# more details on how to customize your logging configuration.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "django.server": {
            "()": "django.utils.log.ServerFormatter",
            "format": "[%(server_time)s] %(message)s",
        },
        "verbose": {
            "format": "%(levelname)s %(asctime)s %(module)s "
            "%(process)d %(thread)d %(message)s"
        },
        "basic": {"format": "[%(asctime)s] %(levelname)s: %(message)s"},
        "tenant_context": {
            "format": "[%(schema_name)s:%(domain_url)s] %(levelname)-7s %(asctime)s %(message)s"
        },
    },
    "filters": {
        "require_debug_false": {"()": "django.utils.log.RequireDebugFalse"},
        "require_debug_true": {"()": "django.utils.log.RequireDebugTrue"},
        "tenant_context": {"()": "django_tenants.log.TenantContextFilter"},
    },
    "handlers": {
        "django.server": {
            "level": "INFO",
            "class": "logging.StreamHandler",
            "formatter": "django.server",
        },
        "console": {
            "filters": ["tenant_context"],
            "class": "logging.StreamHandler",
            "formatter": "basic",
        },
    },
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO"},
        "django.server": {"handlers": ["django.server"], "level": "INFO"},
    },
    "root": {"handlers": ["console"], "level": os.getenv("DJANGO_LOG_LEVEL", "INFO")},
}

# django-allauth
# ------------------------------------------------------------------------------
# https://django-allauth.readthedocs.io/en/latest/configuration.html
ACCOUNT_ADAPTER = "sharekiosk_backend.users.adapters.AccountAdapter"
SOCIALACCOUNT_ADAPTER = "sharekiosk_backend.users.adapters.SocialAccountAdapter"
ACCOUNT_ALLOW_REGISTRATION = bool(
    strtobool(os.getenv("DJANGO_ACCOUNT_ALLOW_REGISTRATION", "True"))
)
ACCOUNT_AUTHENTICATION_METHOD = "username"  # Can't use email address as well for login: can be shared by more than one client.
ACCOUNT_UNIQUE_EMAIL = False  # Clients sometime share email addresses :(
ACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_EMAIL_VERIFICATION = "mandatory"

ACCOUNT_LOGIN_ON_PASSWORD_RESET = (
    True  # Convenience for giving users quick access after a password reset
)
ACCOUNT_PRESERVE_USERNAME_CASING = False  # Usernames not case sensitve: faster than doing 'iexact' queries on database.
ACCOUNT_USERNAME_MIN_LENGTH = 6

ACCOUNT_FORMS = {
    "reset_password": "sharekiosk_backend.users.forms.ResetUserPasswordForm",  # Custom form that can be used in APIs.
    "signup": "sharekiosk_backend.users.forms.SignupForm",
}

# django-compressor
# ------------------------------------------------------------------------------
# https://django-compressor.readthedocs.io/en/latest/quickstart/#installation
INSTALLED_APPS += ["compressor"]
STATICFILES_FINDERS += ["compressor.finders.CompressorFinder"]


# django-rest-framework
# ------------------------------------------------------------------------------
REST_FRAMEWORK = {
    # https://www.django-rest-framework.org/api-guide/permissions/#permissions
    "DEFAULT_PERMISSION_CLASSES": (
        "sharekiosk_backend.core.api.permissions.IsAuthenticatedSuperUser",
    ),
    # https://www.django-rest-framework.org/api-guide/filtering/#setting-filter-backends
    "DEFAULT_FILTER_BACKENDS": ("django_filters.rest_framework.DjangoFilterBackend",),
    # https://www.django-rest-framework.org/api-guide/settings/#exception_handler
    "EXCEPTION_HANDLER": "sharekiosk_backend.core.views.exception_handler",
}

# Your stuff...
# ------------------------------------------------------------------------------
REGISTRY_API_HOST = os.getenv("REGISTRY_API_HOST")
REGISTRY_API_PORT = os.getenv("REGISTRY_API_PORT")
REGISTRY_API_ENDPOINT = os.getenv("REGISTRY_API_ENDPOINT")
REGISTRY_API_USERNAME = os.getenv("REGISTRY_API_USERNAME")
REGISTRY_API_PASSWORD = os.getenv("REGISTRY_API_PASSWORD")

DJANGO_TABLES2_TEMPLATE = "django_tables2/bootstrap4-responsive.html"

DATE_FORMAT = "D, N j, Y, G:i"
SHORT_DATE_FORMAT = "d/m/y"

# Clickatell SMS integration
# https://www.clickatell.com/developers/platform/
CLICKATELL_API_ENDPOINT = os.getenv("CLICKATELL_API_ENDPOINT")
CLICKATELL_API_KEY = os.getenv("CLICKATELL_API_KEY")

# This setting can be used to prevent clients from receiving unintended text messages from pre-production systems.
# Valid config values are:
#   1. 'staff': only send messages if a user with the same cell phone number exists with the `is_staff` check enabled
#   2. 'all': deliver messages to any phone number, including ALL client accounts
CLICKATELL_ALLOWLIST = os.getenv("CLICKATELL_ALLOWLIST", "staff")

# Explorer
# https://github.com/groveco/django-sql-explorer#settings
EXPLORER_CONNECTIONS = {"Default": "default"}
EXPLORER_DEFAULT_CONNECTION = "default"
EXPLORER_TOKEN_AUTH_ENABLED = True
EXPLORER_TOKEN = "4f06da499af608fa22de620c54963ba1cbed245fcdb0fe72"

# https://github.com/Bogdanp/django_dramatiq
DRAMATIQ_BROKER = {
    "BROKER": "dramatiq.brokers.redis.RedisBroker",
    "OPTIONS": {"connection_pool": redis.ConnectionPool.from_url(REDIS_TASK_QUEUE_URI)},
    "MIDDLEWARE": [
        "sharekiosk_backend.taskapp.middleware.LogFailuresMiddleware",
        "dramatiq.middleware.AgeLimit",
        "dramatiq.middleware.TimeLimit",
        "dramatiq.middleware.Retries",
        # "dramatiq.middleware.Callbacks",
        "django_dramatiq.middleware.AdminMiddleware",
        "django_dramatiq.middleware.DbConnectionsMiddleware",
    ],
}

# CELERY
# ------------------------------------------------------------------------------
# https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html
# Celery Configuration Options
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL")
CELERY_BROKER_TRANSPORT = 'redis'
CELERY_RESULT_BACKEND = 'django-db'
CELERY_CACHE_BACKEND = 'default'

# Task settings
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes
CELERY_TASK_SOFT_TIME_LIMIT = 25 * 60  # 25 minutes
CELERY_TASK_ACKS_LATE = True

# Result backend settings
CELERY_RESULT_EXTENDED = True
CELERY_RESULT_BACKEND_ALWAYS_RETRY = True
CELERY_RESULT_BACKEND_MAX_RETRIES = 10

# Message and serialization settings
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'

# Worker settings
CELERY_WORKER_SEND_TASK_EVENTS = True
CELERY_TASK_SEND_SENT_EVENT = True

CELERY_BEAT_SCHEDULE = {
    'daily_holiday_scheduler': {
        'task': 'sharekiosk_backend.core.celery_tasks.daily_holiday_scheduler',
        'schedule': crontab(hour="8-18", minute="*/5", day_of_week='mon-fri'),  # Run at 8:45 AM on weekdays
    },
}

MARKET_OPEN = os.getenv("MARKET_OPEN")
MARKET_CLOSE = os.getenv("MARKET_CLOSE")
EX_DESTINATION = os.getenv("EX_DESTINATION", "4AXT Showcase")

AUTO_APPROVE_PRICE_THRESHOLD = Decimal(
    os.getenv("AUTO_APPROVE_PRICE_THRESHOLD", 0.05)
)  # 5 percent. Set to '-1' to auto-approve without checking the price variance.

AUTO_APPROVE_VALUE_THRESHOLD = Decimal(
    os.getenv("AUTO_APPROVE_VALUE_THRESHOLD", 50_000)
)  # R 50 000. Set to '-1' to auto-approve without checking the total trade value.

# Make django_countries' flag URL tenant-aware. Hard-coded to always use 'public'.
COUNTRIES_FLAG_URL = "public/flags/{code}.gif"
# Upgrading to Django 3.2 requires definition of AutoField as:
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

DEFAULT_UTC_TIMEZONE=timezone.utc
# https://django-simple-history.readthedocs.io/en/stable/admin.html
SIMPLE_HISTORY_REVERT_DISABLED = True

# The number of days we should try to retrieve transaction history from registry
REGISTRY_TRANSACTION_DAYS = os.getenv("REGISTRY_TRANSACTION_DAYS", 30)

# For half day public holidays, the number of minutes that the services should run to properly process messages before
# being shutdown. By default, the value is set to 15 minutes - this is the daily norm.
HALF_DAY_PUBLIC_HOLIDAYS_OFFSET = os.getenv("HALF_DAY_PUBLIC_HOLIDAYS_OFFSET", 15)
