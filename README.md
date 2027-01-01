# همیار کانال — بک‌اند Django + DRF

پروژه «همیار کانال» (دستیار فروش و مدیریت کانال‌های ایتا) — برنامک فارسی و راست‌چین
برای مدیریت سفارش‌ها، محصولات، تحلیل فروش، تولید محتوا و شبکه همکاری.

وضعیت فعلی مخزن:

> برچسب فازها: «فاز ۲ سند» = اسکلت بک‌اند، «مدل داده و API فروش» = فاز پیشین،
> «هویت و مالکیت کانال» = فاز پیشین، «فرصت‌های همکاری» = فاز پیشین،
> «درخواست‌های همکاری» = فاز پیشین، «اعلان‌های درون‌برنامه‌ای» = فاز پیشین، و
> **فاز ۷الف (فاز جاری)** = زیرساخت اتصال UI به API.
> شرح هویت در بخش «ورود برنامک ایتا (فاز ۳ سند)» و `docs/auth.md`، شرح فرصت‌ها
> و درخواست‌ها در `docs/api_collaboration.md`، شرح اعلان‌ها در
> `docs/api_notifications.md` و شرح زیرساخت UI در `docs/ui_wiring.md` است.

- **فاز ۲ سند**: اسکلت **Django 5.2 + Django REST Framework**، انتقال شش صفحهٔ استاتیک
  به قالب‌های Django و کامپوننت مشترک ناوبری پایین.
- **مدل داده و API فروش** (فاز پیشین): مدل‌های `Product`/`Order` و
  `Plan`/`Subscription`، API نسخه‌دار `/api/v1/sales/`، کنترل سقف پلن و مالکیت داده.
- **هویت و مالکیت کانال** (فاز پیشین): هویت کاربر بر پایهٔ initData ایتا، مدل
  `Channel` و مالکیت آن، API `/api/v1/auth/` و `/api/v1/channels/`.
- **فرصت‌های همکاری** (فاز پیشین): مدل و API «فرصت همکاری» با وضعیت‌های
  draft/published/archived، مالکیت سمت سرور، فیلتر/مرتب‌سازی و صفحه‌بندی —
  `/api/v1/opportunities/`.
- **فاز ۵ سند (فاز جاری)**: مدل و API «درخواست همکاری» برای فرصت‌های منتشرشده
  (`pending`/`accepted`/`rejected`/`cancelled`) با قید «یک درخواست فعال برای هر
  فرصت و فرستنده» و گذرهای cancel/accept/reject سمت سرور.
- **اعلان‌های درون‌برنامه‌ای** (فاز پیشین): اپ `notifications` با API
  `/api/v1/notifications/` و ساخت اعلان در همان تراکنش رخداد درخواست همکاری.
- **فاز ۷الف (فاز جاری)**: زیرساخت اتصال UI به API — `static/js/api.js` (تنها
  نقطهٔ مجاز برای پیشوند `/api/v1`)، bootstrap هویت از `initData`، کوکی CSRF
  روی صفحه‌ها، آیکون‌های SVG دست‌ساز، زنگ اعلان در هدر با شمارنده، و صفحهٔ
  جدید `/notifications/`.

**دامنهٔ اتصال UI در این تکه محدود است**: فقط صفحهٔ `/notifications/` به API وصل
شده و زیرساخت مشترک (api.js، auth.js، header-bell.js، زنگ هدر، آیکون خانه) به همهٔ
صفحه‌ها اضافه شده است. منطق فعلی بقیهٔ صفحات (localStorage و mockها) دست‌نخورده
باقی است؛ اتصال صفحهٔ همکاری در ۷ب و فروش/محتوا/پروفایل در ۷ج انجام می‌شود.
جزئیات در `docs/ui_wiring.md`.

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

# ۵) ساخت پایگاه داده (پلن‌ها با data migration بارگذاری می‌شوند)
python manage.py migrate

# ۶) (اختیاری) دادهٔ آزمایشی توسعه
python manage.py seed_demo

# ۷) اجرا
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

