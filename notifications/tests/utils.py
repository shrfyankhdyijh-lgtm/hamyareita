"""زیرساخت مشترک تست‌های اعلان‌ها (فاز ۶ سند)."""
import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from notifications.models import Notification

User = get_user_model()

NOTIFICATIONS_URL = "/api/v1/notifications/"
UNREAD_COUNT_URL = "/api/v1/notifications/unread-count/"
READ_ALL_URL = "/api/v1/notifications/read-all/"


class NotificationsApiTestCase(TestCase):
    """
    پایهٔ تست‌ها: دو کاربر مستقل (گیرنده و «کاربر دیگر») تا ایزولاسیون افقی
    اعلان‌ها اثبات شود، به‌همراه کلاینت احراز‌هویت‌شده و کلاینت ناشناس.
    """

    @classmethod
    def setUpTestData(cls):
        cls.recipient = User.objects.create_user(
            username="notif_recipient", password="TestPass!1234"
        )
        cls.other = User.objects.create_user(username="notif_other", password="TestPass!1234")
        cls.actor = User.objects.create_user(username="notif_actor", password="TestPass!1234")

    def setUp(self):
        self.client = self.authenticated(self.recipient)
        self.client_other = self.authenticated(self.other)
        self.anonymous = APIClient()

    # -------------------------------------------------------------- کمکی‌ها
    @staticmethod
    def authenticated(user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def make_notification(self, recipient=None, **kwargs):
        """ساخت مستقیم رکورد اعلان با کلید یکتای تصادفی."""
        recipient = recipient or self.recipient
        defaults = {
            "actor": self.actor,
            "kind": Notification.Kind.REQUEST_CREATED,
            "title": "درخواست همکاری جدید",
            "body": "برای فرصت «تبادل محتوا» درخواست همکاری جدیدی ثبت شد.",
            "payload": {"request_id": 1, "opportunity_id": 2, "channel_id": 3, "status": "pending"},
            "dedupe_key": f"test:{uuid.uuid4().hex}",
        }
        defaults.update(kwargs)
        return Notification.objects.create(recipient=recipient, **defaults)

    def detail_url(self, notification):
        return f"{NOTIFICATIONS_URL}{notification.id}/"

    def read_url(self, notification):
        return f"{NOTIFICATIONS_URL}{notification.id}/read/"

    def third_client(self):
        """کلاینت احرازشدهٔ کاربر سوم (نه گیرنده و نه عامل رخداد)."""
        user = User.objects.create_user(
            username=f"notif_third_{uuid.uuid4().hex[:8]}", password="TestPass!1234"
        )
        return self.authenticated(user)
