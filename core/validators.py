"""اعتبارسنج‌های مشترک پروژه (شماره موبایل، تصویر محصول)."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

IRAN_MOBILE_PATTERN = r"^09\d{9}$"

validate_iran_mobile = RegexValidator(
    regex=IRAN_MOBILE_PATTERN,
    message="شماره موبایل باید ۱۱ رقم و با ۰۹ شروع شود.",
)

IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
IMAGE_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}


def product_image_max_bytes():
    """سقف حجم تصویر محصول (بایت) از تنظیمات/محیط، پیش‌فرض ۲ مگابایت."""
    return int(getattr(settings, "PRODUCT_IMAGE_MAX_BYTES", 2 * 1024 * 1024))


def validate_product_image(upload):
    """
    اعتبارسنجی سرور تصویر محصول: پسوند مجاز، نوع محتوای مجاز و سقف حجم.
    بررسی معتبربودن خود تصویر توسط ImageField و Pillow انجام می‌شود.
    """
    if not upload:
        return

    max_bytes = product_image_max_bytes()
    size = getattr(upload, "size", None)
    if size is not None and size > max_bytes:
        megabytes = max(1, max_bytes // (1024 * 1024))
        raise ValidationError(f"حجم تصویر نباید بیشتر از {megabytes} مگابایت باشد.")

    name = getattr(upload, "name", "") or ""
    extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if extension not in IMAGE_EXTENSIONS:
        raise ValidationError("فرمت تصویر باید یکی از jpg، png یا webp باشد.")

    content_type = (getattr(upload, "content_type", "") or "").lower()
    if content_type and content_type not in IMAGE_CONTENT_TYPES:
        raise ValidationError("نوع محتوای فایل تصویر معتبر نیست.")
