"""
تست‌های فاز ۳ سند: اعتبارسنجی initData ایتا، ورود/خروج و هویت.

همهٔ داده‌ها ساختگی‌اند (توکن ساختگی + init_data ساخته‌شده در تست) و هیچ تستی
به شبکه یا ایتا وصل نمی‌شود. امضا در تست با پیاده‌سازی مستقل محاسبه می‌شود تا
خطای متقابل (تست و کد از یک تابع مشترک) رخ ندهد.
"""
import datetime
import hashlib
import hmac
import json
import uuid
from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from core.eitaa_auth import validate_init_data
from core.models import Profile, UsedInitData

User = get_user_model()

FAKE_BOT_TOKEN = "1234567890:FAKE-BOT-TOKEN-FOR-TESTS-ONLY"
LOGIN_URL = "/api/v1/auth/eitaa/"
LOGOUT_URL = "/api/v1/auth/logout/"
ME_URL = "/api/v1/auth/me/"
FIXED_NOW = datetime.datetime(2027, 1, 1, 12, 0, tzinfo=datetime.timezone.utc)


# ------------------------------------------------------------------ ابزار تست
def sign_pairs(pairs, bot_token):
    """پیاده‌سازی مستقل امضای سند ۱۷ (HMAC-SHA256 دو مرحله‌ای)."""
    ordered = sorted(((key, value) for key, value in pairs if key != "hash"), key=lambda p: p[0])
    check_string = "\n".join(f"{key}={value}" for key, value in ordered)
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    return hmac.new(secret_key, check_string.encode("utf-8"), hashlib.sha256).hexdigest()


def encoded_user(user_id=5550001, **extra):
    """مقدار `user` همان‌طور که در initData واقعی می‌رسد: JSON با percent-encoding."""
    payload = {
        "id": user_id,
        "first_name": "مهدی",
        "last_name": "هاشمی",
        "language_code": "fa",
        "allows_write_to_pm": True,
    }
    payload.update(extra)
    return quote(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True), safe="")


def auth_pairs(auth_date=None, user_id=5550001, extra=(), omit=(), replacement=None):
    """جفت‌های init_data بدون hash (auth_date پیش‌فرض: همان `FIXED_NOW` تست‌های خالص)."""
    auth_date = int(FIXED_NOW.timestamp()) if auth_date is None else auth_date
    payload = {
        "auth_date": str(auth_date),
        "chat_instance": "-3788475317572404878",
        "chat_type": "private",
        "device_id": "5d41402abc4b2a76b9719d911017c592",
        "user": encoded_user(user_id),
    }
    payload.update(dict(extra))
    if replacement:
        payload.update(replacement)
    for key in omit:
        payload.pop(key, None)
    return list(payload.items())


def make_init_data(pairs, bot_token=FAKE_BOT_TOKEN, hash_value=None):
    """ساخت رشتهٔ init_data با hash درست (یا hash دلخواه برای تست‌های منفی)."""
    digest = sign_pairs(pairs, bot_token) if hash_value is None else hash_value
    return "&".join([f"{key}={value}" for key, value in pairs] + [f"hash={digest}"])


