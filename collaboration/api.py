"""
API فرصت‌های همکاری (فاز ۴ سند) — بدون تغییر UI.

مسیرها زیر `/api/v1/opportunities/` هستند (تصمیم مستندشده در
`docs/api_collaboration.md`). قواعد کلیدی:
    * فهرست عمومی فقط `published` است و بدون احراز هویت هم خواندنی است.
    * `draft`/`archived` فقط برای مالک خودشان دیده می‌شوند؛ برای دیگران ۴۰۴
      (نه ۴۰۳) تا وجود رکورد افشا نشود.
    * ایجاد همیشه با `status=draft` و مالک از `request.user` است.
"""
from django.db.models import Q
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound as DRFNotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from collaboration import errors, services
from collaboration.models import CollaborationRequest, Opportunity
from collaboration.serializers import OpportunitySerializer
from collaboration.serializers_requests import CollaborationRequestSerializer
from collaboration.services import change_status
from core.api import validation_error
from core.pagination import StandardPageNumberPagination

# اکشن‌هایی که نیازمند احراز هویت‌اند (بقیه خواندنی‌اند و ناشناس هم می‌تواند ببیند)
PROTECTED_ACTIONS = {
    "create",
    "update",
    "partial_update",
    "destroy",
    "publish",
    "archive",
    "mine",
    "requests",
}

# فهرست بستهٔ ordering (whitelist) — مقدار نامعتبر → ۴۰۰
ORDERING_OPTIONS = {
    "published_at",
    "-published_at",
    "created_at",
    "-created_at",
    "title",
}

PUBLIC_ORDERING = ("-published_at", "-id")
MINE_ORDERING = ("-created_at", "-id")

# فهرست بستهٔ ordering درخواست‌های همکاری
REQUEST_ORDERING_OPTIONS = {"-created_at", "created_at", "-responded_at"}
REQUEST_DEFAULT_ORDERING = ("-created_at", "-id")


class OpportunityPagination(StandardPageNumberPagination):
    """
    صفحه‌بندی فهرست فرصت‌ها (page/page_size، سقف ۱۰۰ — همان الگوی فروش).

    تفاوت عمدی با `core.pagination.StandardPageNumberPagination`: صفحهٔ نامعتبر
    به‌جای ۴۰۴ پیش‌فرض DRF خطای ۴۰۰ ساختارمند `invalid_page` می‌دهد (قرارداد
    فاز ۴ در docs/api_collaboration.md).
    """

    def paginate_queryset(self, queryset, request, view=None):
        try:
            return super().paginate_queryset(queryset, request, view)
        except DRFNotFound:
            raise errors.invalid_page()


