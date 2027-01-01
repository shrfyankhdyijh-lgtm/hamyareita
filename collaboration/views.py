from django.views.generic import TemplateView

from core import assets
from core.mixins import CsrfCookieMixin


class CollaborationView(CsrfCookieMixin, TemplateView):
    """صفحه شبکه همکاری؛ فهرست کانال‌ها فعلاً همان داده نمایشی داخل صفحه است."""

    template_name = "collaboration/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            active_nav="collaboration",
            header_variant="brand",
            header_title="شبکه همکاری",
            header_subtitle="دستیار هوشمند فروش و رشد کانال‌های ایتا",
            brand_logo_url=assets.BRAND_LOGO_HOME,
            avatar_url=assets.AVATAR_COLLABORATION,
        )
        return context
