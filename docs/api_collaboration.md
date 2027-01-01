# API فرصت‌ها و درخواست‌های همکاری (فاز ۴ و ۵ سند)

این سند قرارداد API «فرصت همکاری» (فاز ۴) و «درخواست همکاری» (فاز ۵) را تعریف
می‌کند: مدل‌ها، مسیرها، وضعیت‌ها و انتقال‌های مجاز، فیلترها/مرتب‌سازی،
صفحه‌بندی، خطاها و تصمیم‌های این فازها. بخش درخواست‌ها در انتهای سند (§۸) آمده
است. اعلان‌های تولیدشده توسط این رخدادها در **`docs/api_notifications.md`**
مستند شده‌اند (§۹ همین سند را ببینید).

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
| ناشناس | ۲۰۰ | ۴۰۳ | ۴۰۳ | ۲۰۰ | ۴۰۴ | ۴۰۳ |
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

`404` برای فرصت ناموجود/غیرقابل‌دسترس و `403` برای ناشناس، با همان بدنهٔ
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

## ۸. درخواست همکاری (فاز ۵ سند)

درخواست همکاری فقط برای فرصت‌های **منتشرشده** ثبت می‌شود. در MVP «درخواست
مستقیم به کانال» (بدون فرصت) وجود ندارد و اعلان‌ها (Notification) کار **فاز ۶** است.

### ۸.۱ مدل `CollaborationRequest`

| فیلد | نوع | توضیح |
|---|---|---|
| `opportunity` | FK به `Opportunity` (`PROTECT`) | فرصت مرجع درخواست |
| `sender` | FK به `auth.User` (`PROTECT`) | درخواست‌دهنده (کاربر واردشده) |
| `receiver` | FK به `auth.User` (`PROTECT`) | همیشه `opportunity.owner`؛ هرگز از بدنه |
| `message` | TextField(1000) | الزامی؛ فاصله‌های اضافی strip می‌شود |
| `status` | choices | `pending`/`accepted`/`rejected`/`cancelled` — پیش‌فرض `pending`، ایندکس‌دار |
| `created_at` | DateTime | خودکار |
| `responded_at` | DateTime (nullable) | هنگام accept/reject پر می‌شود |
| `cancelled_at` | DateTime (nullable) | هنگام cancel پر می‌شود |
| `updated_at` | DateTime | خودکار |

ایندکس‌ها: `(receiver, status)`، `(sender, status)`، `(opportunity, status)`.

قید دیتابیس: `UniqueConstraint(fields=["opportunity", "sender"], condition=Q(status="pending"), name="collab_req_unique_pending")`
— یعنی برای هر (فرصت، فرستنده) فقط **یک** درخواست فعال مجاز است. درخواست‌های
`rejected`/`cancelled` مانع ثبت درخواست جدید نمی‌شوند. این قید روی **SQLite**
به‌صورت *partial index* ساخته می‌شود
(`CREATE UNIQUE INDEX ... WHERE status = 'pending'`) و در تست تأیید شده است.

migration: `collaboration/migrations/0002_collaborationrequest.py`؛
migrationهای فازهای قبل دست‌نخورده‌اند.

### ۸.۲ دیاگرام وضعیت (منبع واحد: `CollaborationRequest.STATUS_TRANSITIONS`)

```
            accept (گیرنده)   ┌────────────┐
   ┌────────────────────────► │ accepted   │  (پایانی)
   │                          └────────────┘
┌──┴───────┐  reject (گیرنده) ┌────────────┐
│ pending  ├────────────────► │ rejected   │  (پایانی)
└──┬───────┘                  └────────────┘
   │ cancel (فرستنده)         ┌────────────┐
   └────────────────────────► │ cancelled  │  (پایانی)
                              └────────────┘
```

هیچ انتقال دیگری مجاز نیست؛ تلاش برای هر گذر خارج از این جدول (مثلاً accept
روی درخواست ردشده یا لغوشده) → `400 invalid_status_transition`.

