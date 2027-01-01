"""تست‌های وضعیت فرصت: انتشار، بایگانی و انتقال‌های نامعتبر."""
from django.utils import timezone

from collaboration.models import Opportunity
from collaboration.tests.utils import CollaborationApiTestCase


class OpportunityStatusTests(CollaborationApiTestCase):
    def test_publish_from_draft_sets_published_at(self):
        opportunity = self.make_opportunity()
        self.assertIsNone(opportunity.published_at)

        response = self.publish(opportunity)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], Opportunity.Status.PUBLISHED)
        self.assertEqual(response.data["status_label"], "منتشرشده")
        self.assertIsNotNone(response.data["published_at"])
        self.assertTrue(response.data["is_owner"])

        opportunity.refresh_from_db()
        self.assertEqual(opportunity.status, Opportunity.Status.PUBLISHED)
        self.assertLess((timezone.now() - opportunity.published_at).total_seconds(), 60)

    def test_archive_from_draft_keeps_published_at_empty(self):
        opportunity = self.make_opportunity()
        response = self.archive(opportunity)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], Opportunity.Status.ARCHIVED)
        self.assertIsNone(response.data["published_at"])

    def test_archive_from_published_keeps_history(self):
        opportunity = self.make_published()
        published_at = opportunity.published_at

        response = self.archive(opportunity)
        self.assertEqual(response.status_code, 200, response.data)
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.status, Opportunity.Status.ARCHIVED)
        self.assertEqual(opportunity.published_at, published_at)

    def test_republish_from_archived_refreshes_published_at(self):
        opportunity = self.make_published()
        first_published_at = opportunity.published_at
        self.archive(opportunity)

        response = self.publish(opportunity)
        self.assertEqual(response.status_code, 200, response.data)
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.status, Opportunity.Status.PUBLISHED)
        self.assertGreaterEqual(opportunity.published_at, first_published_at)

    def test_repeated_publish_is_rejected(self):
        opportunity = self.make_published()
        response = self.publish(opportunity)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "invalid_status_transition")

    def test_repeated_archive_is_rejected(self):
        opportunity = self.make_opportunity()
        self.archive(opportunity)
        response = self.archive(opportunity)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "invalid_status_transition")

    def test_transition_to_draft_is_rejected_on_every_status(self):
        """published → draft و archived → draft در جدول انتقال‌ها وجود ندارند."""
        for prepare in (self.make_published, self.make_archived):
            with self.subTest(prepare=prepare.__name__):
                opportunity = prepare()
                response = self.client.patch(
                    self.detail_url(opportunity),
                    {"status": Opportunity.Status.DRAFT},
                    format="json",
                )
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "invalid_status")
                opportunity.refresh_from_db()
                self.assertNotEqual(opportunity.status, Opportunity.Status.DRAFT)

    def test_status_in_patch_body_is_rejected(self):
        opportunity = self.make_opportunity()
        response = self.client.patch(
            self.detail_url(opportunity),
            {"status": Opportunity.Status.PUBLISHED},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "invalid_status")
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.status, Opportunity.Status.DRAFT)
        self.assertIsNone(opportunity.published_at)

    def test_owner_can_edit_other_fields_without_changing_status(self):
        opportunity = self.make_opportunity()
        response = self.client.patch(
            self.detail_url(opportunity), {"title": "  عنوان ویرایش‌شده  "}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["title"], "عنوان ویرایش‌شده")
        self.assertEqual(response.data["status"], Opportunity.Status.DRAFT)
        self.assertIsNone(response.data["published_at"])

    def test_owner_field_cannot_be_changed_via_patch(self):
        opportunity = self.make_opportunity()
        response = self.client.patch(
            self.detail_url(opportunity), {"owner": self.other.id}, format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "owner_not_allowed")
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.owner_id, self.owner.id)

    def test_other_user_cannot_publish_or_archive(self):
        opportunity = self.make_opportunity()
        self.assertEqual(self.publish(opportunity, client=self.client_other).status_code, 404)
        self.assertEqual(self.archive(opportunity, client=self.client_other).status_code, 404)
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.status, Opportunity.Status.DRAFT)

    def test_anonymous_cannot_publish_or_archive(self):
        opportunity = self.make_opportunity()
        for action_name in ("publish", "archive"):
            with self.subTest(action=action_name):
                response = self.anonymous.post(
                    f"{self.detail_url(opportunity)}{action_name}/", {}, format="json"
                )
                self.assertEqual(response.status_code, 403, response.data)
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.status, Opportunity.Status.DRAFT)
