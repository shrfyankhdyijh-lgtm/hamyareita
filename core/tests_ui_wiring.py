"""
تست‌های فاز ۷الف — زیرساخت UI: api.js، bootstrap هویت، آیکون‌های SVG،
زنگ اعلان و صفحهٔ /notifications/.

این تست‌ها رفتار سمت سرور و قواعد سبک پروژه را می‌سنجند (هیچ‌کدام به شبکه یا
ایتا وصل نمی‌شوند).
"""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase

BASE_DIR = Path(settings.BASE_DIR)
ICONS_DIR = BASE_DIR / "static" / "images" / "icons"
JS_DIR = BASE_DIR / "static" / "js"

REQUIRED_ICONS = [
    "home.svg",
    "bell.svg",
    "bell-active.svg",
    "clock.svg",
    "check.svg",
    "close.svg",
    "empty-bell.svg",
]

# متن پیام حالت ناشناس (بدون initData) — باید در قالب صفحهٔ اعلان‌ها باشد
ANONYMOUS_MESSAGE = "برای استفاده از حساب، برنامه را از داخل ایتا باز کنید"

PAGE_URLS = ["/", "/sales/", "/analytics/", "/content/", "/collaboration/", "/profile/", "/notifications/"]


class ApiPrefixRuleTests(SimpleTestCase):
    """
    قاعدهٔ فاز ۷الف: رشتهٔ "/api/v1" فقط در `static/js/api.js` مجاز است.

    (این تست جایگزین قاعدهٔ فازهای ۲ تا ۶ است که می‌گفت هیچ ارجاعی به /api/v1
    در قالب‌ها و static نباشد؛ از این فاز UI به API وصل می‌شود اما فقط از یک
    نقطه: لایهٔ api.js.)
    """

    def test_api_prefix_only_lives_in_api_js(self):
        offenders = []
        for root in ("templates", "static"):
            for path in (BASE_DIR / root).rglob("*"):
                if not path.is_file():
                    continue
                if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico"}:
                    continue
                if path.resolve() == (JS_DIR / "api.js").resolve():
                    continue
                if "/api/v1" in path.read_text(encoding="utf-8", errors="ignore"):
                    offenders.append(str(path.relative_to(BASE_DIR)))
        self.assertEqual(
            offenders,
            [],
            "رشتهٔ /api/v1 فقط باید در static/js/api.js باشد؛ این فایل‌ها آن را دارند: "
            + "، ".join(offenders),
        )

    def test_api_js_is_the_single_api_base(self):
        source = (JS_DIR / "api.js").read_text(encoding="utf-8")
        self.assertIn('var API_BASE = "/api/v1/";', source)
        self.assertIn("credentials: \"same-origin\"", source)
        self.assertIn("X-CSRFToken", source)
        self.assertIn("csrftoken", source)

    def test_api_js_has_no_credentials_or_secrets(self):
        source = (JS_DIR / "api.js").read_text(encoding="utf-8")
        for pattern in ["Bearer ", "sk-", "password", "api_key", "EITAA_BOT_TOKEN", "secret"]:
            self.assertNotIn(pattern, source)

    def test_no_secrets_in_any_static_js(self):
        for path in JS_DIR.glob("*.js"):
            source = path.read_text(encoding="utf-8")
            for pattern in ["Bearer ", "sk-", "password", "api_key", "EITAA_BOT_TOKEN", "secret"]:
                with self.subTest(file=path.name, pattern=pattern):
                    self.assertNotIn(pattern, source)

    def test_ui_scripts_are_loaded_from_static(self):
        html = Client().get("/notifications/").content.decode()
        for script in ["api.js", "auth.js", "header-bell.js", "nav.js", "notifications.js"]:
            with self.subTest(script=script):
                self.assertIn(f"/static/js/{script}", html)

    def test_notifications_script_is_not_loaded_on_other_pages(self):
        html = Client().get("/").content.decode()
        self.assertNotIn("notifications.js", html)


