# API اعلان‌های درون‌برنامه‌ای (فاز ۶ سند)

این سند قرارداد API و مدل «اعلان» را تعریف می‌کند: مدل، سرویس ساخت اعلان،
رخدادهایی که اعلان می‌سازند، مسیرها، فیلترها/مرتب‌سازی، صفحه‌بندی، خطاها و
تصمیم‌های این فاز.

مسیر انتخابی: **`/api/v1/notifications/`**.

**اتصال به UI در فاز ۷ انجام می‌شود**؛ در این فاز هیچ فایلی در `templates/` و
`static/` تغییر نکرده است و هیچ ارجاعی به `/api/v1/` در آن‌ها وجود ندارد.

## ۱. دامنه

- اعلان‌ها **فقط درون‌برنامه‌ای** هستند: هیچ پیامی به ایتا، ایمیل یا سرویس
  بیرونی فرستاده نمی‌شود (push/ارسال واقعی خارج از دامنهٔ MVP است).
- اعلان‌ها فقط برای **رخدادهای درخواست همکاری** ساخته می‌شوند (فاز ۵).
- ساخت اعلان هیچ مسیر API ندارد؛ تنها مسیر ساخت، سرویس داخلی
  `notifications.services.notify` است که از `collaboration.services` صدا زده
  می‌شود.

## ۲. مدل `notifications.Notification`

اپ مستقل `notifications` (ثبت‌شده در `INSTALLED_APPS`)؛ مدل `Notification` در
`collaboration` وجود ندارد.

| فیلد | نوع | توضیح |
|---|---|---|
| `recipient` | FK به `auth.User` (`PROTECT`, `related_name="notifications"`) | گیرندهٔ اعلان؛ تنها کسی که اعلان را می‌بیند |
| `actor` | FK به `auth.User` (`PROTECT`, `null=True`, `related_name="+"`) | عامل رخداد (اختیاری) |
| `kind` | CharField(32) با `TextChoices` | `request_created` / `request_accepted` / `request_rejected` / `request_cancelled` |
| `title` | CharField(120) | عنوان سرورساخته |
| `body` | CharField(500) | متن سرورساخته (بدون دادهٔ حساس) |
| `payload` | JSONField(default=dict) | فقط شناسه‌ها: `request_id`, `opportunity_id`, `channel_id`, `status` |
| `read_at` | DateTimeField(null=True, db_index=True) | زمان خواندن؛ `NULL` = خوانده‌نشده |
| `created_at` | DateTimeField(auto_now_add) | زمان ساخت |
| `dedupe_key` | CharField(120, **unique**) | کلید یکتایی رخداد (قرارداد پایین) |

برچسب فارسی `kind` (در پاسخ با نام `kind_label`):

| کد | برچسب |
|---|---|
| `request_created` | درخواست جدید |
| `request_accepted` | درخواست پذیرفته شد |
| `request_rejected` | درخواست رد شد |
| `request_cancelled` | درخواست لغو شد |

ایندکس‌ها: `notif_recipient_read_idx` روی `(recipient, read_at)` و
`notif_recipient_created_idx` روی `(recipient, -created_at)`.
`ordering = ["-created_at", "-id"]`. هیچ نرمال‌سازی مخفی در `save()` نیست.

migration: `notifications/migrations/0001_initial.py`.

### قرارداد `dedupe_key`

```
collab_request:<request_id>:<kind>
```

سازندهٔ آن `notifications.services.dedupe_key_for_request(request_id, kind)` است.
هر (درخواست، نوع رخداد) حداکثر **یک** اعلان می‌سازد؛ تکرار همان کلید رکورد
جدیدی نمی‌سازد و خطا نمی‌دهد (رفتار idempotent).

## ۳. سرویس ساخت اعلان (`notifications/services.py`)

```python
notify(*, recipient, actor, kind, title, body="", payload=None, dedupe_key)
```

- داخل `transaction.atomic` و با `get_or_create` روی `dedupe_key`؛
- `recipient` خالی → هیچ اعلانی ساخته نمی‌شود؛
- `recipient == actor` → اعلان ساخته نمی‌شود (نگهبان تدافعی)؛
- `title`/`body` به ۱۲۰/۵۰۰ نویسه بریده می‌شوند؛ `payload` فقط شناسه‌ها؛
- خطای احتمالی به فراخواننده پرتاب می‌شود تا تراکنش عملیات اصلی هم rollback شود.