## ورود برنامک ایتا (فاز ۳ سند)

ورود کاربر بر پایهٔ اعتبارسنجی **سمت سرور** `initData` ایتا انجام می‌شود؛ الگوریتم،
کدهای خطا و تصمیم‌های امنیتی در `docs/auth.md` مستند شده‌اند. هیچ «ورود آزمایشی»
یا بایپس توسعه وجود ندارد و **UI هنوز به این endpointها وصل نیست** (فاز ۷ سند).

```
POST                 /api/v1/auth/eitaa/        # ورود با init_data (CSRF-exempt، منطقاً HTTPS)
POST                 /api/v1/auth/logout/       # خروج (نیازمند session + CSRF)
GET                  /api/v1/auth/me/           # مشخصات کاربر احرازشده
GET/POST             /api/v1/channels/          # فهرست/ایجاد کانال کاربر
GET/PATCH/PUT/DELETE /api/v1/channels/<id>/     # فقط مالک؛ کانال دیگران → ۴۰۴
```

- اگر `EITAA_BOT_TOKEN` تنظیم نشده باشد، ورود **غیرفعال** است: پاسخ `503` با کد
  `auth_unavailable` و هیچ کاربری ساخته نمی‌شود.
- `initDataUnsafe` هیچ مسیری در سرور ندارد؛ هیچ ورودی جز امضای معتبر هویت نمی‌سازد.
- هر `hash` معتبر فقط یک‌بار مصرف می‌شود (ضد بازپخش: `replayed_init_data` / ۴۰۱).
- ورود با شمارهٔ تلفن ممنوع است (`eitaa_docs/33_publishing_requirements.md`).
- نقشهٔ فازها: مدل داده و API فروش در `## API فروش` بالا مستند شده است (پیش از این
  فاز)، و فاز جاری = **فاز ۳ سند: هویت و مالکیت کانال**.

### متغیرهای محیطی ورود

| متغیر | پیش‌فرض | توضیح |
|---|---|---|
| `EITAA_BOT_TOKEN` | خالی | توکن برنامک/ربات ایتا؛ خالی = ورود غیرفعال (۵۰۳). محرمانه است. |
| `EITAA_AUTH_MAX_AGE` | `86400` | حداکثر عقب‌بودن `auth_date` (ثانیه) |
| `EITAA_AUTH_FUTURE_SKEW` | `60` | حداکثر جلو‌بودن `auth_date` (ثانیه) |

### مدل‌ها و migration این فاز

`core.Profile` (هویت ایتا، بدون شمارهٔ تلفن)، `core.UsedInitData` (ضد بازپخش)،
`core.Channel` (مالک + عنوان/معرفی/`eitaa_channel_id`/`is_active`) —
migration: `core/migrations/0001_initial.py`.

## فرصت‌های همکاری (فاز ۴ سند)

مدل `collaboration.Opportunity` (مالک + کانال + عنوان/توضیحات/دسته/نوع/شرایط +
وضعیت `draft`/`published`/`archived`) و API نسخه‌دار زیر `/api/v1/opportunities/`.
قرارداد کامل (جدول مسیرها، انتقال‌های مجاز وضعیت، فیلترها، صفحه‌بندی، خطاها و
تصمیم‌های فاز) در **`docs/api_collaboration.md`** آمده است.

```
GET                  /api/v1/opportunities/            # فهرست عمومی: فقط published (ناشناس هم ۲۰۰)
GET                  /api/v1/opportunities/mine/       # فهرست خود کاربر: همهٔ وضعیت‌ها (واردشده)
POST                 /api/v1/opportunities/            # ایجاد؛ همیشه draft، مالک از session
GET/PATCH/PUT/DELETE /api/v1/opportunities/<id>/        # جزئیات/ویرایش/حذف (draft/archived فقط مالک)
POST                 /api/v1/opportunities/<id>/publish/  # draft/archived → published
POST                 /api/v1/opportunities/<id>/archive/  # draft/published → archived
```