### ۸.۳ معنی «پذیرش»

**«پذیرش» فقط موافقت اولیهٔ گیرنده برای شروع هماهنگی است.** هیچ تضمین اجرای
تبلیغ، تعهد فروشگاهی، قرارداد یا زمان‌بندی‌ای در مدل/پاسخ وجود ندارد و
پاسخ‌ها هیچ فیلد تضمین‌کننده‌ای برنمی‌گردانند (تست `accept_means_initial_agreement_only`
کلیدهای پاسخ را دقیقاً کنترل می‌کند).

### ۸.۴ مسیرها

| متد | مسیر | دسترسی | خروجی |
|---|---|---|---|
| POST | `/api/v1/opportunities/<id>/requests/` | واردشده | `201` با درخواست `pending` |
| GET | `/api/v1/collaboration/requests/received/` | واردشده | درخواست‌های دریافتی (`receiver=کاربر`) |
| GET | `/api/v1/collaboration/requests/sent/` | واردشده | درخواست‌های ارسالی (`sender=کاربر`) |
| GET | `/api/v1/collaboration/requests/<id>/` | فقط فرستنده یا گیرنده | جزئیات یا ۴۰۴ |
| POST | `/api/v1/collaboration/requests/<id>/cancel/` | فقط فرستنده | `200` (pending → cancelled) |
| POST | `/api/v1/collaboration/requests/<id>/accept/` | فقط گیرنده | `200` (pending → accepted) |
| POST | `/api/v1/collaboration/requests/<id>/reject/` | فقط گیرنده | `200` (pending → rejected) |

اکشن‌های وضعیت هیچ بدنه‌ای نمی‌پذیرند؛ ارسال هر فیلد در بدنه → `400`.

