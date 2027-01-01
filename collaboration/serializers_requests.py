"""سریالایزر درخواست همکاری (فاز ۵ سند)."""
from rest_framework import serializers

from collaboration.models import REQUEST_MESSAGE_MAX, CollaborationRequest
from core.serializers import StrictFieldsMixin, profile_or_none


def public_user_summary(user):
    """خلاصهٔ عمومی کاربر برای پاسخ‌ها: شناسه + نام نمایشی (بدون دادهٔ حساس)."""
    if user is None:
        return None
    profile = profile_or_none(user)
    display_name = profile.display_name if profile is not None else user.get_username()
    return {"id": user.pk, "display_name": display_name}


class CollaborationRequestSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """
    درخواست همکاری.

    تنها فیلد نوشتنی `message` است؛ `receiver` (و `sender`/`status`) فقط‌خواندنی
    هستند و ارسال آن‌ها در بدنه با `StrictFieldsMixin` رد می‌شود (۴۰۰).
    """

    # فقط‌خواندنی‌ها: از بدنه پذیرفته نمی‌شوند
    opportunity = serializers.SerializerMethodField()
    sender = serializers.SerializerMethodField()
    receiver = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = CollaborationRequest
        fields = [
            "id",
            "status",
            "status_label",
            "message",
            "created_at",
            "responded_at",
            "cancelled_at",
            "opportunity",
            "sender",
            "receiver",
            "role",
            "is_owner",
        ]
        read_only_fields = ["id", "status", "created_at", "responded_at", "cancelled_at"]

    # ------------------------------------------------------------- اعتبارسنجی
    def validate_message(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("متن پیام درخواست الزامی است.")
        if len(value) > REQUEST_MESSAGE_MAX:
            raise serializers.ValidationError(
                f"متن پیام نباید بیشتر از {REQUEST_MESSAGE_MAX} نویسه باشد."
            )
        return value

    # ---------------------------------------------------------------- خروجی
    def _user(self):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return None
        return user

    def get_opportunity(self, obj):
        """خلاصهٔ فرصت: شناسه، عنوان، وضعیت و کانال — بدون توضیحات کامل."""
        channel = getattr(obj.opportunity, "channel", None)
        return {
            "id": obj.opportunity_id,
            "title": obj.opportunity.title,
            "status": obj.opportunity.status,
            "channel": {"id": channel.id, "title": channel.title} if channel else None,
        }

    def get_sender(self, obj):
        return public_user_summary(obj.sender)

    def get_receiver(self, obj):
        return public_user_summary(obj.receiver)

    def get_role(self, obj):
        """نسبت کاربر جاری به این درخواست: sender یا receiver."""
        user = self._user()
        if user is None:
            return None
        if obj.sender_id == user.pk:
            return "sender"
        if obj.receiver_id == user.pk:
            return "receiver"
        return None

    def get_is_owner(self, obj):
        """آیا کاربر جاری مالک فرصت است (برای سازگاری با فاز ۴)."""
        user = self._user()
        return bool(user) and obj.opportunity.owner_id == user.pk
