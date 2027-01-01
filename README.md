# همیار کانال — اسکلت بک‌اند و قالب مشترک (فاز ۲)

پروژه «همیار کانال» (دستیار فروش و مدیریت کانال‌های ایتا) — برنامک فارسی و راست‌چین
برای مدیریت سفارش‌ها، محصولات، تحلیل فروش، تولید محتوا و شبکه همکاری.

این مخزن در فاز ۲ به یک اسکلت **Django 5.2 + Django REST Framework** تبدیل شده است:
شش صفحهٔ استاتیک به قالب‌های Django منتقل شده‌اند و یک کامپوننت مشترک ناوبری پایین
برای همهٔ صفحات ساخته شده است. **هیچ مدل، API یا منطق کسب‌وکاری در این فاز ساخته نشده**
و منطق فعلی صفحات (localStorage) دست‌نخورده باقی مانده است.

## پیش‌نیازها

- Python 3.11 یا بالاتر (توسعه روی 3.15.2 انجام شده است)
- pip

## راه‌اندازی

```powershell
# ۱) ساخت محیط مجازی
python -m venv .venv

# ۲) فعال‌سازی (PowerShell)
.venv\Scripts\Activate.ps1

# ۳) نصب وابستگی‌ها
pip install -r requirements.txt

# ۴) ساخت فایل محیطی از نمونه و مقداردهی کلید محرمانه
Copy-Item .env.example .env
# سپس در .env مقدار DJANGO_SECRET_KEY را با یک رشتهٔ تصادفی بلند جایگزین کنید

# ۵) ساخت پایگاه داده (فقط جدول‌های داخلی Django؛ مدل کسب‌وکاری وجود ندارد)
python manage.py migrate

# ۶) اجرا
python manage.py runserver
```

سپس در مرورگر: <http://127.0.0.1:8000/>

> بدون فایل `.env` هم در حالت `DEBUG=True` پروژه اجرا می‌شود (مقدار موقت توسعه)، اما
> برای هر محیط واقعی باید `DJANGO_SECRET_KEY` و `DJANGO_ALLOWED_HOSTS` تنظیم شود؛
> در غیر این صورت پروژه با خطای پیکربندی متوقف می‌شود.

## اجرای تست‌ها

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run   # باید «No changes detected» بدهد
python manage.py test
```

## مسیرها و نام‌های URL

| مسیر | نام URL | قالب | توضیح |
|---|---|---|---|
| `/` | `core:home` | `core/home.html` | صفحه خانه |
| `/sales/` | `sales:index` | `sales/index.html` | مدیریت فروش؛ `?view=products` نمای محصولات را باز می‌کند |
| `/analytics/` | `analytics:index` | `analytics/index.html` | تحلیل و رشد |
| `/content/` | `content_tools:index` | `content_tools/index.html` | تولید محتوا |
| `/collaboration/` | `collaboration:index` | `collaboration/index.html` | شبکه همکاری |
| `/profile/` | `core:profile` | `core/profile.html` | پروفایل و اشتراک |
| `/health/` | `health` | — | بررسی سلامت؛ پاسخ `{"status": "ok"}` با کد 200 |

### ریدایرکت مسیرهای قدیمی

مسیرهای نسخهٔ استاتیک با **301** به مسیرهای جدید منتقل می‌شوند تا هیچ لینکی نشکند.
پارامترهای query هم منتقل می‌شوند (مثلاً `/sales.html?view=products` ← `/sales/?view=products`).

| قدیمی | جدید |
|---|---|
| `/index.html` | `/` |
| `/sales.html` | `/sales/` |
| `/analytics.html` | `/analytics/` |
| `/content.html` | `/content/` |
| `/collaboration.html` | `/collaboration/` |
| `/profile.html` | `/profile/` |

## ناوبری پایین مشترک

نوار ناوبری پایین یک کامپوننت مستقل است و در **همهٔ شش صفحه**، از جمله صفحهٔ پروفایل،
نمایش داده می‌شود.

### محل کامپوننت

| فایل | نقش |
|---|---|
| `templates/includes/bottom_nav.html` | مارک‌آپ ناوبری (منبع واحد) |
| `static/css/nav.css` | استایل ناوبری + رزرو فضای پایین صفحه |
| `static/js/nav.js` | رفتار پیشرونده (فقط fallback تشخیص تب فعال) |

### نحوهٔ فراخوانی

قالب پایه `templates/base.html` این کامپوننت را یک‌بار برای همهٔ صفحات فرا می‌خواند:

```django
{% include "includes/bottom_nav.html" %}
```

قاعده: هیچ صفحه‌ای نباید نوار را دوباره کپی کند. برای افزودن آیتم جدید فقط
`templates/includes/bottom_nav.html` را ویرایش کنید.

### تعیین تب فعال

تب فعال **سمت سرور** تعیین می‌شود. هر ویو مقدار `active_nav` را در context می‌فرستد:

```python
context.update(active_nav="sales")   # یکی از: home | sales | analytics | content | collaboration
```

قالب بر اساس `active_nav` کلاس `active` و `aria-current="page"` را روی آیتم درست
می‌گذارد و خط جداکنندهٔ آیتم سمت راست آن را حذف می‌کند (`hide-divider`).

صفحهٔ پروفایل `active_nav=""` دارد: نوار را می‌بیند ولی هیچ تبی فعال نیست.

`static/js/nav.js` فقط fallback است؛ اگر هیچ آیتم فعالی در خروجی سرور نبود (مثلاً هنگام
مشاهدهٔ فایل HTML پیش از مهاجرت)، تب را از روی مسیر صفحه تشخیص می‌دهد.

### ترتیب آیتم‌ها

ترتیب بصری راست‌به‌چپ (چون سند `dir="rtl"` است، اولین آیتم DOM در سمت راست قرار می‌گیرد):

```
مدیریت فروش ← تحلیل و رشد ← خانه (تب مرکزی) ← تولید محتوا ← شبکه همکاری
```

### آیکون‌ها

آیکون‌ها فقط از دارایی‌های موجود پروژه (همان URL‌های `uupload.ir`) استفاده می‌کنند و
هیچ آیکونی دانلود نشده است. آیکون تب «خانه» همان لوگوی برند پروژه است، چون در فایل‌های
موجود آیکون مستقل «خانه» وجود ندارد.

### رزرو فضای پایین صفحه

نوار `position: fixed` است، بنابراین `static/css/nav.css` این قاعده را برای همهٔ صفحات
اعمال می‌کند:

```css
.main-content { padding-bottom: calc(var(--nav-height) + 32px) !important; }
```

توکن‌های `--nav-height: 76px`، `--radius-nav: 32px` و `--shadow-nav` در `:root` مشترک
تعریف شده‌اند. نوار فاصلهٔ پایین را با `env(safe-area-inset-bottom)` تنظیم می‌کند و
ناحیهٔ لمس هر آیتم حداقل ۴۴ پیکسل است.

## ساختار پروژه

```
config/                 تنظیمات، urls، wsgi، asgi
core/                   خانه، پروفایل، health
sales/                  مدیریت فروش
analytics/              تحلیل و رشد
content_tools/          تولید محتوا
collaboration/          شبکه همکاری
subscriptions/          اشتراک‌ها (خالی؛ برای فازهای بعد)
templates/
  base.html             قالب پایه با بلوک‌های title/extra_head/extra_css/content/extra_js
  includes/header.html  هدر مشترک (سه حالت ظاهری صفحات)
  includes/bottom_nav.html
  core/home.html, core/profile.html
  sales/index.html, analytics/index.html, content_tools/index.html, collaboration/index.html
  404.html, 500.html
