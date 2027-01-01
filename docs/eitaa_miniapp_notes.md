# یادداشت مطالعهٔ مستندات برنامک ایتا

مرجع: پوشهٔ `eitaa_docs/` در ریشهٔ پروژه (۳۶ فایل Markdown، استخراج‌شده از
<https://developer.eitaa.com/docs/Home>، تاریخ استخراج ۲۰۲۶-۱۲-۲۰؛ در مخزن
کامیت **نشده** و فقط به‌عنوان مرجع مطالعه استفاده می‌شود).

این یادداشت فقط یافته‌های مستندات است؛ **در این فاز هیچ اتصال، کتابخانه یا کد
مربوط به ایتا پیاده‌سازی نشده** و هیچ ادعای تأیید حساب ایتا وجود ندارد.

---

## ۱. ورود/احراز هویت کاربر و شناسهٔ کاربر

- هنگام باز شدن برنامک، کلاینت ایتا داده‌های اولیه را در `window.Eitaa.WebApp`
  قرار می‌دهد: `initData` (رشتهٔ خام مناسب اعتبارسنجی) و `initDataUnsafe`
  (شیء تجزیه‌شده). مستند صریحاً می‌گوید به `initDataUnsafe` نباید اعتماد شود و
  اعتبارسنجی باید در سرور انجام شود — `06_jssdk_reference.md` (جدول مقدارها) و
  `08_jssdk_init_data.md` (`WebAppInitData`).
- ساختار دادهٔ اولیه (`08_jssdk_init_data.md` → `WebAppInitData`):
  `query_id`، `user`، `chat_type`، `chat_instance`، `start_param`، `auth_date`،
  `device_id`، `hash`. فیلدهای `chat_type`/`chat_instance`/`start_param` فقط در
  «برنامک» و هنگام باز شدن با لینک مستقیم برگردانده می‌شوند.
- شیء کاربر (`08_jssdk_init_data.md` → `WebAppUser`): `id` (شناسهٔ یکتا، تا ۵۲
  بیت مهم؛ ذخیره به‌صورت عدد صحیح ۶۴ بیتی امن است)، `first_name`، `last_name`،
  `language_code`، `allows_write_to_pm`.
- الگوریتم اعتبارسنجی (`17_authorization_via_hash.md`): تبدیل `initData` به
  جفت‌های `key=value`، جدا کردن `hash`، مرتب‌سازی الفبایی، اتصال با `\n`، سپس
  `HMAC-SHA256("WebAppData", bot_token)` و در ادامه `HMAC-SHA256(secret, joined)`
  و مقایسه با `hash`. توصیهٔ مستند: افزودن بررسی انقضای `auth_date`.
- سرویس کمکی اصالت‌سنجی (`18_validate_hash.md`): `POST/GET`
  `https://eitaayar.ir/api/app/verify` با `token`، `hash`، `ip`؛ اعتبار پاسخ فقط
  **یک دقیقه** از زمان ایجاد دادهٔ اولیه، **یک‌بارمصرف**، و سقف **۲۰ درخواست در
  ثانیه** برای هر IP (سرویس صرفاً برای امنیت بیشتر و اجباری نیست).
- الزام انتشار (`33_publishing_requirements.md`): «ورود کاربر باید **فقط** بر
  اساس Init Data انجام شود» و «ورود با شماره تلفن یا Contact Data به‌عنوان روش
  اصلی احراز هویت **مجاز نیست**».
- **شناسهٔ کاربر در این پروژه:** `user.id` ایتا (نه شمارهٔ تلفن). `device_id` و
  `auth_date` هم برای تشخیص حساب/دستگاه و انقضا در دسترس‌اند.

## ۲. الزامات صفحه و نمایش

- محیط اجرا (`03_architecture_overview.md`): اندروید و دسکتاپ داخل WebView
  داخلی؛ نسخهٔ وب ایتا داخل `<iframe>`.
- هدرهای ممنوع برای اجرا در وب (`22_display_on_web.md` و `35_web_notice.md`):
  برنامک **نباید** هدر `X-Frame-Options: sameorigin` و
  `Content-Security-Policy: frame-ancestors self` را بفرستد، وگرنه در وب ایتا
  باز نمی‌شود.
