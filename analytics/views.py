from django.views.generic import TemplateView

from core import assets
from core.mixins import CsrfCookieMixin


class AnalyticsView(CsrfCookieMixin, TemplateView):
    """صفحه تحلیل و رشد؛ در این فاز همان منطق نمایشی فعلی صفحات حفظ می‌شود."""

    template_name = "analytics/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            active_nav="analytics",
            header_variant="brand-split",
            header_title="تحلیل و رشد",
            header_subtitle="دستیار هوشمند فروش و رشد کانال‌های ایتا",
            brand_logo_url=assets.BRAND_LOGO_ANALYTICS,
            avatar_url=assets.AVATAR_ANALYTICS,
        )
        return context
