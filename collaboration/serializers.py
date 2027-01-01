"""
سریالایزر فرصت همکاری.

فیلدهای نوشتنی محدودند: `owner` (توسط کاربر واردشده تعیین می‌شود)، `status`
و `published_at` فقط از مسیرهای publish/archive قابل تغییرند. هر فیلد اضافی در
بدنهٔ درخواست با `StrictFieldsMixin` رد می‌شود.
"""
from rest_framework import serializers

from collaboration.errors import channel_not_owned
from collaboration.models import (
    OPPORTUNITY_DESCRIPTION_MAX,
    OPPORTUNITY_REQUIREMENTS_MAX,
    OPPORTUNITY_TITLE_MAX,
    Opportunity,
)
from core.models import Channel
from core.serializers import StrictFieldsMixin, profile_or_none


class OpportunitySerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """فرصت همکاری؛ خروجی شامل خلاصهٔ مالک و کانال و برچسب فارسی وضعیت است."""

    # فقط‌خواندنی: هر مقدار `owner` در بدنه نادیده گرفته نمی‌شود بلکه رد می‌شود
    owner = serializers.SerializerMethodField()
    # نوشتنی (شناسهٔ کانال) ولی در خروجی به شکل {"id", "title"} رندر می‌شود
    channel = serializers.PrimaryKeyRelatedField(queryset=Channel.objects.all())

    status_label = serializers.CharField(source="get_status_display", read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    collaboration_type_label = serializers.CharField(
        source="get_collaboration_type_display", read_only=True
    )

    class Meta:
        model = Opportunity
        fields = [
            "id",
            "title",
            "description",
            "category",
            "category_label",
            "collaboration_type",
            "collaboration_type_label",
            "requirements",
            "status",
            "status_label",
            "published_at",
            "created_at",
            "updated_at",
            "owner",
            "channel",
        ]
        read_only_fields = ["id", "status", "published_at", "created_at", "updated_at"]

    # ------------------------------------------------------------- اعتبارسنجی
    def validate_title(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("عنوان فرصت همکاری الزامی است.")
        if len(value) > OPPORTUNITY_TITLE_MAX:
            raise serializers.ValidationError(
                f"عنوان نباید بیشتر از {OPPORTUNITY_TITLE_MAX} نویسه باشد."
            )
        return value

    def validate_description(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("توضیحات فرصت همکاری الزامی است.")
        if len(value) > OPPORTUNITY_DESCRIPTION_MAX:
            raise serializers.ValidationError(
                f"توضیحات نباید بیشتر از {OPPORTUNITY_DESCRIPTION_MAX} نویسه باشد."
            )
        return value

    def validate_requirements(self, value):
        value = (value or "").strip()
        if len(value) > OPPORTUNITY_REQUIREMENTS_MAX:
            raise serializers.ValidationError(
                f"شرایط همکاری نباید بیشتر از {OPPORTUNITY_REQUIREMENTS_MAX} نویسه باشد."
            )
        return value

    def validate_category(self, value):
        if value not in Opportunity.Category.values:
            raise serializers.ValidationError("دستهٔ انتخابی نامعتبر است.")
        return value

    def validate_collaboration_type(self, value):
        if value not in Opportunity.CollaborationType.values:
            raise serializers.ValidationError("نوع همکاری انتخابی نامعتبر است.")
        return value

    def validate_channel(self, value):
        """کانال باید متعلق به همان کاربر واردشده باشد."""
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated or value.owner_id != user.pk:
            raise channel_not_owned()
        return value

    # ---------------------------------------------------------------- خروجی
    def get_owner(self, obj):
        """خلاصهٔ عمومی مالک: شناسه و نام نمایشی (بدون هیچ دادهٔ حساسی)."""
        profile = profile_or_none(obj.owner)
        display_name = (
            profile.display_name if profile is not None else obj.owner.get_username()
        )
        return {"id": obj.owner_id, "display_name": display_name}

    def to_representation(self, instance):
        """نمایش کانال به شکل خلاصه و افزودن `is_owner` فقط برای کاربر واردشده."""
        data = super().to_representation(instance)
        data["channel"] = {"id": instance.channel_id, "title": instance.channel.title}

        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            data["is_owner"] = instance.owner_id == user.pk
        return data