- viewport و ناحیهٔ امن (`11_jssdk_safe_area.md`): `safeAreaInset` و
  `contentSafeAreaInset` (بالا/پایین/چپ/راست) و متغیرهای CSS
  `--tg-safe-area-inset-*` و `--tg-content-safe-area-inset-*`؛ همچنین
  `viewportHeight` و `viewportStableHeight` (و `--tg-viewport-*`). مستند توصیه
  می‌کند برای پین‌کردن عناصر به پایین صفحه از `viewportStableHeight` استفاده شود،
  نه `viewportHeight`.
- تم (`09_jssdk_theme_params.md`): `--tg-theme-bg-color`، `...-text-color`،
  `...-button-color`، `...-bottom-bar-bg-color`، `--tg-color-scheme` (روشن/تاریک).
- حداقل اندازهٔ صفحه یا دامنهٔ عرض مشخصی در مستندات **یافت نشد**؛ فقط
  `isFullscreen`/`expand()`/`requestFullscreen()` برای توسعهٔ ارتفاع وجود دارد.
- دکمهٔ بازگشت (`07_jssdk_buttons.md` و `33_publishing_requirements.md`):
  در صفحات داخلی `BackButton.show()` و در صفحهٔ اصلی `BackButton.hide()`؛
  نمونهٔ تابع `onRouteChange` در `33_publishing_requirements.md` آمده است.
- دکمه‌های پایین (`07_jssdk_buttons.md`): `MainButton` و `SecondaryButton`
  (با `position`: left/right/top/bottom). نکتهٔ مهم: «نمایش دکمه اصلی باعث
  مخفی‌شدن دکمه از منوی پیوست می‌شود».
- پاپ‌آپ‌ها (`10_jssdk_popups.md`): `showPopup`/`showAlert`/`showConfirm` و
  اسکن QR (فقط اندروید).
- پیوند و فایل (`15_jssdk_open_link_and_download.md`): `openLink` (مرورگر خارجی،
  باید در پاسخ به تعامل کاربر فراخوانی شود)، `openEitaaLink` و `downloadFile`
  (فقط اندروید، کیت v1.4).
- «فقط کافیست SDK را به وب‌اپ اضافه کنید» و اسکریپت باید در `<head>` و پیش از
  هر اسکریپت دیگری بارگذاری شود؛ دانلود/ذخیرهٔ محلی فایل `eitaa-web-app.js`
  صریحاً ممنوع شده است — `02_why_use_eitaa_apps.md`، `04_quick_start.md`،
  `06_jssdk_reference.md`.

## ۳. الزامات فنی و یزبانی

- **HTTPS الزامی** است و آدرس دکمه **نباید ریدایرکت داشته باشد** —
  `04_quick_start.md` و `05_management_panel.md`.
- ارتباط برنامک با سرور توسعه‌دهنده باید از HTTPS انجام شود —
  `03_architecture_overview.md`.
- هدرها: تنها منع صریح، دو هدر `X-Frame-Options: sameorigin` و
  `Content-Security-Policy: frame-ancestors self` است (`22_display_on_web.md`،
  `35_web_notice.md`). توضیح دیگری دربارهٔ CORS در مستندات **یافت نشد**.
- CSP: فقط محدودیت `frame-ancestors self` مطرح شده؛ سیاست کامل CSP در مستندات
  **یافت نشد**.
- محدودیت درخواست: فقط سقف ۲۰ درخواست در ثانیه روی سرویس اصالت‌سنجی hash
  (`18_validate_hash.md`). محدودیت نرخ دیگری برای APIها **یافت نشد**.
- ثبت و مدیریت: سه مرحلهٔ ثبت برنامه/برنامک در «برنامک من»
  (`04_quick_start.md`، `05_management_panel.md`)؛ آدرس برنامک، shortname،
  بازگشت دکمه و انتشار در مرکز برنامک‌ها.
- ارسال پیام به کاربر (`20_send_message.md`): `POST
  https://eitaayar.ir/api/app/sendMessage` با `token`، `chat_id`، `text`؛ نیازمند
  دسترسی ارسال که با زدن کلید شروع یا باز کردن از لینک مستقیم گرفته می‌شود؛
  اعتبار روزانهٔ ارسال پیام محدود است.
- تست/دیباگ (`32_testing_and_debugging.md`): اشکال‌زدایی WebView در اندروید و
  دسکتاپ؛ بررسی `typeof window.Eitaa.WebApp !== "undefined"`.