# ---------------------------------------------------- اعتبارسنجی (تابع خالص)
class InitDataValidationTests(TestCase):
    """تابع `validate_init_data` بدون تماس شبکه‌ای و با `now` تزریق‌شده."""

    def validate(self, init_data, token=FAKE_BOT_TOKEN, **kwargs):
        kwargs.setdefault("now", FIXED_NOW)
        return validate_init_data(init_data, token, **kwargs)

    def test_valid_signature_is_accepted(self):
        pairs = auth_pairs()
        result = self.validate(make_init_data(pairs))
        self.assertEqual(result["user"]["id"], 5550001)
        self.assertEqual(result["user"]["first_name"], "مهدی")
        self.assertEqual(result["chat_type"], "private")
        self.assertEqual(result["auth_date"], int(FIXED_NOW.timestamp()))
        self.assertEqual(result["hash"], sign_pairs(pairs, FAKE_BOT_TOKEN))

    def test_key_order_does_not_change_signature(self):
        pairs = auth_pairs()
        self.assertEqual(self.validate(make_init_data(pairs))["user"]["id"], 5550001)
        self.assertEqual(self.validate(make_init_data(list(reversed(pairs))))["user"]["id"], 5550001)

    def test_changing_a_value_breaks_signature(self):
        pairs = auth_pairs()
        tampered = [("device_id", "ATTACKER") if key == "device_id" else (key, value) for key, value in pairs]
        with self.assertRaises(Exception) as ctx:
            self.validate(make_init_data(pairs, hash_value=sign_pairs(tampered, FAKE_BOT_TOKEN)))
        self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_adding_a_pair_breaks_signature(self):
        pairs = auth_pairs()
        signed_extra = sign_pairs(pairs, FAKE_BOT_TOKEN)
        init_data = make_init_data(pairs + [("start_param", "boom")], hash_value=signed_extra)
        with self.assertRaises(Exception) as ctx:
            self.validate(init_data)
        self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_optional_fields_are_not_required(self):
        pairs = auth_pairs(omit=("chat_instance", "chat_type", "device_id"))
        result = self.validate(make_init_data(pairs))
        self.assertEqual(result["user"]["id"], 5550001)
        self.assertIsNone(result["chat_type"])
        self.assertIsNone(result["device_id"])

    def test_wrong_hash_is_rejected(self):
        pairs = auth_pairs()
        wrong = "0" * 64
        with self.assertRaises(Exception) as ctx:
            self.validate(make_init_data(pairs, hash_value=wrong))
        self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_empty_hash_is_rejected(self):
        pairs = auth_pairs()
        with self.assertRaises(Exception) as ctx:
            self.validate(make_init_data(pairs, hash_value=""))
        self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_short_or_non_hex_hash_is_rejected(self):
        pairs = auth_pairs()
        for bad in ["abc123", "z" * 64, "g" * 64]:
            with self.subTest(bad=bad):
                with self.assertRaises(Exception) as ctx:
                    self.validate(make_init_data(pairs, hash_value=bad))
                self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_missing_hash_is_rejected(self):
        pairs = auth_pairs()
        init_data = "&".join(f"{key}={value}" for key, value in pairs)
        with self.assertRaises(Exception) as ctx:
            self.validate(init_data)
        self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_invalid_user_payload_is_rejected(self):
        for raw_user in ["not-json", "%7B%7D", "[]", "{}", json.dumps({"id": 0}), json.dumps({"id": -5}), json.dumps({"id": "abc"})]:
            with self.subTest(raw_user=raw_user):
                pairs = auth_pairs(replacement={"user": raw_user})
                with self.assertRaises(Exception) as ctx:
                    self.validate(make_init_data(pairs))
                self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_user_id_as_digit_string_is_accepted(self):
        pairs = auth_pairs(replacement={"user": quote(json.dumps({"id": "12345"}), safe="")})
        self.assertEqual(self.validate(make_init_data(pairs))["user"]["id"], 12345)

    def test_missing_auth_date_is_rejected(self):
        pairs = auth_pairs(omit=("auth_date",))
        with self.assertRaises(Exception) as ctx:
            self.validate(make_init_data(pairs))
        self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_non_numeric_auth_date_is_rejected(self):
        for bad in ["abc", "", "-5", "1.5"]:
            with self.subTest(bad=bad):
                pairs = auth_pairs(replacement={"auth_date": bad})
                with self.assertRaises(Exception) as ctx:
                    self.validate(make_init_data(pairs))
                self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_garbage_init_data_is_rejected(self):
        for bad in ["", "   ", "no-equals-sign", "&"]:
            with self.subTest(bad=bad):
                with self.assertRaises(Exception) as ctx:
                    self.validate(bad)
                self.assertEqual(ctx.exception.code, "invalid_init_data")

    def test_auth_date_in_future_beyond_skew_is_rejected(self):
        auth_date = int(FIXED_NOW.timestamp()) + 61
        with self.assertRaises(Exception) as ctx:
            self.validate(make_init_data(auth_pairs(auth_date=auth_date)))
        self.assertEqual(ctx.exception.code, "init_data_from_future")

    def test_auth_date_at_future_skew_boundary_is_accepted(self):
        auth_date = int(FIXED_NOW.timestamp()) + 60
        self.assertEqual(self.validate(make_init_data(auth_pairs(auth_date=auth_date)))["auth_date"], auth_date)

    def test_auth_date_older_than_max_age_is_rejected(self):
        auth_date = int(FIXED_NOW.timestamp()) - 86401
        with self.assertRaises(Exception) as ctx:
            self.validate(make_init_data(auth_pairs(auth_date=auth_date)))
        self.assertEqual(ctx.exception.code, "init_data_expired")

    def test_auth_date_at_max_age_boundary_is_accepted(self):
        auth_date = int(FIXED_NOW.timestamp()) - 86400
        self.assertEqual(self.validate(make_init_data(auth_pairs(auth_date=auth_date)))["auth_date"], auth_date)

    def test_window_values_come_from_settings(self):
        pairs = auth_pairs(auth_date=int(FIXED_NOW.timestamp()) - 3600)
        with override_settings(EITAA_AUTH_MAX_AGE=600):
            with self.assertRaises(Exception) as ctx:
                self.validate(make_init_data(pairs))
            self.assertEqual(ctx.exception.code, "init_data_expired")

    def test_missing_bot_token_disables_validation(self):
        for token in [None, "", "   "]:
            with self.subTest(token=token):
                with self.assertRaises(Exception) as ctx:
                    self.validate(make_init_data(auth_pairs()), token=token)
                self.assertEqual(ctx.exception.code, "auth_unavailable")
                self.assertEqual(ctx.exception.status_code, 503)


