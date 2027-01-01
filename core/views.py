from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from core import assets
from core.mixins import CsrfCookieMixin


@require_GET
def health(request):
    """
    بررسی سلامت سرویس.
    پاسخ JSON ساده و بدون افشای اطلاعات حساس (بدون نسخه، مسیر، پیکربندی یا وضعیت پایگاه داده).
    """
    return JsonResponse({"status": "ok"})


class HomeView(CsrfCookieMixin, TemplateView):
    """صفحه خانه؛ نقطه شروع مسیرهای اصلی."""

    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            active_nav="home",
            header_variant="brand",
            header_title="همیار کانال",
            header_subtitle="دستیار فروش و مدیریت کانال‌های ایتا",
            brand_logo_url=assets.BRAND_LOGO_HOME,
            avatar_url=assets.AVATAR_HOME,
        )
        return context


class ProfileView(CsrfCookieMixin, TemplateView):
    """
    صفحه پروفایل.
    طبق تصمیم کارفرما نوار ناوبری پایین در این صفحه هم دیده می‌شود،
    اما هیچ‌کدام از آیتم‌ها تب فعال ندارد (active_nav خالی است).
    """

    template_name = "core/profile.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            active_nav="",
            header_variant="profile",
            header_title="پروفایل",
            brand_logo_url=assets.BRAND_LOGO_HOME,
            back_icon_url=assets.BACK_CHEVRON,
        )
        return context
