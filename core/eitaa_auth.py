"""
اعتبارسنجی initData ایتا در سمت سرور (بدون هیچ تماس شبکه‌ای و بدون وابستگی به DB).

الگوریتم دقیقاً بر پایهٔ `eitaa_docs/17_authorization_via_hash.md` و
`eitaa_docs/18_validate_hash.md`:

    1. `initData` یک رشتهٔ query-param (`key=value&key=value`) است؛ مقدار `hash` جدا می‌شود.
    2. جفت‌های باقی‌مانده بر اساس کلید به‌صورت الفبایی مرتب می‌شوند.
    3. جفت‌ها با `\\n` به هم می‌چسبند → `data_check_string`.
    4. `secret_key = HMAC_SHA256(key=b"WebAppData", msg=bot_token)`
    5. `signature = HMAC_SHA256(key=secret_key, msg=data_check_string).hexdigest()`
    6. مقایسهٔ `signature` با `hash` فقط با `hmac.compare_digest` (نه `==`)

تصمیم‌های پروژه (سند ایتا عدد مشخصی برای پنجرهٔ زمانی ندارد):

    * `auth_date` باید عدد صحیح باشد.
    * «آینده»: حداکثر `EITAA_AUTH_FUTURE_SKEW` ثانیه (پیش‌فرض ۶۰).
    * «گذشته»: حداکثر `EITAA_AUTH_MAX_AGE` ثانیه (پیش‌فرض ۲۴ ساعت).
    * هر `hash` معتبر فقط یک‌بار مصرف‌شدنی است (ضد بازپخش در `core.identity`).

توجه: طبق دستور کارفرما مقدارها در `data_check_string` **خام** (بدون decode/encode)
استفاده می‌شوند؛ برای پارس JSON کاربر، مقدار `user` درصدی‌کدگشایی می‌شود
(چون در initData واقعی، JSON کاربر percent-encoded است). جزئیات و ریسک این تصمیم
در `docs/auth.md` ثبت شده است.
"""
import hashlib
import hmac
import json
from urllib.parse import unquote

from django.conf import settings
from django.utils import timezone

WEBAPP_DATA_KEY = b"WebAppData"
HASH_FIELD = "hash"
AUTH_DATE_FIELD = "auth_date"
USER_FIELD = "user"
REQUIRED_FIELDS = (HASH_FIELD, AUTH_DATE_FIELD, USER_FIELD)
HASH_HEX_LENGTH = 64
HEX_DIGITS = set("0123456789abcdef")

OPTIONAL_FIELDS = ("query_id", "chat_instance", "chat_type", "device_id", "start_param")

USER_REQUIRED_SUBFIELD = "id"