class OpportunityViewSet(ModelViewSet):
    """
    فهرست/جزئیات/ایجاد/ویرایش/حذف فرصت همکاری + گذرهای `publish`/`archive` و
    فهرست خصوصی `mine`.

    دسترسی‌ها کاملاً سمت سرور تعیین می‌شوند: مالکیت از `request.user` می‌آید و
    هیچ مقداری از بدنه مالکیت را تغییر نمی‌دهد.
    """

    serializer_class = OpportunitySerializer
    pagination_class = OpportunityPagination

    # ------------------------------------------------------------- دسترسی‌ها
    def get_permissions(self):
        if self.action in PROTECTED_ACTIONS:
            return [IsAuthenticated()]
        return [AllowAny()]

    def get_queryset(self):
        """
        محدودهٔ کوئری بر اساس اکشن:
            * اکشن‌های نوشتنی و `mine` → فقط دارایی خود کاربر
            * فهرست عمومی (`list`) → فقط `published`
            * جزئیات (`retrieve`) → `published` برای همه، سایر وضعیت‌ها فقط مالک
        """
        queryset = Opportunity.objects.select_related("owner", "owner__profile", "channel")
        action = self.action

        if action in PROTECTED_ACTIONS:
            return queryset.filter(owner=self.request.user)
        if action == "list":
            return self._filter(queryset.filter(status=Opportunity.Status.PUBLISHED), public=True)

        user = self.request.user
        if user is not None and user.is_authenticated:
            return queryset.filter(
                Q(status=Opportunity.Status.PUBLISHED) | Q(owner=user)
            )
        return queryset.filter(status=Opportunity.Status.PUBLISHED)

    # --------------------------------------------------------------- فیلترها
    def _filter(self, queryset, *, public):
        """
        فیلترهای مشترک فهرست عمومی و «مال من».

        در فهرست عمومی `status` فقط می‌تواند `published` باشد (هر مقدار دیگری →
        `invalid_status_filter`)؛ در `mine` هر وضعیت معتبر مجاز است.
        """
        params = self.request.query_params

        status = (params.get("status") or "").strip()
        if status:
            if public and status != Opportunity.Status.PUBLISHED:
                raise errors.invalid_status_filter()
            if status not in Opportunity.Status.values:
                raise validation_error({"status": ["وضعیت انتخابی معتبر نیست."]})
            queryset = queryset.filter(status=status)

        category = (params.get("category") or "").strip()
        if category:
            if category not in Opportunity.Category.values:
                raise validation_error({"category": ["دستهٔ انتخابی معتبر نیست."]})
            queryset = queryset.filter(category=category)

        collaboration_type = (params.get("collaboration_type") or "").strip()
        if collaboration_type:
            if collaboration_type not in Opportunity.CollaborationType.values:
                raise validation_error(
                    {"collaboration_type": ["نوع همکاری انتخابی معتبر نیست."]}
                )
            queryset = queryset.filter(collaboration_type=collaboration_type)

        queryset = self._apply_id_filter(queryset, params, "channel", "channel_id")
        queryset = self._apply_id_filter(queryset, params, "owner", "owner_id")

        query = (params.get("q") or "").strip()
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query) | Q(description__icontains=query)
            )

        ordering = (params.get("ordering") or "").strip()
        if ordering:
            if ordering not in ORDERING_OPTIONS:
                raise validation_error({"ordering": ["مقدار مرتب‌سازی معتبر نیست."]})
            return queryset.order_by(ordering, "-id")
        return queryset.order_by(*(PUBLIC_ORDERING if public else MINE_ORDERING))

    @staticmethod
    def _apply_id_filter(queryset, params, param_name, field_name):
        """فیلتر شناسه‌ای (channel/owner): مقدار غیرعددی → ۴۰۰، نبود → بی‌اثر."""
        raw_value = (params.get(param_name) or "").strip()
        if not raw_value:
            return queryset
        if not raw_value.isdigit():
            raise validation_error({param_name: ["شناسه باید عدد باشد."]})
        return queryset.filter(**{field_name: int(raw_value)})

    # ------------------------------------------------- نوشتن (create/update)
    def create(self, request, *args, **kwargs):
        """ایجاد فرصت؛ `owner` از کاربر واردشده و `status` همیشه `draft` است."""
        self._reject_foreign_fields(request.data, status_message=(
            "وضعیت در زمان ایجاد تعیین نمی‌شود؛ فرصت همکاری همیشه با «پیش‌نویس» ساخته می‌شود."
        ))
        return super().create(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        """ویرایش فقط برای مالک؛ تغییر `owner`/`status` از این مسیر مجاز نیست."""
        self._reject_foreign_fields(request.data, status_message=(
            "تغییر وضعیت فقط از مسیرهای publish و archive مجاز است."
        ))
        return super().update(request, *args, **kwargs)

    def perform_create(self, serializer):
        """مالکیت و وضعیت اولیه سمت سرور تعیین می‌شوند (نه از بدنهٔ درخواست)."""
        serializer.save(owner=self.request.user, status=Opportunity.DEFAULT_STATUS)

    @staticmethod
    def _reject_foreign_fields(data, *, status_message):
        """رد صریح `owner` و `status` در بدنه (به‌جای نادیده‌گرفتن سرسری)."""
        keys = set(data.keys()) if hasattr(data, "keys") else set()
        if "owner" in keys:
            raise errors.owner_not_allowed()
        if "status" in keys:
            raise errors.invalid_status(status_message)

    # ------------------------------------------------------------ گذر وضعیت
    @action(detail=True, methods=["post"], url_path="publish")
    def publish(self, request, pk=None):
        """انتشار فرصت مالک (draft/archived → published؛ published_at پر می‌شود)."""
        opportunity = self.get_object()
        change_status(opportunity, Opportunity.Status.PUBLISHED)
        return Response(self.get_serializer(opportunity).data)

    @action(detail=True, methods=["post"], url_path="archive")
    def archive(self, request, pk=None):
        """بایگانی فرصت مالک (draft/published → archived)."""
        opportunity = self.get_object()
        change_status(opportunity, Opportunity.Status.ARCHIVED)
        return Response(self.get_serializer(opportunity).data)

    # ------------------------------------------------------ فهرست «مال من»
    @action(detail=False, methods=["get"], url_path="mine")
    def mine(self, request):
        """فهرست فرصت‌های خود کاربر با همهٔ وضعیت‌ها (فیلتر/صفحه‌بندی مشترک)."""
        queryset = self._filter(self.get_queryset(), public=False)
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

    # ------------------------------------------------- درخواست همکاری (فاز ۵)
    @action(detail=True, methods=["post"], url_path="requests")
    def requests(self, request, pk=None):
        """
        ثبت درخواست همکاری برای یک فرصت **منتشرشده**
        (`POST /api/v1/opportunities/<id>/requests/`).

        فرصت ناموجود یا `draft`/`archived` → ۴۰۴ (وجود رکورد افشا نمی‌شود)؛
        فرصت خودِ کاربر → ۴۰۰ `cannot_request_own_opportunity`؛ درخواست فعال
        تکراری → ۴۰۹ `duplicate_active_request`. گیرنده همیشه مالک فرصت است.
        """
        opportunity = (
            Opportunity.objects.select_related("owner")
            .filter(pk=pk, status=Opportunity.Status.PUBLISHED)
            .first()
        )

        serializer = CollaborationRequestSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)

        created = services.create_request(
            opportunity=opportunity,
            sender=request.user,
            message=serializer.validated_data["message"],
        )
        return Response(
            CollaborationRequestSerializer(created, context={"request": request}).data,
            status=201,
        )


