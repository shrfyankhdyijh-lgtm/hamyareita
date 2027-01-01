"""API کانال‌ها: مالکیت و مجوز دسترسی کاملاً سمت سرور."""
from django.db.models import Q
from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet

from core.api import validation_error
from core.models import Channel
from core.serializers import ChannelSerializer


class ChannelViewSet(ModelViewSet):
    """
    فهرست/ایجاد/جزئیات/ویرایش/حذف کانال‌های کاربر.

    مالکیت:
        * `get_queryset` همیشه به `owner=request.user` محدود است؛ دسترسی به کانال
          کاربر دیگر → ۴۰۴ (نه ۴۰۳ افشاگر).
        * `owner` در `perform_create` از کاربر احراز‌شده تعیین می‌شود و هر مقدار
          فرستاده‌شده در بدنه نادیده گرفته می‌شود (به‌دلیل `read_only` بودن فیلد،
          ارسال آن هم با خطای اعتبارسنجی رد می‌شود).

    در این فاز هیچ فهرست عمومی کانال وجود ندارد؛ کانال غیرفعال فقط برای مالک
    خودش در همین endpoint دیده می‌شود و در APIهای بعدی (مثل فرصت‌های همکاری)
    باید با فیلتر `is_active=True` مصرف شود.
    """

    permission_classes = [IsAuthenticated]
    queryset = Channel.objects.all()
    serializer_class = ChannelSerializer

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset().filter(owner=self.request.user)
        params = self.request.query_params

        is_active = params.get("is_active")
        if is_active is not None and is_active != "":
            normalized = is_active.strip().lower()
            if normalized in {"true", "1", "yes"}:
                queryset = queryset.filter(is_active=True)
            elif normalized in {"false", "0", "no"}:
                queryset = queryset.filter(is_active=False)
            else:
                raise validation_error({"is_active": ["مقدار باید true یا false باشد."]})

        query = (params.get("q") or "").strip()
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query) | Q(description__icontains=query)
            )
        return queryset
