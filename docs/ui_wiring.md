# اتصال UI به API (فاز ۷الف)

این سند زیرساخت اتصال رابط کاربری به API را توضیح می‌دهد: منبع `initData`،
جریان ورود، CSRF، جایگاه `api.js`، قاعدهٔ SVG و قاعدهٔ `localStorage`.

در این تکه فقط **زیرساخت** ساخته شد: لایهٔ fetch، bootstrap هویت، آیکون‌های
SVG، زنگ اعلان در هدر و صفحهٔ `/notifications/`. صفحهٔ همکاری (تب‌ها/کارت
درخواست) و صفحه‌های فروش/محتوا/پروفایل در ۷ب و ۷ج وصل می‌شوند و در این تکه
دست‌نخورده مانده‌اند.

## ۱. منبع `initData` (با شاهد از `eitaa_docs/`)

`eitaa_docs/06_jssdk_reference.md` (بخش «پس از اتصال اسکریپت»):

> «پس از اتصال اسکریپت یک شیء با نام `window.Eitaa.WebApp` با مقادیر زیر در
> دسترس قرار می‌گیرد» و در جدول: `initData` = «یک رشته از داده خام انتقال داده
> شده به برنامک که مناسب اعتبار سنجی داده است. **توجه:** اعتبارسنجی داده حتما
> در سرور انجام شود!»

و `eitaa_docs/04_quick_start.md` نمونهٔ بارگذاری اسکریپت رسمی را نشان می‌دهد:

```html
<script src="https://developer.eitaa.com/eitaa-web-app.js"></script>
...
<button onclick="window.Eitaa?.WebApp.close()">بستن برنامه</button>
```

**نتیجه:** منبع رسمی `window.Eitaa.WebApp.initData` است (نه `window.EitaaWebApp`).
`eitaa_docs/08_jssdk_init_data.md` ساختار `WebAppInitData` را تعریف می‌کند
(`query_id`, `user`, `chat_type`, `chat_instance`, `start_param`, `auth_date`,
`device_id`, `hash`) و تأکید می‌کند `initDataUnsafe` «داده‌ای است که نباید به
آن اعتماد کرد».

### ترتیب بررسی در کد (`static/js/auth.js`)

1. `window.Eitaa.WebApp.initData` ← **منبع مستند و اصلی**
2. `window.EitaaWebApp.initData` ← سازگاری با نمونه‌های قدیمی‌تر
3. `window.Telegram.WebApp.initData` ← سازگاری با کیت‌های هم‌خانواده
4. پارامتر query به نام `initData` در `location.search` ← فقط برای تست محلی

اگر هیچ‌کدام مقدار غیرخالی نداد، `initData` در دسترس نیست و برنامه در حالت
**ناشناس** می‌ماند.

> اسکریپت رسمی `eitaa-web-app.js` در این فاز به قالب‌ها اضافه **نشده** است؛
> افزودن آن (و تصمیم دربارهٔ `X_FRAME_OPTIONS`) کار فاز انتشار/۸ است.
> در نتیجه، در مرورگر دسکتاپ معمولی `window.Eitaa` وجود ندارد و برنامه فقط
> حالت ناشناس را نشان می‌دهد.

## ۲. جریان ورود

```
صفحه باز می‌شود
      │
      ▼
GET /api/v1/auth/me/ ──── 200 ──► کاربر وارد است (نام نمایشی در هدر پر می‌شود)
      │
      ├─ 403/401 ─► initData موجود است؟
      │                 ├─ بله ─► POST /api/v1/auth/eitaa/ {"init_data": "..."}
      │                 │            ├─ 200 ─► وارد شد (session + csrftoken)
      │                 │            └─ خطا ─► حالت ناشناس (login_failed)
      │                 └─ نه ──► حالت ناشناس (no_init_data)
      │
      └─ خطای شبکه ─► حالت ناشناس (network_error)
```

قرارداد ورود از `docs/auth.md` گرفته شده است: بدنه **فقط** `init_data`، پاسخ
`200 {"user": {...}}`، و خطاها با کدهای `auth_unavailable` (۵۰۳)،
`invalid_init_data`، `init_data_expired`، `init_data_from_future` و
`replayed_init_data` (۴۰۱).

پیام‌های حالت ناشناس (فارسی، بدون افشای جزئیات):

| دلیل | پیام |
|---|---|
| `no_init_data` | «برای استفاده از حساب، برنامه را از داخل ایتا باز کنید» |
| `login_failed` | «ورود به حساب انجام نشد؛ برنامه را دوباره از ایتا باز کنید» |
| `network_error` | «ارتباط با سرور برقرار نشد؛ دوباره تلاش کن» |

