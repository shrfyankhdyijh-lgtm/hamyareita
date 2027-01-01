# API فرصت‌های همکاری (فاز ۴ سند)

این سند قرارداد API «فرصت همکاری» را تعریف می‌کند: مدل، مسیرها، وضعیت‌ها و
انتقال‌های مجاز، فیلترها/مرتب‌سازی، صفحه‌بندی، خطاها و تصمیم‌های این فاز.

مسیر انتخابی: **`/api/v1/opportunities/`** (به‌جای `collaboration/`)؛ کوتاه،
منابع‌محور و هم‌راستا با `/api/v1/sales/...` و `/api/v1/channels/`.

**اتصال به UI در فاز ۷ انجام می‌شود**؛ در این فاز هیچ فایلی در `templates/` و
`static/` تغییر نکرده است.

## ۱. مدل `collaboration.Opportunity`

| فیلد | نوع | توضیح |
|---|---|---|
| `owner` | FK به `auth.User` (`PROTECT`) | از کاربر واردشده تعیین می‌شود؛ در بدنه پذیرفته نمی‌شود |
| `channel` | FK به `core.Channel` (`PROTECT`) | باید متعلق به همان کاربر باشد |
| `title` | CharField(120) | الزامی؛ فاصله‌های اضافی strip می‌شود |
| `description` | TextField(2000) | الزامی |
| `category` | choices | `training`/`store`/`entertainment`/`service`/`other` |
| `collaboration_type` | choices | `content_exchange`/`cross_promotion`/`channel_intro`/`other` |
| `requirements` | TextField(1000) | اختیاری |
| `status` | choices | `draft`/`published`/`archived` — پیش‌فرض `draft`، ایندکس‌دار |
| `published_at` | DateTime (nullable) | فقط هنگام ورود به `published` پر می‌شود |
| `created_at` / `updated_at` | DateTime | خودکار |

ایندکس‌ها: `(status, -published_at)` برای فهرست عمومی و `(owner, status)` برای
«مال من». migration: `collaboration/migrations/0001_initial.py`.

برچسب‌های فارسی validate سمت سرور: دسته‌ها «آموزشی، فروشگاهی، سرگرمی، خدماتی،
سایر» و نوع‌ها «تبادل محتوا، تبلیغ متقابل، معرفی کانال، سایر». مقدار نامعتبر →
`400`.

## ۲. وضعیت‌ها و انتقال‌های مجاز

جدول انتقال‌ها منبع واحد قواعد است (`Opportunity.STATUS_TRANSITIONS` و
`collaboration/services.py`):

| از | به | مجاز؟ |
|---|---|---|
| `draft` | `published` | ✅ (`published_at` پر می‌شود) |
| `draft` | `archived` | ✅ |
| `published` | `archived` | ✅ (`published_at` حفظ می‌شود) |
| `archived` | `published` | ✅ (`published_at` تازه می‌شود) |
| `published` | `draft` | ❌ `400 invalid_status_transition` |
| `archived` | `draft` | ❌ `400 invalid_status_transition` |
| تکرار همان وضعیت | — | ❌ `400 invalid_status_transition` |

- ایجاد همیشه با `draft` است؛ `status` در بدنهٔ POST → `400 invalid_status`.
- تغییر وضعیت فقط از مسیرهای `publish`/`archive`؛ `status` در PATCH/PUT →
  `400 invalid_status`.

## ۳. مسیرها

