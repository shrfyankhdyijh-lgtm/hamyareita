"""
تست‌های اسکلت بک‌اند و کامپوننت مشترک ناوبری پایین (فاز ۲).

این تست‌ها فقط رفتار فاز ۲ را می‌سنجند: مسیرها، ریدایرکت‌ها، health check،
وجود و ترتیب نوار ناوبری در همه صفحات، تب فعال، و نبود ارجاع *.html.
"""
import io
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

BASE_DIR = Path(settings.BASE_DIR)

# مسیرها و نام قالب مورد انتظار هر صفحه
PAGES = [
    ("core:home", "/", "core/home.html", "home"),
    ("sales:index", "/sales/", "sales/index.html", "sales"),
    ("analytics:index", "/analytics/", "analytics/index.html", "analytics"),
    ("content_tools:index", "/content/", "content_tools/index.html", "content"),
    ("collaboration:index", "/collaboration/", "collaboration/index.html", "collaboration"),
]

# صفحه پروفایل: نوار پایین دارد ولی هیچ تب فعالی ندارد
PROFILE = ("core:profile", "/profile/", "core/profile.html")

LEGACY_REDIRECTS = [
    ("/index.html", "/"),
    ("/sales.html", "/sales/"),
    ("/analytics.html", "/analytics/"),
    ("/content.html", "/content/"),
    ("/collaboration.html", "/collaboration/"),
    ("/profile.html", "/profile/"),
]

NAV_ORDER = ["sales", "analytics", "home", "content", "collaboration"]


class RouteTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()

    def test_all_pages_return_200_with_expected_template(self):
        for url_name, url, template, _nav in PAGES:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn(template, [t.name for t in response.templates])
                self.assertIn("base.html", [t.name for t in response.templates])

    def test_profile_page_returns_200(self):
        response = self.client.get(PROFILE[1])
        self.assertEqual(response.status_code, 200)
        self.assertIn(PROFILE[2], [t.name for t in response.templates])

    def test_url_names_resolve_to_expected_paths(self):
        for url_name, url, _template, _nav in PAGES:
            with self.subTest(url_name=url_name):
                self.assertEqual(reverse(url_name), url)
        self.assertEqual(reverse("core:profile"), PROFILE[1])
        self.assertEqual(reverse("health"), "/health/")

    def test_sales_view_query_param_is_supported(self):
        response = self.client.get("/sales/?view=products")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-initial-view="products"')

        response = self.client.get("/sales/")
        self.assertContains(response, 'data-initial-view="orders"')

    def test_legacy_html_paths_redirect_permanently(self):
        for old, new in LEGACY_REDIRECTS:
            with self.subTest(old=old):
                response = self.client.get(old)
                self.assertEqual(response.status_code, 301)
                self.assertEqual(response["Location"], new)

    def test_legacy_sales_path_keeps_query_string(self):
        response = self.client.get("/sales.html?view=products")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/sales/?view=products")


class HealthTests(SimpleTestCase):
    def test_health_returns_ok_json(self):
        response = Client().get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(json.loads(response.content), {"status": "ok"})

    def test_health_does_not_leak_details(self):
        payload = json.loads(Client().get("/health/").content)
        self.assertEqual(set(payload.keys()), {"status"})

    def test_health_rejects_post(self):
        response = Client().post("/health/")
        self.assertEqual(response.status_code, 405)