class InitDataError(Exception):
    """خطای اعتبارسنجی initData با کد پایدار و پیام فارسی کاربرپسند."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        self.code = code
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _invalid(message: str = "اطلاعات ورود ایتا ناقص یا نامعتبر است.") -> InitDataError:
    """خطای ساختاری/امضا: یک کد عمومی تا جزئیات داخلی افشا نشود."""
    return InitDataError("invalid_init_data", message, 400)


def split_pairs(init_data) -> list:
    """
    جفت‌های `(key, value)` رشتهٔ initData را **خام** (بدون decode) برمی‌گرداند.

    فقط روی نخستین `=` می‌شکند تا مقدارهایی که `=` دارند خراب نشوند.
    """
    if not isinstance(init_data, str) or not init_data.strip():
        raise _invalid("دادهٔ ورود (init_data) دریافت نشد.")

    pairs = []
    for chunk in init_data.strip().split("&"):
        if chunk == "":
            continue
        if "=" not in chunk:
            raise _invalid("ساختار دادهٔ ورود ایتا معتبر نیست.")
        key, value = chunk.split("=", 1)
        if not key:
            raise _invalid("ساختار دادهٔ ورود ایتا معتبر نیست.")
        pairs.append((key, value))
    if not pairs:
        raise _invalid("دادهٔ ورود (init_data) دریافت نشد.")
    return pairs


def data_check_string(pairs) -> str:
    """جفت‌ها (بدون `hash`) به ترتیب الفبایی کلید و متصل با `\\n`."""
    ordered = sorted((key, value) for key, value in pairs if key != HASH_FIELD)
    return "\n".join(f"{key}={value}" for key, value in ordered)


def compute_signature(check_string: str, bot_token: str) -> str:
    """امضای hex بر پایهٔ الگوریتم سند (HMAC-SHA256 دو مرحله‌ای)."""
    secret_key = hmac.new(WEBAPP_DATA_KEY, bot_token.encode("utf-8"), hashlib.sha256).digest()
    return hmac.new(secret_key, check_string.encode("utf-8"), hashlib.sha256).hexdigest()


def _single_value(pairs, key) -> str:
    """مقدار یک کلید؛ تکراری بودن کلیدهای حساس یک دادهٔ نامعتبر است."""
    values = [value for pair_key, value in pairs if pair_key == key]
    if len(values) != 1:
        raise _invalid()
    return values[0]


def _optional_value(pairs, key):
    values = [value for pair_key, value in pairs if pair_key == key]
    if len(values) != 1:
        return None
    return unquote(values[0])


def _parse_auth_date(raw_value) -> int:
    value = (raw_value or "").strip()
    if not value.isdigit():
        raise _invalid("زمان ارسال اطلاعات ورود ایتا معتبر نیست.")
    auth_date = int(value)
    if auth_date <= 0:
        raise _invalid("زمان ارسال اطلاعات ورود ایتا معتبر نیست.")
    return auth_date


def _parse_user(raw_value) -> dict:
    """
    مقدار `user` یک JSON است (در initData واقعی percent-encoded می‌رسد).
    حداقل شرط: `id` عدد صحیح مثبت.
    """
    try:
        payload = json.loads(unquote(raw_value or ""))
    except (ValueError, TypeError):
        raise _invalid("اطلاعات کاربر در دادهٔ ورود ایتا معتبر نیست.")
    if not isinstance(payload, dict):
        raise _invalid("اطلاعات کاربر در دادهٔ ورود ایتا معتبر نیست.")

    user_id = payload.get(USER_REQUIRED_SUBFIELD)
    if isinstance(user_id, bool):
        user_id = None
    elif isinstance(user_id, str) and user_id.strip().isdigit():
        user_id = int(user_id.strip())
    if not isinstance(user_id, int) or user_id <= 0:
        raise _invalid("شناسهٔ کاربر ایتا در دادهٔ ورود معتبر نیست.")

    return {
        "id": user_id,
        "first_name": str(payload.get("first_name") or "").strip(),
        "last_name": str(payload.get("last_name") or "").strip(),
        "language_code": str(payload.get("language_code") or "").strip(),
        "allows_write_to_pm": bool(payload.get("allows_write_to_pm", False)),
    }


def _timestamp(value) -> int:
    """تبدیل datetime (آگاه یا ساده) به ثانیهٔ یونیکس."""
    if timezone.is_naive(value):
        value = timezone.make_aware(value, timezone.utc)
    return int(value.timestamp())


def _check_time_window(auth_date, now, max_age, future_skew):
    now_ts = _timestamp(now)
    if auth_date > now_ts + future_skew:
        raise InitDataError(
            "init_data_from_future",
            "زمان اطلاعات ورود جلوتر از حد مجاز است؛ ساعت دستگاه را بررسی کنید.",
            400,
        )
    if now_ts - auth_date > max_age:
        raise InitDataError(
            "init_data_expired",
            "اطلاعات ورود منقضی شده است. برنامک را ببندید و دوباره باز کنید.",
            400,
        )


def validate_init_data(init_data, bot_token, now=None, max_age=None, future_skew=None) -> dict:
    """
    اعتبارسنجی خالص initData؛ در صورت اعتبار، دادهٔ نرمال‌شده را برمی‌گرداند.

    خروجی: `{"hash", "auth_date", "user", "device_id", "chat_type", ...}`
    خطاها از نوع `InitDataError` با کد پایدار هستند:
    `auth_unavailable` (503)، `invalid_init_data` (400)،
    `init_data_expired` (400)، `init_data_from_future` (400).
    """
    # اگر توکن برنامک تنظیم نشده باشد، ورود باید غیرفعال بماند (نه اینکه هش رد شود
    # یا کاربری ساخته شود).
    if not isinstance(bot_token, str) or not bot_token.strip():
        raise InitDataError(
            "auth_unavailable",
            "ورود برنامک ایتا در این نسخه فعال نیست؛ توکن برنامک تنظیم نشده است.",
            503,
        )

    now = now or timezone.now()
    max_age = settings.EITAA_AUTH_MAX_AGE if max_age is None else max_age
    future_skew = settings.EITAA_AUTH_FUTURE_SKEW if future_skew is None else future_skew

    pairs = split_pairs(init_data)
    present_keys = {key for key, _value in pairs}
    for field in REQUIRED_FIELDS:
        if field not in present_keys:
            raise _invalid()

    received_hash = _single_value(pairs, HASH_FIELD).strip().lower()
    if len(received_hash) != HASH_HEX_LENGTH or set(received_hash) - HEX_DIGITS:
        raise _invalid("امضای دادهٔ ورود ایتا معتبر نیست.")

    # امضا پیش از هر پارس کردن دادهٔ غیرقابل‌اعتماد بررسی می‌شود.
    expected = compute_signature(data_check_string(pairs), bot_token)
    if not hmac.compare_digest(expected, received_hash):
        raise _invalid("امضای دادهٔ ورود ایتا معتبر نیست.")

    auth_date = _parse_auth_date(_single_value(pairs, AUTH_DATE_FIELD))
    _check_time_window(auth_date, now, max_age, future_skew)

    return {
        "hash": received_hash,
        "auth_date": auth_date,
        "user": _parse_user(_single_value(pairs, USER_FIELD)),
        **{field: _optional_value(pairs, field) for field in OPTIONAL_FIELDS},
    }