| متد | مسیر | دسترسی | خروجی |
|---|---|---|---|
| GET | `/api/v1/opportunities/` | عمومی (ناشناس هم ۲۰۰) | فقط `published` + فیلتر/صفحه‌بندی |
| GET | `/api/v1/opportunities/{id}/` | `published` برای همه؛ `draft`/`archived` فقط مالک | جزئیات یا ۴۰۴ |
| POST | `/api/v1/opportunities/` | واردشده | `201` با فرصت `draft` |
| PATCH/PUT | `/api/v1/opportunities/{id}/` | فقط مالک | `200` یا ۴۰۴ |
| DELETE | `/api/v1/opportunities/{id}/` | فقط مالک | `204` یا ۴۰۴ |
| POST | `/api/v1/opportunities/{id}/publish/` | فقط مالک | `200` با فرصت به‌روزشده |
| POST | `/api/v1/opportunities/{id}/archive/` | فقط مالک | `200` با فرصت به‌روزشده |
| GET | `/api/v1/opportunities/mine/` | واردشده | فهرست خود کاربر با همهٔ وضعیت‌ها |

فیلدهای خروجی: `id, title, description, category, category_label,
collaboration_type, collaboration_type_label, requirements, status,
status_label, published_at, created_at, updated_at, owner, channel` و
`is_owner` (فقط برای کاربر واردشده). `owner` خلاصهٔ عمومی
`{"id", "display_name"}` و `channel` خلاصهٔ `{"id", "title"}` است؛ هیچ دادهٔ
حساسی (شمارهٔ تلفن، initData، توکن) در پاسخ نیست.

## ۴. فیلترها، مرتب‌سازی و صفحه‌بندی

| پارامتر | مقدار مجاز | نکته |
|---|---|---|
| `status` | در `mine`: هر وضعیت معتبر | در فهرست عمومی فقط `published`؛ غیر آن → `400 invalid_status_filter` |
| `category` | یکی از دسته‌ها | مقدار نامعتبر → `400 validation_error` |
| `collaboration_type` | یکی از نوع‌ها | مقدار نامعتبر → `400 validation_error` |
| `channel` | شناسهٔ عددی | غیرعددی → `400` |
| `owner` | شناسهٔ عددی | در فهرست عمومی فقط `published` آن کاربر؛ هیچ `draft` افشا نمی‌شود |
| `q` | متن | جست‌وجوی `icontains` در `title` و `description` |
| `ordering` | `published_at`, `-published_at`, `created_at`, `-created_at`, `title` | whitelist؛ غیر آن → `400 validation_error` |
| `page`, `page_size` | عدد صحیح مثبت | سقف `page_size` = ۱۰۰ |

- مرتب‌سازی پیش‌فرض: فهرست عمومی `-published_at` و «مال من» `-created_at`
  (هر دو با شکست تساوی روی `-id`).
- ساختار پاسخ: `{"count", "next", "previous", "results"}` با شمارهٔ صفحه.
- `page` نامعتبر (غیرعددی، صفر، منفی، خارج از بازه) → `400 invalid_page`
  (پیاده‌سازی در `collaboration/api.py:OpportunityPagination`).
- `page_size` غیرعددی/صفر در DRF به مقدار پیش‌فرض برمی‌گردد (همان الگوی فروش)؛
  مقادیر بیش از ۱۰۰ بریده می‌شوند.

## ۵. امنیت و دسترسی

| وضعیت درخواست‌کننده | فهرست عمومی | `mine` | ساخت | جزئیات `published` | جزئیات `draft`/`archived` | ویرایش/حذف/publish/archive |
|---|---|---|---|---|---|---|
| ناشناس | ۲۰۰ | ۴۰۱/۴۰۳ | ۴۰۱/۴۰۳ | ۲۰۰ | ۴۰۴ | ۴۰۱/۴۰۳ |
| کاربر دیگر | ۲۰۰ (فقط published) | ۲۰۰ (فقط دارایی خودش) | ۲۰۱ | ۲۰۰ (`is_owner=false`) | ۴۰۴ | ۴۰۴ |
| مالک | ۲۰۰ | ۲۰۰ (همهٔ وضعیت‌ها) | ۲۰۱ | ۲۰۰ (`is_owner=true`) | ۲۰۰ | ۲۰۰/۲۰۴ |

- مالکیت همیشه از `request.user` می‌آید؛ `owner` در بدنه →
  `400 owner_not_allowed`.
