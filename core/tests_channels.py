"""تست‌های فاز ۳ سند: مدل کانال، اعتبارسنجی و ماتریس دسترسی مالکیت."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from core.models import Channel

User = get_user_model()

CHANNELS_URL = "/api/v1/channels/"


class ChannelApiTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username="channel_owner", password="TestPass!1234")
        cls.other = User.objects.create_user(username="channel_other", password="TestPass!1234")

    def setUp(self):
        self.client = self.authenticated(self.owner)
        self.client_other = self.authenticated(self.other)
        self.anonymous = APIClient()

    @staticmethod
    def authenticated(user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def make_channel(self, owner=None, **kwargs):
        payload = {"title": "فروشگاه آریا", "description": "پوشاک و کیف چرم"}
        payload.update(kwargs)
        return Channel.objects.create(owner=owner or self.owner, **payload)

    def detail_url(self, channel):
        return f"{CHANNELS_URL}{channel.id}/"


class ChannelAccessMatrixTests(ChannelApiTestCase):
    """ناشناس ۴۰۳، کاربر دیگر ۴۰۴، مالک ۲۰۰/۲۰۱/۲۰۴ (AC-13)."""

    def test_anonymous_is_rejected_on_every_route(self):
        channel = self.make_channel()
        requests = [
            ("get", CHANNELS_URL),
            ("post", CHANNELS_URL),
            ("get", self.detail_url(channel)),
            ("patch", self.detail_url(channel)),
            ("delete", self.detail_url(channel)),
        ]
        for method, url in requests:
            with self.subTest(method=method, url=url):
                response = getattr(self.anonymous, method)(url, {}, format="json")
                self.assertEqual(response.status_code, 403, response.data)

    def test_owner_can_create_read_update_and_delete(self):
        created = self.client.post(
            CHANNELS_URL, {"title": "  کانال من  ", "description": "معرفی"}, format="json"
        )
        self.assertEqual(created.status_code, 201, created.data)
        channel_id = created.data["id"]
        self.assertEqual(created.data["owner"], self.owner.id)
        self.assertEqual(created.data["title"], "کانال من")  # فاصله‌های اضافی حذف می‌شود
        self.assertTrue(created.data["is_active"])

        detail = self.client.get(f"{CHANNELS_URL}{channel_id}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["title"], "کانال من")

        patched = self.client.patch(
            f"{CHANNELS_URL}{channel_id}/", {"description": "توضیح تازه"}, format="json"
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.data["description"], "توضیح تازه")

        deleted = self.client.delete(f"{CHANNELS_URL}{channel_id}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(Channel.objects.count(), 0)

    def test_owner_field_in_body_is_rejected(self):
        for body in [
            {"title": "کانال", "owner": self.other.id},
            {"title": "کانال", "is_verified": True},
        ]:
            with self.subTest(body=list(body.keys())):
                response = self.client.post(CHANNELS_URL, body, format="json")
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "validation_error")
        self.assertEqual(Channel.objects.count(), 0)

    def test_other_user_gets_404_not_403(self):
        channel = self.make_channel()
        self.assertEqual(self.client_other.get(self.detail_url(channel)).status_code, 404)
        patch = self.client_other.patch(
            self.detail_url(channel), {"title": "دستکاری"}, format="json"
        )
        self.assertEqual(patch.status_code, 404)
        self.assertEqual(self.client_other.delete(self.detail_url(channel)).status_code, 404)

        channel.refresh_from_db()
        self.assertEqual(channel.title, "فروشگاه آریا")
        self.assertEqual(channel.owner_id, self.owner.id)

    def test_list_is_limited_to_own_channels(self):
        self.make_channel(owner=self.owner, title="کانال الف")
        self.make_channel(owner=self.other, title="کانال ب")

        owner_list = self.client.get(CHANNELS_URL)
        self.assertEqual(owner_list.data["count"], 1)
        self.assertEqual(owner_list.data["results"][0]["title"], "کانال الف")

        other_list = self.client_other.get(CHANNELS_URL)
        self.assertEqual(other_list.data["count"], 1)
        self.assertEqual(other_list.data["results"][0]["title"], "کانال ب")

    def test_inactive_channel_is_visible_only_to_its_owner(self):
        channel = self.make_channel(is_active=False)
        self.assertEqual(self.client.get(self.detail_url(channel)).status_code, 200)
        self.assertEqual(self.client_other.get(self.detail_url(channel)).status_code, 404)


class ChannelValidationTests(ChannelApiTestCase):
    def test_title_is_required_and_bounded(self):
        for body in [
            {"title": ""},
            {"title": "   "},
            {"title": "خ" * 121},
            {},
        ]:
            with self.subTest(body=body):
                response = self.client.post(CHANNELS_URL, body, format="json")
                self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(Channel.objects.count(), 0)

    def test_description_is_bounded(self):
        response = self.client.post(
            CHANNELS_URL, {"title": "کانال", "description": "ط" * 281}, format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("description", response.data["fields"])

    def test_max_length_values_are_accepted(self):
        response = self.client.post(
            CHANNELS_URL,
            {"title": "خ" * 120, "description": "ط" * 280},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(len(response.data["title"]), 120)

    def test_empty_eitaa_channel_id_is_stored_as_null(self):
        first = self.make_channel(eitaa_channel_id="")
        second = self.make_channel(title="کانال دوم", eitaa_channel_id="")
        self.assertIsNone(first.eitaa_channel_id)
        self.assertIsNone(second.eitaa_channel_id)

        created = self.client.post(
            CHANNELS_URL, {"title": "کانال سوم", "eitaa_channel_id": "  "}, format="json"
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertIsNone(created.data["eitaa_channel_id"])

    def test_duplicate_eitaa_channel_id_is_rejected(self):
        existing = self.make_channel(eitaa_channel_id="aria-shop")
        response = self.client.post(
            CHANNELS_URL,
            {"title": "کانال تکراری", "eitaa_channel_id": existing.eitaa_channel_id},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("eitaa_channel_id", response.data["fields"])

    def test_filters_and_search_are_owner_scoped(self):
        self.make_channel(title="کانال محرمانه", is_active=False)
        invalid = self.client.get(CHANNELS_URL, {"is_active": "maybe"})
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.data["code"], "validation_error")

        inactive = self.client.get(CHANNELS_URL, {"is_active": "false"})
        self.assertEqual(inactive.data["count"], 1)
        self.assertEqual(self.client.get(CHANNELS_URL, {"is_active": "true"}).data["count"], 0)

        hit = self.client.get(CHANNELS_URL, {"q": "محرمانه"})
        self.assertEqual(hit.data["count"], 1)
        miss = self.client_other.get(CHANNELS_URL, {"q": "محرمانه"})
        self.assertEqual(miss.data["count"], 0)
        self.assertEqual(miss.data["results"], [])
