"""زیرساخت مشترک تست‌های API فرصت‌ها و درخواست‌های همکاری (فاز ۴ و ۵ سند)."""
import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from collaboration.models import CollaborationRequest, Opportunity
from core.models import Channel

User = get_user_model()

OPPORTUNITIES_URL = "/api/v1/opportunities/"
MINE_URL = "/api/v1/opportunities/mine/"
REQUESTS_RECEIVED_URL = "/api/v1/collaboration/requests/received/"
REQUESTS_SENT_URL = "/api/v1/collaboration/requests/sent/"
REQUEST_MESSAGE = "سلام، برای تبادل محتوا با کانال شما آماده‌ایم."


class CollaborationApiTestCase(TestCase):
    """
    پایهٔ تست‌ها: دو کاربر مستقل هر یک با یک کانال (برای اثبات مالکیت و
    ایزولاسیون افقی)، به‌همراه کلاینت احراز‌هویت‌شده و کلاینت ناشناس.
    """

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="opp_owner", password="TestPass!1234")
        cls.other = User.objects.create_user(username="opp_other", password="TestPass!1234")
        cls.owner_channel = Channel.objects.create(owner=cls.owner, title="فروشگاه آریا")
        cls.other_channel = Channel.objects.create(owner=cls.other, title="کانال رقیب")

    def setUp(self):
        self.client = self.authenticated(self.owner)
        self.client_other = self.authenticated(self.other)
        self.anonymous = APIClient()

    # -------------------------------------------------------------- کمکی‌ها
    @staticmethod
    def authenticated(user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def channel_for(self, user):
        return self.owner_channel if user == self.owner else self.other_channel

    def payload(self, **kwargs):
        """بدنهٔ معتبر ایجاد فرصت؛ با kwargs قابل بازنویسی/افزودن است."""
        payload = {
            "channel": self.owner_channel.id,
            "title": "تبادل محتوا با کانال پوشاک",
            "description": "به دنبال کانالی در حوزه پوشاک برای تبادل محتوا هستم.",
            "category": Opportunity.Category.STORE,
            "collaboration_type": Opportunity.CollaborationType.CONTENT_EXCHANGE,
            "requirements": "حداقل ۵۰۰ عضو و محتوای هفتگی",
        }
        payload.update(kwargs)
        return payload

    def make_opportunity(self, owner=None, **kwargs):
        owner = owner or self.owner
        defaults = {
            "channel": self.channel_for(owner),
            "title": "فرصت آزمون",
            "description": "توضیح فرصت آزمون برای همکاری متقابل.",
            "category": Opportunity.Category.TRAINING,
            "collaboration_type": Opportunity.CollaborationType.CROSS_PROMOTION,
            "requirements": "",
        }
        defaults.update(kwargs)
        return Opportunity.objects.create(owner=owner, **defaults)

    def detail_url(self, opportunity):
        return f"{OPPORTUNITIES_URL}{opportunity.id}/"

    def publish(self, opportunity, client=None):
        client = client if client is not None else self.authenticated(opportunity.owner)
        return client.post(f"{self.detail_url(opportunity)}publish/", {}, format="json")

    def archive(self, opportunity, client=None):
        client = client if client is not None else self.authenticated(opportunity.owner)
        return client.post(f"{self.detail_url(opportunity)}archive/", {}, format="json")

    def make_published(self, owner=None, **kwargs):
        opportunity = self.make_opportunity(owner=owner, **kwargs)
        response = self.publish(opportunity)
        self.assertEqual(response.status_code, 200, response.data)
        opportunity.refresh_from_db()
        return opportunity

    def make_archived(self, owner=None, **kwargs):
        opportunity = self.make_opportunity(owner=owner, **kwargs)
        response = self.archive(opportunity)
        self.assertEqual(response.status_code, 200, response.data)
        opportunity.refresh_from_db()
        return opportunity

    # ------------------------------------------- کمکی‌های درخواست همکاری (فاز ۵)
    def opportunity_for_requests(self, **kwargs):
        """فرصت منتشرشدهٔ کاربر B — گیرندهٔ پیش‌فرض درخواست‌ها."""
        return self.make_published(owner=self.other, **kwargs)

    def post_request(self, opportunity, client=None, body=None):
        """ثبت درخواست برای فرصت (پیش‌فرض: کاربر A فرستنده است)."""
        client = client if client is not None else self.client
        payload = {"message": REQUEST_MESSAGE}
        payload.update(body or {})
        return client.post(
            f"{OPPORTUNITIES_URL}{opportunity.id}/requests/", payload, format="json"
        )

    def make_request(self, opportunity=None, sender=None, **kwargs):
        """ساخت مستقیم رکورد درخواست (برای تست‌های سرویس/قید دیتابیس)."""
        opportunity = opportunity or self.opportunity_for_requests()
        sender = sender or self.owner
        defaults = {"message": "پیشنهاد همکاری", "receiver": opportunity.owner}
        defaults.update(kwargs)
        return CollaborationRequest.objects.create(
            opportunity=opportunity, sender=sender, **defaults
        )

    def request_detail_url(self, collaboration_request):
        return f"/api/v1/collaboration/requests/{collaboration_request.id}/"

    def request_action_url(self, collaboration_request, action):
        return f"{self.request_detail_url(collaboration_request)}{action}/"

    def request_action(self, action, collaboration_request, client=None):
        """اجرای cancel/accept/reject روی یک درخواست."""
        client = client if client is not None else self.client
        return client.post(self.request_action_url(collaboration_request, action), {}, format="json")

    def third_client(self):
        """کلاینت احرازشدهٔ کاربر سوم (نه فرستنده و نه گیرندهٔ فرصت‌ها)."""
        user = User.objects.create_user(
            username=f"opp_third_{uuid.uuid4().hex[:8]}", password="TestPass!1234"
        )
        return self.authenticated(user)

    def prepare_request(self, status, **kwargs):
        """درخواست با وضعیت مشخص (accepted/rejected/cancelled) برای تست گذرهای نامعتبر."""
        collaboration_request = self.make_request(**kwargs)
        now = timezone.now()
        updates = {"status": status, "updated_at": now}
        if status in CollaborationRequest.RESPONDED_STATUSES:
            updates["responded_at"] = now
        elif status == CollaborationRequest.Status.CANCELLED:
            updates["cancelled_at"] = now
        CollaborationRequest.objects.filter(pk=collaboration_request.pk).update(**updates)
        collaboration_request.refresh_from_db()
        return collaboration_request
