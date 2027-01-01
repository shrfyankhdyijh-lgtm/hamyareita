"""سریالایزر اعلان درون‌برنامه‌ای (فاز ۶ سند)."""
from rest_framework import serializers

from core.serializers import public_user_summary
from notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """
    اعلان کاربر جاری.

    همهٔ فیلدهای نوشتنی وجود ندارند: اعلان فقط از سرویس داخلی و در پی یک رخداد
    واقعی ساخته می‌شود (هیچ مسیر POST کاربری برای ساخت اعلان وجود ندارد).

    خروجی: `id, kind, kind_label, title, body, payload, is_read, read_at,
    created_at, actor ({id, display_name} یا null)`. `recipient` در خروجی نمی‌آید
    چون همیشه کاربر جاری است و هیچ دادهٔ حساسی برگردانده نمی‌شود.
    """

    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    is_read = serializers.BooleanField(read_only=True)
    actor = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "id",
            "kind",
            "kind_label",
            "title",
            "body",
            "payload",
            "is_read",
            "read_at",
            "created_at",
            "actor",
        ]
        read_only_fields = ["id", "kind", "title", "body", "payload", "read_at", "created_at"]

    def get_actor(self, obj):
        """خلاصهٔ عمومی عامل رخداد (شناسه + نام نمایشی) یا null."""
        return public_user_summary(obj.actor)
