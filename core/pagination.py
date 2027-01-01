"""صفحه‌بندی مشترک API: خروجی یکدست {"count", "next", "previous", "results"}."""
from rest_framework.exceptions import NotFound as DRFNotFound
from rest_framework.pagination import PageNumberPagination

from core.api import invalid_page


class StandardPageNumberPagination(PageNumberPagination):
    """صفحه‌بندی استاندارد پروژه؛ پارامتر اختیاری page_size (حداکثر ۱۰۰)."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class StructuredPageNumberPagination(StandardPageNumberPagination):
    """
    همان صفحه‌بندی استاندارد، اما `page` نامعتبر به‌جای ۴۰۴ پیش‌فرض DRF خطای
    ۴۰۰ ساختارمند `invalid_page` می‌دهد (قرارداد فازهای ۴ تا ۶).

    منبع واحد این رفتار برای فهرست فرصت‌ها، درخواست‌های همکاری و اعلان‌ها است؛
    پیاده‌سازی اختصاصی هر اپ صرفاً از همین کلاس ارث‌بری می‌کند.
    """

    def paginate_queryset(self, queryset, request, view=None):
        try:
            return super().paginate_queryset(queryset, request, view)
        except DRFNotFound:
            raise invalid_page()
