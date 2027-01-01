from django.views.generic import TemplateView

from core import assets
from core.mixins import CsrfCookieMixin


class ContentView(CsrfCookieMixin, TemplateView):
    """صفحه تولید محتوا؛ تولید واقعی متن در این فاز انجام نمی‌شود."""

    template_name = "content_tools/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            active_nav="content",
            header_variant="brand",
            header_title="تولید محتوا",
            header_subtitle="دستیار فروش و مدیریت کانال‌های ایتا",
            brand_logo_url=assets.BRAND_LOGO_HOME,
            avatar_url=assets.AVATAR_CONTENT,
        )
        return context
