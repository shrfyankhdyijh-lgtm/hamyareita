"""
تنظیمات Django برای پروژه «همیار کانال».

همه مقادیر حساس از متغیرهای محیطی خوانده می‌شوند (فایل .env در ریشه پروژه).
هیچ کلید محرمانه‌ای در کد قرار ندارد. فایل .env.example نمونه است.
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# بارگذاری .env در صورت وجود؛ در نبود آن، فقط متغیرهای محیطی سیستم استفاده می‌شوند.
load_dotenv(BASE_DIR / ".env")


def env(name: str, default=None):
    """خواندن رشته از محیط؛ رشته خالی به‌معنی «تنظیم‌نشده» است."""
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def env_bool(name: str, default: bool = False) -> bool:
    value = env(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default=None):
    value = env(name)
    if value is None:
        return list(default or [])
    return [item.strip() for item in value.split(",") if item.strip()]


# ---------------------------------------------------------------- امنیت پایه
DEBUG = env_bool("DJANGO_DEBUG", True)

SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        # مقدار موقت فقط برای اجرای محلی؛ در محیط واقعی DJANGO_SECRET_KEY الزامی است.
        SECRET_KEY = "django-insecure-local-development-only-change-me"
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY تنظیم نشده است. فایل .env را از .env.example بسازید."
        )

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", ["127.0.0.1", "localhost"] if DEBUG else [])
if not DEBUG and not ALLOWED_HOSTS:
    raise ImproperlyConfigured("در محیط واقعی DJANGO_ALLOWED_HOSTS باید تنظیم شود.")

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# ------------------------------------------------------------------- برنامه‌ها
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # REST Framework فقط ثبت شده است؛ در این فاز هیچ API یا مدل کسب‌وکاری ساخته نمی‌شود.
    "rest_framework",
    # اپ‌های پروژه
    "core",
    "sales",
    "analytics",
    "content_tools",
    "collaboration",
    "notifications",
    "subscriptions",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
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
        "DIRS": [BASE_DIR / "templates"],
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

# --------------------------------------------------------------- پایگاه داده
# پیش‌فرض توسعه: SQLite. ساختار طوری است که با تغییر DB_ENGINE به PostgreSQL
# و نصب psycopg، بدون بازنویسی منطق برنامه قابل انتقال باشد.
DB_ENGINE = env("DB_ENGINE", "django.db.backends.sqlite3")

if DB_ENGINE == "django.db.backends.postgresql":
    DATABASES = {
        "default": {
            "ENGINE": DB_ENGINE,
            "NAME": env("DB_NAME"),
            "USER": env("DB_USER"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "5432"),
            "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "60")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / env("DB_NAME", "db.sqlite3"),
        }
    }

# ------------------------------------------------------------ اعتبارسنجی رمز
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ------------------------------------------------------- زبان، زمان و استاتیک
LANGUAGE_CODE = env("DJANGO_LANGUAGE_CODE", "fa")
TIME_ZONE = env("DJANGO_TIME_ZONE", "Asia/Tehran")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# سقف حجم تصویر محصول (بایت). قابل تنظیم از محیط؛ پیش‌فرض ۲ مگابایت.
PRODUCT_IMAGE_MAX_BYTES = int(
    env("PRODUCT_IMAGE_MAX_BYTES", str(2 * 1024 * 1024))
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ------------------------------------------------------------------- لاگ‌گیری
LOG_LEVEL = env("DJANGO_LOG_LEVEL", "INFO").upper()

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {
            "format": "[{levelname}] {asctime} {name}: {message}",
            "style": "{",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        }
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
    },
}

# ------------------------------------------------------- تنظیمات REST Framework
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": (
        ["rest_framework.renderers.JSONRenderer", "rest_framework.renderers.BrowsableAPIRenderer"]
        if DEBUG
        else ["rest_framework.renderers.JSONRenderer"]
    ),
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # خروجی یکدست خطا: {"code", "message", "fields"} — مستند در docs/api_sales.md
    "EXCEPTION_HANDLER": "core.api.api_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "core.pagination.StandardPageNumberPagination",
    "PAGE_SIZE": 20,
}

# ------------------------------------------------- ورود برنامک ایتا (فاز ۳ سند)
# توکن برنامک/ربات ایتا برای اعتبارسنجی initData. اگر تنظیم نشده باشد، endpoint
# ورود غیرفعال است و با ۵۰۳ پاسخ می‌دهد (هیچ هشی رد و هیچ کاربری ساخته نمی‌شود).
EITAA_BOT_TOKEN = env("EITAA_BOT_TOKEN")

# پنجرهٔ زمانی امضای initData (ثانیه). سند ایتا عدد مشخصی تعیین نکرده است؛
# این دو مقدار تصمیم پروژه‌اند و در docs/auth.md توضیح داده شده‌اند.
EITAA_AUTH_MAX_AGE = int(env("EITAA_AUTH_MAX_AGE", "86400"))       # گذشته: ۲۴ ساعت
EITAA_AUTH_FUTURE_SKEW = int(env("EITAA_AUTH_FUTURE_SKEW", "60"))  # آینده: ۶۰ ثانیه

# ------------------------------------------------------------ سخت‌سازی محیط واقعی
if not DEBUG:
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
    X_FRAME_OPTIONS = "DENY"
