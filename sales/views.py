from django.views.generic import TemplateView

from core import assets
from core.mixins import CsrfCookieMixin


class SalesView(CsrfCookieMixin, TemplateView):
    """
    صفحه مدیریت فروش.
    پارامتر query «view=products» پشتیبانی می‌شود (معادل sales.html?view=products
    در نسخه استاتیک) و مقدار آن از سرور به قالب داده می‌شود.
    """

    template_name = "sales/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            active_nav="sales",
            header_variant="brand",
            header_title="مدیریت فروش",
            header_subtitle="دستیار هوشمند فروش و مدیریت کانال‌های ایتا",
            brand_logo_url=assets.BRAND_LOGO_HOME,
            avatar_url=assets.AVATAR_SALES,
            initial_view="products" if self.request.GET.get("view") == "products" else "orders",
        )
        return context
