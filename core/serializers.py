"""سریالایزرهای مشترک `core` و سریالایزر کانال."""
from rest_framework import serializers

from core.models import (
    CHANNEL_DESCRIPTION_MAX,
    CHANNEL_ID_MAX,
    CHANNEL_TITLE_MAX,
    Channel,
    Profile,
)


class StrictFieldsMixin:
    """
    رد فیلدهای ناشناخته/فقط‌خواندی در بدنهٔ درخواست.

    مثال: ارسال `owner` یا `total_price` در PATCH خطای اعتبارسنجی می‌دهد.
    (این میکسین از فاز ۲ سند در `sales` بود و اکنون منبع واحد مشترک دارد.)
    """

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            writable = {name for name, field in self.fields.items() if not field.read_only}
            unknown = sorted(set(data.keys()) - writable)
            if unknown:
                raise serializers.ValidationError(
                    {key: ["این فیلد در این درخواست مجاز نیست."] for key in unknown}
                )
        return super().to_internal_value(data)


class ChannelSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """کانال کاربر. مالک همیشه از کاربر احراز‌هویت‌شده تعیین می‌شود، نه از بدنه."""

    owner = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Channel
        fields = [
            "id",
            "owner",
            "title",
            "description",
            "eitaa_channel_id",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "owner", "created_at", "updated_at"]

    def validate_title(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("عنوان کانال الزامی است.")
        if len(value) > CHANNEL_TITLE_MAX:
            raise serializers.ValidationError(
                f"عنوان کانال نباید بیشتر از {CHANNEL_TITLE_MAX} نویسه باشد."
            )
        return value

    def validate_description(self, value):
        value = (value or "").strip()
        if len(value) > CHANNEL_DESCRIPTION_MAX:
            raise serializers.ValidationError(
                f"معرفی کوتاه نباید بیشتر از {CHANNEL_DESCRIPTION_MAX} نویسه باشد."
            )
        return value

    def validate_eitaa_channel_id(self, value):
        """رشتهٔ خالی به NULL تبدیل می‌شود تا یکتایی برای کانال‌های متصل‌نشده مشکلی نسازد."""
        value = (value or "").strip()
        if not value:
            return None
        if len(value) > CHANNEL_ID_MAX:
            raise serializers.ValidationError(
                f"شناسهٔ کانال نباید بیشتر از {CHANNEL_ID_MAX} نویسه باشد."
            )
        return value


def profile_or_none(user):
    """پروفایل کاربر در صورت وجود؛ کاربران بدون پروفایل (مثل کاربر نمونهٔ توسعه) خطا نمی‌دهند."""
    try:
        return user.profile
    except Profile.DoesNotExist:
        return None


def public_user_payload(user):
    """
    مشخصات عمومی کاربر برای پاسخ‌های ورود/`me`.

    فقط دادهٔ غیرحساس برمی‌گردد؛ شمارهٔ تلفن نه ذخیره می‌شود و نه برگردانده می‌شود.
    """
    profile = profile_or_none(user)
    if profile is None:
        return {
            "user_id": user.pk,
            "eitaa_user_id": None,
            "first_name": "",
            "last_name": "",
            "display_name": user.get_username(),
            "language_code": "",
        }
    return {
        "user_id": profile.user_id,
        "eitaa_user_id": profile.eitaa_user_id,
        "first_name": profile.first_name,
        "last_name": profile.last_name,
        "display_name": profile.display_name,
        "language_code": profile.language_code,
    }


def public_user_summary(user):
    """
    خلاصهٔ عمومی کاربر برای پاسخ‌های API: شناسه + نام نمایشی.

    منبع واحد این شکل خروجی است؛ هیچ دادهٔ حساسی (شمارهٔ تلفن، ایمیل، initData)
    برگردانده نمی‌شود. کاربر `None` هم مقدار `None` می‌دهد.
    """
    if user is None:
        return None
    profile = profile_or_none(user)
    display_name = profile.display_name if profile is not None else user.get_username()
    return {"id": user.pk, "display_name": display_name}