- فهرست عمومی فیلترهای `category`, `collaboration_type`, `channel`, `owner`, `q`
  و مرتب‌سازی whitelist (`published_at`, `created_at`, `title` و معکوس‌ها) دارد؛
  `status` غیر از `published` در فهرست عمومی → `400 invalid_status_filter`.
- صفحه‌بندی `page`/`page_size` با سقف ۱۰۰ و ساختار
  `{"count","next","previous","results"}`؛ `page` نامعتبر → `400 invalid_page`.
- دسترسی به `draft`/`archived` کاربر دیگر در هیچ مسیری ممکن نیست (`404`)؛
  `owner` در بدنه → `400 owner_not_allowed` و کانال کاربر دیگر →
  `400 channel_not_owned`.
- **UI هنوز به این endpointها وصل نیست** (اتصال در فاز ۷) و در این فاز هیچ فایلی
  در `templates/` و `static/` تغییر نکرده است.

## درخواست‌های همکاری (فاز ۵ سند)

مدل `collaboration.CollaborationRequest` — درخواست همکاری **فقط برای فرصت‌های
`published`**؛ در MVP «درخواست مستقیم به کانال» وجود ندارد. قرارداد کامل در
`docs/api_collaboration.md` §۸ آمده است.

```
POST /api/v1/opportunities/<id>/requests/                 # ثبت درخواست (پیش‌فرض pending)
GET  /api/v1/collaboration/requests/received/             # درخواست‌های دریافتی من
GET  /api/v1/collaboration/requests/sent/                 # درخواست‌های ارسالی من
GET  /api/v1/collaboration/requests/<id>/                 # جزئیات (فقط طرفین)
POST /api/v1/collaboration/requests/<id>/accept/          # پذیرش (گیرنده = مالک فرصت)
POST /api/v1/collaboration/requests/<id>/reject/          # رد (گیرنده)
POST /api/v1/collaboration/requests/<id>/cancel/          # لغو (فرستنده)
```

- قید دیتابیس: برای هر (فرصت، فرستنده) فقط **یک** درخواست `pending` مجاز است
  (`UniqueConstraint` جزئی روی SQLite)؛ درخواست تکراری → `409 duplicate_active_request`.
- فرصت `draft`/`archived` یا ناموجود → `404`؛ درخواست برای فرصت خودِ کاربر →
  `400 cannot_request_own_opportunity`.
- «پذیرش» فقط **موافقت اولیهٔ شروع هماهنگی** است؛ هیچ تضمین اجرای تبلیغ یا تعهدی
  در مدل/پاسخ وجود ندارد.
- تغییر وضعیت‌ها با `select_for_update` داخل تراکنش انجام می‌شود تا برخورد
  هم‌زمان به به‌روزرسانی گم‌شده تبدیل نشود؛ اعلان‌ها (Notification) کار **فاز ۶** است.
- **UI هنوز به این endpointها وصل نیست** (اتصال در فاز ۷) و `templates/` و
  `static/` دست‌نخورده‌اند.

## اعلان‌های درون‌برنامه‌ای (فاز ۶ سند)

اپ مستقل `notifications` با مدل `notifications.Notification` (گیرنده، عامل
رخداد، نوع، عنوان/متن سرورساخته، `payload` فقط شناسه‌ها، `read_at`،
`dedupe_key` یکتا) — migration: `notifications/migrations/0001_initial.py`.
قرارداد کامل در **`docs/api_notifications.md`** آمده است.

```
GET  /api/v1/notifications/               # اعلان‌های من (فیلتر unread/kind، ordering، صفحه‌بندی)
GET  /api/v1/notifications/<id>/          # جزئیات (فقط گیرنده؛ غیر آن ۴۰۴)
POST /api/v1/notifications/<id>/read/     # خواندن یک اعلان (idempotent)
POST /api/v1/notifications/read-all/      # خواندن همه → {"updated": n}
GET  /api/v1/notifications/unread-count/  # شمارش خوانده‌نشده‌ها → {"unread": n}
```

