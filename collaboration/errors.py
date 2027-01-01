"""
کدهای خطای فاز ۴ (فرصت‌های همکاری).

همهٔ خطاها ساختار یکدست `{"code", "message", "fields"}` دارند (مدیریت مرکزی در
`core.api.api_exception_handler`) و پیام‌ها فارسی و قابل‌نمایش در UI هستند؛
جزئیات داخلی (traceback، نام جدول و ...) هرگز به کاربر برنمی‌گردد.
"""
from rest_framework import status

from core.api import ApiError


def invalid_status(message: str) -> ApiError:
    """`status` در بدنهٔ ایجاد/ویرایش ارسال شده است (فقط publish/archive مجازند)."""
    return ApiError(code="invalid_status", message=message, status_code=status.HTTP_400_BAD_REQUEST)


def invalid_status_transition(current_label: str, target_label: str) -> ApiError:
    """انتقال وضعیت خواسته‌شده در جدول انتقال‌های مجاز نیست."""
    return ApiError(
        code="invalid_status_transition",
        message=(
            f"تغییر وضعیت از «{current_label}» به «{target_label}» مجاز نیست."
        ),
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def invalid_status_filter() -> ApiError:
    """فیلتر `status` در فهرست عمومی فقط می‌تواند `published` باشد."""
    return ApiError(
        code="invalid_status_filter",
        message="در فهرست عمومی فقط فرصت‌های «منتشرشده» قابل مشاهده‌اند.",
        fields={"status": ["مقدار مجاز در فهرست عمومی فقط published است."]},
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def channel_not_owned() -> ApiError:
    """کانال انتخابی متعلق به کاربر واردشده نیست."""
    return ApiError(
        code="channel_not_owned",
        message="کانال انتخاب‌شده متعلق به حساب شما نیست.",
        fields={"channel": ["کانال باید از کانال‌های خود شما باشد."]},
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def owner_not_allowed() -> ApiError:
    """`owner` در بدنهٔ درخواست ارسال شده است؛ مالک از کاربر واردشده تعیین می‌شود."""
    return ApiError(
        code="owner_not_allowed",
        message="مالک از کاربر واردشده تعیین می‌شود و در بدنهٔ درخواست پذیرفته نمی‌شود.",
        fields={"owner": ["این فیلد فقط‌خواندنی است."]},
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def invalid_page() -> ApiError:
    """شماره/اندازهٔ صفحه نامعتبر (به‌جای ۴۰۴ پیش‌فرض DRF که برای UI مبهم است)."""
    return ApiError(
        code="invalid_page",
        message="شمارهٔ صفحه یا اندازهٔ صفحه نامعتبر است.",
        fields={"page": ["page باید عدد صحیح مثبت و page_size حداکثر ۱۰۰ باشد."]},
        status_code=status.HTTP_400_BAD_REQUEST,
    )
