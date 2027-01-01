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


def invalid_status_filter(
    message: str = "در فهرست عمومی فقط فرصت‌های «منتشرشده» قابل مشاهده‌اند.",
    field_message: str = "مقدار مجاز در فهرست عمومی فقط published است.",
) -> ApiError:
    """
    فیلتر `status` نامعتبر است.

    پیش‌فرض پیام برای فهرست عمومی فرصت‌ها است؛ فهرست‌های درخواست همکاری پیام
    خودشان را پاس می‌دهند (همان کد، پیام مناسب‌تر).
    """
    return ApiError(
        code="invalid_status_filter",
        message=message,
        fields={"status": [field_message]},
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


# ------------------------------------------------------- درخواست همکاری (فاز ۵)
def cannot_request_own_opportunity() -> ApiError:
    """کاربر برای فرصت خودش درخواست همکاری نمی‌تواند ثبت کند."""
    return ApiError(
        code="cannot_request_own_opportunity",
        message="نمی‌توانید برای فرصت همکاری خودتان درخواست بفرستید.",
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def duplicate_active_request() -> ApiError:
    """
    درخواست «در انتظار پاسخ» برای همین فرصت و همین کاربر وجود دارد.

    کد ۴۰۹ (Conflict) انتخاب شد، نه ۴۰۰؛ چون درخواست از نظر ساختاری درست است و
    فقط با وضعیت فعلی منابع تعارض دارد. این پاسخ در مسیر «برخورد هم‌زمان»
    (IntegrityError قید یکتایی) هم برگردانده می‌شود، نه ۵۰۰.
    """
    return ApiError(
        code="duplicate_active_request",
        message="شما یک درخواست در انتظار پاسخ برای این فرصت دارید.",
        status_code=status.HTTP_409_CONFLICT,
    )


def opportunity_not_available_for_request() -> ApiError:
    """فرصت ناموجود یا منتشرنشده؛ وجود رکورد افشا نمی‌شود (۴۰۴)."""
    return ApiError(
        code="not_found",
        message="فرصت همکاری موردنظر یافت نشد.",
        status_code=status.HTTP_404_NOT_FOUND,
    )