سرویس‌های کمکی: `mark_read(notification)` (idempotent)،
`mark_all_read(user) -> int`، `unread_count(user) -> int`.

## ۴. رخدادهایی که اعلان می‌سازند

همه در **همان تراکنش** عملیات اصلی و پس از موفقیت آن ثبت می‌شوند
(`collaboration/services.py`):

| رخداد | گیرنده | عامل | `kind` |
|---|---|---|---|
| ثبت درخواست (`create_request`) | مالک فرصت (`opportunity.owner`) | فرستنده | `request_created` |
| پذیرش (`accept`) | فرستنده | گیرنده (مالک فرصت) | `request_accepted` |
| رد (`reject`) | فرستنده | گیرنده | `request_rejected` |
| لغو (`cancel`) | گیرنده (مالک فرصت) | فرستنده | `request_cancelled` |

- گذر نامعتبر (`400 invalid_status_transition`)، درخواست تکراری
  (`409 duplicate_active_request`)، `404` و `403` هیچ اعلانی نمی‌سازند.
- اگر ساخت اعلان خطا بدهد، کل عملیات اصلی rollback می‌شود (درخواست ثبت
  نمی‌شود / وضعیت تغییر نمی‌کند).
- متن اعلان **سرورساخته** است: `title` ثابت + عنوان فرصت. متن پیام درخواست
  (ورودی کاربر)، شمارهٔ تلفن، ایمیل و `initData` هرگز در `title`/`body`/`payload`
  ذخیره نمی‌شوند.

## ۵. مسیرها

همهٔ مسیرها `IsAuthenticated` هستند (ناشناس → **۴۰۳** با کد `not_authenticated`).

| متد | مسیر | ورودی | پاسخ موفق |
|---|---|---|---|
| GET | `/api/v1/notifications/` | `unread`, `kind`, `ordering`, `page`, `page_size` | `200 {"count","next","previous","results":[...]}` |
| GET | `/api/v1/notifications/<id>/` | — | `200 {notification}` |
| POST | `/api/v1/notifications/<id>/read/` | بدنهٔ خالی | `200 {notification}` (idempotent) |
| POST | `/api/v1/notifications/read-all/` | بدنهٔ خالی | `200 {"updated": n}` |
| GET | `/api/v1/notifications/unread-count/` | — | `200 {"unread": n}` |

هیچ مسیر کاربری برای **ساخت/ویرایش/حذف** اعلان وجود ندارد
(`POST /api/v1/notifications/` → `405 method_not_allowed`).

### شکل خروجی اعلان

```json
{
  "id": 12,
  "kind": "request_accepted",
  "kind_label": "درخواست پذیرفته شد",
  "title": "درخواست همکاری پذیرفته شد",
  "body": "درخواست شما برای فرصت «تبادل محتوا با کانال پوشاک» پذیرفته شد.",
  "payload": {"request_id": 5, "opportunity_id": 3, "channel_id": 1, "status": "accepted"},
  "is_read": false,
  "read_at": null,
  "created_at": "2027-01-01T16:00:00+03:30",
  "actor": {"id": 7, "display_name": "مهدی هاشمی"}
}
```

`actor` می‌تواند `null` باشد. `recipient` در خروجی نمی‌آید چون همیشه کاربر
جاری است. هیچ دادهٔ حساسی (تلفن، ایمیل، `initData`، توکن) در پاسخ نیست.

## ۶. فیلتر، مرتب‌سازی و صفحه‌بندی

- `unread=true|false` (همچنین `1`/`0`)؛ هر مقدار دیگر → `400 invalid_filter`
  با `fields.unread`.
- `kind` یکی از چهار کد معتبر؛ مقدار دیگر → `400 invalid_filter` با `fields.kind`.
- `ordering` فقط `-created_at` یا `created_at` (پیش‌فرض `-created_at` با شکست
  تساوی روی `-id`)؛ مقدار دیگر → `400 invalid_ordering`.
- صفحه‌بندی همان الگوی فازهای ۴ و ۵: `{"count","next","previous","results"}`،
  `page_size` پیش‌فرض ۲۰ و سقف ۱۰۰، `page` نامعتبر → `400 invalid_page`.
- نبود داده → `results: []` (نه خطا).
- فیلترها هرگز از محدودهٔ `recipient=request.user` خارج نمی‌شوند.

