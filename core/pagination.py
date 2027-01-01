"""صفحه‌بندی مشترک API: خروجی یکدست {"count", "next", "previous", "results"}."""
from rest_framework.pagination import PageNumberPagination


class StandardPageNumberPagination(PageNumberPagination):
    """صفحه‌بندی استاندارد پروژه؛ پارامتر اختیاری page_size (حداکثر ۱۰۰)."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