# --------------------------------------------------------------- ورود با API
class EitaaLoginApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def login(self, init_data, **kwargs):
        return self.client.post(LOGIN_URL, {"init_data": init_data}, format="json", **kwargs)

    def fresh_init_data(self, user_id=5550001):
        """
        init_data با زمان حال واقعی و یک `query_id` یکتا.

        یکتایی لازم است چون ضدبازپخش هر init_data تکراری را رد می‌کند (همان رفتاری
        که در تست `replayed_init_data` سنجیده می‌شود).
        """
        return make_init_data(
            auth_pairs(
                auth_date=int(timezone.now().timestamp()),
                user_id=user_id,
                extra=(("query_id", uuid.uuid4().hex),),
            )
        )

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_login_creates_user_and_establishes_session(self):
        response = self.login(self.fresh_init_data())
        self.assertEqual(response.status_code, 200, response.data)
        profile = Profile.objects.get(eitaa_user_id=5550001)
        self.assertEqual(response.data["user"]["eitaa_user_id"], 5550001)
        self.assertEqual(response.data["user"]["display_name"], "مهدی هاشمی")
        self.assertFalse(profile.user.has_usable_password())
        self.assertIsNotNone(profile.last_login_at)

        me = self.client.get(ME_URL)
        self.assertEqual(me.status_code, 200, me.data)
        self.assertEqual(me.data["user"]["eitaa_user_id"], 5550001)

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_login_response_sets_csrf_cookie(self):
        response = self.login(self.fresh_init_data())
        self.assertIn("csrftoken", response.cookies)

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_login_is_csrf_exempt(self):
        """کاربر پیش از ورود session/CSRF ندارد؛ ورود باید بدون توکن CSRF کار کند."""
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            LOGIN_URL,
            data=json.dumps({"init_data": self.fresh_init_data()}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_second_login_reuses_the_same_account(self):
        self.login(self.fresh_init_data())
        user_id = Profile.objects.get(eitaa_user_id=5550001).user_id
        second = self.login(self.fresh_init_data())
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(User.objects.filter(profile__eitaa_user_id=5550001).count(), 1)
        self.assertEqual(User.objects.get(pk=user_id).profile.eitaa_user_id, 5550001)

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_replayed_init_data_is_rejected(self):
        init_data = self.fresh_init_data()
        self.assertEqual(self.login(init_data).status_code, 200)
        replay = self.login(init_data)
        self.assertEqual(replay.status_code, 401, replay.data)
        self.assertEqual(replay.data["code"], "replayed_init_data")
        self.assertEqual(UsedInitData.objects.count(), 1)

    @override_settings(EITAA_BOT_TOKEN=None)
    def test_missing_bot_token_returns_503_and_creates_no_user(self):
        response = self.login(self.fresh_init_data())
        self.assertEqual(response.status_code, 503, response.data)
        self.assertEqual(response.data["code"], "auth_unavailable")
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Profile.objects.count(), 0)
        self.assertEqual(UsedInitData.objects.count(), 0)

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_get_login_endpoint_is_not_allowed(self):
        response = self.client.get(LOGIN_URL)
        self.assertEqual(response.status_code, 405)

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_missing_init_data_is_rejected(self):
        response = self.client.post(LOGIN_URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "invalid_init_data")

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_extra_body_fields_are_rejected(self):
        """هیچ ورودی به‌جز init_data نمی‌تواند هویت بسازد."""
        for body in [
            {"init_data": self.fresh_init_data(), "eitaa_user_id": 999},
            {"init_data": self.fresh_init_data(), "user_id": 1},
            {"user_id": 1},
        ]:
            with self.subTest(body=list(body.keys())):
                response = self.client.post(LOGIN_URL, body, format="json")
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "invalid_init_data")
                self.assertEqual(Profile.objects.count(), 0)

    @override_settings(EITAA_BOT_TOKEN="another-token")
    def test_signature_from_other_token_is_rejected(self):
        response = self.login(make_init_data(auth_pairs()))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "invalid_init_data")
        self.assertEqual(Profile.objects.count(), 0)

    def test_anonymous_me_and_logout_are_rejected(self):
        self.assertIn(self.client.get(ME_URL).status_code, (401, 403))
        self.assertIn(self.client.post(LOGOUT_URL).status_code, (401, 403))

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_logout_ends_the_session(self):
        self.login(self.fresh_init_data())
        self.assertEqual(self.client.get(ME_URL).status_code, 200)
        logout = self.client.post(LOGOUT_URL)
        self.assertEqual(logout.status_code, 200, logout.data)
        self.assertIn(self.client.get(ME_URL).status_code, (401, 403))

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_get_me_does_not_allow_post(self):
        self.login(self.fresh_init_data())
        self.assertEqual(self.client.post(ME_URL).status_code, 405)

    @override_settings(EITAA_BOT_TOKEN=FAKE_BOT_TOKEN)
    def test_session_from_eitaa_login_works_on_sales_api(self):
        """مسیرهای فازهای قبل همچنان IsAuthenticated‌اند و به نشست واقعی وصل شده‌اند."""
        self.login(self.fresh_init_data())
        self.assertEqual(self.client.get("/api/v1/sales/orders/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/sales/products/").status_code, 200)
        anonymous = APIClient()
        self.assertIn(anonymous.get("/api/v1/sales/orders/").status_code, (401, 403))