class IconAssetTests(SimpleTestCase):
    """قواعد سخت آیکون‌های SVG دست‌ساز پروژه (فاز ۷الف)."""

    def test_required_icon_files_exist(self):
        for name in REQUIRED_ICONS:
            with self.subTest(icon=name):
                self.assertTrue((ICONS_DIR / name).exists(), f"آیکون {name} پیدا نشد")

    def test_icons_follow_the_svg_rules(self):
        for path in sorted(ICONS_DIR.glob("*.svg")):
            source = path.read_text(encoding="utf-8")
            with self.subTest(icon=path.name):
                self.assertIn('viewBox="0 0 24 24"', source)
                self.assertIsNone(re.search(r"<svg[^>]*\swidth\s*=", source))
                self.assertIsNone(re.search(r"<svg[^>]*\sheight\s*=", source))
                self.assertNotIn("<script", source.lower())
                self.assertNotIn("<foreignObject", source)
                self.assertNotIn("<image", source.lower())
                self.assertIsNone(re.search(r"<style[^>]*>.*url\(", source, re.S | re.I))
                self.assertIsNone(re.search(r'href\s*=\s*"https?://', source))
                self.assertIsNone(re.search(r"xlink:href\s*=\s*\"https?://", source))
                self.assertTrue(
                    'aria-hidden="true"' in source or 'role="img"' in source,
                    "ریشهٔ SVG باید aria-hidden یا role داشته باشد",
                )

    def test_icons_use_brand_palette_colors(self):
        palette = {"#FF6B00", "#4B5563", "#D1D5DB"}
        for path in sorted(ICONS_DIR.glob("*.svg")):
            colors = set(re.findall(r"#[0-9A-Fa-f]{6}", path.read_text(encoding="utf-8")))
            with self.subTest(icon=path.name):
                self.assertTrue(colors, "آیکون باید رنگ ثابت داشته باشد (img رنگ CSS را ارث نمی‌برد)")
                self.assertTrue(colors <= palette, f"رنگ خارج از پالت: {colors - palette}")

    def test_no_uploaded_svg_is_accepted_anywhere(self):
        """
        SVG آپلودی کاربر هیچ‌جا پذیرفته نمی‌شود: نه مسیر آپلود محصول SVG قبول
        می‌کند و نه قالب‌ها SVG درون‌خطی از دادهٔ کاربر رندر می‌کنند.
        """
        from core import validators

        # تنها انواع مجاز تصویر محصول jpeg/png/webp هستند؛ SVG پذیرفته نمی‌شود.
        self.assertEqual(
            set(validators.IMAGE_CONTENT_TYPES), {"image/jpeg", "image/png", "image/webp"}
        )
        self.assertNotIn("image/svg+xml", validators.IMAGE_CONTENT_TYPES)
        for path in (BASE_DIR / "templates").rglob("*.html"):
            source = path.read_text(encoding="utf-8")
            with self.subTest(template=path.name):
                self.assertNotIn("|safe", source.replace(" ", ""))


class HeaderBellTests(SimpleTestCase):
    def test_header_has_bell_linking_to_notifications(self):
        for url in PAGE_URLS:
            with self.subTest(url=url):
                html = Client().get(url).content.decode()
                self.assertIn('class="header-bell"', html)
                self.assertIn('href="/notifications/"', html)
                self.assertIn("data-bell-badge", html)
                self.assertIn("data-bell-icon", html)

    def test_bell_icon_comes_from_static_not_external_url(self):
        html = Client().get("/").content.decode()
        self.assertIn("/static/images/icons/bell.svg", html)
        self.assertIn("/static/images/icons/bell-active.svg", html)
        self.assertIsNone(re.search(r'src="https?://[^"]*bell', html))

    def test_bell_badge_starts_hidden(self):
        html = Client().get("/").content.decode()
        badge = re.search(r"<span class=\"bell-badge\"[^>]*>", html).group(0)
        self.assertIn("hidden", badge)

    def test_bell_script_has_no_polling(self):
        source = (JS_DIR / "header-bell.js").read_text(encoding="utf-8")
        self.assertNotIn("setInterval", source)
        self.assertIn("MIN_INTERVAL_MS = 30000", source)
        self.assertIn("visibilitychange", source)
        self.assertIn("pageshow", source)
        self.assertIn("+99", source)

    def test_display_name_slot_exists_in_header(self):
        html = Client().get("/").content.decode()
        self.assertIn("data-user-name", html)


class HomeTabIconTests(SimpleTestCase):
    def test_home_tab_uses_static_svg_icon(self):
        html = Client().get("/").content.decode()
        nav_block = re.search(r'<nav class="bottom-nav".*?</nav>', html, re.S).group(0)
        home_tag = re.search(r'<a [^>]*data-nav="home".*?</a>', nav_block, re.S).group(0)
        self.assertIn("/static/images/icons/home.svg", home_tag)
        self.assertNotIn("brand_logo.jpeg", home_tag)

    def test_other_tab_icons_still_use_existing_project_assets(self):
        html = Client().get("/").content.decode()
        nav_block = re.search(r'<nav class="bottom-nav".*?</nav>', html, re.S).group(0)
        srcs = re.findall(r'<img src="([^"]+)"', nav_block)
        self.assertEqual(len(srcs), 5)
        external = [src for src in srcs if src.startswith("https://s31.uupload.ir/")]
        self.assertEqual(len(external), 4)
        self.assertEqual(len([src for src in srcs if src.endswith("home.svg")]), 1)


