"""
تست‌های اعلان‌های رخدادهای درخواست همکاری (فاز ۶ سند).

چهار رخداد باید دقیقاً یک اعلان با گیرنده/عامل/نوع درست بسازند، در **همان
تراکنش** عملیات اصلی؛ خطاها (گذار نامعتبر، درخواست تکراری، ۴۰۴) هیچ اعلانی
نسازند و شکست ساخت اعلان کل عملیات را rollback کند.
"""
from unittest import mock

from collaboration.models import CollaborationRequest
from collaboration.tests.utils import CollaborationApiTestCase
from notifications.models import Notification


class RequestCreatedNotificationTests(CollaborationApiTestCase):
    def test_create_request_notifies_the_opportunity_owner(self):
        opportunity = self.opportunity_for_requests()
        response = self.post_request(opportunity)
        self.assertEqual(response.status_code, 201, response.data)

        self.assertEqual(Notification.objects.count(), 1)
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.other)  # مالک فرصت
        self.assertEqual(notification.actor, self.owner)  # فرستنده
        self.assertEqual(notification.kind, Notification.Kind.REQUEST_CREATED)
        self.assertIsNone(notification.read_at)

    def test_payload_contains_only_ids_and_status(self):
        opportunity = self.opportunity_for_requests()
        created = self.post_request(opportunity).data
        notification = Notification.objects.get()
        self.assertEqual(
            notification.payload,
            {
                "request_id": created["id"],
                "opportunity_id": opportunity.id,
                "channel_id": opportunity.channel_id,
                "status": CollaborationRequest.Status.PENDING,
            },
        )

    def test_dedupe_key_follows_the_documented_contract(self):
        opportunity = self.opportunity_for_requests()
        created = self.post_request(opportunity).data
        notification = Notification.objects.get()
        self.assertEqual(
            notification.dedupe_key,
            f"collab_request:{created['id']}:request_created",
        )

    def test_body_does_not_contain_the_request_message(self):
        """متن پیام درخواست (ورودی کاربر) هرگز در اعلان ذخیره نمی‌شود."""
        opportunity = self.opportunity_for_requests()
        secret_message = "این پیام محرمانهٔ کاربر است ۰۹۱۲۱۲۳۴۵۶۷"
        self.post_request(opportunity, body={"message": secret_message})
        notification = Notification.objects.get()
        self.assertNotIn(secret_message, notification.body)
        self.assertNotIn(secret_message, notification.title)
        self.assertNotIn("09121234567", str(notification.payload))

    def test_duplicate_request_creates_no_extra_notification(self):
        opportunity = self.opportunity_for_requests()
        self.assertEqual(self.post_request(opportunity).status_code, 201)
        duplicate = self.post_request(opportunity)
        self.assertEqual(duplicate.status_code, 409, duplicate.data)
        self.assertEqual(Notification.objects.count(), 1)

    def test_non_published_opportunity_creates_no_notification(self):
        draft = self.make_opportunity(owner=self.other)
        response = self.post_request(draft)
        self.assertEqual(response.status_code, 404, response.data)
        self.assertEqual(Notification.objects.count(), 0)

    def test_own_opportunity_creates_no_notification(self):
        opportunity = self.make_published(owner=self.owner)
        response = self.post_request(opportunity)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(Notification.objects.count(), 0)

    def test_anonymous_request_creates_no_notification(self):
        opportunity = self.opportunity_for_requests()
        response = self.post_request(opportunity, client=self.anonymous)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(Notification.objects.count(), 0)

    def test_invalid_message_creates_no_notification(self):
        opportunity = self.opportunity_for_requests()
        response = self.post_request(opportunity, body={"message": "   "})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(Notification.objects.count(), 0)

    def test_notification_failure_rolls_back_the_whole_request_creation(self):
        opportunity = self.opportunity_for_requests()
        with mock.patch(
            "notifications.services.notify", side_effect=RuntimeError("notification boom")
        ):
            response = self.post_request(opportunity)
        self.assertEqual(response.status_code, 500, response.data)
        self.assertEqual(CollaborationRequest.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)


