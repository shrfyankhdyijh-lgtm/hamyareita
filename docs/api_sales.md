# قرارداد API فروش (نسخهٔ v1)

دامنه: مدل داده و API فاز ۲ سند (محصول، سفارش، مشتری، خلاصهٔ آماری).
همهٔ مسیرها زیر پیشوند `/api/v1/sales/` هستند و **فقط برای کاربر احراز‌هویت‌شدهٔ
مالک داده** کار می‌کنند (`IsAuthenticated` + SessionAuthentication).

> در این فاز صفحهٔ ورود واقعی ساخته نشده است؛ برای ساخت داده توسعه از
> `python manage.py seed_demo` استفاده کنید (بخش انتهای همین سند).

## ۱. سبک پاسخ‌ها

- **فهرست‌ها (صفحه‌بندی‌شده):** `{"count": n, "next": url|null, "previous": url|null, "results": [...]}`
  - پارامترهای صفحه: `page` و `page_size` (پیش‌فرض ۲۰، حداکثر ۱۰۰).
- **جزئیات:** شیء مستقیم (بدون پوشش `results`).
- **آماری (`summary`):** شیء مستقیم.
- **خطا:** ساختار یکدست
  `{"code": "...", "message": "...", "fields": {...}}`
  (`fields` فقط در خطاهای اعتبارسنجی). جزئیات فنی سرور هرگز بازگردانده نمی‌شود.
- همهٔ مبالغ به‌صورت **رشتهٔ عدد صحیح تومان** برگردانده می‌شوند (بدون اعشار،
  بدون خطای شناوری).

### کدهای خطا

| code | HTTP | معنا |
|---|---|---|
| `validation_error` | 400 | ورودی نامعتبر (جزئیات در `fields`) |
| `plan_limit_reached` | 400 | رسیدن به سقف سفارش ماهانهٔ پلن (AC-12) |
| `product_inactive` | 400 | محصول غیرفعال در سفارش جدید (AC-04) |
| `product_not_found` | 400 | محصول در دسترس کاربر نیست (ناموجود یا مالک دیگر) |
| `not_authenticated` | 401 | نیاز به ورود |
| `authentication_failed` | 401 | احراز هویت ناموفق |
| `permission_denied` | 403 | دسترسی مجاز نیست |
| `not_found` | 404 | دادهٔ کاربر دیگر یا ناموجود (بدون افشای وجود داده) |
| `method_not_allowed` | 405 | متد مجاز نیست |
| `throttled` | 429 | تعداد درخواست بیش از حد |
| `server_error` | 500 | خطای پیش‌بینی‌نشده (پاسخ عمومی) |

## ۲. مسیرها

| متد | مسیر | توضیح |
|---|---|---|
| GET | `/api/v1/sales/products/` | فهرست محصولات کاربر |
| POST | `/api/v1/sales/products/` | ایجاد محصول (مالک از کاربر احراز‌هویت‌شده) |
| GET | `/api/v1/sales/products/<id>/` | جزئیات محصول |
| PATCH/PUT | `/api/v1/sales/products/<id>/` | ویرایش محصول |
| DELETE | `/api/v1/sales/products/<id>/` | حذف محصول (سفارش‌ها حفظ می‌شوند؛ `product` = null) |
| POST | `/api/v1/sales/products/<id>/toggle/` | فعال/غیرفعال کردن (AC-04) |
| GET | `/api/v1/sales/orders/` | فهرست سفارش‌ها با فیلتر/جست‌وجو |
| POST | `/api/v1/sales/orders/` | ثبت سفارش (کنترل سقف پلن در سرور) |
| GET | `/api/v1/sales/orders/<id>/` | جزئیات سفارش |
| PATCH/PUT | `/api/v1/sales/orders/<id>/` | ویرایش سفارش |
| DELETE | `/api/v1/sales/orders/<id>/` | حذف سفارش |
| POST | `/api/v1/sales/orders/<id>/status/` | تغییر وضعیت (AC-08) |
| GET | `/api/v1/sales/customers/` | تجمیع مشتریان از سفارش‌ها |
| GET | `/api/v1/sales/summary/` | آمار سفارش‌ها، درآمد و پرفروش‌ها |