- اعلان‌ها **فقط درون‌برنامه‌ای** هستند؛ هیچ پیامی به ایتا یا سرویس بیرونی
  فرستاده نمی‌شود.
- هر رخداد درخواست همکاری در **همان تراکنش** اعلان می‌سازد: ثبت درخواست →
  `request_created` برای مالک فرصت؛ پذیرش/رد → `request_accepted`/`request_rejected`
  برای فرستنده؛ لغو → `request_cancelled` برای گیرنده. گذر نامعتبر/۴۰۹/۴۰۴
  هیچ اعلانی نمی‌سازد.
- `dedupe_key` با قرارداد `collab_request:<request_id>:<kind>` یکتاست؛ تکرار
  رخداد اعلان تکراری نمی‌سازد.
- متن اعلان سرورساخته است؛ متن پیام درخواست، شمارهٔ تلفن و `initData` هرگز در
  اعلان ذخیره نمی‌شوند.
- **UI هنوز به این endpointها وصل نیست** (اتصال در فاز ۷) و `templates/` و
  `static/` دست‌نخورده‌اند.

## زیرساخت اتصال UI به API (فاز ۷الف)

شرح کامل در **`docs/ui_wiring.md`** است. خلاصه:

- **`static/js/api.js` تنها جای مجاز برای رشتهٔ `/api/v1`** در کل پروژه است. بقیهٔ
  کدها فقط `HamyarApi.get(path)` / `HamyarApi.post(path, body)` را صدا می‌زنند
  (مثلاً `apiGet("notifications/")`). این لایه `credentials: "same-origin"` را
  می‌فرستد، کوکی `csrftoken` را در هدر `X-CSRFToken` برای متدهای تغییردهنده
  می‌گذارد، پاسخ غیر 2xx را به `{status, code, message}` تبدیل می‌کند و در خطای
  شبکه پیام ثابت فارسی «ارتباط با سرور برقرار نشد؛ دوباره تلاش کن» می‌دهد.
- **bootstrap هویت** (`static/js/auth.js`) در هر صفحه اجرا می‌شود: اول
  `GET auth/me/`؛ اگر ۴۰۳/۴۰۱ بود و `initData` موجود بود، `POST auth/eitaa/`
  طبق `docs/auth.md`. منبع `initData` طبق `eitaa_docs/06_jssdk_reference.md`
  `window.Eitaa.WebApp.initData` است (با fallback به `window.EitaaWebApp`،
  `window.Telegram.WebApp` و پارامتر query برای تست محلی). در مرورگر بدون
  `initData` هیچ هویت جعلی ساخته نمی‌شود و برنامه در حالت ناشناس می‌ماند و پیام
  «برای استفاده از حساب، برنامه را از داخل ایتا باز کنید» را نشان می‌دهد.
- **CSRF**: همهٔ ویوهای صفحه‌ها از `core.mixins.CsrfCookieMixin` (یعنی
  `@ensure_csrf_cookie`) استفاده می‌کنند تا کوکی `csrftoken` ست شود؛ endpoint ورود
  بدون توکن CSRF کار می‌کند و POSTهای بعد از ورود توکن را می‌فرستند.
- **آیکون‌های SVG** دست‌ساز در `static/images/icons/` (`home`, `bell`,
  `bell-active`, `clock`, `check`, `close`, `empty-bell`) با `viewBox="0 0 24 24"`،
  بدون `width/height` ثابت، بدون اسکریپت/ارجاع خارجی. در قالب‌ها همیشه با
  `{% static %}` و `<img alt="">` استفاده می‌شوند. **SVG آپلودی کاربر هیچ‌جا
  پذیرفته نمی‌شود** (اعتبارسنجی تصویر محصول فقط jpeg/png/webp است).
- **زنگ اعلان هدر** (`templates/includes/header_bell.html` +
  `static/js/header-bell.js`): شمارنده از `GET /api/v1/notifications/unread-count/`؛
  صفر = نشان کاملاً مخفی، بیش از ۹۹ = `+99`. بدون polling؛ فقط بارگذاری صفحه،
  `pageshow`/`visibilitychange` (حداقل ۳۰ ثانیه از آخرین واکشی) و بعد از خواندن اعلان.
