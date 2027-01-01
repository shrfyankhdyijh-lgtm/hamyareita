"""
هویت کاربر بر پایهٔ initData اعتبارسنجی‌شده.

مسئولیت‌ها:
    * مصرف یک‌بارهٔ `hash` (ضد بازپخش) با یکتایی در پایگاه داده.
    * پیدا کردن/ساختن کاربر از `eitaa_user_id` و به‌روزرسانی پروفایل.

هیچ ورودی‌ای به‌جز خروجی امضاشدهٔ `core.eitaa_auth.validate_init_data` در
ساخت هویت استفاده نمی‌شود؛ `initDataUnsafe` هیچ مسیری در سرور ندارد.
"""
import logging

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.api import ApiError
from core.models import Profile, UsedInitData

logger = logging.getLogger("hamyar.auth")

USERNAME_PREFIX = "eitaa_"
USERNAME_MAX_LENGTH = 150
USERNAME_MAX_ATTEMPTS = 5


def consume_init_data_hash(hash_value: str) -> None:
    """
    یک `hash` معتبر را مصرف می‌کند؛ مصرف دوبارهٔ همان هش → خطای `replayed_init_data`.

    ثبت در یک `transaction.atomic` جدا انجام می‌شود تا در صورت `IntegrityError`
    تراکنش بیرونی سالم بماند.
    """
    try:
        with transaction.atomic():
            UsedInitData.objects.create(hash=hash_value)
    except IntegrityError:
        logger.info("تلاش برای استفادهٔ دوباره از initData")
        raise ApiError(
            code="replayed_init_data",
            message="این اطلاعات ورود قبلاً استفاده شده است. برنامک را ببندید و دوباره باز کنید.",
            status_code=401,
        )


def unique_username(eitaa_user_id: int) -> str:
    """نام کاربری قطعی برای شناسهٔ ایتا؛ در تعارض نادر، پسوند عددی اضافه می‌شود."""
    base = f"{USERNAME_PREFIX}{eitaa_user_id}"
    candidate = base[:USERNAME_MAX_LENGTH]
    attempt = 1
    while attempt <= USERNAME_MAX_ATTEMPTS and get_user_model().objects.filter(
        username=candidate
    ).exists():
        suffix = f"-{attempt}"
        candidate = f"{base[: USERNAME_MAX_LENGTH - len(suffix)]}{suffix}"
        attempt += 1
    return candidate


def _create_profile(eitaa_user_id: int, user_payload: dict) -> Profile:
    """ساخت کاربر و پروفایل؛ در رقابت همزمان، پروفایل موجود بازخوانی می‌شود."""
    user_model = get_user_model()
    user = user_model(username=unique_username(eitaa_user_id))
    user.set_unusable_password()  # ورود فقط با initData ایتا؛ رمز محلی وجود ندارد
    user.save()
    try:
        with transaction.atomic():
            return Profile.objects.create(
                user=user,
                eitaa_user_id=eitaa_user_id,
                first_name=user_payload.get("first_name", ""),
                last_name=user_payload.get("last_name", ""),
                language_code=user_payload.get("language_code", ""),
                last_login_at=timezone.now(),
            )
    except IntegrityError:
        logger.info("پروفایل همزمان برای شناسهٔ ایتا ساخته شده بود؛ بازخوانی می‌شود.")
        with transaction.atomic():
            user_model.objects.filter(pk=user.pk).delete()
        return Profile.objects.select_related("user").get(eitaa_user_id=eitaa_user_id)


def _sync_profile(profile: Profile, user_payload: dict) -> None:
    """به‌روزرسانی نام/زبان/آخرین ورود از دادهٔ امضاشده."""
    changed_fields = []
    for field, value in (
        ("first_name", user_payload.get("first_name", "")),
        ("last_name", user_payload.get("last_name", "")),
        ("language_code", user_payload.get("language_code", "")),
    ):
        if getattr(profile, field) != value:
            setattr(profile, field, value)
            changed_fields.append(field)
    profile.last_login_at = timezone.now()
    changed_fields += ["last_login_at", "updated_at"]
    profile.save(update_fields=changed_fields)


def user_for_init_data(user_payload: dict) -> Profile:
    """
    پروفایل متناظر `eitaa_user_id` را برمی‌گرداند یا می‌سازد (داخل تراکنش).

    فقط `id` از دادهٔ کاربر مبنای هویت است؛ سایر فیلدها صرفاً نمایشی و به‌روزرسانی‌شدنی‌اند.
    """
    eitaa_user_id = user_payload["id"]
    with transaction.atomic():
        profile = (
            Profile.objects.select_related("user").filter(eitaa_user_id=eitaa_user_id).first()
        )
        if profile is None:
            profile = _create_profile(eitaa_user_id, user_payload)
        _sync_profile(profile, user_payload)
        return profile