class CollaborationRequestViewSet(ModelViewSet):
    """
    درخواست‌های همکاری: جزئیات برای طرفین، فهرست‌های `received`/`sent` و
    گذرهای `cancel`/`accept`/`reject`.

    محدودهٔ کوئری بر اساس اکشن تعیین می‌شود تا هیچ کاربری درخواست دیگران را
    نبیند؛ دسترسی غیرمجاز → ۴۰۴ (نه ۴۰۳ افشاگر).
    """

    serializer_class = CollaborationRequestSerializer
    pagination_class = OpportunityPagination
    permission_classes = [IsAuthenticated]
    queryset = CollaborationRequest.objects.all()

    def get_queryset(self):
        """
        محدودهٔ کوئری بر اساس اکشن:
            * `received`/`accept`/`reject` → فقط درخواست‌هایی که کاربر گیرندهٔ آن‌هاست
            * `sent`/`cancel` → فقط درخواست‌های ارسالی کاربر
            * `retrieve` → فقط درخواست‌هایی که کاربر طرف آن‌هاست (فرستنده یا گیرنده)
        """
        queryset = CollaborationRequest.objects.select_related(
            "opportunity",
            "opportunity__channel",
            "sender",
            "receiver",
            "sender__profile",
            "receiver__profile",
        )
        user = self.request.user
        action = self.action

        if action in {"received", "accept", "reject"}:
            return queryset.filter(receiver=user)
        if action in {"sent", "cancel"}:
            return queryset.filter(sender=user)
        if action == "retrieve":
            return queryset.filter(Q(sender=user) | Q(receiver=user))
        return queryset.none()

    def retrieve(self, request, pk=None):
        """جزئیات درخواست؛ فقط برای فرستنده یا گیرنده (غیر آن ۴۰۴)."""
        instance = self.get_object()
        return Response(self.get_serializer(instance).data)

    def _filter(self, queryset):
        """فیلتر `status` و مرتب‌سازی whitelist روی فهرست‌های received/sent."""
        params = self.request.query_params

        status = (params.get("status") or "").strip()
        if status:
            if status not in CollaborationRequest.Status.values:
                raise errors.invalid_status_filter(
                    message="وضعیت انتخابی برای درخواست‌های همکاری نامعتبر است.",
                    field_message="مقدار مجاز یکی از pending/accepted/rejected/cancelled است.",
                )
            queryset = queryset.filter(status=status)

        ordering = (params.get("ordering") or "").strip()
        if ordering:
            if ordering not in REQUEST_ORDERING_OPTIONS:
                raise validation_error({"ordering": ["مقدار مرتب‌سازی معتبر نیست."]})
            return queryset.order_by(ordering, "-id")
        return queryset.order_by(*REQUEST_DEFAULT_ORDERING)

    def _list(self, queryset):
        """فهرست صفحه‌بندی‌شده با ساختار یکدست {"count","next","previous","results"}."""
        queryset = self._filter(queryset)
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

    @action(detail=False, methods=["get"], url_path="received")
    def received(self, request):
        """درخواست‌های دریافتی کاربر (`receiver=request.user`)."""
        return self._list(self.get_queryset())

    @action(detail=False, methods=["get"], url_path="sent")
    def sent(self, request):
        """درخواست‌های ارسالی کاربر (`sender=request.user`)."""
        return self._list(self.get_queryset())

    @staticmethod
    def _reject_body(request):
        """اکشن‌های تغییر وضعیت هیچ ورودی بدنه نمی‌پذیرند (هر فیلد → ۴۰۰)."""
        keys = set(request.data.keys()) if hasattr(request.data, "keys") else set()
        if keys:
            raise validation_error(
                {key: ["این فیلد در این درخواست مجاز نیست."] for key in sorted(keys)}
            )

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        """لغو درخواست توسط فرستنده (pending → cancelled؛ `cancelled_at` پر می‌شود)."""
        self._reject_body(request)
        instance = self.get_object()
        updated = services.respond_to_request(
            request_id=instance.pk, target=CollaborationRequest.Status.CANCELLED
        )
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=["post"], url_path="accept")
    def accept(self, request, pk=None):
        """
        پذیرش درخواست توسط گیرنده (pending → accepted؛ `responded_at` پر می‌شود).

        «پذیرش» فقط موافقت اولیهٔ گیرنده برای شروع هماهنگی است و هیچ تضمین
        اجرای تبلیغ/تعهد فروشگاهی ایجاد نمی‌کند (در `docs/api_collaboration.md`
        و همین docstring صریح ذکر شده است).
        """
        self._reject_body(request)
        instance = self.get_object()
        updated = services.respond_to_request(
            request_id=instance.pk, target=CollaborationRequest.Status.ACCEPTED
        )
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        """رد درخواست توسط گیرنده (pending → rejected؛ `responded_at` پر می‌شود)."""
        self._reject_body(request)
        instance = self.get_object()
        updated = services.respond_to_request(
            request_id=instance.pk, target=CollaborationRequest.Status.REJECTED
        )
        return Response(self.get_serializer(updated).data)