static/
  css/nav.css
  js/nav.js
tools/migrate_templates.py   ابزار یک‌بارهٔ انتقال HTML به قالب (بازتولید اولیه)
HTML/HTML/                   فایل‌های استاتیک اصلی — دست‌نخورده و فقط مرجع
```

## متغیرهای محیطی

نمونهٔ کامل در `.env.example` است. مهم‌ترین‌ها:

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `DJANGO_DEBUG` | `True` | حالت توسعه |
| `DJANGO_SECRET_KEY` | — | در محیط واقعی الزامی |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost` | فهرست با کاما |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | خالی | فهرست با کاما |
| `DJANGO_LOG_LEVEL` | `INFO` | سطح لاگ کنسول |
| `DB_ENGINE` | `django.db.backends.sqlite3` | برای PostgreSQL: `django.db.backends.postgresql` |

پایگاه داده پیش‌فرض SQLite است؛ با تغییر `DB_ENGINE` و نصب `psycopg` می‌توان بدون
بازنویسی منطق برنامه به PostgreSQL منتقل شد.

## نکات این فاز

- **منطق صفحات تغییر نکرده است**: همهٔ اسکریپت‌های درون‌خطی (localStorage، مودال‌ها،
  نمودارها) عیناً از فایل‌های اصلی منتقل شده‌اند. حذف localStorage و اتصال به API
  کار فازهای بعد است.
- **تصاویر و فونت**: طبق تصمیم کارفرما همان URL‌های `uupload.ir` و CDN فونت
  `Vazirmatn` باقی مانده‌اند؛ هیچ تصویری دانلود یا به `static` منتقل نشده است.
- **فایل‌های مرجع**: پوشهٔ `HTML/HTML` و آرشیوهای `.rar` دست‌نخورده‌اند.
- **`tools/migrate_templates.py`**: ابزار یک‌بارهٔ انتقال HTML به قالب. پس از این فاز
  قالب‌ها را دستی ویرایش کنید؛ اجرای دوبارهٔ این ابزار ویرایش‌های دستی را بازنویسی می‌کند.
- **مدل/API**: هیچ مدل، سریالایزر یا endpoint کسب‌وکاری ساخته نشده است؛ DRF فقط در
  `INSTALLED_APPS` ثبت شده و پیکربندی پایه دارد.