### پارامترهای فهرست

| مسیر | پارامترها |
|---|---|
| `products/` | `q` (نام/توضیحات)، `is_active` (`true`/`false`)، `page`، `page_size` |
| `orders/` | `status` (کدهای `new`/`pending`/`done`/`cancelled`)، `product` (شناسه)، `q` (نام مشتری/تلفن/نام محصول/شناسه سفارش)، `ordering` (`created_at`، `-created_at`، `order_date`، `-order_date`، `total_price`، `-total_price`)، `page`، `page_size` |
| `customers/` | `q` (نام/تلفن مشتری)، `page`، `page_size` |

## ۳. ورودی و خروجی

### Product

ورودی نوشتنی: `name` (≤۱۲۰، الزامی)، `price` (صحیح ۰ تا ۹٫۹۹۹٫۹۹۹٫۹۹۹)،
`description`، `stock` (۰ یعنی نامشخص)، `image` (jpg/png/webp، سقف حجم از
`PRODUCT_IMAGE_MAX_BYTES`)، `is_active`.

خروجی: `{"id", "owner", "name", "price", "description", "stock", "image",
"is_active", "created_at", "updated_at"}`

### Order

ورودی نوشتنی: `product` (اختیاری)، `customer_name` (الزامی)، `phone`
(اختیاری؛ الگوی `^09\d{9}$`)، `quantity` (۱ تا ۱۰۰۰)، `order_date`
(پیش‌فرض امروز؛ تاریخ آینده رد می‌شود)، `description`، و در **سفارش بدون محصول**
`product_name_snapshot` (الزامی) و `unit_price_snapshot` (الزامی).

خروجی: `{"id", "owner", "product", "product_name_snapshot", "unit_price_snapshot",
"customer_name", "phone", "quantity", "total_price", "order_date", "status",
"status_label", "description", "completed_at", "created_at", "product_image_url"}`

- وضعیت‌ها با کد پایدار و برچسب فارسی: `new`=جدید، `pending`=در حال پیگیری،
  `done`=تکمیل‌شده، `cancelled`=لغوشده.
- `status`، `total_price`، `completed_at` و `owner` **فقط‌خواندنی** هستند؛
  ارسال‌شان در بدنهٔ درخواست با خطای اعتبارسنجی رد می‌شود.
- تغییر وضعیت فقط از طریق `orders/<id>/status/` با بدنهٔ `{"status": "..."}`.

### customers (هر ردیف)

`{"customer_name", "phone", "orders_count", "completed_total", "last_order_date"}`

### summary

```json
{
  "counts": {"new": 0, "pending": 0, "done": 0, "cancelled": 0, "total": 0},
  "revenue": {"completed_total": "0", "completed_orders": 0},
  "bestsellers": [
    {"product": 1, "name": "...", "quantity": 3, "revenue": "3000", "orders_count": 1}
  ]
}
```

## ۴. قواعد کسب‌وکار اعمال‌شده در سرور

- **قیمت و مبلغ کل:** با انتخاب محصول، نام و قیمت واحد از خود محصول خوانده و در
  سفارش snapshot می‌شود؛ مقدار ارسالی کلاینت برای قیمت نادیده گرفته می‌شود.
  `total_price` همیشه در سرور محاسبه می‌شود (قیمت واحد × تعداد) — AC-05.
- **سفارش بدون محصول:** نام و قیمت از ورودی خوانده و اعتبارسنجی می‌شود — AC-06.
- **تغییر قیمت محصول:** سفارش‌های قبلی تغییر نمی‌کنند؛ snapshot فقط وقتی محصول
  سفارش واقعاً عوض شود تازه می‌شود — AC-07.