فیلدهای پاسخ: `id, status, status_label («در انتظار پاسخ»، «پذیرفته‌شده»،
«ردشده»، «لغوشده»)، message, created_at, responded_at, cancelled_at,
opportunity ({id, title, status, channel:{id,title}}), sender ({id, display_name}),
receiver ({id, display_name}), role («sender»/«receiver» نسبت به کاربر جاری),
is_owner (آیا کاربر مالک فرصت است). هیچ دادهٔ حساسی (شمارهٔ تلفن، ایمیل،
initData، توکن) در پاسخ نیست.

### ۸.۵ ماتریس دسترسی

| درخواست‌کننده | ثبت درخواست | received/sent | جزئیات | cancel | accept/reject |
|---|---|---|---|---|---|
| ناشناس | ۴۰۳ | ۴۰۳ | ۴۰۳ | ۴۰۳ | ۴۰۳ |
| فرستنده | `201` (اگر فرصت منتشرشده و مالکش نباشد) | ۲۰۰ (فقط دادهٔ خودش) | ۲۰۰ (`role=sender`) | ۲۰۰ | ۴۰۴ |
| گیرنده (مالک فرصت) | ۴۰۰ `cannot_request_own_opportunity` | ۲۰۰ (فقط دادهٔ خودش) | ۲۰۰ (`role=receiver`) | ۴۰۴ | ۲۰۰ |
| کاربر دیگر | `201` برای فرصت‌های منتشرشدهٔ دیگران | ۲۰۰ (فقط دادهٔ خودش) | ۴۰۴ | ۴۰۴ | ۴۰۴ |

### ۸.۶ فیلتر، مرتب‌سازی و صفحه‌بندی

- `received`/`sent`: فیلتر `status` (هر مقدار معتبر؛ نامعتبر →
  `400 invalid_status_filter`)، مرتب‌سازی whitelist
  (`-created_at`, `created_at`, `-responded_at`)؛ مقدار نامعتبر → `400 validation_error`.
  مرتب‌سازی پیش‌فرض `-created_at` با شکست تساوی روی `-id`.
- صفحه‌بندی همان الگوی فاز ۴: `{"count","next","previous","results"}`، سقف
  `page_size` = ۱۰۰، `page` نامعتبر → `400 invalid_page`.
- نبود داده → `results: []` (نه خطا).

### ۸.۷ کدهای خطای این بخش

| code | HTTP | معنا |
|---|---|---|
| `cannot_request_own_opportunity` | 400 | درخواست برای فرصت خودِ کاربر |
| `duplicate_active_request` | 409 | درخواست «در انتظار پاسخ» تکراری (هم بررسی اولیه و هم برخورد هم‌زمان) |
| `invalid_status_transition` | 400 | گذر وضعیت خارج از جدول مجاز |
| `invalid_status_filter` | 400 | مقدار فیلتر `status` نامعتبر |
| `invalid_page` | 400 | `page` نامعتبر |
| `not_found` | 404 | فرصت ناموجود/منتشرنشده یا درخواست بدون دسترسی |
| `validation_error` | 400 | اعتبارسنجی ورودی (پیام خالی/بلند، فیلد غیرمجاز) |

### ۸.۸ تصمیم‌های این بخش

1. **۴۰۹ برای درخواست تکراری** (نه ۴۰۰): درخواست از نظر ساختاری درست است و
   فقط با وضعیت فعلی منابع تعارض دارد؛ همین ۴۰۹ در مسیر `IntegrityError` قید
   یک‌تایی هم برگردانده می‌شود تا برخورد هم‌زمان به ۵۰۰ تبدیل نشود.
2. **۴۰۴ برای فرصت منتشرنشده** (مثل `draft`/`archived`) تا وجود رکورد کاربر
   دیگر افشا نشود.
3. **عملیات هم‌زمان با `select_for_update` داخل `transaction.atomic`**؛ وضعیت
   فعلی همیشه از دیتابیس دوباره خوانده می‌شود، پس «نویسندهٔ دوم» ۴۰۰ می‌گیرد
   و به‌روزرسانی گم‌شده رخ نمی‌دهد.
4. **تست رقابتی بدون Thread**: چون SQLite قفل سطح‌فایل دارد، برخورد هم‌زمان با
   «شبیه‌سازی مستقیم سرویس» (رکورد کهنه) و با «دور زدن بررسی اولیه از طریق
   mock» تست می‌شود (هر دو در `collaboration/tests/`).
5. **`receiver` فقط‌خواندنی**: هر مقدار در بدنه رد می‌شود (strict fields).
6. **اکشن‌های وضعیت بدون بدنه**: هر فیلد در بدنه → ۴۰۰.

## ۹. موارد باز

- اتصال UI به این endpointها: **فاز ۷** (در این فاز `templates/` و `static/`
  هیچ ارجاعی به `/api/v1/` ندارند و تست دامنه این را تضمین می‌کند).
- **اعلان‌های درخواست همکاری** (فاز ۶): پیاده‌سازی شدند و در
  **`docs/api_notifications.md`** مستند شده‌اند. خلاصه:
  ثبت درخواست → اعلان `request_created` برای مالک فرصت؛ پذیرش/رد → اعلان
  `request_accepted`/`request_rejected` برای فرستنده؛ لغو → اعلان
  `request_cancelled` برای گیرنده. همه در همان تراکنش رخداد ساخته می‌شوند و
  گذر نامعتبر/۴۰۹/۴۰۴ هیچ اعلانی نمی‌سازد. مسیر مطالعهٔ اعلان‌ها:
  `/api/v1/notifications/` (فهرست/جزئیات/`read`/`read-all`/`unread-count`).
- سیاست فعال بودن کانال در ساخت فرصت، و سقف تعداد فرصت/درخواست بر اساس پلن
  اشتراک، در این فاز تعریف نشده و در صورت نیاز در فازهای بعد اضافه می‌شود.
- پاک‌سازی/بایگانی درخواست‌های قدیمی (housekeeping) هنوز تعریف نشده است.
