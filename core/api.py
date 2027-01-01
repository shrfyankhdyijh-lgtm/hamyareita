"""
ساختار یکدست پاسخ خطا در APIهای پروژه «همیار کانال».

قرارداد پاسخ خطا (مستندشده در docs/api_sales.md):

    {"code": "...", "message": "...", "fields": {...}}

`fields` فقط در خطاهای اعتبارسنجی می‌آید. جزئیات فنی (traceback، نام جدول،
مسیر فایل و ...) هرگز به کاربر برنمی‌گردد.
"""
import logging

from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("hamyar.api")


class OwnerScopedMixin:
    """
    همهٔ کوئری‌ها به مالک درخواست‌کننده محدود می‌شوند (AC-13).
    درخواست روی دادهٔ کاربر دیگر به ۴۰۴ می‌رسد و وجود داده افشا نمی‌شود.

    این میکسین منبع واحد فاز ۳ به بعد است (کانال، همکاری، ...)؛ نسخهٔ محلی
    `sales.api` صرفاً برای سازگاری، از همین کلاس ارث‌بری می‌کند.
    """

    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)


class ApiError(exceptions.APIException):
    """
    خطای ساختارمند و قابل‌نمایش در UI با کد ماشین‌خوان پایدار.

    کدها (code) بخشی از قرارداد API هستند و در docs/api_sales.md فهرست شده‌اند:
    plan_limit_reached، product_inactive، product_not_found، validation_error و ...
    """

    status_code = status.HTTP_400_BAD_REQUEST
    default_error_code = "error"
    default_message = "خطای نامشخص رخ داد."

    def __init__(self, message=None, code=None, fields=None, status_code=None):
        self.error_code = code or self.default_error_code
        self.message = message or self.default_message
        self.fields = fields or {}
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail=self.message, code=self.error_code)
        # جلوگیری از تبدیل پیام فارسی به لیست در renderer پیش‌فرض DRF
        self.detail = self.message

    def as_payload(self):
        payload = {"code": self.error_code, "message": self.message}
        if self.fields:
            payload["fields"] = self.fields
        return payload


def validation_error(fields, message="اطلاعات ورودی نامعتبر است."):
    """خطای اعتبارسنجی با جزئیات فیلدها."""
    return ApiError(message=message, code="validation_error", fields=fields)


def plan_limit_reached():
    """سقف سفارش ماهانه پلن کاربر پر شده است (AC-12)."""
    return ApiError(
        message="به سقف سفارش ماهانهٔ پلن خود رسیده‌اید. برای ادامه، پلن را ارتقا دهید.",
        code="plan_limit_reached",
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def product_inactive():
    """محصول انتخاب‌شده غیرفعال است و در سفارش جدید قابل انتخاب نیست (AC-04)."""
    return ApiError(
        message="محصول انتخاب‌شده غیرفعال است و در سفارش جدید قابل انتخاب نیست.",
        code="product_inactive",
    )


def product_not_found():
    """محصول در دسترس کاربر نیست (یا وجود ندارد یا مالک دیگری است)."""
    return ApiError(
        message="محصول انتخاب‌شده یافت نشد.",
        code="product_not_found",
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def invalid_page():
    """
    شماره/اندازهٔ صفحه نامعتبر (به‌جای ۴۰۴ پیش‌فرض DRF که برای UI مبهم است).

    منبع واحد این خطا در `core.api` است و صفحه‌بندی مشترک
    (`core.pagination.StructuredPageNumberPagination`) آن را بالا می‌اندازد.
    """
    return ApiError(
        code="invalid_page",
        message="شمارهٔ صفحه یا اندازهٔ صفحه نامعتبر است.",
        fields={"page": ["page باید عدد صحیح مثبت و page_size حداکثر ۱۰۰ باشد."]},
        status_code=status.HTTP_400_BAD_REQUEST,
    )


# نگاشت خطاهای استاندارد DRF به پیام فارسی + کد پایدار
_ERROR_MAP = (
    (exceptions.ValidationError, "validation_error", "اطلاعات ورودی نامعتبر است."),
    (exceptions.NotFound, "not_found", "موردی با این شناسه یافت نشد."),
    # `get_object()` در DRF خطای Http404 جنگو را پرتاب می‌کند (نه NotFound خود DRF)؛
    # بدون این نگاشت، کد پاسخ ۴۰۴ به «error» عمومی می‌افتاد.
    (Http404, "not_found", "موردی با این شناسه یافت نشد."),
    (exceptions.NotAuthenticated, "not_authenticated", "برای این عملیات باید وارد حساب کاربری خود شوید."),
    (exceptions.AuthenticationFailed, "authentication_failed", "احراز هویت ناموفق بود."),
    (exceptions.PermissionDenied, "permission_denied", "شما به این عملیات دسترسی ندارید."),
    (exceptions.MethodNotAllowed, "method_not_allowed", "این متد برای این مسیر مجاز نیست."),
    (exceptions.Throttled, "throttled", "تعداد درخواست‌ها از حد مجاز بیشتر است."),
)


def api_exception_handler(exc, context):
    """مدیریت یکدست خطاهای API؛ خروجی همیشه JSON ساختارمند و فارسی است."""
    if isinstance(exc, ApiError):
        return Response(exc.as_payload(), status=exc.status_code)

    response = exception_handler(exc, context)
    if response is None:
        logger.exception("خطای مدیریت‌نشده در API: %s", exc.__class__.__name__)
        return Response(
            {"code": "server_error", "message": "خطای غیرمنتظره در سرور رخ داد."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code, message = "error", "خطای نامشخص رخ داد."
    for exception_class, mapped_code, mapped_message in _ERROR_MAP:
        if isinstance(exc, exception_class):
            code, message = mapped_code, mapped_message
            break

    payload = {"code": code, "message": message}
    if isinstance(exc, exceptions.ValidationError) and response.data:
        payload["fields"] = response.data
    response.data = payload
    return response