- **صفحهٔ `/notifications/`** (`templates/notifications.html` +
  `static/js/notifications.js`): فهرست اعلان‌ها با «بارگذاری بیشتر» (`next`)،
  دکمهٔ «خوانده شد» برای هر آیتم و «همه را خوانده‌ام»؛ باز کردن صفحه اعلانی را
  خوانده نمی‌کند. حالت‌های loading/error/empty/anonymous دارد.
- **`is_owner`**: فیلد `is_owner` که در سریالایزرهای قبلی برای سازگاری مانده
  دست‌نخورده است؛ حذف/جایگزینی آن کار فازهای بعد است.

## مسیرها و نام‌های URL

| مسیر | نام URL | قالب | توضیح |
|---|---|---|---|
| `/` | `core:home` | `core/home.html` | صفحه خانه |
| `/sales/` | `sales:index` | `sales/index.html` | مدیریت فروش؛ `?view=products` نمای محصولات را باز می‌کند |
| `/analytics/` | `analytics:index` | `analytics/index.html` | تحلیل و رشد |
| `/content/` | `content_tools:index` | `content_tools/index.html` | تولید محتوا |
| `/collaboration/` | `collaboration:index` | `collaboration/index.html` | شبکه همکاری |
| `/profile/` | `core:profile` | `core/profile.html` | پروفایل و اشتراک |
| `/notifications/` | `notifications:index` | `notifications.html` | اعلان‌های درون‌برنامه‌ای (بدون تب فعال در نوار پایین) |
| `/health/` | `health` | — | بررسی سلامت؛ پاسخ `{"status": "ok"}` با کد 200 |
| `/api/v1/sales/products/` | `sales_api:product-list` | — | فهرست/ایجاد محصول |
| `/api/v1/sales/orders/` | `sales_api:order-list` | — | فهرست/ثبت سفارش |
| `/api/v1/sales/customers/` | `sales_api:customers` | — | تجمیع مشتریان |
| `/api/v1/sales/summary/` | `sales_api:summary` | — | آمار فروش |
| `/api/v1/auth/eitaa/` | `core_api:auth-eitaa` | — | ورود با initData امضاشدهٔ ایتا |
| `/api/v1/auth/me/` | `core_api:auth-me` | — | مشخصات کاربر احرازشده |
| `/api/v1/auth/logout/` | `core_api:auth-logout` | — | خروج از حساب |
| `/api/v1/channels/` | `core_api:channel-list` | — | فهرست/ایجاد کانال کاربر |
| `/api/v1/opportunities/` | `collaboration_api:opportunity-list` | — | فهرست عمومی/ایجاد فرصت همکاری |
| `/api/v1/opportunities/mine/` | `collaboration_api:opportunity-mine` | — | فهرست فرصت‌های خود کاربر |
| `/api/v1/opportunities/<id>/requests/` | `collaboration_api:opportunity-requests` | — | ثبت درخواست همکاری برای فرصت منتشرشده |
| `/api/v1/collaboration/requests/received/` | `collaboration_api:collaboration-request-received` | — | درخواست‌های دریافتی کاربر |
| `/api/v1/collaboration/requests/sent/` | `collaboration_api:collaboration-request-sent` | — | درخواست‌های ارسالی کاربر |
| `/api/v1/collaboration/requests/<id>/` | `collaboration_api:collaboration-request-detail` | — | جزئیات درخواست (طرفین) |
| `/api/v1/collaboration/requests/<id>/accept/` | `collaboration_api:collaboration-request-accept` | — | پذیرش توسط گیرنده |
| `/api/v1/collaboration/requests/<id>/reject/` | `collaboration_api:collaboration-request-reject` | — | رد توسط گیرنده |
| `/api/v1/collaboration/requests/<id>/cancel/` | `collaboration_api:collaboration-request-cancel` | — | لغو توسط فرستنده |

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

## مدل داده

