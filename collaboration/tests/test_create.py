"""تست‌های ایجاد فرصت همکاری: مالکیت، وضعیت اولیه و اعتبارسنجی ورودی."""
from collaboration.models import Opportunity
from collaboration.tests.utils import (
    OPPORTUNITIES_URL,
    CollaborationApiTestCase,
)


class OpportunityCreateTests(CollaborationApiTestCase):
    def test_owner_can_create_draft_opportunity(self):
        response = self.client.post(OPPORTUNITIES_URL, self.payload(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], Opportunity.Status.DRAFT)
        self.assertEqual(response.data["status_label"], "پیش‌نویس")
        self.assertIsNone(response.data["published_at"])
        self.assertEqual(response.data["owner"]["id"], self.owner.id)
        self.assertNotIn("phone", response.data["owner"])
        self.assertTrue(response.data["is_owner"])
        self.assertEqual(response.data["channel"], {"id": self.owner_channel.id, "title": "فروشگاه آریا"})

        opportunity = Opportunity.objects.get(id=response.data["id"])
        self.assertEqual(opportunity.owner_id, self.owner.id)
        self.assertEqual(opportunity.status, Opportunity.Status.DRAFT)
        self.assertIsNone(opportunity.published_at)

    def test_whitespace_is_trimmed_on_create(self):
        response = self.client.post(
            OPPORTUNITIES_URL,
            self.payload(
                title="  تبادل محتوا  ",
                description="  توضیح  ",
                requirements="  شرط  ",
            ),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["title"], "تبادل محتوا")
        self.assertEqual(response.data["description"], "توضیح")
        self.assertEqual(response.data["requirements"], "شرط")

    def test_status_in_body_is_rejected(self):
        response = self.client.post(
            OPPORTUNITIES_URL,
            self.payload(status=Opportunity.Status.PUBLISHED),
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "invalid_status")
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_owner_in_body_is_rejected(self):
        response = self.client.post(
            OPPORTUNITIES_URL, self.payload(owner=self.other.id), format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "owner_not_allowed")
        self.assertIn("owner", response.data["fields"])
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_anonymous_cannot_create(self):
        response = self.anonymous.post(OPPORTUNITIES_URL, self.payload(), format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_channel_of_another_user_is_rejected(self):
        response = self.client.post(
            OPPORTUNITIES_URL, self.payload(channel=self.other_channel.id), format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "channel_not_owned")
        self.assertIn("channel", response.data["fields"])
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_unknown_channel_and_unknown_field_are_rejected(self):
        unknown_channel = self.client.post(
            OPPORTUNITIES_URL, self.payload(channel=999999), format="json"
        )
        self.assertEqual(unknown_channel.status_code, 400, unknown_channel.data)
        self.assertIn("channel", unknown_channel.data["fields"])

        extra_field = self.client.post(
            OPPORTUNITIES_URL, self.payload(is_verified=True), format="json"
        )
        self.assertEqual(extra_field.status_code, 400, extra_field.data)
        self.assertEqual(extra_field.data["code"], "validation_error")
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_required_and_bounded_text_fields(self):
        bad_bodies = [
            {"title": ""},
            {"title": "   "},
            {"title": "ع" * 121},
            {"description": ""},
            {"description": "ط" * 2001},
            {"requirements": "ش" * 1001},
            {"title": None},
        ]
        for overrides in bad_bodies:
            with self.subTest(overrides=list(overrides.keys())):
                body = self.payload()
                body.update(overrides)
                response = self.client.post(OPPORTUNITIES_URL, body, format="json")
                self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_invalid_category_and_type_are_rejected(self):
        for field, value in [
            ("category", "دستهٔ نامعتبر"),
            ("collaboration_type", "نوع نامعتبر"),
        ]:
            with self.subTest(field=field):
                response = self.client.post(
                    OPPORTUNITIES_URL, self.payload(**{field: value}), format="json"
                )
                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn(field, response.data["fields"])
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_max_length_values_are_accepted(self):
        response = self.client.post(
            OPPORTUNITIES_URL,
            self.payload(
                title="ع" * 120,
                description="ط" * 2000,
                requirements="ش" * 1000,
            ),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(len(response.data["title"]), 120)
        self.assertEqual(len(response.data["description"]), 2000)
