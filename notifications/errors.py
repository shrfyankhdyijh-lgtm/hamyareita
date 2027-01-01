"""
کدهای خطای فاز ۶ (اعلان‌ها).

همهٔ خطاها ساختار یکدست `{"code", "message", "fields"}` دارند (مدیریت مرکزی در
`core.api.api_exception_handler`) و پیام‌ها فارسی و قابل‌نمایش در UI هستند؛
جزئیات داخلی (traceback، نام جدول و ...) هرگز به کاربر برنمی‌گردد.
"""
from rest_framework import status

from core.api import ApiError


def invalid_filter(*, field: str, message: str, field_message: str) -> ApiError:
    """مقدار فیلتر نامعتبر (`unread`/`kind`) → ۴۰۰ با کد پایدار `invalid_filter`."""
    return ApiError(
        code="invalid_filter",
        message=message,
        fields={field: [field_message]},
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def invalid_ordering() -> ApiError:
    """مقدار `ordering` خارج از فهرست بستهٔ مجاز → ۴۰۰ با کد `invalid_ordering`."""
    return ApiError(
        code="invalid_ordering",
        message="مقدار مرتب‌سازی معتبر نیست.",
        fields={"ordering": ["مقدار مجاز -created_at یا created_at است."]},
        status_code=status.HTTP_400_BAD_REQUEST,
    )