| اپ | مدل | نکته |
|---|---|---|
| `sales` | `Product` | مالک، نام، قیمت (`Decimal`)، موجودی (۰ = نامشخص)، تصویر اعتبارسنجی‌شده، فعال/غیرفعال |
| `sales` | `Order` | محصول اختیاری (`SET_NULL`)، snapshot نام و قیمت، تعداد، مبلغ کل محاسبه‌شده در سرور، وضعیت چهارگانه، `completed_at` |
| `subscriptions` | `Plan` | چهار پلن `free`/`basic`/`pro`/`max` با سقف‌های سند؛ بارگذاری با data migration |
| `subscriptions` | `Subscription` | پلن، وضعیت، بازهٔ مصرف و شمارنده‌های مصرف |
| `core` | `Profile` | هویت کاربر ایتا (`eitaa_user_id` یکتا)، نام/زبان، بدون شمارهٔ تلفن |
| `core` | `UsedInitData` | `hash` یکتا برای جلوگیری از بازپخش initData |
| `core` | `Channel` | کانال کاربر (مالک `PROTECT`)، شناسهٔ ایتا (nullable/unique)، فعال/غیرفعال |
| `collaboration` | `Opportunity` | فرصت همکاری: مالک + کانال، دسته/نوع (whitelist)، وضعیت `draft`/`published`/`archived`، `published_at` |
| `collaboration` | `CollaborationRequest` | درخواست همکاری: فرصت + فرستنده + گیرنده (= مالک فرصت)، پیام، وضعیت `pending`/`accepted`/`rejected`/`cancelled`، قید «یک درخواست فعال» |

همهٔ مدل‌های کسب‌وکار `owner` دارند و کوئری‌ها همیشه به مالک درخواست‌کننده محدود می‌شوند
(دادهٔ کاربر دیگر → `404`). مبالغ با `DecimalField(max_digits=12, decimal_places=0)` ذخیره
می‌شوند و مبلغ کل صرفاً در سرور محاسبه می‌شود.

### وضعیت‌های سفارش (کد پایدار + برچسب فارسی)

| کد | برچسب | اثر در گزارش |
|---|---|---|
| `new` | جدید | در تعداد کل؛ بدون سهم در درآمد |
| `pending` | در حال پیگیری | در تعداد کل؛ بدون سهم در درآمد |
| `done` | تکمیل‌شده | تنها منبع درآمد و پرفروش‌ها |
| `cancelled` | لغوشده | در تعداد کل؛ بدون سهم در درآمد |

## API فروش

قرارداد کامل در `docs/api_sales.md` است. خلاصه:

```
GET/POST           /api/v1/sales/products/
GET/PATCH/DELETE   /api/v1/sales/products/<id>/
POST               /api/v1/sales/products/<id>/toggle/
GET/POST           /api/v1/sales/orders/
GET/PATCH/DELETE   /api/v1/sales/orders/<id>/
POST               /api/v1/sales/orders/<id>/status/
GET                /api/v1/sales/customers/
GET                /api/v1/sales/summary/
```

- همهٔ مسیرها `IsAuthenticated` هستند (SessionAuthentication + CSRF).
- فهرست‌ها: `{"count", "next", "previous", "results"}` با `page`/`page_size`.
- خطاها: `{"code", "message", "fields"}` — کدهای مهم: `validation_error`،
  `plan_limit_reached`، `product_inactive`، `product_not_found`.
- درآمد و پرفروش‌ها فقط از سفارش‌های `done` محاسبه می‌شوند.

### دادهٔ آزمایشی توسعه

```powershell
python manage.py seed_demo                 # کاربر demo / رمز demo12345
python manage.py seed_demo --orders 10    # تعداد سفارش نمونه
python manage.py seed_demo --reset        # پاک‌کردن دادهٔ همان کاربر نمونه
python manage.py seed_demo --reset --force  # اجبار --reset در حالت DEBUG=False
```

این ورود آزمایشی توسعه است و ادعای تأیید حساب ایتا نیست؛ ورود واقعی برنامک کار فاز بعد است.
یادداشت مطالعهٔ مستندات برنامک ایتا در `docs/eitaa_miniapp_notes.md` است.

