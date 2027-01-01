"""میکسین‌های مشترک ویوهای صفحه (فاز ۷الف)."""
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie


class CsrfCookieMixin:
    """
    کوکی `csrftoken` را روی پاسخ صفحهٔ HTML تضمین می‌کند.

    چرا لازم است: پس از ورود، درخواست‌های تغییریابندهٔ API با
    `SessionAuthentication` و هدر `X-CSRFToken` فرستاده می‌شوند
    (`static/js/api.js`). اگر صفحهٔ HTML کوکی CSRF را ست نکند، اولین POST
    (مثل «خوانده شد») با ۴۰۳ رد می‌شود.

    این میکسین روی همهٔ ویوهای صفحه (خانه، فروش، تحلیل، محتوا، همکاری،
    پروفایل و اعلان‌ها) اعمال شده است تا رفتار در همهٔ صفحات یکسان باشد.
    """

    @method_decorator(ensure_csrf_cookie)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)
