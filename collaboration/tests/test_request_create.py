"""تست‌های ثبت درخواست همکاری (POST /api/v1/opportunities/<id>/requests/)."""
from unittest import mock

from collaboration.models import CollaborationRequest
from collaboration.tests.utils import (
    REQUEST_MESSAGE,
    CollaborationApiTestCase,
)


class RequestCreateTests(CollaborationApiTestCase):
    """قواعد ایجاد: فقط فرصت منتشرشده، گیرنده = مالک، و ضدتکرار."""

    def test_sender_can_create_request_for_published_opportunity(self):
        opportunity = self.opportunity_for_requests()
        response = self.post_request(opportunity)
        self.assertEqual(response.status_code, 201, response.data)

        self.assertEqual(response.data["status"], CollaborationRequest.Status.PENDING)
        self.assertEqual(response.data["status_label"], "در انتظار پاسخ")
        self.assertEqual(response.data["message"], REQUEST_MESSAGE)
        self.assertEqual(response.data["role"], "sender")
        self.assertIsNone(response.data["responded_at"])
        self.assertIsNone(response.data["cancelled_at"])
        self.assertEqual(response.data["sender"]["id"], self.owner.id)
        self.assertEqual(response.data["receiver"]["id"], self.other.id)
        self.assertEqual(
            set(response.data["opportunity"].keys()), {"id", "title", "status", "channel"}
        )
        self.assertEqual(response.data["opportunity"]["id"], opportunity.id)
        self.assertEqual(
            response.data["opportunity"]["channel"],
            {"id": self.other_channel.id, "title": "کانال رقیب"},
        )

        created = CollaborationRequest.objects.get(id=response.data["id"])
        self.assertEqual(created.sender_id, self.owner.id)
        self.assertEqual(created.receiver_id, self.other.id)
        self.assertEqual(created.receiver_id, created.opportunity.owner_id)

    def test_no_sensitive_fields_in_request_payload(self):
        opportunity = self.opportunity_for_requests()
        response = self.post_request(opportunity)
        for summary in ("sender", "receiver"):
            self.assertEqual(set(response.data[summary].keys()), {"id", "display_name"})
        self.assertNotIn("phone", str(response.data))
        self.assertNotIn("email", str(response.data))

    def test_message_whitespace_is_trimmed(self):
        opportunity = self.opportunity_for_requests()
        response = self.post_request(opportunity, body={"message": "   سلام   "})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["message"], "سلام")

    def test_anonymous_is_rejected(self):
        opportunity = self.opportunity_for_requests()
        response = self.post_request(opportunity, client=self.anonymous)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(CollaborationRequest.objects.count(), 0)

    def test_non_published_opportunities_are_404(self):
        draft = self.make_opportunity(owner=self.other, title="پیش‌نویس")
        archived = self.make_archived(owner=self.other, title="بایگانی")
        for opportunity in (draft, archived):
            with self.subTest(status=opportunity.status):
                response = self.post_request(opportunity)
                self.assertEqual(response.status_code, 404, response.data)
        self.assertEqual(CollaborationRequest.objects.count(), 0)

    def test_missing_opportunity_is_404(self):
        response = self.client.post(
            "/api/v1/opportunities/999999/requests/",
            {"message": REQUEST_MESSAGE},
            format="json",
        )
        self.assertEqual(response.status_code, 404, response.data)

    def test_owner_cannot_request_own_opportunity(self):
        opportunity = self.make_published(owner=self.owner, title="فرصت خودم")
        response = self.post_request(opportunity, client=self.client)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "cannot_request_own_opportunity")
        self.assertEqual(CollaborationRequest.objects.count(), 0)

    def test_foreign_and_readonly_fields_in_body_are_rejected(self):
        opportunity = self.opportunity_for_requests()
        bodies = [
            {"receiver": self.other.id},
            {"sender": self.other.id},
            {"status": CollaborationRequest.Status.ACCEPTED},
            {"opportunity": opportunity.id},
            {"is_verified": True},
        ]
        for body in bodies:
            with self.subTest(body=list(body.keys())):
                response = self.post_request(opportunity, body=body)
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "validation_error")
        self.assertEqual(CollaborationRequest.objects.count(), 0)

    def test_message_is_required_and_bounded(self):
        opportunity = self.opportunity_for_requests()
        for body in [{"message": ""}, {"message": "   "}, {"message": "ط" * 1001}]:
            with self.subTest(body=body):
                response = self.post_request(opportunity, body=body)
                self.assertEqual(response.status_code, 400, response.data)
                self.assertIn("message", response.data["fields"])

        missing = self.client.post(
            f"/api/v1/opportunities/{opportunity.id}/requests/", {}, format="json"
        )
        self.assertEqual(missing.status_code, 400, missing.data)
        self.assertIn("message", missing.data["fields"])
        self.assertEqual(CollaborationRequest.objects.count(), 0)

    def test_max_length_message_is_accepted(self):
        opportunity = self.opportunity_for_requests()
        response = self.post_request(opportunity, body={"message": "ط" * 1000})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(len(response.data["message"]), 1000)

    def test_duplicate_pending_request_is_conflict(self):
        opportunity = self.opportunity_for_requests()
        first = self.post_request(opportunity)
        self.assertEqual(first.status_code, 201, first.data)

        second = self.post_request(opportunity)
        self.assertEqual(second.status_code, 409, second.data)
        self.assertEqual(second.data["code"], "duplicate_active_request")
        self.assertEqual(CollaborationRequest.objects.count(), 1)

    def test_duplicate_is_conflict_even_when_precheck_is_bypassed(self):
        """مسیر برخورد هم‌زمان: قید دیتابیس → ۴۰۹ (نه ۵۰۰)."""
        opportunity = self.opportunity_for_requests()
        self.make_request(opportunity=opportunity, sender=self.owner)

        with mock.patch("collaboration.services.active_request_exists", return_value=False):
            response = self.post_request(opportunity)

        self.assertEqual(response.status_code, 409, response.data)
        self.assertEqual(response.data["code"], "duplicate_active_request")
        self.assertEqual(CollaborationRequest.objects.count(), 1)

    def test_new_request_is_allowed_after_rejected_or_cancelled(self):
        opportunity = self.opportunity_for_requests()
        first = CollaborationRequest.objects.get(id=self.post_request(opportunity).data["id"])
        rejected = self.request_action("reject", first, client=self.client_other)
        self.assertEqual(rejected.status_code, 200, rejected.data)
        self.assertEqual(self.post_request(opportunity).status_code, 201)

        second = CollaborationRequest.objects.filter(
            status=CollaborationRequest.Status.PENDING
        ).first()
        self.assertEqual(self.request_action("cancel", second).status_code, 200)
        self.assertEqual(self.post_request(opportunity).status_code, 201)
        self.assertEqual(CollaborationRequest.objects.count(), 3)

    def test_create_does_not_leak_draft_opportunity_existence(self):
        """فرصت پیش‌نویس دیگران با ۴۰۴ پاسخ می‌گیرد (کد not_found، بدون افشای وجود)."""
        draft = self.make_opportunity(owner=self.other)
        response = self.post_request(draft)
        self.assertEqual(response.data["code"], "not_found")

        other_draft = self.make_opportunity(owner=self.owner)
        self.assertEqual(
            self.post_request(other_draft, client=self.client_other).status_code, 404
        )