در حالت `DEBUG=False` (محیط واقعی) اجرای `--reset` بدون پرچم تأیید `--force` با
خطای `CommandError` متوقف می‌شود، چون دادهٔ موجود کاربر نمونه را حذف می‌کند.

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

چهار تب کناری از دارایی‌های موجود پروژه (همان URL‌های `uupload.ir`) استفاده می‌کنند و
هیچ آیکونی دانلود نشده است. آیکون تب «خانه» از فاز ۷الف **SVG دست‌ساز مستقل**
`static/images/icons/home.svg` است (TODO قبلی آیکون خانه بسته شد).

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
notifications/          مدل و API اعلان‌های درون‌برنامه‌ای (فاز ۶)
notifications/views.py, urls.py        صفحهٔ /notifications/ (فاز ۷الف)
subscriptions/          مدل Plan/Subscription، خدمات سقف پلن، تست
sales/                  صفحه مدیریت فروش + مدل و API محصول/سفارش
core/api.py             ساختار یکدست خطای API
core/validators.py      اعتبارسنجی تصویر محصول و شماره موبایل
core/pagination.py      صفحه‌بندی مشترک API
core/mixins.py          CsrfCookieMixin (@ensure_csrf_cookie روی ویوهای صفحه)
core/management/commands/seed_demo.py   دادهٔ آزمایشی توسعه
docs/eitaa_miniapp_notes.md             یادداشت مستندات برنامک ایتا
docs/api_sales.md                       قرارداد API فروش
docs/api_notifications.md               قرارداد API اعلان‌ها (فاز ۶)
docs/ui_wiring.md                       زیرساخت اتصال UI به API (فاز ۷الف)
templates/
  base.html             قالب پایه با بلوک‌های title/extra_head/extra_css/content/extra_js
  includes/header.html  هدر مشترک (سه حالت ظاهری صفحات)
  includes/header_bell.html   زنگ اعلان هدر + نشان شمارنده
  includes/bottom_nav.html
  notifications.html    صفحهٔ اعلان‌ها (فاز ۷الف)
  core/home.html, core/profile.html
  sales/index.html, analytics/index.html, content_tools/index.html, collaboration/index.html
  404.html, 500.html