- یافته‌های اضافه: افزونهٔ وردپرس و جوملا (`26_wordpress_plugin.md`،
  `27_joomla_plugin.md`) و کتابخانهٔ `eitaa-miniapp` (`31_frontend_integration_package.md`)
  و نمونه‌های Next.js (`29_finance_sample_nextjs.md`، `30_todo_sample_nextjs.md`)
  همگی مسیر «دریافت initData در کلاینت → ارسال به سرور → اعتبارسنجی و صدور نشست»
  را نشان می‌دهند؛ در نمونهٔ مدیریت مالی، هدر `EitaaInitData` برای ارسال و
  `userId` ایتا به‌عنوان کلید دادهٔ سروری استفاده شده است.

## ۴. نکات مؤثر بر مدل کاربر، مالکیت داده و مسیرهای API این پروژه

- **کلید هویت کاربر** در بک‌اند باید شناسهٔ ایتا (`user.id`) باشد، نه شمارهٔ
  تلفن؛ در نتیجه فیلد اختصاصی «شناسهٔ ایتا» روی مدل کاربر/پروفایل لازم است
  (فازهای بعد). شمارهٔ تلفن فقط با `requestContact()` و در صورت «نیاز واقعی»
  قابل دریافت و ذخیره است (`33_publishing_requirements.md`).
- **مالکیت و ایزولاسیون:** چون هر کاربر با یک شناسهٔ ایتا شناخته می‌شود، مالکیت
  همهٔ داده‌های کسب‌وکار باید به همان شناسه گره بخورد؛ این دقیقاً همان اصلی است
  که در این فاز با `owner` و پاسخ ۴۰۴ روی دادهٔ کاربر دیگر پیاده شده است.
- **مسیر API ورود (فاز ۳):** کلاینت `initData` را به سرور می‌فرستد (مثلاً هدر
  اختصاصی مثل نمونهٔ `EitaaInitData`)، سرور با توکن برنامه (فقط در env سمت سرور)
  HMAC-SHA256 را بازمحاسبه می‌کند، `auth_date` را برای انقضا بررسی می‌کند و سپس
  نشست/Django user را می‌سازد. `token` برنامه هرگز نباید در فرانت‌اند یا مخزن
  قرار بگیرد.
- **device_id / chat_instance:** برای تشخیص «کدام حساب روی کدام دستگاه» در دسترس‌اند
  و می‌توانند برای بررسی نشست مشکوک استفاده شوند؛ اجباری نیستند.
- **الزامات انتشار که روی محصول اثر دارند:** پیام خوش‌آمدگویی در اولین ورود
  (`20_send_message.md`، `33_publishing_requirements.md`)، پشتیبانی از
  اندروید/دسکتاپ/وب، دکمهٔ بازگشت صحیح، و برای فروش: **نماد اعتماد الکترونیک** و
  باز کردن درگاه پرداخت با `openLink()` **خارج از ایتا**؛ همچنین وجود جای
  ورود «کد تخفیف» برای تیم بررسی.
- **همپوشانی احتمالی نوار پایین:** دکمهٔ اصلی بومی ایتا در پایین صفحه نمایش داده
  می‌شود (`07_jssdk_buttons.md`) و ناحیهٔ امن پایین در `--tg-safe-area-inset-bottom`
  است؛ نوار ناوبری سفارشی این پروژه در فاز ۷ باید با همان متغیرها هماهنگ شود
  (اکنون از `env(safe-area-inset-bottom)` استفاده می‌کند که در WebView ایتا
  ممکن است صفر باشد).
- **ریسک هدرها:** در تنظیمات فعلی پروژه، در حالت غیر‌توسعه
  `X_FRAME_OPTIONS = "DENY"` فعال می‌شود؛ این با الزام اجرای برنامک در وب ایتا
  (iframe) در تناقض است و در فاز انتشار باید به مقدار مناسب تغییر کند
  (`22_display_on_web.md`، `35_web_notice.md`). در این فاز تغییری اعمال نشد.

## ۵. مواردی که در `eitaa_docs/` یافت نشد

- روش ورود جایگزین برای محیط وب خارج از برنامک (نمونه‌ها فقط OTP/شماره را برای
  «حالت وب مستقل» نشان می‌دهند، نه به‌عنوان ورود اصلی برنامک).
- فهرست کامل هدرهای امنیتی توصیه‌شده، CORS، سیاست CSP و محدودیت نرخ APIهای
  عمومی (بیش از موارد ذکرشده).
- سازوکار رسمی Push Notification؛ مستند صریحاً می‌گوید Push ممکن نیست و فقط
  ارسال پیام از طریق برنامه وجود دارد (`34_faq.md`).
