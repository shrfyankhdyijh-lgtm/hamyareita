"""زیرساخت مشترک تست‌های API فرصت‌های همکاری (فاز ۴ سند)."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from collaboration.models import Opportunity
from core.models import Channel

User = get_user_model()

OPPORTUNITIES_URL = "/api/v1/opportunities/"
MINE_URL = "/api/v1/opportunities/mine/"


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