class RequestStatusNotificationTests(CollaborationApiTestCase):
    def test_accept_notifies_the_sender(self):
        collaboration_request = self.make_request()
        response = self.request_action("accept", collaboration_request, client=self.client_other)
        self.assertEqual(response.status_code, 200, response.data)

        self.assertEqual(Notification.objects.count(), 1)
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.owner)  # فرستنده
        self.assertEqual(notification.actor, self.other)  # گیرنده/مالک فرصت
        self.assertEqual(notification.kind, Notification.Kind.REQUEST_ACCEPTED)
        self.assertEqual(notification.payload["status"], CollaborationRequest.Status.ACCEPTED)
        self.assertEqual(
            notification.dedupe_key,
            f"collab_request:{collaboration_request.id}:request_accepted",
        )

    def test_reject_notifies_the_sender(self):
        collaboration_request = self.make_request()
        response = self.request_action("reject", collaboration_request, client=self.client_other)
        self.assertEqual(response.status_code, 200, response.data)

        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.owner)
        self.assertEqual(notification.actor, self.other)
        self.assertEqual(notification.kind, Notification.Kind.REQUEST_REJECTED)
        self.assertEqual(notification.payload["status"], CollaborationRequest.Status.REJECTED)

    def test_cancel_notifies_the_receiver(self):
        collaboration_request = self.make_request()
        response = self.request_action("cancel", collaboration_request)
        self.assertEqual(response.status_code, 200, response.data)

        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.other)  # گیرنده = مالک فرصت
        self.assertEqual(notification.actor, self.owner)  # فرستنده
        self.assertEqual(notification.kind, Notification.Kind.REQUEST_CANCELLED)
        self.assertEqual(notification.payload["status"], CollaborationRequest.Status.CANCELLED)

    def test_each_event_creates_exactly_one_notification(self):
        collaboration_request = self.make_request()
        self.request_action("accept", collaboration_request, client=self.client_other)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(Notification.objects.filter(kind="request_accepted").count(), 1)
        self.assertEqual(Notification.objects.filter(kind="request_created").count(), 0)

    def test_invalid_transition_creates_no_notification(self):
        for prepare in ("accepted", "rejected", "cancelled"):
            with self.subTest(prepared=prepare):
                collaboration_request = self.prepare_request(prepare)
                before = Notification.objects.count()
                response = self.request_action(
                    "accept", collaboration_request, client=self.client_other
                )
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(Notification.objects.count(), before)

    def test_unauthorized_action_creates_no_notification(self):
        collaboration_request = self.make_request()
        response = self.request_action("accept", collaboration_request, client=self.client)
        self.assertEqual(response.status_code, 404, response.data)
        self.assertEqual(Notification.objects.count(), 0)

    def test_anonymous_action_creates_no_notification(self):
        collaboration_request = self.make_request()
        response = self.request_action("cancel", collaboration_request, client=self.anonymous)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(Notification.objects.count(), 0)

    def test_missing_request_creates_no_notification(self):
        response = self.client_other.post("/api/v1/collaboration/requests/999999/accept/", {}, format="json")
        self.assertEqual(response.status_code, 404, response.data)
        self.assertEqual(Notification.objects.count(), 0)

    def test_body_field_rejection_creates_no_notification(self):
        collaboration_request = self.make_request()
        response = self.client_other.post(
            self.request_action_url(collaboration_request, "accept"),
            {"status": "accepted"},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(Notification.objects.count(), 0)

    def test_notification_failure_rolls_back_the_status_change(self):
        collaboration_request = self.make_request()
        with mock.patch(
            "notifications.services.notify", side_effect=RuntimeError("notification boom")
        ):
            response = self.request_action(
                "accept", collaboration_request, client=self.client_other
            )
        self.assertEqual(response.status_code, 500, response.data)
        collaboration_request.refresh_from_db()
        self.assertEqual(collaboration_request.status, CollaborationRequest.Status.PENDING)
        self.assertIsNone(collaboration_request.responded_at)
        self.assertEqual(Notification.objects.count(), 0)

    def test_notification_body_mentions_the_opportunity_title_only(self):
        opportunity = self.opportunity_for_requests(title="تبادل محتوا با کانال پوشاک")
        collaboration_request = self.make_request(opportunity=opportunity)
        self.request_action("accept", collaboration_request, client=self.client_other)
        notification = Notification.objects.get()
        self.assertIn("تبادل محتوا با کانال پوشاک", notification.body)
        self.assertNotIn("پیشنهاد همکاری", notification.body)

    def test_self_notification_is_never_created(self):
        """نگهبان تدافعی: اگر گیرنده و عامل یکی باشند، اعلانی ساخته نمی‌شود."""
        from notifications import services

        result = services.notify(
            recipient=self.owner,
            actor=self.owner,
            kind=Notification.Kind.REQUEST_CREATED,
            title="به خودم",
            dedupe_key="collab_request:0:request_created",
        )
        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)