## ۷. امنیت و دسترسی

| درخواست‌کننده | فهرست | جزئیات | `read` | `read-all` | `unread-count` |
|---|---|---|---|---|---|
| ناشناس | ۴۰۳ | ۴۰۳ | ۴۰۳ | ۴۰۳ | ۴۰۳ |
| گیرنده | ۲۰۰ (فقط اعلان‌های خودش) | ۲۰۰ | ۲۰۰ (idempotent) | ۲۰۰ `{"updated": n}` | ۲۰۰ `{"unread": n}` |
| کاربر دیگر | ۲۰۰ (فقط اعلان‌های خودش؛ اعلان من در فهرستش نیست) | ۴۰۴ | ۴۰۴ | ۲۰۰ (فقط اعلان‌های خودش) | ۲۰۰ (فقط اعلان‌های خودش) |

- `get_queryset()` همیشه `recipient=request.user` است؛ اعلان کاربر دیگر `404`
  می‌دهد (نه ۴۰۳) تا وجود رکورد افشا نشود.
- `read`/`read-all` هیچ فیلد بدنه نمی‌پذیرند؛ هر فیلد → `400 validation_error`.

## ۸. کدهای خطا

| code | HTTP | معنا |
|---|---|---|
| `invalid_filter` | 400 | مقدار `unread` یا `kind` نامعتبر |
| `invalid_ordering` | 400 | مقدار `ordering` خارج از فهرست مجاز |
| `invalid_page` | 400 | `page` نامعتبر (منبع واحد: `core.api.invalid_page`) |
| `not_found` | 404 | اعلان ناموجود یا متعلق به کاربر دیگر |
| `not_authenticated` | 403 | درخواست ناشناس |
| `validation_error` | 400 | فیلد غیرمجاز در بدنهٔ `read`/`read-all` |
| `method_not_allowed` | 405 | متد غیرمجاز (مثل ساخت/حذف اعلان) |

ساختار خطا یکدست است: `{"code", "message"}` و در خطاهای ورودی `fields` هم
اضافه می‌شود؛ جزئیات داخلی هرگز برنمی‌گردد.

## ۹. تصمیم‌های این فاز

1. **اپ مستقل `notifications`** (نه مدل داخل `collaboration`) تا مرز دامنه روشن
   بماند و تست دامنه (`core.tests.ProjectHygieneTests`) هم همین را تضمین کند.
2. **`dedupe_key` یکتا** به‌جای «بررسی وجود + ساخت»: هم جلوی اعلان تکراری در
   پردازش دوبارهٔ یک رخداد را می‌گیرد و هم در برخورد هم‌زمان خطا نمی‌دهد.
3. **اعلان در همان تراکنش رخداد**: یا هر دو (تغییر وضعیت + اعلان) ثبت می‌شوند یا
   هیچ‌کدام؛ هیچ وضعیت «درخواست پذیرفته شد ولی اعلانی ساخته نشد» نمی‌ماند.
4. **بدون `recipient` در خروجی** و بدون مسیر ساخت/حذف اعلان: سطح حملهٔ API کوچک
   و قرارداد ساده‌تر می‌ماند.
5. **`read` idempotent**: خواندن دوباره `read_at` را بازنویسی نمی‌کند تا زمان
   واقعی خواندن حفظ شود.
6. **`invalid_page` به `core.api` منتقل شد** و `core.pagination.StructuredPageNumberPagination`
   منبع واحد رفتار «صفحهٔ نامعتبر → ۴۰۰» برای فازهای ۴ تا ۶ است.
7. **`404` از `get_object()` حالا کد `not_found` می‌دهد** (قبلاً به کد عمومی
   `error` می‌افتاد) چون `Http404` جنگو به `_ERROR_MAP` اضافه شد.
8. **بدون push واقعی**: ارسال نوتیفیکیشن به ایتا خارج از دامنهٔ MVP است.

## ۱۰. موارد باز

- اتصال UI (زنگ اعلان، شمارش خوانده‌نشده‌ها، فهرست اعلان‌ها): **فاز ۷**.
- حذف/بایگانی اعلان‌های قدیمی (housekeeping) و سقف تعداد اعلان: تعریف نشده.
- اعلان برای رخدادهای غیرهمکاری (سفارش، محتوا، اشتراک): فازهای بعد.
