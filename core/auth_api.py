"""endpointهای احراز هویت برنامک ایتا (فاز ۳ سند: هویت و مالکیت)."""
import logging

from django.conf import settings
from django.contrib.auth import login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api import ApiError
from core.eitaa_auth import InitDataError, validate_init_data
from core.identity import consume_init_data_hash, user_for_init_data
from core.serializers import public_user_payload

logger = logging.getLogger("hamyar.auth")

LOGIN_BODY_FIELDS = {"init_data"}


def _login_body_error() -> ApiError:
    return ApiError(
        code="invalid_init_data",
        message="بدنهٔ درخواست ورود فقط باید شامل init_data باشد.",
        status_code=400,
    )


def _extract_init_data(request):
    """
    فقط `init_data` از بدنه خوانده می‌شود.

    هیچ فیلد دیگری از درخواست (مثل user_id یا شمارهٔ تلفن) اعتبار ندارد؛ وجود
    فیلد اضافه → خطای ۴۰۰ (نه نادیده‌گرفتن سرسری).
    """
    body = request.data if hasattr(request.data, "keys") else {}
    if set(body.keys()) - LOGIN_BODY_FIELDS:
        raise _login_body_error()
    return body.get("init_data")


@method_decorator(ensure_csrf_cookie, name="dispatch")
class EitaaLoginView(APIView):
    """
    `POST /api/v1/auth/eitaa/` — ورود با `initData` امضاشدهٔ ایتا.

    این ویو CSRF-exempt است (DRF به‌طور پیش‌فرض `APIView` را exempt می‌کند) چون
    کاربر پیش از ورود نه session دارد و نه توکن CSRF. در عوض پس از `login()`
    توکن CSRF تازه در پاسخ تثبیت می‌شود تا درخواست‌های تغییریابندهٔ بعدی معتبر باشند.

    فقط `POST` مجاز است؛ `GET` پاسخ ۴۰۵ می‌گیرد.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            init_data = _extract_init_data(request)
            validation = validate_init_data(
                init_data,
                bot_token=settings.EITAA_BOT_TOKEN,
                max_age=settings.EITAA_AUTH_MAX_AGE,
                future_skew=settings.EITAA_AUTH_FUTURE_SKEW,
            )
        except InitDataError as exc:
            logger.info("ورود ایتا رد شد: %s", exc.code)
            raise ApiError(message=exc.message, code=exc.code, status_code=exc.status_code)

        consume_init_data_hash(validation["hash"])
        profile = user_for_init_data(validation["user"])
        login(request, profile.user)
        logger.info("ورود موفق ایتا برای شناسه %s", profile.eitaa_user_id)
        return Response({"user": public_user_payload(profile.user)}, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """
    `POST /api/v1/auth/logout/` — پایان نشست.

    نیازمند session و CSRF است (متد تغییریابنده با SessionAuthentication).
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({"detail": "از حساب خارج شدید."}, status=status.HTTP_200_OK)


class MeView(APIView):
    """`GET /api/v1/auth/me/` — مشخصات عمومی کاربر احرازشده (۴۰۱ برای ناشناس)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"user": public_user_payload(request.user)}, status=status.HTTP_200_OK)