class NotificationsPageTests(SimpleTestCase):
    def test_page_returns_200_rtl_for_anonymous(self):
        response = Client().get("/notifications/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn('dir="rtl"', html)
        self.assertIn('lang="fa"', html)
        self.assertIn("اعلان‌ها", html)

    def test_page_uses_shared_layout(self):
        html = Client().get("/notifications/").content.decode()
        self.assertIn('class="app-header"', html)
        self.assertEqual(html.count('class="bottom-nav"'), 1)
        self.assertEqual(len(re.findall(r'data-nav="([^"]+)"', html)), 5)

    def test_page_has_no_active_tab(self):
        html = Client().get("/notifications/").content.decode()
        self.assertEqual(html.count('aria-current="page"'), 0)
        self.assertNotIn("nav-item active", html)

    def test_page_contains_all_states(self):
        html = Client().get("/notifications/").content.decode()
        for state in ["loading", "error", "empty", "anonymous"]:
            with self.subTest(state=state):
                self.assertIn(f'data-state="{state}"', html)
        self.assertIn("data-load-more", html)
        self.assertIn("data-read-all", html)
        self.assertIn("data-retry", html)
        self.assertIn("data-notif-list", html)

    def test_page_contains_persian_empty_and_anonymous_messages(self):
        html = Client().get("/notifications/").content.decode()
        self.assertIn("اعلانی نداری", html)
        self.assertIn(ANONYMOUS_MESSAGE, html)
        self.assertIn("تلاش دوباره", html)

    def test_page_uses_static_icons_only(self):
        html = Client().get("/notifications/").content.decode()
        for icon in ["clock.svg", "check.svg", "close.svg", "empty-bell.svg", "bell.svg"]:
            with self.subTest(icon=icon):
                self.assertIn(f"/static/images/icons/{icon}", html)

    def test_notifications_script_never_uses_innerhtml(self):
        source = (JS_DIR / "notifications.js").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", source)
        self.assertNotIn("insertAdjacentHTML", source)
        self.assertNotIn("document.write", source)

    def test_notifications_script_does_not_auto_mark_as_read(self):
        """باز کردن صفحه نباید اعلان‌ها را خوانده کند (خواندن فقط با کلیک)."""
        source = (JS_DIR / "notifications.js").read_text(encoding="utf-8")
        self.assertNotIn("read-all/", source.split("function markAllRead")[0])
        self.assertIn("addEventListener(\"click\"", source)

    def test_notifications_page_has_touch_friendly_controls(self):
        html = Client().get("/notifications/").content.decode()
        self.assertIn("min-height: 44px", html)


class CsrfCookieTests(TestCase):
    """کوکی CSRF روی صفحات + رفتار POST با/بدون توکن (فاز ۷الف، گام ۴)."""

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="csrf_user", password="TestPass!1234"
        )

    def test_every_page_sets_the_csrf_cookie(self):
        for url in PAGE_URLS:
            with self.subTest(url=url):
                response = Client().get(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn("csrftoken", response.cookies)

    def test_post_without_csrf_token_is_rejected_with_session(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.post(
            "/api/v1/notifications/read-all/", {}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 403)

    def test_post_with_csrf_token_succeeds(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        page = client.get("/notifications/")
        token = page.cookies["csrftoken"].value
        response = client.post(
            "/api/v1/notifications/read-all/",
            {},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json(), {"updated": 0})

    def test_login_endpoint_does_not_require_a_csrf_token(self):
        """
        ورود باید بدون توکن CSRF کار کند (کاربر هنوز نه session دارد نه توکن)؛
        پس پاسخ هرگز ۴۰۳ نیست: در نبود توکن ربات ۵۰۳ `auth_unavailable` و در
        صورت وجود توکن ۴۰۰ اعتبارسنجی initData برمی‌گردد.
        """
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            "/api/v1/auth/eitaa/",
            {"init_data": "hash=abc&auth_date=1&user=%7B%7D"},
            content_type="application/json",
        )
        self.assertNotEqual(response.status_code, 403)
        self.assertIn(response.status_code, (400, 503), response.content)


class PageViewCsrfMixinTests(SimpleTestCase):
    def test_all_page_views_use_the_csrf_cookie_mixin(self):
        from analytics.views import AnalyticsView
        from collaboration.views import CollaborationView
        from content_tools.views import ContentView
        from core.mixins import CsrfCookieMixin
        from core.views import HomeView, ProfileView
        from notifications.views import NotificationsView
        from sales.views import SalesView

        for view in [
            HomeView,
            ProfileView,
            SalesView,
            AnalyticsView,
            ContentView,
            CollaborationView,
            NotificationsView,
        ]:
            with self.subTest(view=view.__name__):
                self.assertTrue(issubclass(view, CsrfCookieMixin))