- کانال کاربر دیگر در ساخت → `400 channel_not_owned`.
- دسترسی به دادهٔ کاربر دیگر `404` می‌دهد (نه ۴۰۳) تا وجود رکورد افشا نشود.
- هیچ ورودی‌ای جز امضا/دادهٔ مالک، هویت یا مالکیت نمی‌سازد؛ در این فاز هیچ
  اتصالی به ایتا یا سرویس بیرونی وجود ندارد.

## ۶. نمونهٔ خطاها

```json
{"code": "invalid_status", "message": "وضعیت در زمان ایجاد تعیین نمی‌شود؛ فرصت همکاری همیشه با «پیش‌نویس» ساخته می‌شود."}
{"code": "invalid_status_transition", "message": "تغییر وضعیت از «منتشرشده» به «پیش‌نویس» مجاز نیست."}
{"code": "invalid_status_filter", "message": "در فهرست عمومی فقط فرصت‌های «منتشرشده» قابل مشاهده‌اند.", "fields": {"status": ["..."]}}
{"code": "channel_not_owned", "message": "کانال انتخاب‌شده متعلق به حساب شما نیست.", "fields": {"channel": ["..."]}}
{"code": "owner_not_allowed", "message": "مالک از کاربر واردشده تعیین می‌شود و در بدنهٔ درخواست پذیرفته نمی‌شود.", "fields": {"owner": ["..."]}}
{"code": "invalid_page", "message": "شمارهٔ صفحه یا اندازهٔ صفحه نامعتبر است."}
{"code": "validation_error", "message": "اطلاعات ورودی نامعتبر است.", "fields": {"title": ["..."]}}
```

`404` برای فرصت ناموجود/غیرقابل‌دسترس و `401/403` برای ناشناس، با همان بدنهٔ
ساختارمند `{"code","message"}` برگردانده می‌شوند.

## ۷. تصمیم‌های این فاز

1. **مسیر API**: `/api/v1/opportunities/` انتخاب شد (پیشنهاد سند فاز ۴).
2. **`status` در فهرست عمومی**: مقدار غیر از `published` نادیده گرفته نمی‌شود؛
   `400 invalid_status_filter` برمی‌گردد (رفتار صریح و مستند).
3. **`page` نامعتبر → ۴۰۰** (کلاس صفحه‌بندی اختصاصی) به‌جای `404` پیش‌فرض DRF؛
   `page_size` همان الگوی فروش (بیش از ۱۰۰ بریده می‌شود).
4. **تکرار همان وضعیت** (`publish` روی فرصت منتشرشده) خطای
   `invalid_status_transition` است، چون جدول انتقال‌ها آن را تعریف نکرده.
5. **`published_at` در بایگانی پاک نمی‌شود** (سابقهٔ انتشار برای گزارش‌گیری) و
   در انتشار مجدد تازه می‌شود.
6. **مدل در اپ موجود `collaboration`** قرار گرفت (نه اپ جدید) و مدل‌های فازهای
   قبل دست‌نخورده ماندند.
7. **برچسب‌های فارسی** (`status_label`, `category_label`,
   `collaboration_type_label`) به‌صورت افزودنی در پاسخ آمدند تا UI فارسی به
   نگاشت سمت کلاینت نیاز نداشته باشد.
8. **فعال/غیرفعال بودن کانال** در این فاز در ساخت فرصت بررسی نمی‌شود؛ سند فاز ۴
   چنین الزامی ندارد (در «موارد باز» ثبت شد).

## ۸. موارد باز

- اتصال UI به این endpointها: **فاز ۷**.
- مدل‌های `CollaborationRequest` و `Notification` (فاز ۵ به بعد) هنوز ساخته
  نشده‌اند.
- سیاست فعال بودن کانال در ساخت فرصت، و سقف تعداد فرصت بر اساس پلن اشتراک، در
  این فاز تعریف نشده و در صورت نیاز در فازهای بعد اضافه می‌شود.
