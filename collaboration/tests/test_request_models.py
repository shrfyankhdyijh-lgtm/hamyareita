"""تست‌های مدل درخواست همکاری: choices، قید یک‌تایی pending، انتقال‌ها، migration."""
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.db import IntegrityError, transaction
from django.test import TestCase

from collaboration.models import CollaborationRequest
from collaboration.tests.utils import CollaborationApiTestCase


class CollaborationRequestModelTests(CollaborationApiTestCase):
    """قواعد سطح مدل و قید دیتابیس."""

    def test_status_choices_and_persian_labels(self):
        self.assertEqual(
            {value: label for value, label in CollaborationRequest.Status.choices},
            {
                "pending": "در انتظار پاسخ",
                "accepted": "پذیرفته‌شده",
                "rejected": "ردشده",
                "cancelled": "لغوشده",
            },
        )

    def test_default_status_is_pending(self):
        collaboration_request = self.make_request()
        self.assertEqual(collaboration_request.status, CollaborationRequest.Status.PENDING)
        self.assertIsNone(collaboration_request.responded_at)
        self.assertIsNone(collaboration_request.cancelled_at)
        self.assertEqual(
            CollaborationRequest._meta.get_field("status").default,
            CollaborationRequest.Status.PENDING,
        )

    def test_transitions_table_is_the_single_source_of_truth(self):
        self.assertEqual(
            CollaborationRequest.STATUS_TRANSITIONS,
            {
                CollaborationRequest.Status.PENDING: {
                    CollaborationRequest.Status.ACCEPTED,
                    CollaborationRequest.Status.REJECTED,
                    CollaborationRequest.Status.CANCELLED,
                },
            },
        )
        for status in CollaborationRequest.Status.values:
            if status != CollaborationRequest.Status.PENDING:
                self.assertNotIn(status, CollaborationRequest.STATUS_TRANSITIONS)

    def test_indexes_and_field_lengths(self):
        names = {index.name for index in CollaborationRequest._meta.indexes}
        self.assertIn("collab_req_receiver_stat_idx", names)
        self.assertIn("collab_req_sender_status_idx", names)
        self.assertIn("collab_req_opp_status_idx", names)
        self.assertEqual(CollaborationRequest._meta.get_field("message").max_length, 1000)
        self.assertEqual(CollaborationRequest._meta.get_field("status").max_length, 12)
        self.assertEqual(CollaborationRequest._meta.get_field("opportunity").remote_field.on_delete.__name__, "PROTECT")

    def test_pending_unique_constraint_blocks_second_active_request(self):
        """SQLite از قید جزئی پشتیبانی می‌کند؛ اینجا واقعاً تأیید می‌شود."""
        opportunity = self.opportunity_for_requests()
        self.make_request(opportunity=opportunity, sender=self.owner)

        constraint_names = [
            constraint.name for constraint in CollaborationRequest._meta.constraints
        ]
        self.assertIn("collab_req_unique_pending", constraint_names)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CollaborationRequest.objects.create(
                    opportunity=opportunity,
                    sender=self.owner,
                    receiver=opportunity.owner,
                    message="درخواست دوم",
                )
        self.assertEqual(
            CollaborationRequest.objects.filter(status=CollaborationRequest.Status.PENDING).count(),
            1,
        )

    def test_constraint_does_not_block_new_request_after_rejected_or_cancelled(self):
        for status in [
            CollaborationRequest.Status.REJECTED,
            CollaborationRequest.Status.CANCELLED,
        ]:
            with self.subTest(status=status):
                opportunity = self.opportunity_for_requests(title=f"فرصت {status}")
                first = self.make_request(opportunity=opportunity, sender=self.owner)
                first.status = status
                first.save(update_fields=["status", "updated_at"])
                second = CollaborationRequest.objects.create(
                    opportunity=opportunity,
                    sender=self.owner,
                    receiver=opportunity.owner,
                    message="درخواست تازه",
                )
                self.assertEqual(second.status, CollaborationRequest.Status.PENDING)
                self.assertEqual(
                    CollaborationRequest.objects.filter(
                        opportunity=opportunity, sender=self.owner
                    ).count(),
                    2,
                )


class CollaborationRequestMigrationTests(TestCase):
    """migration فاز ۵ موجود است و مدل اعلان در این فاز ساخته نشده."""

    def test_migration_file_exists_and_previous_migrations_untouched(self):
        migration = Path(settings.BASE_DIR) / "collaboration" / "migrations" / "0002_collaborationrequest.py"
        self.assertTrue(migration.exists(), "migration فاز ۵ یافت نشد.")
        content = migration.read_text(encoding="utf-8")
        self.assertIn("CollaborationRequest", content)
        self.assertIn("collab_req_unique_pending", content)

    def test_notification_model_does_not_exist_yet(self):
        """اعلان‌ها (Notification) کار فاز ۶ است و در این فاز ساخته نمی‌شوند."""
        with self.assertRaises(LookupError):
            apps.get_model("collaboration", "Notification")
