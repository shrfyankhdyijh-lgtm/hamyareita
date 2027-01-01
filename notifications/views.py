"""صفحهٔ اعلان‌ها (فاز ۷الف) — پوستهٔ HTML؛ داده از API خوانده می‌شود."""
from django.views.generic import TemplateView

from core import assets
from core.mixins import CsrfCookieMixin


class NotificationsView(CsrfCookieMixin, TemplateView):
    """
    صفحه `/notifications/`.

    محتوای فهرست در مرورگر و از `GET /api/v1/notifications/` خوانده می‌شود
    (`static/js/notifications.js`)؛ این ویو هیچ داده‌ای از دیتابیس نمی‌خواند و
    هیچ هویتی نمی‌سازد. نوار پایین در این صفحه هم دیده می‌شود ولی هیچ تبی فعال
    نیست (اعلان‌ها آیتم ناوبری نیستند — مثل صفحهٔ پروفایل).
    """

    template_name = "notifications.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            active_nav="",
            header_variant="brand",
            header_title="اعلان‌ها",
            header_subtitle="دستیار فروش و مدیریت کانال‌های ایتا",
            brand_logo_url=assets.BRAND_LOGO_HOME,
            avatar_url=assets.AVATAR_HOME,
        )
        return context