static/
  css/nav.css
  js/nav.js
  css/shared.css
  js/api.js             تنها لایهٔ fetch به /api/v1 (تنها جای مجاز این رشته)
  js/auth.js            bootstrap هویت از initData
  js/header-bell.js     شمارندهٔ زنگ اعلان هدر
  js/notifications.js   کنترلر صفحهٔ /notifications/
  images/icons/*.svg    آیکون‌های SVG دست‌ساز (home, bell, bell-active, clock, check, close, empty-bell)
subscriptions/migrations/0002_seed_plans.py   بارگذاری چهار پلن با data migration
sales/migrations/0001_initial.py              جداول Product/Order
sales/tests/                                  تست‌های محصول/سفارش/گزارش/امنیت/سقف پلن
tools/migrate_templates.py   ابزار یک‌بارهٔ انتقال HTML به قالب (بازتولید اولیه)
HTML/HTML/                   فایل‌های استاتیک اصلی — دست‌نخورده و فقط مرجع
eitaa_docs/                  مرجع مطالعهٔ مستندات ایتا (در مخزن کامیت نمی‌شود)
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
| `PRODUCT_IMAGE_MAX_BYTES` | `2097152` | سقف حجم تصویر محصول (۲ مگابایت) |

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
- **دامنهٔ فاز جاری (فاز ۷الف)**: زیرساخت اتصال UI به API (api.js، bootstrap
  هویت، CSRF، آیکون‌های SVG، زنگ اعلان هدر، صفحهٔ `/notifications/`).
  قالب‌ها و `static/` در این تکه **عمداً** تغییر کرده‌اند (افزودن اسکریپت‌های
  مشترک، زنگ هدر، آیکون خانه) اما منطق localStorage و mockها دست‌نخورده است.
- **دامنهٔ فازهای پیشین**: فروش (محصول/سفارش)، اشتراک، هویت کاربر
  (اعتبارسنجی initData ایتا)، کانال، **فرصت همکاری**
  (`collaboration.Opportunity`)، **درخواست همکاری**
  (`collaboration.CollaborationRequest`) و **اعلان درون‌برنامه‌ای**
  (`notifications.Notification`) پیاده شده‌اند. مدل `ContentGeneration` به
  فازهای بعد موکول شده است؛ پرداخت، اتصال واقعی ایتا، پیام خوش‌آمدگویی،
  push واقعی اعلان‌ها و AI واقعی پیاده نشده‌اند.
  (سند فازبندی نام `CollaborationOpportunity` را به کار می‌برد؛ در کد این مدل
  `collaboration.Opportunity` نام گرفته است.)
- **بازهٔ مصرف پلن**: بر مبنای **ماه شمسی** و ساعت محلی `Asia/Tehran` است
  (`subscriptions/periods.py` نقطهٔ واحد تعریف بازه؛ تبدیل تقویم با `jdatetime`).
  شمارش سقف ماهانه از `created_at` سفارش‌های بازهٔ جاری انجام می‌شود.
- **تصویر محصول**: `ImageField` است و اعتبارسنجی نوع/حجم در سرور انجام می‌شود؛ برای
  همین مورد `Pillow` به `requirements.txt` اضافه شده است.

## قبل از انتشار (چک‌لیست)

موارد زیر عمداً در این فاز تغییر نکرده‌اند و باید پیش از انتشار واقعی برنامک در ایتا
انجام شوند (مستند `eitaa_docs/`):

- **`X_FRAME_OPTIONS` در حال حاضر `DENY` است** (در `config/settings.py` برای
  `DEBUG=False`) و **پیش از انتشار باید بازنگری/تغییر کند** تا بارگذاری iframe در وب
  ایتا ممکن شود؛ این تصمیم آگاهانه است و نباید گم شود.
- **بارگذاری در iframe وب ایتا**: نسخهٔ وب ایتا برنامک را داخل `<iframe>` بارگذاری
  می‌کند؛ پس هدر `X-Frame-Options` نباید مانع شود و باید `CSP frame-ancestors` مناسب
  تنظیم شود (مرجع: `eitaa_docs/22_display_on_web.md` و `eitaa_docs/35_web_notice.md`).
  **در حال حاضر** در `config/settings.py` برای حالت `DEBUG=False` مقدار
  `X_FRAME_OPTIONS = "DENY"` تنظیم شده است؛ این مقدار برای اجرای داخل iframe ایتا
  نامناسب است و **در فاز انتشار باید بازنگری شود**. در این فاز دست نخورده باقی مانده.
- **HTTPS و عدم ریدایرکت لینک دکمه**: دامنه باید HTTPS باشد و URL دکمهٔ ایتا نباید
  ریدایرکت شود (مرجع: `eitaa_docs/33_publishing_requirements.md`).
- **احراز هویت برنامک**: اعتبارسنجی `initData` امضاشده با HMAC-SHA256 و توکن ربات
  سمت سرور پیاده شده است (فاز ۳ سند؛ `core/eitaa_auth.py` و `docs/auth.md`)؛ برای
  فعال شدن ورود واقعی، `EITAA_BOT_TOKEN` باید از پنل ایتا گرفته و در `.env` قرار
  گیرد (مرجع: `eitaa_docs/17_authorization_via_hash.md`).
- **الزامات فروشگاهی ایتا**: نماد اعتماد الکترونیکی و پرداخت خارج از ایتا با
  `openLink()` و کد تخفیف ۱۰۰٪ برای بازبین‌ها (مرجع: `eitaa_docs/33_publishing_requirements.md`).
- **متغیرهای safe-area و BackButton**: استفاده از `--tg-safe-area-inset-*` و
  `BackButton.show()/.hide()` (مرجع: `eitaa_docs/22_display_on_web.md`).