هیچ هویت جعلی ساخته نمی‌شود: در نبود `initData` هیچ کاربر آزمایشی/دِمویی
وارد نمی‌شود و دکمه‌های نیازمند حساب `disabled` + `aria-disabled` می‌مانند.

## ۳. CSRF

- همهٔ ویوهای صفحه از `core.mixins.CsrfCookieMixin` استفاده می‌کنند تا کوکی
  `csrftoken` روی پاسخ HTML ست شود (خانه، فروش، تحلیل، محتوا، همکاری، پروفایل
  و اعلان‌ها).
- `static/js/api.js` کوکی `csrftoken` را می‌خواند و برای متدهای
  `POST/PUT/PATCH/DELETE` هدر `X-CSRFToken` می‌فرستد (`credentials: 'same-origin'`).
- `POST /api/v1/auth/eitaa/` نیازی به توکن CSRF ندارد (کاربر پیش از ورود نه
  session دارد نه توکن)؛ خود ویو پس از `login()` کوکی CSRF تازه را تثبیت می‌کند.
- POST بدون توکن با session معتبر → **۴۰۳**؛ با توکن → موفق (تست‌شده در
  `core/tests_ui_wiring.py::CsrfCookieTests`).

## ۴. جایگاه `api.js`

`static/js/api.js` **تنها** فایلی است که پیشوند `/api/v1/` را می‌شناسد. بقیهٔ
فایل‌های JS مسیر نسبی می‌دهند:

```js
apiGet("auth/me/");
apiPost("notifications/12/read/", {});
```

قواعد لایه:

| وضعیت | خروجی |
|---|---|
| پاسخ 2xx | `{ok: true, status, data}` |
| پاسخ غیر 2xx | Promise ردشده با `{status, code, message, fields}` (از ساختار `{"code","message","fields"}`) |
| خطای شبکه/abort | `{status: 0, code: "network_error", message: "ارتباط با سرور برقرار نشد؛ دوباره تلاش کن"}` |

هیچ traceback یا JSON خام به کاربر نمایش داده نمی‌شود؛ فقط `message` فارسی.
هیچ توکن/کلید محرمانه‌ای در فایل‌های JS نیست (تست سبک پروژه این را می‌سنجد).

قاعدهٔ تست‌شده: رشتهٔ `/api/v1` در هیچ قالب و هیچ فایل JS دیگری نباید باشد
(`core/tests.py::ProjectHygieneTests.test_api_prefix_is_only_referenced_in_api_js`
و `core/tests_ui_wiring.py::ApiPrefixRuleTests`).

## ۵. قاعدهٔ SVG

- آیکون‌ها در `static/images/icons/` هستند: `home.svg`, `bell.svg`,
  `bell-active.svg`, `clock.svg`, `check.svg`, `close.svg`, `empty-bell.svg`.
- همه دست‌ساز پروژه‌اند: `viewBox="0 0 24 24"`، بدون `width`/`height` ثابت،
  بدون `<script>`، بدون `<foreignObject>`، بدون `<image>`، بدون `href` خارجی،
  بدون `<style>` با `url()`، ریشه `aria-hidden="true"`.
- چون `<img>` رنگ CSS را ارث نمی‌برد، رنگ داخل SVG ثابت و از پالت پروژه است
  (`#FF6B00`، `#4B5563`، `#D1D5DB`)؛ برای حالت فعالِ زنگ فایل جدا
  (`bell-active.svg`) وجود دارد و آیکون خانهٔ فعال با فیلتر CSS سفید می‌شود.
- در قالب‌ها همیشه `{% static 'images/icons/…' %}` با `alt=""` (تزیینی) و
  `aria-label` روی دکمه/لینک.
- **SVG آپلودی کاربر هیچ‌جا پذیرفته نمی‌شود**: انواع مجاز تصویر محصول فقط
  `image/jpeg`, `image/png`, `image/webp` هستند (`core/validators.py`) و هیچ
  قالبی SVG درون‌خطی از دادهٔ کاربر رندر نمی‌کند (هیچ `|safe` در قالب‌ها نیست).

## ۶. قاعدهٔ `localStorage`

- `localStorage` **مبنای هویت سروری نیست**؛ هویت فقط از session سمت سرور
  می‌آید. مقدار موجود `eitaa_user` حداکثر می‌تواند برای نمایش اولیهٔ نام
  استفاده شود.
