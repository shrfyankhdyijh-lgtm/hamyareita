"""
ابزار یک‌بارهٔ انتقال صفحات استاتیک به قالب‌های Django (فاز ۲).

این اسکریپت فایل‌های HTML موجود در پوشهٔ مرجع HTML/HTML را می‌خواند و بدون
دست‌کاری محتوای آن‌ها، معادل Django آن‌ها را در پوشهٔ templates می‌سازد:

* استایل درون‌خطی هر صفحه عیناً منتقل می‌شود (به‌جز بلوک نوار ناوبری در
  index.html که به static/css/nav.css منتقل شده است).
* مارک‌آپ هدر تکراری حذف می‌شود و جایش includes/header.html می‌آید.
* همه ارجاع‌های *.html با {% url %} جایگزین می‌شوند تا خروجی رندرشده هیچ
  ارجاع .html نداشته باشد.
* ماژول‌های مودال و Toast هر صفحه به بلوک body_after_shell و اسکریپت‌ها به
  بلوک extra_js منتقل می‌شوند.

فایل‌های مبدأ دست‌نخورده می‌مانند. اجرا:
    .venv\\Scripts\\python.exe tools/migrate_templates.py
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "HTML" / "HTML"
TEMPLATES_DIR = ROOT / "templates"

# نگاشت ارجاع‌های قدیمی به نام مسیرهای Django. ترتیب مهم است:
# ابتدا حالت دارای query string و سپس حالت ساده.
LINK_REPLACEMENTS = [
    ("sales.html?view=products", "{% url 'sales:index' %}?view=products"),
    ("index.html", "{% url 'core:home' %}"),
    ("profile.html", "{% url 'core:profile' %}"),
    ("sales.html", "{% url 'sales:index' %}"),
    ("analytics.html", "{% url 'analytics:index' %}"),
    ("content.html", "{% url 'content_tools:index' %}"),
    ("collaboration.html", "{% url 'collaboration:index' %}"),
]


def _replace_links(text: str) -> str:
    """جایگزینی همه ارجاع‌های *.html با تگ {% url %}."""
    for old, new in LINK_REPLACEMENTS:
        text = text.replace(old, new)
    return text


def _clean_comments(text: str) -> str:
    """
    پاک‌سازی نام فایل‌های .html از توضیحات HTML (کامنت‌ها).
    این‌ها لینک نیستند، اما برای اینکه خروجی رندرشده هیچ ارجاع .html نداشته باشد
    به عبارت خنثی تبدیل می‌شوند.
    """

    def repl(match: re.Match) -> str:
        return re.sub(r"[\w\-]+\.html", "صفحه اصلی", match.group(0))

    text = re.sub(r"<!--.*?-->", repl, text, flags=re.S)
    return re.sub(r"/\*.*?\*/", repl, text, flags=re.S)


def _extract(text: str) -> dict:
    """استخراج اجزای سازندهٔ صفحه از فایل HTML اصلی."""
    title = re.search(r"<title>(.*?)</title>", text, re.S).group(1).strip()
    viewport = re.search(r'<meta name="viewport" content="([^"]*)"', text).group(1).strip()
    style = re.search(r"<style>(.*?)</style>", text, re.S).group(1)
    body = re.search(r"<body>(.*?)</body>", text, re.S).group(1)

    # هدر هر صفحه تکراری است؛ حذف می‌شود چون قالب پایه هدر مشترک را می‌آورد.
    header_match = re.search(r"[ \t]*<header class=\"app-header\">.*?</header>\n?", body, re.S)
    if not header_match:
        raise SystemExit("هدر app-header در فایل مبدأ پیدا نشد.")
    body = body[: header_match.start()] + body[header_match.end():]

    main = re.search(r"<main([^>]*)>(.*?)</main>", body, re.S)
    main_attrs = main.group(1).strip()
    main_inner = main.group(2)

    after_main = body[body.index("</main>") + len("</main>"):]
    shell_close = after_main.index("</div>")
    trailing = after_main[shell_close + len("</div>"):]

    scripts = re.findall(r"<script>(.*?)</script>", trailing, re.S)
    trailing_without_scripts = re.sub(r"<script>.*?</script>", "", trailing, flags=re.S)

    # فقط بخش id و ویژگی‌های اضافی main لازم است؛ class در base.html هست.
    extra_main_attrs = main_attrs.replace('class="main-content"', "").strip()

    return {
        "title": title,
        "viewport": viewport,
        "style": style,
        "content": main_inner,
        "extra_main_attrs": extra_main_attrs,
        "body_after_shell": trailing_without_scripts.strip("\n"),
        "scripts": [s.strip() for s in scripts],
    }


def _clean_index_style(style: str) -> str:
    """حذف قواعد CSS نوار ناوبری از استایل صفحهٔ خانه (منتقل‌شده به nav.css)."""
    marker = "نوار ناوبری پایین مشترک"
    if marker not in style:
        raise SystemExit("بلوک CSS نوار ناوبری در index.html پیدا نشد.")
    start = style.rindex("/*", 0, style.index(marker))
    end_marker = ".nav-item.active img {"
    end = style.index("}", style.index(end_marker)) + 1
    # خطوط خالی باقی‌مانده هم پاک می‌شوند.
    style = style[:start] + style[end:]
    # قاعدهٔ اندازهٔ برچسب نوار در media query صفحه هم تکراری است.
    style = style.replace(
        "      .nav-label {\n        font-size: 9.5px;\n      }\n",
        "",
    )
    return style


def _clean_index_script(script: str) -> str:
    """حذف منطق تشخیص تب نوار ناوبری از اسکریپت صفحهٔ خانه."""
    start_marker = "// تنظیم خودکار وضعیت فعال نوار ناوبری"
    end_marker = "// گزارش خطا در صورت در دسترس نبودن"
    if start_marker not in script or end_marker not in script:
        raise SystemExit("منطق JS نوار ناوبری در index.html پیدا نشد.")
    start = script.index(start_marker)
    end = script.index(end_marker)
    # بدنهٔ IIFE باید حفظ شود؛ فقط بلوک تشخیص تب نوار ناوبری حذف می‌شود.
    return script[:start] + "(function () {\n      " + script[end:]


def _render_template(page: dict, extracted: dict) -> str:
    """ساخت متن قالب Django برای یک صفحه."""
    out = []
    out.append('{% extends "base.html" %}')
    out.append("")
    out.append("{% block title %}" + extracted["title"] + "{% endblock %}")
    out.append("")
    out.append("{% block viewport %}<meta name=\"viewport\" content=\""
               + extracted["viewport"] + "\">{% endblock %}")
    out.append("")
    out.append("{% block extra_css %}")
    out.append("<style>" + extracted["style"] + "</style>")
    out.append("{% endblock %}")
    out.append("")

    if page.get("main_attrs"):
        out.append("{% block main_attrs %} " + page["main_attrs"] + "{% endblock %}")
        out.append("")

    out.append("{% block content %}" + extracted["content"] + "{% endblock %}")
    out.append("")

    if extracted["body_after_shell"]:
        out.append("{% block body_after_shell %}")
        out.append(extracted["body_after_shell"])
        out.append("{% endblock %}")
        out.append("")

    if extracted["scripts"]:
        out.append("{% block extra_js %}")
        for script in extracted["scripts"]:
            out.append("<script>")
            out.append(script)
            out.append("</script>")
        out.append("{% endblock %}")
        out.append("")

    return "\n".join(out)


# ---------------------------------------------------------------------------
# پیکربندی هر صفحه
# ---------------------------------------------------------------------------
PAGES = [
    {
        "src": "index.html",
        "dest": "core/home.html",
        "main_attrs": "",
        "post_process": lambda d: {
            **d,
            "style": _clean_index_style(d["style"]),
            "scripts": [_clean_index_script(s) for s in d["scripts"]],
        },
    },
]

# پیکربندی صفحهٔ فروش به‌صورت تابع جداگانه، چون ویرایش کوچک JS لازم دارد.
SALES_VIEW_PARAM_OLD = """      // بررسی پارامتر view=products از صفحه تحلیل و رشد
      const viewParam = new URLSearchParams(window.location.search).get('view');
      if (viewParam === 'products') {
        switchTab('products');
      }"""

SALES_VIEW_PARAM_NEW = """      // نمای اولیه از سمت سرور تعیین می‌شود ({% url 'sales:index' %}?view=products)
      // و در صورت نبود آن، از query string مرورگر خوانده می‌شود تا رفتار قبلی حفظ شود.
      const initialViewFromServer = document.querySelector('.segmented-tabs').dataset.initialView;
      const isProductsView = initialViewFromServer === 'products' ||
        new URLSearchParams(window.location.search).get('view') === 'products';
      if (isProductsView) {
        switchTab('products');
      }"""


def _sales_post_process(extracted: dict) -> dict:
    content = extracted["content"].replace(
        '<div class="segmented-tabs" role="tablist">',
        '<div class="segmented-tabs" role="tablist" data-initial-view="{{ initial_view }}">',
    )
    if "data-initial-view" not in content:
        raise SystemExit("عنصر segmented-tabs در sales.html پیدا نشد.")
    scripts = [
        s.replace(SALES_VIEW_PARAM_OLD, SALES_VIEW_PARAM_NEW) for s in extracted["scripts"]
    ]
    if "initialViewFromServer" not in scripts[0]:
        raise SystemExit("منطق پارامتر view در sales.html پیدا نشد.")
    return {**extracted, "content": content, "scripts": scripts}


PROFILE_HOME_LINK_OLD = """          window.location.href = 'index.html';"""
PROFILE_HOME_LINK_NEW = """          window.location.href = "{% url 'core:home' %}";"""


def _profile_post_process(extracted: dict) -> dict:
    scripts = [
        s.replace(PROFILE_HOME_LINK_OLD, PROFILE_HOME_LINK_NEW) for s in extracted["scripts"]
    ]
    if "{% url 'core:home' %}" not in scripts[0]:
        raise SystemExit("ارجاع index.html در اسکریپت profile.html پیدا نشد.")
    return {**extracted, "scripts": scripts}


PAGES += [
    {
        "src": "sales.html",
        "dest": "sales/index.html",
        "main_attrs": "",
        "post_process": _sales_post_process,
    },
    {
        "src": "analytics.html",
        "dest": "analytics/index.html",
        "main_attrs": 'id="analyticsRoot"',
        "post_process": None,
    },
    {
        "src": "content.html",
        "dest": "content_tools/index.html",
        "main_attrs": "",
        "post_process": None,
    },
    {
        "src": "collaboration.html",
        "dest": "collaboration/index.html",
        "main_attrs": "",
        "post_process": None,
    },
    {
        "src": "profile.html",
        "dest": "core/profile.html",
        "main_attrs": 'id="profileRoot"',
        "post_process": _profile_post_process,
    },
]


def main() -> int:
    for page in PAGES:
        source = SRC_DIR / page["src"]
        if not source.exists():
            raise SystemExit(f"فایل مبدأ پیدا نشد: {source}")

        text = source.read_text(encoding="utf-8")
        extracted = _extract(text)

        # جایگزینی ارجاع‌ها پیش از پردازش‌های اختصاصی
        extracted["content"] = _replace_links(extracted["content"])
        extracted["body_after_shell"] = _replace_links(extracted["body_after_shell"]).strip()
        extracted["scripts"] = [_replace_links(s) for s in extracted["scripts"]]

        extracted["content"] = _clean_comments(extracted["content"])
        extracted["body_after_shell"] = _clean_comments(extracted["body_after_shell"])
        extracted["style"] = _clean_comments(extracted["style"])

        if page["post_process"]:
            extracted = page["post_process"](extracted)

        if page["main_attrs"]:
            extracted["extra_main_attrs"] = page["main_attrs"]

        dest = TEMPLATES_DIR / page["dest"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        rendered = _render_template(page, extracted)
        # تنها ارجاع مجاز .html، خط extends به قالب پایه است.
        body_for_check = rendered.replace('{% extends "base.html" %}', "")
        if ".html" in body_for_check:
            context = re.search(r".{0,60}\.html.{0,60}", body_for_check)
            raise SystemExit(
                f"ارجاع *.html در قالب {page['dest']} باقی مانده است: {context.group(0)!r}"
            )
        dest.write_text(rendered, encoding="utf-8")
        print(f"{page['src']}  ->  templates/{page['dest']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
