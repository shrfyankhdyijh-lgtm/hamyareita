"""تست‌های لغو/پذیرش/رد درخواست همکاری و رفتار «برندهٔ اول» در عملیات هم‌زمان."""
import uuid

from django.contrib.auth import get_user_model

from collaboration import services
from collaboration.models import CollaborationRequest
from collaboration.tests.utils import CollaborationApiTestCase
from core.api import ApiError

User = get_user_model()

REQUEST_DOCUMENTED_FIELDS = {
    "id",
    "status",
    "status_label",
    "message",
    "created_at",
    "responded_at",
    "cancelled_at",
    "opportunity",
    "sender",
    "receiver",
    "role",
    "is_owner",
}


class CancelRequestTests(CollaborationApiTestCase):
    def test_sender_can_cancel_pending_request(self):
        collaboration_request = self.make_request()
        response = self.request_action("cancel", collaboration_request)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], CollaborationRequest.Status.CANCELLED)
        self.assertEqual(response.data["status_label"], "لغوشده")
        self.assertEqual(response.data["role"], "sender")

        collaboration_request.refresh_from_db()
        self.assertEqual(collaboration_request.status, CollaborationRequest.Status.CANCELLED)
        self.assertIsNotNone(collaboration_request.cancelled_at)
        self.assertIsNone(collaboration_request.responded_at)

    def test_receiver_and_third_user_get_404(self):
        collaboration_request = self.make_request()
        self.assertEqual(
            self.request_action("cancel", collaboration_request, client=self.client_other).status_code,
            404,
        )
        self.assertEqual(
            self.request_action("cancel", collaboration_request, client=self.third_client()).status_code,
            404,
        )
        collaboration_request.refresh_from_db()
        self.assertEqual(collaboration_request.status, CollaborationRequest.Status.PENDING)

    def test_anonymous_cancel_is_rejected(self):
        collaboration_request = self.make_request()
        response = self.request_action("cancel", collaboration_request, client=self.anonymous)
        self.assertEqual(response.status_code, 403, response.data)

    def test_cancel_is_only_valid_from_pending(self):
        for prepare in ("accepted", "rejected", "cancelled"):
            with self.subTest(previous=prepare):
                collaboration_request = self.prepare_request(prepare)
                response = self.request_action("cancel", collaboration_request)
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "invalid_status_transition")

    def test_service_re_reads_row_under_lock_so_second_writer_loses(self):
        """
        شبیه‌سازی مستقیم سرویس برای عملیات هم‌زمان (بدون Thread؛ SQLite قفل فایل
        دارد): ثبت‌کنندهٔ دوم با «رکورد کهنه» باید ۴۰۰ بگیرد، نه به‌روزرسانی گم‌شده.
        """
        collaboration_request = self.make_request()
        stale_snapshot = CollaborationRequest.objects.get(pk=collaboration_request.pk)
        self.assertEqual(stale_snapshot.status, CollaborationRequest.Status.PENDING)

        accepted = self.request_action("accept", collaboration_request, client=self.client_other)
        self.assertEqual(accepted.status_code, 200, accepted.data)

        with self.assertRaises(ApiError) as context:
            services.respond_to_request(
                request_id=stale_snapshot.pk, target=CollaborationRequest.Status.REJECTED
            )
        self.assertEqual(context.exception.error_code, "invalid_status_transition")

        collaboration_request.refresh_from_db()
        self.assertEqual(collaboration_request.status, CollaborationRequest.Status.ACCEPTED)
        self.assertEqual(
            CollaborationRequest.objects.filter(
                status=CollaborationRequest.Status.PENDING
            ).count(),
            0,
        )


class AcceptRejectTests(CollaborationApiTestCase):
    def test_receiver_can_accept(self):
        collaboration_request = self.make_request()
        response = self.request_action("accept", collaboration_request, client=self.client_other)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], CollaborationRequest.Status.ACCEPTED)
        self.assertEqual(response.data["status_label"], "پذیرفته‌شده")
        self.assertEqual(response.data["role"], "receiver")
        self.assertTrue(response.data["is_owner"])
        self.assertIsNotNone(response.data["responded_at"])

        collaboration_request.refresh_from_db()
        self.assertIsNotNone(collaboration_request.responded_at)
        self.assertIsNone(collaboration_request.cancelled_at)

    def test_receiver_can_reject(self):
        collaboration_request = self.make_request()
        response = self.request_action("reject", collaboration_request, client=self.client_other)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], CollaborationRequest.Status.REJECTED)
        self.assertEqual(response.data["status_label"], "ردشده")
        collaboration_request.refresh_from_db()
        self.assertIsNotNone(collaboration_request.responded_at)

    def test_sender_and_third_user_get_404(self):
        collaboration_request = self.make_request()
        for action in ("accept", "reject"):
            with self.subTest(action=action):
                self.assertEqual(self.request_action(action, collaboration_request).status_code, 404)
                self.assertEqual(
                    self.request_action(
                        action, collaboration_request, client=self.third_client()
                    ).status_code,
                    404,
                )
        collaboration_request.refresh_from_db()
        self.assertEqual(collaboration_request.status, CollaborationRequest.Status.PENDING)

    def test_anonymous_accept_and_reject_are_rejected(self):
        collaboration_request = self.make_request()
        for action in ("accept", "reject"):
            with self.subTest(action=action):
                response = self.request_action(action, collaboration_request, client=self.anonymous)
                self.assertEqual(response.status_code, 403, response.data)

    def test_status_in_body_is_not_accepted(self):
        collaboration_request = self.make_request()
        response = self.client_other.post(
            self.request_action_url(collaboration_request, "accept"),
            {"status": CollaborationRequest.Status.PENDING},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        collaboration_request.refresh_from_db()
        self.assertEqual(collaboration_request.status, CollaborationRequest.Status.PENDING)

    def test_accept_and_reject_are_only_valid_from_pending(self):
        for action, previous in [
            ("accept", "accepted"),
            ("accept", "rejected"),
            ("accept", "cancelled"),
            ("reject", "accepted"),
            ("reject", "rejected"),
            ("reject", "cancelled"),
        ]:
            with self.subTest(action=action, previous=previous):
                collaboration_request = self.prepare_request(previous)
                response = self.request_action(action, collaboration_request, client=self.client_other)
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "invalid_status_transition")

    def test_repeated_accept_does_not_update_gone_row(self):
        collaboration_request = self.make_request()
        first = self.request_action("accept", collaboration_request, client=self.client_other)
        self.assertEqual(first.status_code, 200)
        second = self.request_action("accept", collaboration_request, client=self.client_other)
        self.assertEqual(second.status_code, 400, second.data)
        self.assertEqual(second.data["code"], "invalid_status_transition")

    def test_action_requires_post(self):
        collaboration_request = self.make_request()
        for action in ("cancel", "accept", "reject"):
            with self.subTest(action=action):
                response = self.client_other.get(
                    self.request_action_url(collaboration_request, action)
                )
                self.assertEqual(response.status_code, 405, response.data)

    def test_accept_means_initial_agreement_only(self):
        """
        پذیرش فقط موافقت اولیه است؛ پاسخ هیچ فیلد تضمین‌کنندهٔ اجرای تبلیغ ندارد
        و شکل پاسخ دقیقاً همان فیلدهای مستندشده است.
        """
        collaboration_request = self.make_request()
        response = self.request_action("accept", collaboration_request, client=self.client_other)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data.keys()), REQUEST_DOCUMENTED_FIELDS)
        for forbidden in ("guarantee", "ad_commitment", "contract", "promised_at"):
            self.assertNotIn(forbidden, response.data)