- **وضعیت:** `completed_at` هنگام ورود به `done` پر و هنگام خروج از آن خالی
  می‌شود — AC-08.
- **گزارش‌گیری:** درآمد و پرفروش‌ها فقط از سفارش‌های `done` محاسبه می‌شوند —
  AC-09، AC-10.
- **حالت خالی:** فهرست‌ها `results: []` برمی‌گردانند، نه خطا — AC-11.
- **سقف پلن:** هنگام ثبت سفارش، تعداد سفارش‌های بازهٔ جاری کاربر در سرور از
  پایگاه داده شمرده می‌شود؛ رسیدن به سقف → `plan_limit_reached` — AC-12.
  بازهٔ مصرف **ماه شمسی** است (از نیمه‌شب اول ماه شمسی تا نیمه‌شب اول ماه شمسی
  بعد، به وقت محلی `Asia/Tehran`) و شمارش بر مبنای `created_at` سفارش است.
  محاسبهٔ مرزها با کتابخانهٔ `jdatetime` و منطقهٔ زمانی `Asia/Tehran` انجام
  می‌شود و **نقطهٔ واحد تغییر این قاعده `subscriptions/periods.py` است**؛ هیچ
  جای دیگری از پروژه نباید تقویم/مرز ماه را حساب کند.
- **مالکیت:** `get_queryset()` همیشه به `owner=request.user` محدود است؛ درخواست
  روی دادهٔ کاربر دیگر → ۴۰۴ — AC-13.

### تصمیم قیمت: تفاوت UI فعلی با API (برای فاز ۷)

در UI فعلی، پس از انتخاب محصول در فرم سفارش، فیلد «قیمت واحد» همچنان دستی
قابل ویرایش است. تصمیم این فاز: **سرور قیمت محصول را مرجع می‌گیرد**. هر مقدار
قیمتی که کلاینت بفرستد — حتی وقتی `product` هم در بدنه هست — نادیده گرفته می‌شود
و `unit_price_snapshot` از خود محصول خوانده می‌شود. قیمت دستی فقط در حالت
«سفارش بدون محصول» معتبر است.

اقدام لازم در فاز اتصال UI (فاز ۷ سند): پس از انتخاب محصول، فیلد قیمت واحد باید
**قفل/فقط‌خواندنی** نمایش داده شود تا مقدار مرجع سرور با انتظار کاربر هماهنگ باشد.

## ۵. سقف پلن‌ها (از سند نیازمندی، بارگذاری با data migration)

| پلن | code | سفارش/ماه | اعتبار AI/ماه | کانال | کاربر |
|---|---|---|---|---|---|
| رایگان | `free` | ۳۰ | ۱۰ | ۱ | ۱ |
| پایه | `basic` | ۲۰۰ | ۱۰۰ | ۱ | ۱ |
| حرفه‌ای («پیشنهاد ویژه») | `pro` | ۱۰۰۰ | ۵۰۰ | ۱ | ۳ |
| مکس | `max` | ۵۰۰۰ | ۱۵۰۰ | ۳ | ۱۰ |

## ۶. دادهٔ توسعه

```powershell
python manage.py migrate
python manage.py seed_demo                 # کاربر demo با رمز demo12345
python manage.py seed_demo --orders 10    # تعداد سفارش نمونه
python manage.py seed_demo --reset        # پاک‌کردن دادهٔ همان کاربر نمونه
python manage.py seed_demo --reset --force  # اجبار --reset در حالت DEBUG=False
```

`seed_demo` کاربر نمونه می‌سازد و اشتراک پلن «رایگان» را روی آن فعال می‌کند؛
این ورود آزمایشی توسعه است و به‌معنای تأیید حساب ایتا نیست.

در حالت `DEBUG=False` (محیط واقعی) اجرای `--reset` بدون پرچم تأیید `--force`
با خطای `CommandError` متوقف می‌شود، چون دادهٔ موجود کاربر نمونه را حذف می‌کند.