class BottomNavTests(SimpleTestCase):
    def setUp(self):
        self.client = Client()

    def _nav_items(self, html: str):
        """استخراج ترتیب data-nav آیتم‌های نوار پایین از خروجی رندرشده."""
        nav_block = re.search(r'<nav class="bottom-nav".*?</nav>', html, re.S)
        self.assertIsNotNone(nav_block, "نوار ناوبری در خروجی پیدا نشد")
        return re.findall(r'data-nav="([^"]+)"', nav_block.group(0))

    def test_bottom_nav_present_on_every_page(self):
        for _name, url, _template, _nav in PAGES:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertEqual(html.count('class="bottom-nav"'), 1)
                self.assertEqual(len(self._nav_items(html)), 5)

        html = self.client.get(PROFILE[1]).content.decode()
        self.assertEqual(html.count('class="bottom-nav"'), 1)
        self.assertEqual(len(self._nav_items(html)), 5)

    def test_bottom_nav_item_order_is_correct(self):
        for _name, url, _template, _nav in PAGES:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertEqual(self._nav_items(html), NAV_ORDER)

        html = self.client.get(PROFILE[1]).content.decode()
        self.assertEqual(self._nav_items(html), NAV_ORDER)

    def test_only_the_current_page_tab_is_active(self):
        for _name, url, _template, nav in PAGES:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                active = re.findall(r'data-nav="([^"]+)"[^>]*aria-current="page"', html)
                self.assertEqual(active, [nav])
                self.assertEqual(html.count('aria-current="page"'), 1)

    def test_profile_has_no_active_tab(self):
        html = self.client.get(PROFILE[1]).content.decode()
        self.assertEqual(html.count('aria-current="page"'), 0)
        self.assertNotIn("nav-item active", html)

    def test_divider_is_hidden_next_to_active_tab(self):
        """هم‌رفتار با منطق اصلی: خط جداکنندهٔ آیتم سمت راستِ تب فعال حذف می‌شود."""
        expected = {
            "/": "analytics",
            "/analytics/": "sales",
            "/content/": "home",
            "/collaboration/": "content",
            "/sales/": None,
            "/profile/": None,
        }
        for url, hidden_item in expected.items():
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                nav_block = re.search(r'<nav class="bottom-nav".*?</nav>', html, re.S).group(0)
                hidden = [
                    re.search(r'data-nav="([^"]+)"', tag).group(1)
                    for tag in re.findall(r"<a [^>]*>", nav_block)
                    if "hide-divider" in tag
                ]
                self.assertEqual(hidden, [hidden_item] if hidden_item else [])

    def test_nav_links_point_to_django_routes(self):
        html = self.client.get("/").content.decode()
        nav_block = re.search(r'<nav class="bottom-nav".*?</nav>', html, re.S).group(0)
        hrefs = re.findall(r'href="([^"]+)"', nav_block)
        self.assertEqual(hrefs, ["/sales/", "/analytics/", "/", "/content/", "/collaboration/"])

    def test_nav_has_accessible_labels(self):
        html = self.client.get("/").content.decode()
        nav_block = re.search(r'<nav class="bottom-nav".*?</nav>', html, re.S).group(0)
        self.assertIn('aria-label="ناوبری اصلی"', nav_block)
        for label in ["مدیریت فروش", "تحلیل و رشد", "خانه", "تولید محتوا", "شبکه همکاری"]:
            self.assertIn(f'aria-label="{label}"', nav_block)

    def test_nav_assets_are_loaded_from_static(self):
        html = self.client.get("/").content.decode()
        self.assertIn("/static/css/nav.css", html)
        self.assertIn("/static/js/nav.js", html)
        self.assertIn("/static/css/shared.css", html)

    def test_shared_header_is_used_on_all_pages(self):
        for _name, url, _template, _nav in PAGES:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertIn('class="app-header"', html)
                self.assertIn('class="header-profile"', html)
                self.assertIn('class="brand-logo"', html)

        profile_html = self.client.get(PROFILE[1]).content.decode()
        self.assertIn('class="app-header"', profile_html)
        self.assertIn('class="header-title"', profile_html)

    def test_header_avatar_ring_is_removed_in_shared_css(self):
        css = (BASE_DIR / "static" / "css" / "shared.css").read_text(encoding="utf-8")
        self.assertIn("border: 0 !important", css)
        self.assertIn("outline: 0 !important", css)
        self.assertIn("box-shadow: none !important", css)
        self.assertIn("background: transparent !important", css)

    def test_nav_active_pill_is_shared_and_symmetric(self):
        css = (BASE_DIR / "static" / "css" / "nav.css").read_text(encoding="utf-8")
        self.assertIn("border-radius: 24px", css)
        self.assertIn("transform: none", css)
        self.assertIn("width: 24px", css)
        self.assertIn("height: 24px", css)

    def test_all_pages_reserve_the_same_bottom_space(self):
        css = (BASE_DIR / "static" / "css" / "nav.css").read_text(encoding="utf-8")
        self.assertEqual(css.count("padding-bottom: calc(var(--nav-height) + 32px)"), 1)
        self.assertIn("--nav-height: 76px", css)

    def test_home_tab_icon_is_the_standalone_svg(self):
        """
        فاز ۷الف: TODO قبلی «آیکون مستقل خانه» بسته شد و تب خانه اکنون
        `static/images/icons/home.svg` را استفاده می‌کند (نه لوگوی برند).
        """
        nav = (BASE_DIR / "templates" / "includes" / "bottom_nav.html").read_text(encoding="utf-8")
        self.assertIn("images/icons/home.svg", nav)
        self.assertNotIn("brand_logo.jpeg", nav)
        self.assertIn("TODO قبلی «آیکون مستقل خانه»", nav)

    def test_nav_icons_use_existing_project_assets_only(self):
        """چهار آیکون از دارایی‌های موجود پروژه‌اند و آیکون خانه SVG دست‌ساز خود پروژه است."""
        html = self.client.get("/").content.decode()
        nav_block = re.search(r'<nav class="bottom-nav".*?</nav>', html, re.S).group(0)
        srcs = re.findall(r'<img src="([^"]+)"', nav_block)
        self.assertEqual(len(srcs), 5)
        for src in srcs:
            self.assertTrue(
                src.startswith("https://s31.uupload.ir/") or src == "/static/images/icons/home.svg",
                src,
            )

    def test_no_html_file_references_in_rendered_output(self):
        for _name, url, _template, _nav in PAGES:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertNotIn(".html", html)

        html = self.client.get(PROFILE[1]).content.decode()
        self.assertNotIn(".html", html)

    def test_no_legacy_html_links_in_rendered_output(self):
        for _name, url, _template, _nav in PAGES:
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertIsNone(re.search(r'href="[^"]*\.html[^"]*"', html))

        html = self.client.get(PROFILE[1]).content.decode()
        self.assertIsNone(re.search(r'href="[^"]*\.html[^"]*"', html))

    def test_nav_css_reserves_bottom_space_for_all_pages(self):
        css = (BASE_DIR / "static" / "css" / "nav.css").read_text(encoding="utf-8")
        self.assertIn("--nav-height: 76px", css)
        self.assertIn("--radius-nav: 32px", css)
        self.assertIn("--shadow-nav", css)
        self.assertIn("env(safe-area-inset-bottom", css)
        self.assertIn(".main-content", css)
        self.assertIn("padding-bottom: calc(var(--nav-height) + 32px)", css)
        self.assertIn("min-height: 44px", css)


