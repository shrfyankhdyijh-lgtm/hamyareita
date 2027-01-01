"""تست‌های جزئیات، خواندن یک/همه و شمارش خوانده‌نشده‌ها (فاز ۶ سند)."""
from django.utils import timezone
from notifications.models import Notification
from notifications.tests.utils import (
    NOTIFICATIONS_URL,
    READ_ALL_URL,
    UNREAD_COUNT_URL,
    NotificationsApiTestCase,
)


class NotificationDetailTests(NotificationsApiTestCase):
    def test_recipient_can_read_detail(self):
        notification = self.make_notification()
        response = self.client.get(self.detail_url(notification))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["id"], notification.id)
        self.assertEqual(response.data["kind"], Notification.Kind.REQUEST_CREATED)

    def test_other_user_gets_404_on_detail(self):
        notification = self.make_notification()
        response = self.client_other.get(self.detail_url(notification))
        self.assertEqual(response.status_code, 404, response.data)
        self.assertEqual(response.data["code"], "not_found")

    def test_third_user_gets_404_on_detail(self):
        notification = self.make_notification()
        response = self.third_client().get(self.detail_url(notification))
        self.assertEqual(response.status_code, 404, response.data)

    def test_anonymous_gets_403_on_detail(self):
        notification = self.make_notification()
        response = self.anonymous.get(self.detail_url(notification))
        self.assertEqual(response.status_code, 403, response.data)

    def test_missing_notification_is_404(self):
        response = self.client.get(f"{NOTIFICATIONS_URL}999999/")
        self.assertEqual(response.status_code, 404, response.data)
        self.assertEqual(response.data["code"], "not_found")

    def test_detail_does_not_leak_other_users_notification_content(self):
        notification = self.make_notification(title="راز کاربر دیگر")
        response = self.client_other.get(self.detail_url(notification))
        self.assertNotIn("راز کاربر دیگر", str(response.data))


class NotificationReadTests(NotificationsApiTestCase):
    def test_recipient_can_mark_as_read(self):
        notification = self.make_notification()
        response = self.client.post(self.read_url(notification), {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["is_read"])
        self.assertIsNotNone(response.data["read_at"])
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_read_is_idempotent_and_keeps_read_at(self):
        notification = self.make_notification()
        first = self.client.post(self.read_url(notification), {}, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        second = self.client.post(self.read_url(notification), {}, format="json")
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(first.data["read_at"], second.data["read_at"])

    def test_other_user_cannot_mark_my_notification_as_read(self):
        notification = self.make_notification()
        response = self.client_other.post(self.read_url(notification), {}, format="json")
        self.assertEqual(response.status_code, 404, response.data)
        notification.refresh_from_db()
        self.assertIsNone(notification.read_at)

    def test_anonymous_cannot_mark_as_read(self):
        notification = self.make_notification()
        response = self.anonymous.post(self.read_url(notification), {}, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        notification.refresh_from_db()
        self.assertIsNone(notification.read_at)

    def test_read_rejects_any_body_field(self):
        notification = self.make_notification()
        response = self.client.post(
            self.read_url(notification), {"read_at": "2020-01-01T00:00:00Z"}, format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "validation_error")
        notification.refresh_from_db()
        self.assertIsNone(notification.read_at)

    def test_read_all_marks_every_unread_notification_of_the_user(self):
        self.make_notification()
        self.make_notification()
        self.make_notification(recipient=self.other)
        response = self.client.post(READ_ALL_URL, {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, {"updated": 2})
        self.assertEqual(
            Notification.objects.filter(recipient=self.recipient, read_at__isnull=True).count(), 0
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.other, read_at__isnull=True).count(), 1
        )

    def test_read_all_returns_zero_when_nothing_is_unread(self):
        response = self.client.post(READ_ALL_URL, {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, {"updated": 0})

    def test_read_all_rejects_any_body_field(self):
        self.make_notification()
        response = self.client.post(READ_ALL_URL, {"all": True}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "validation_error")
        self.assertEqual(
            Notification.objects.filter(recipient=self.recipient, read_at__isnull=True).count(), 1
        )

    def test_read_all_requires_authentication(self):
        response = self.anonymous.post(READ_ALL_URL, {}, format="json")
        self.assertEqual(response.status_code, 403, response.data)

    def test_unread_count_endpoint(self):
        self.make_notification()
        self.make_notification()
        self.make_notification(read_at=timezone.now())
        self.make_notification(recipient=self.other)
        response = self.client.get(UNREAD_COUNT_URL)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, {"unread": 2})

    def test_unread_count_is_zero_when_empty(self):
        response = self.client.get(UNREAD_COUNT_URL)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, {"unread": 0})

    def test_unread_count_requires_authentication(self):
        response = self.anonymous.get(UNREAD_COUNT_URL)
        self.assertEqual(response.status_code, 403, response.data)

    def test_unread_count_drops_after_reading(self):
        notification = self.make_notification()
        self.assertEqual(self.client.get(UNREAD_COUNT_URL).data, {"unread": 1})
        self.client.post(self.read_url(notification), {}, format="json")
        self.assertEqual(self.client.get(UNREAD_COUNT_URL).data, {"unread": 0})

    def test_there_is_no_create_or_delete_route(self):
        """اعلان هیچ مسیر کاربری برای ساخت/حذف ندارد (فقط سرویس داخلی)."""
        self.assertEqual(self.client.post(NOTIFICATIONS_URL, {}, format="json").status_code, 405)
        notification = self.make_notification()
        self.assertEqual(self.client.delete(self.detail_url(notification)).status_code, 405)