- در این فاز **هیچ کلید جدیدی** برای دادهٔ سروری ساخته نشد؛ کلیدهای قبلی
  صفحات (سفارش، محصول، اعتبار AI، ...) دست‌نخورده‌اند.
- دادهٔ اعلان‌ها هرگز در `localStorage` کش نمی‌شود؛ هر بار از API خوانده می‌شود.

## ۷. زنگ اعلان در هدر

- در `templates/includes/header_bell.html` (شامل‌شده در `includes/header.html`
  برای هر دو حالت هدر) — لینک به `/notifications/` با ناحیهٔ لمس ۴۴×۴۴.
- عدد از `GET /api/v1/notifications/unread-count/`؛ صفر → نشان کاملاً مخفی،
  بیش از ۹۹ → `+99`؛ ۴۰۳ → نشان مخفی و بدون پیام خطا.
- بدون polling: فقط بارگذاری صفحه، `pageshow`/`visibilitychange` (حداقل ۳۰
  ثانیه فاصله از آخرین واکشی) و پس از هر اکشن خواندن
  (رویداد `hamyar:notifications-changed`). هیچ `setInterval` وجود ندارد.

## ۸. صفحهٔ `/notifications/`

- مسیر: `notifications:index` → `templates/notifications.html`، ویو
  `notifications.views.NotificationsView` (فقط پوستهٔ HTML؛ داده از API).
- نوار پایین دارد ولی هیچ تب فعالی ندارد (اعلان‌ها آیتم ناوبری نیستند — مثل
  پروفایل).
- فهرست: `GET /api/v1/notifications/` با ترتیب پیش‌فرض و بدون فیلتر؛
  «بارگذاری بیشتر» با پارامتر `page` تا تمام شدن `next`.
- هر آیتم: `kind_label`, `title`, `body`, زمان شمسی
  (`toLocaleDateString('fa-IR')` — همان قالب تاریخ صفحات فعلی)،
  `actor.display_name` (اگر بود) و نشان خوانده‌نشده.
- «خوانده شد» → `POST /api/v1/notifications/<id>/read/`؛ دکمه در حین درخواست
  غیرفعال و پس از موفقیت با نشان «خوانده شد» جایگزین می‌شود (کلیک دوباره چیزی
  نمی‌فرستد). «همه را خوانده‌ام» → `POST /api/v1/notifications/read-all/` و
  بارگذاری مجدد فهرست + به‌روزرسانی شمارنده.
- باز کردن صفحه به‌تنهایی هیچ اعلانی را خوانده نمی‌کند.
- حالت‌ها: `loading` (اسکلت ساده)، `error` (پیام فارسی + «تلاش دوباره»)،
  `empty` («اعلانی نداری»)، `anonymous` (پیام باز کردن از ایتا).
- متن‌ها با `textContent` نوشته می‌شوند؛ هیچ HTML خامی از دادهٔ سرور ساخته
  نمی‌شود.

## ۹. یادداشت `is_owner`

در پاسخ فرصت‌های همکاری (`collaboration/serializers.py`) فیلد `is_owner` فقط
برای **سازگاری با قرارداد فاز ۴** باقی مانده است (کلاینت فاز ۴ بر آن تکیه
داشت) و هیچ منطق مجوزی بر پایهٔ آن تصمیم نمی‌گیرد: مالکیت همیشه سمت سرور از
`request.user` تعیین می‌شود. اگر مصرف‌کننده‌ای پیدا نشد، در فاز بعد قابل حذف
است.

## ۱۰. وضعیت صفحه‌ها در این تکه

| صفحه | وضعیت ۷الف |
|---|---|
| `/` خانه | دست‌نخورده (فقط هدر مشترک: زنگ + نام نمایشی + اسکریپت‌های پایه) |
| `/sales/` | دست‌نخورده (۷ج) |
| `/analytics/` | دست‌نخورده |
| `/content/` | دست‌نخورده (۷ج) |
| `/collaboration/` | دست‌نخورده (۷ب) |
| `/profile/` | دست‌نخورده (۷ج) |
| `/notifications/` | **جدید** — کامل وصل به API |

## ۱۱. موارد باز

- افزودن اسکریپت رسمی `eitaa-web-app.js` و تصمیم `X_FRAME_OPTIONS` → فاز ۸.
- اتصال صفحهٔ همکاری (تب‌ها و کارت‌های درخواست) → ۷ب؛ فروش/محتوا/پروفایل → ۷ج.
- حذف `localStorage`های قدیمی صفحات → فازهای بعد.
- `is_owner`: حذف یا نگه‌داشتن برای سازگاری (بخش ۹).
