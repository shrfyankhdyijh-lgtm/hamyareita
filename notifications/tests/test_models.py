"""تست‌های مدل `notifications.Notification` (فاز ۶ سند)."""
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from notifications.models import Notification
from notifications.tests.utils import NotificationsApiTestCase


class NotificationModelTests(NotificationsApiTestCase):
    def test_kind_choices_are_stable_codes(self):
        self.assertEqual(
            list(Notification.Kind.values),
            ["request_created", "request_accepted", "request_rejected", "request_cancelled"],
        )

    def test_kind_labels_are_persian(self):
        self.assertEqual(Notification.Kind.REQUEST_CREATED.label, "درخواست جدید")
        self.assertEqual(Notification.Kind.REQUEST_ACCEPTED.label, "درخواست پذیرفته شد")
        self.assertEqual(Notification.Kind.REQUEST_REJECTED.label, "درخواست رد شد")
        self.assertEqual(Notification.Kind.REQUEST_CANCELLED.label, "درخواست لغو شد")

    def test_dedupe_key_is_unique_at_database_level(self):
        self.make_notification(dedupe_key="collab_request:1:request_created")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_notification(dedupe_key="collab_request:1:request_created")

    def test_payload_defaults_to_empty_dict(self):
        field = Notification._meta.get_field("payload")
        self.assertIs(field.default, dict)
        notification = Notification.objects.create(
            recipient=self.recipient,
            kind=Notification.Kind.REQUEST_ACCEPTED,
            title="بدون داده",
            dedupe_key="test:payload-default",
        )
        self.assertEqual(notification.payload, {})

    def test_indexes_are_declared(self):
        index_names = {index.name for index in Notification._meta.indexes}
        self.assertEqual(
            index_names, {"notif_recipient_read_idx", "notif_recipient_created_idx"}
        )

    def test_ordering_is_newest_first(self):
        self.assertEqual(list(Notification._meta.ordering), ["-created_at", "-id"])

    def test_is_read_property_reflects_read_at(self):
        notification = self.make_notification()
        self.assertFalse(notification.is_read)
        notification.read_at = timezone.now()
        self.assertTrue(notification.is_read)

    def test_recipient_related_name_is_notifications(self):
        notification = self.make_notification()
        self.assertEqual(list(self.recipient.notifications.all()), [notification])

    def test_str_returns_kind_label(self):
        notification = self.make_notification(kind=Notification.Kind.REQUEST_REJECTED)
        self.assertIn("درخواست رد شد", str(notification))

    def test_save_does_not_silently_normalise_fields(self):
        """هیچ نرمال‌سازی مخفی در `save()` نیست؛ مقدار ذخیره‌شده همان است که داده شده."""
        notification = self.make_notification(
            title="  عنوان با فاصله  ", body="  متن  ", dedupe_key="test:no-normalise"
        )
        notification.refresh_from_db()
        self.assertEqual(notification.title, "  عنوان با فاصله  ")
        self.assertEqual(notification.body, "  متن  ")

    def test_read_at_is_nullable_and_indexed(self):
        field = Notification._meta.get_field("read_at")
        self.assertTrue(field.null)
        self.assertTrue(field.db_index)

    def test_actor_is_nullable_but_recipient_is_required(self):
        self.assertTrue(Notification._meta.get_field("actor").null)
        self.assertFalse(Notification._meta.get_field("recipient").null)
        notification = self.make_notification(actor=None)
        self.assertIsNone(notification.actor)


class NotificationMigrationTests(NotificationsApiTestCase):
    def test_initial_migration_exists(self):
        from pathlib import Path

        from django.conf import settings

        path = Path(settings.BASE_DIR) / "notifications" / "migrations" / "0001_initial.py"
        self.assertTrue(path.exists())
        content = path.read_text(encoding="utf-8")
        self.assertIn("name='Notification'", content)
        self.assertIn("notif_recipient_read_idx", content)
        self.assertIn("notif_recipient_created_idx", content)

    def test_notification_table_is_created_and_queryable(self):
        Notification.objects.create(
            recipient=self.recipient,
            kind=Notification.Kind.REQUEST_CANCELLED,
            title="آزمون مهاجرت",
            dedupe_key="test:migration-check",
        )
        self.assertEqual(Notification.objects.count(), 1)
