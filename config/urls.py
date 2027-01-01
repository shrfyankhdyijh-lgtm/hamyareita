"""مسیرهای ریشه پروژه «همیار کانال»."""
from django.urls import include, path
from django.views.generic import RedirectView

from core.views import health

urlpatterns = [
    path("health/", health, name="health"),

    path("", include("core.urls")),
    path("sales/", include("sales.urls")),
    path("analytics/", include("analytics.urls")),
    path("content/", include("content_tools.urls")),
    path("collaboration/", include("collaboration.urls")),
    path("notifications/", include("notifications.urls")),

    # API نسخه‌دار بخش فروش (فاز ۲ سند: مدل داده و API محصول/سفارش/مشتری/خلاصه).
    # قرارداد: /api/v1/sales/products/، /api/v1/sales/orders/، customers/، summary/
    path("api/v1/sales/", include("sales.api_urls")),

    # API نسخه‌دار فاز ۳ سند: ورود ایتا (/api/v1/auth/eitaa/) و کانال‌ها (/api/v1/channels/).
    path("api/v1/", include("core.api_urls")),

    # API نسخه‌دار فاز ۴ سند: فرصت‌های همکاری (/api/v1/opportunities/).
    path("api/v1/", include("collaboration.api_urls")),

    # API نسخه‌دار فاز ۶ سند: اعلان‌های درون‌برنامه‌ای (/api/v1/notifications/).
    path("api/v1/", include("notifications.api_urls")),

    # ------------------------------------------------------------------
    # سازگاری با مسیرهای قدیمی *.html نسخه استاتیک (ریدایرکت دائمی 301).
    # پرس‌وجوها (مثل sales.html?view=products) با query_string=True منتقل می‌شوند.
    # ------------------------------------------------------------------
    path(
        "index.html",
        RedirectView.as_view(pattern_name="core:home", permanent=True, query_string=True),
    ),
    path(
        "sales.html",
        RedirectView.as_view(pattern_name="sales:index", permanent=True, query_string=True),
    ),
    path(
        "analytics.html",
        RedirectView.as_view(pattern_name="analytics:index", permanent=True, query_string=True),
    ),
    path(
        "content.html",
        RedirectView.as_view(pattern_name="content_tools:index", permanent=True, query_string=True),
    ),
    path(
        "collaboration.html",
        RedirectView.as_view(pattern_name="collaboration:index", permanent=True, query_string=True),
    ),
    path(
        "profile.html",
        RedirectView.as_view(pattern_name="core:profile", permanent=True, query_string=True),
    ),
]
