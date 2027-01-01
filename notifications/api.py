"""
API اعلان‌های درون‌برنامه‌ای (فاز ۶ سند) — بدون تغییر UI.

مسیرها زیر `/api/v1/notifications/` هستند (قرارداد کامل در
`docs/api_notifications.md`). قواعد کلیدی:
    * همهٔ مسیرها `IsAuthenticated` (ناشناس → ۴۰۳).
    * همهٔ کوئری‌ها به `recipient=request.user` محدودند؛ اعلان کاربر دیگر → ۴۰۴
      (نه ۴۰۳) تا وجود رکورد افشا نشود.
    * ساخت اعلان هیچ مسیر API ندارد؛ فقط سرویس داخلی (`notifications.services`).
"""
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from core.api import validation_error
from core.pagination import StructuredPageNumberPagination
from notifications import errors, services
from notifications.models import Notification
from notifications.serializers import NotificationSerializer

# فهرست بستهٔ ordering (whitelist) — مقدار نامعتبر → ۴۰۰ invalid_ordering
ORDERING_OPTIONS = {"-created_at", "created_at"}
DEFAULT_ORDERING = ("-created_at", "-id")

# مقادیر پذیرفتهٔ فیلتر `unread` (هر مقدار دیگری → ۴۰۰ invalid_filter)
TRUE_VALUES = {"true", "1"}
FALSE_VALUES = {"false", "0"}


class NotificationPagination(StructuredPageNumberPagination):
    """
    صفحه‌بندی اعلان‌ها (page/page_size، سقف ۱۰۰ — همان الگوی فازهای ۴ و ۵).

    صفحهٔ نامعتبر → ۴۰۰ ساختارمند `invalid_page` (نه ۴۰۴ پیش‌فرض DRF).
    """


class NotificationViewSet(GenericViewSet):
    """
    فهرست/جزئیات اعلان‌های کاربر + خواندن یک/همه و شمارش خوانده‌نشده‌ها.

    هیچ اکشن نوشتنی (ایجاد/ویرایش/حذف اعلان) وجود ندارد؛ فقط `read` و
    `read-all` که وضعیت خوانده‌شدن را تغییر می‌دهند.
    """

    serializer_class = NotificationSerializer
    pagination_class = NotificationPagination
    permission_classes = [IsAuthenticated]
    queryset = Notification.objects.all()

    def get_queryset(self):
        """همیشه محدود به `recipient=request.user` (ایزولاسیون کامل مالکیت)."""
        return Notification.objects.filter(recipient=self.request.user).select_related(
            "actor", "actor__profile"
        )

    # ------------------------------------------------------------- فیلترها
    def _filter(self, queryset):
        """فیلترهای `unread` و `kind` و مرتب‌سازی whitelist روی فهرست کاربر."""
        params = self.request.query_params

        unread = (params.get("unread") or "").strip().lower()
        if unread:
            if unread in TRUE_VALUES:
                queryset = queryset.filter(read_at__isnull=True)
            elif unread in FALSE_VALUES:
                queryset = queryset.filter(read_at__isnull=False)
            else:
                raise errors.invalid_filter(
                    field="unread",
                    message="مقدار فیلتر «خوانده‌نشده» نامعتبر است.",
                    field_message="مقدار مجاز true یا false است.",
                )

        kind = (params.get("kind") or "").strip()
        if kind:
            if kind not in Notification.Kind.values:
                raise errors.invalid_filter(
                    field="kind",
                    message="نوع اعلان انتخابی نامعتبر است.",
                    field_message="مقدار مجاز: " + "، ".join(Notification.Kind.values),
                )
            queryset = queryset.filter(kind=kind)

        ordering = (params.get("ordering") or "").strip()
        if ordering:
            if ordering not in ORDERING_OPTIONS:
                raise errors.invalid_ordering()
            return queryset.order_by(ordering, "-id")
        return queryset.order_by(*DEFAULT_ORDERING)

    # --------------------------------------------------------------- مسیرها
    def list(self, request):
        """فهرست اعلان‌های کاربر با ساختار `{"count","next","previous","results"}`."""
        queryset = self._filter(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(
            {
                "count": queryset.count(),
                "next": None,
                "previous": None,
                "results": self.get_serializer(queryset, many=True).data,
            }
        )

    def retrieve(self, request, pk=None):
        """جزئیات یک اعلان؛ فقط برای گیرنده (غیر آن ۴۰۴)."""
        instance = self.get_object()
        return Response(self.get_serializer(instance).data)

    @staticmethod
    def _reject_body(request):
        """اکشن‌های `read`/`read-all` هیچ ورودی بدنه نمی‌پذیرند (هر فیلد → ۴۰۰)."""
        keys = set(request.data.keys()) if hasattr(request.data, "keys") else set()
        if keys:
            raise validation_error(
                {key: ["این فیلد در این درخواست مجاز نیست."] for key in sorted(keys)}
            )

    @action(detail=True, methods=["post"], url_path="read")
    def read(self, request, pk=None):
        """
        علامت‌گذاری یک اعلان به‌عنوان خوانده‌شده (idempotent).

        اعلان خواندهٔ قبلی همان `read_at` را نگه می‌دارد و پاسخ دوباره ۲۰۰ است.
        """
        self._reject_body(request)
        instance = services.mark_read(self.get_object())
        return Response(self.get_serializer(instance).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        """خواندن همهٔ اعلان‌های خوانده‌نشدهٔ کاربر؛ خروجی `{"updated": n}`."""
        self._reject_body(request)
        return Response({"updated": services.mark_all_read(request.user)})

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        """شمارش اعلان‌های خوانده‌نشده؛ خروجی `{"unread": n}`."""
        return Response({"unread": services.unread_count(request.user)})