class ErrorPageTests(SimpleTestCase):
    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_404_uses_persian_template(self):
        response = Client().get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "۴۰۴", status_code=404)
        self.assertContains(response, "بازگشت به خانه", status_code=404)

    def test_error_templates_exist(self):
        self.assertTrue((BASE_DIR / "templates" / "404.html").exists())
        self.assertTrue((BASE_DIR / "templates" / "500.html").exists())


class ProjectHygieneTests(SimpleTestCase):
    """بررسی‌های سبک پروژه: نبود کلید محرمانه در کد و کامل بودن فایل‌های پیکربندی."""

    REQUIRED_ENV_KEYS = [
        "DJANGO_DEBUG",
        "DJANGO_SECRET_KEY",
        "DJANGO_ALLOWED_HOSTS",
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "DJANGO_LOG_LEVEL",
    ]

    def test_env_example_exists_and_documents_required_keys(self):
        env_example = (BASE_DIR / ".env.example").read_text(encoding="utf-8")
        for key in self.REQUIRED_ENV_KEYS:
            self.assertIn(key, env_example)

    def test_env_example_has_no_real_secret(self):
        env_example = (BASE_DIR / ".env.example").read_text(encoding="utf-8")
        for line in env_example.splitlines():
            if line.startswith("DJANGO_SECRET_KEY="):
                value = line.split("=", 1)[1]
                self.assertTrue(
                    "replace" in value or value == "",
                    "مقدار DJANGO_SECRET_KEY در .env.example نباید واقعی باشد.",
                )

    def test_gitignore_covers_secrets_and_artifacts(self):
        gitignore = (BASE_DIR / ".gitignore").read_text(encoding="utf-8")
        for pattern in [".env", "db.sqlite3", "__pycache__", ".venv", "media/", "eitaa_docs/"]:
            self.assertIn(pattern, gitignore)

    def test_env_example_documents_every_env_key_used_in_settings(self):
        """
        هر متغیری که settings.py از محیط می‌خواند باید در .env.example مستند باشد.
        کلیدهای اختیاری هم کافی است به‌صورت کامنت `# KEY=value` آمده باشند؛ تطبیق
        بر پایهٔ «وجود نام کلید» است، نه فرمت دقیق خط.
        """
        used = self.env_keys_used_in_settings()
        self.assertTrue(used, "هیچ متغیر محیطی در config/settings.py پیدا نشد")
        env_example = (BASE_DIR / ".env.example").read_text(encoding="utf-8")
        missing = sorted(key for key in used if key not in env_example)
        if missing:
            self.fail(
                "این کلیدها در config/settings.py خوانده می‌شوند ولی در .env.example نیستند: "
                + "، ".join(missing)
                + " — هر کلید (حتی اختیاری) باید حداقل به شکل کامنت `# KEY=` مستند شود."
            )

    @staticmethod
    def env_keys_used_in_settings():
        """کلیدهایی که settings.py از محیط می‌خواند (env / env_bool / env_list)."""
        settings_source = (BASE_DIR / "config" / "settings.py").read_text(encoding="utf-8")
        return set(re.findall(r'env(?:_bool|_list)?\(\s*"([A-Z0-9_]+)"', settings_source))

    def test_optional_env_keys_are_documented_even_when_commented(self):
        """کلیدهای اختیاری (مثل تنظیمات PostgreSQL) باید حتی به‌صورت کامنت آمده باشند."""
        env_example = (BASE_DIR / ".env.example").read_text(encoding="utf-8")
        for key, sample in [("DB_ENGINE", "# DB_ENGINE="), ("DB_CONN_MAX_AGE", "# DB_CONN_MAX_AGE=")]:
            with self.subTest(key=key):
                self.assertIn(sample, env_example)

    def test_requirements_lists_django_and_drf(self):
        requirements = (BASE_DIR / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("Django", requirements)
        self.assertIn("djangorestframework", requirements)

    def test_settings_use_env_for_secrets_and_debug(self):
        settings_source = (BASE_DIR / "config" / "settings.py").read_text(encoding="utf-8")
        self.assertIn('env("DJANGO_SECRET_KEY")', settings_source)
        self.assertIn('env_bool("DJANGO_DEBUG"', settings_source)
        self.assertIn('env_list("DJANGO_ALLOWED_HOSTS"', settings_source)
        self.assertIn('env_list("DJANGO_CSRF_TRUSTED_ORIGINS")', settings_source)

    def test_timezone_language_and_tz_setting(self):
        self.assertTrue(settings.USE_TZ)
        self.assertEqual(settings.TIME_ZONE, "Asia/Tehran")
        self.assertEqual(settings.LANGUAGE_CODE, "fa")

    def test_rest_framework_is_registered(self):
        self.assertIn("rest_framework", settings.INSTALLED_APPS)

    def test_all_project_apps_are_registered(self):
        for app in [
            "core",
            "sales",
            "analytics",
            "content_tools",
            "collaboration",
            "notifications",
            "subscriptions",
        ]:
            self.assertIn(app, settings.INSTALLED_APPS)

    def test_models_match_current_phase_scope(self):
        """
        فاز ۲ سند: `sales.Product`، `sales.Order`، `subscriptions.Plan`، `subscriptions.Subscription`.
        فاز ۳ سند: `core.Profile`، `core.UsedInitData`، `core.Channel`.
        فاز ۴ سند: `collaboration.Opportunity`.
        فاز ۵ سند: `collaboration.CollaborationRequest`.
        فاز ۶ سند: `notifications.Notification` (در اپ مستقل خودش، نه `collaboration`).
        مدل‌های محتوا به فازهای بعد موکول شده‌اند و هنوز نباید
        وجود داشته باشند. (مدل‌های داخلی Django مثل User استثنا هستند.)

        این assert با «تساوی مجموعه‌ای دقیق» کار می‌کند: هر مدل جدیدی خارج از این
        فهرست، تست را قرمز می‌کند و فاز بعد باید آگاهانه آن را به‌روز کند.
        """
        from django.apps import apps

        expected = {
            ("core", "Profile"),
            ("core", "UsedInitData"),
            ("core", "Channel"),
            ("collaboration", "Opportunity"),
            ("collaboration", "CollaborationRequest"),
            ("notifications", "Notification"),
            ("sales", "Product"),
            ("sales", "Order"),
            ("subscriptions", "Plan"),
            ("subscriptions", "Subscription"),
        }
        found = {
            (model._meta.app_label, model._meta.object_name)
            for app in [
                "core",
                "sales",
                "analytics",
                "content_tools",
                "collaboration",
                "notifications",
                "subscriptions",
            ]
            for model in apps.get_app_config(app).get_models()
        }
        self.assertEqual(found, expected)

    def test_notification_model_lives_in_its_own_app(self):
        """
        فاز ۶ سند: مدل اعلان (`notifications.Notification`) در اپ مستقل `notifications`
        ساخته شده است؛ اپ `collaboration` نباید هیچ مدل `Notification` داشته باشد.
        """
        from django.apps import apps

        self.assertIsNotNone(apps.get_model("notifications", "Notification"))
        collaboration_model_names = {
            model._meta.object_name for model in apps.get_app_config("collaboration").get_models()
        }
        self.assertNotIn("Notification", collaboration_model_names)

    def test_eitaa_bot_token_has_no_default_and_stays_env_driven(self):
        """توکن برنامک ایتا نباید در کد مقدار پیش‌فرض داشته باشد."""
        settings_source = (BASE_DIR / "config" / "settings.py").read_text(encoding="utf-8")
        self.assertIn('EITAA_BOT_TOKEN = env("EITAA_BOT_TOKEN")', settings_source)
        self.assertIsNone(settings.EITAA_BOT_TOKEN)

    def test_no_hardcoded_bot_token_in_project_sources(self):
        """هیچ توکن واقعی (الگوی «شناسه:رشتهٔ بلند») در کد غیرتستی پروژه نباشد."""
        pattern = re.compile(r"\d{6,}:[A-Za-z0-9_-]{25,}")
        offenders = []
        for root in ("config", "core", "sales", "subscriptions"):
            for path in (BASE_DIR / root).rglob("*.py"):
                if path.name.startswith("test"):
                    continue
                if pattern.search(path.read_text(encoding="utf-8")):
                    offenders.append(str(path.relative_to(BASE_DIR)))
        self.assertEqual(offenders, [], f"توکن مشکوک در این فایل‌ها: {offenders}")

    def test_server_has_no_init_data_unsafe_path(self):
        """
        سرور هرگز شیء دادهٔ اولیهٔ سمت کلاینت (initDataUnsafe) را نمی‌خواند.
        تنها ذکر مجاز آن در توضیحات مستنداتی است؛ الگوی خواندن در کد غیرتستی
        ممنوع است.
        """
        pattern = re.compile(r"initDataUnsafe\s*[.\[]")
        offenders = []
        for root in ("config", "core", "sales", "subscriptions"):
            for path in (BASE_DIR / root).rglob("*.py"):
                if path.name.startswith("test"):
                    continue
                if pattern.search(path.read_text(encoding="utf-8")):
                    offenders.append(str(path.relative_to(BASE_DIR)))
        self.assertEqual(offenders, [])

    def test_api_prefix_is_only_referenced_in_api_js(self):
        """
        فاز ۷الف: UI به API وصل شد، اما از یک نقطه: `static/js/api.js`.
        هیچ قالب یا فایل static دیگری نباید رشتهٔ `/api/v1` را داشته باشد
        (جزئیات و تست کامل در `core/tests_ui_wiring.py`).
        """
        offenders = []
        for root in ("templates", "static"):
            for path in (BASE_DIR / root).rglob("*"):
                if not path.is_file():
                    continue
                if path.resolve() == (BASE_DIR / "static" / "js" / "api.js").resolve():
                    continue
                if "/api/v1" in path.read_text(encoding="utf-8", errors="ignore"):
                    offenders.append(str(path.relative_to(BASE_DIR)))
        self.assertEqual(offenders, [])


class SeedDemoGuardTests(TestCase):
    """
    دستور `seed_demo` فقط ابزار توسعه است؛ در حالت DEBUG=False اجرای مخرب
    `--reset` (که دادهٔ کاربر نمونه را حذف می‌کند) بدون تأیید صریح `--force` ممنوع است.
    """

    @staticmethod
    def _run(*args):
        return call_command("seed_demo", *args, stdout=io.StringIO())

    def _demo_user_exists(self):
        return get_user_model().objects.filter(username="demo").exists()

    @override_settings(DEBUG=True)
    def test_reset_is_allowed_in_debug_mode(self):
        self._run("--reset")
        self.assertTrue(self._demo_user_exists())

    @override_settings(DEBUG=False)
    def test_reset_is_blocked_without_explicit_force(self):
        with self.assertRaisesMessage(CommandError, "--force"):
            self._run("--reset")
        self.assertFalse(self._demo_user_exists())

    @override_settings(DEBUG=False)
    def test_reset_is_allowed_with_explicit_force(self):
        self._run("--reset", "--force")
        self.assertTrue(self._demo_user_exists())
