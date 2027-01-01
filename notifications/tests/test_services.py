"""تست‌های سرویس اعلان (`notifications.services`) — idempotency و نگهبان‌ها."""
from unittest import mock

from django.db import transaction
from django.test import TestCase
from django.utils import timezone

from notifications import services
from notifications.models import Notification
from notifications.tests.utils import NotificationsApiTestCase


class NotifyServiceTests(NotificationsApiTestCase):
    def test_notify_creates_a_notification(self):
        created = services.notify(
            recipient=self.recipient,
            actor=self.actor,
            kind=Notification.Kind.REQUEST_CREATED,
            title="درخواست همکاری جدید",
            body="متن اعلان",
            payload={"request_id": 7},
            dedupe_key="collab_request:7:request_created",
        )
        self.assertIsNotNone(created.pk)
        self.assertEqual(created.recipient, self.recipient)
        self.assertEqual(created.actor, self.actor)
        self.assertEqual(created.payload, {"request_id": 7})
        self.assertIsNone(created.read_at)
        self.assertEqual(Notification.objects.count(), 1)

    def test_notify_is_idempotent_for_the_same_dedupe_key(self):
        first = services.notify(
            recipient=self.recipient,
            actor=self.actor,
            kind=Notification.Kind.REQUEST_CREATED,
            title="عنوان اول",
            dedupe_key="collab_request:9:request_created",
        )
        second = services.notify(
            recipient=self.recipient,
            actor=self.actor,
            kind=Notification.Kind.REQUEST_CREATED,
            title="عنوان دوم",
            dedupe_key="collab_request:9:request_created",
        )
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(Notification.objects.get().title, "عنوان اول")

    def test_notify_skips_when_recipient_is_the_actor(self):
        result = services.notify(
            recipient=self.recipient,
            actor=self.recipient,
            kind=Notification.Kind.REQUEST_CREATED,
            title="برای خودم",
            dedupe_key="collab_request:10:request_created",
        )
        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)

    def test_notify_skips_when_recipient_is_none(self):
        result = services.notify(
            recipient=None,
            actor=self.actor,
            kind=Notification.Kind.REQUEST_CREATED,
            title="بی‌گیرنده",
            dedupe_key="collab_request:11:request_created",
        )
        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)

    def test_notify_clips_title_and_body_to_field_limits(self):
        created = services.notify(
            recipient=self.recipient,
            actor=self.actor,
            kind=Notification.Kind.REQUEST_ACCEPTED,
            title="ع" * 300,
            body="ب" * 900,
            dedupe_key="collab_request:12:request_accepted",
        )
        self.assertEqual(len(created.title), 120)
        self.assertEqual(len(created.body), 500)

    def test_notify_stores_a_copy_of_payload(self):
        payload = {"request_id": 5}
        created = services.notify(
            recipient=self.recipient,
            actor=self.actor,
            kind=Notification.Kind.REQUEST_CREATED,
            title="کپی داده",
            payload=payload,
            dedupe_key="collab_request:5:request_created",
        )
        payload["request_id"] = 999
        created.refresh_from_db()
        self.assertEqual(created.payload, {"request_id": 5})

    def test_dedupe_key_contract(self):
        self.assertEqual(
            services.dedupe_key_for_request(42, Notification.Kind.REQUEST_ACCEPTED),
            "collab_request:42:request_accepted",
        )

    def test_notify_error_propagates_so_the_caller_transaction_rolls_back(self):
        """اگر ساخت اعلان خطا بدهد، تراکنش فراخواننده باید کامل rollback شود."""
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                Notification.objects.create(
                    recipient=self.recipient,
                    kind=Notification.Kind.REQUEST_CREATED,
                    title="قبل از خطا",
                    dedupe_key="test:rollback-probe",
                )
                with mock.patch.object(
                    Notification.objects, "get_or_create", side_effect=RuntimeError("boom")
                ):
                    services.notify(
                        recipient=self.other,
                        actor=self.actor,
                        kind=Notification.Kind.REQUEST_CREATED,
                        title="اعلان خطادار",
                        dedupe_key="test:rollback-probe-2",
                    )
        self.assertEqual(Notification.objects.count(), 0)


class ReadStateServiceTests(NotificationsApiTestCase):
    def test_mark_read_sets_read_at(self):
        notification = self.make_notification()
        updated = services.mark_read(notification)
        self.assertIsNotNone(updated.read_at)
        updated.refresh_from_db()
        self.assertIsNotNone(updated.read_at)

    def test_mark_read_is_idempotent(self):
        notification = self.make_notification()
        first = services.mark_read(notification)
        first_read_at = first.read_at
        second = services.mark_read(first)
        self.assertEqual(second.read_at, first_read_at)

    def test_mark_all_read_returns_number_of_updated_rows(self):
        self.make_notification()
        self.make_notification()
        self.make_notification(recipient=self.other)
        self.assertEqual(services.mark_all_read(self.recipient), 2)
        self.assertEqual(
            Notification.objects.filter(recipient=self.recipient, read_at__isnull=True).count(), 0
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.other, read_at__isnull=True).count(), 1
        )

    def test_mark_all_read_returns_zero_when_nothing_unread(self):
        self.assertEqual(services.mark_all_read(self.recipient), 0)
        self.make_notification(read_at=timezone.now())
        self.assertEqual(services.mark_all_read(self.recipient), 0)

    def test_unread_count_only_counts_the_given_user(self):
        self.make_notification()
        self.make_notification(read_at=timezone.now())
        self.make_notification(recipient=self.other)
        self.assertEqual(services.unread_count(self.recipient), 1)
        self.assertEqual(services.unread_count(self.other), 1)
