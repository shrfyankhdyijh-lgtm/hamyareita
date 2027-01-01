"""تست‌های فهرست اعلان‌ها: مالکیت، فیلترها، مرتب‌سازی و صفحه‌بندی (فاز ۶ سند)."""
from django.utils import timezone
from notifications.models import Notification
from notifications.tests.utils import NOTIFICATIONS_URL, NotificationsApiTestCase

DOCUMENTED_FIELDS = {
    "id",
    "kind",
    "kind_label",
    "title",
    "body",
    "payload",
    "is_read",
    "read_at",
    "created_at",
    "actor",
}


class NotificationListTests(NotificationsApiTestCase):
    def test_list_returns_only_own_notifications(self):
        mine = self.make_notification()
        self.make_notification(recipient=self.other, title="اعلان کاربر دیگر")

        response = self.client.get(NOTIFICATIONS_URL)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)
        ids = [row["id"] for row in response.data["results"]]
        self.assertEqual(ids, [mine.id])

    def test_other_user_list_does_not_include_my_notifications(self):
        self.make_notification()
        response = self.client_other.get(NOTIFICATIONS_URL)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["results"], [])

    def test_empty_list_returns_empty_results_not_error(self):
        response = self.client.get(NOTIFICATIONS_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])

    def test_response_fields_match_contract(self):
        self.make_notification()
        response = self.client.get(NOTIFICATIONS_URL)
        row = response.data["results"][0]
        self.assertEqual(set(row.keys()), DOCUMENTED_FIELDS)
        self.assertEqual(row["kind_label"], "درخواست جدید")
        self.assertEqual(row["actor"], {"id": self.actor.id, "display_name": "notif_actor"})
        self.assertFalse(row["is_read"])
        self.assertIsNone(row["read_at"])
        self.assertNotIn("recipient", row)

    def test_actor_is_null_when_there_is_no_actor(self):
        self.make_notification(actor=None)
        response = self.client.get(NOTIFICATIONS_URL)
        self.assertIsNone(response.data["results"][0]["actor"])

    def test_response_contains_no_sensitive_fields(self):
        self.make_notification()
        response = self.client.get(NOTIFICATIONS_URL)
        self.assertNotIn("password", str(response.data))
        self.assertNotIn("eitaa_user_id", str(response.data))

    def test_anonymous_is_rejected_with_403(self):
        self.make_notification()
        response = self.anonymous.get(NOTIFICATIONS_URL)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data["code"], "not_authenticated")

    # ------------------------------------------------------------- فیلترها
    def test_unread_true_filter(self):
        unread = self.make_notification()
        self.make_notification(read_at=timezone.now())
        response = self.client.get(NOTIFICATIONS_URL, {"unread": "true"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([row["id"] for row in response.data["results"]], [unread.id])

    def test_unread_false_filter(self):
        self.make_notification()
        read = self.make_notification(read_at=timezone.now())
        response = self.client.get(NOTIFICATIONS_URL, {"unread": "false"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([row["id"] for row in response.data["results"]], [read.id])

    def test_unread_invalid_value_returns_400_invalid_filter(self):
        response = self.client.get(NOTIFICATIONS_URL, {"unread": "maybe"})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "invalid_filter")
        self.assertIn("unread", response.data["fields"])

    def test_kind_filter_accepts_every_valid_kind(self):
        accepted = self.make_notification(kind=Notification.Kind.REQUEST_ACCEPTED)
        self.make_notification(kind=Notification.Kind.REQUEST_REJECTED)
        response = self.client.get(NOTIFICATIONS_URL, {"kind": "request_accepted"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([row["id"] for row in response.data["results"]], [accepted.id])

    def test_kind_invalid_value_returns_400_invalid_filter(self):
        response = self.client.get(NOTIFICATIONS_URL, {"kind": "something_else"})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "invalid_filter")
        self.assertIn("kind", response.data["fields"])

    def test_filters_cannot_escape_ownership(self):
        """فیلترها فقط روی دادهٔ خود کاربر اعمال می‌شوند، نه دادهٔ دیگران."""
        self.make_notification(recipient=self.other, kind=Notification.Kind.REQUEST_ACCEPTED)
        response = self.client.get(NOTIFICATIONS_URL, {"kind": "request_accepted", "unread": "true"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["results"], [])

    # -------------------------------------------------------- مرتب‌سازی
    def test_default_ordering_is_newest_first(self):
        older = self.make_notification()
        newer = self.make_notification()
        response = self.client.get(NOTIFICATIONS_URL)
        self.assertEqual([row["id"] for row in response.data["results"]], [newer.id, older.id])

    def test_ordering_created_at_ascending(self):
        older = self.make_notification()
        newer = self.make_notification()
        response = self.client.get(NOTIFICATIONS_URL, {"ordering": "created_at"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([row["id"] for row in response.data["results"]], [older.id, newer.id])

    def test_ordering_invalid_value_returns_400_invalid_ordering(self):
        for value in ("title", "-read_at", "recipient", "created_at; DROP TABLE"):
            with self.subTest(ordering=value):
                response = self.client.get(NOTIFICATIONS_URL, {"ordering": value})
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "invalid_ordering")

    # -------------------------------------------------------- صفحه‌بندی
    def test_pagination_structure_and_page_size_cap(self):
        for _ in range(3):
            self.make_notification()
        response = self.client.get(NOTIFICATIONS_URL, {"page_size": 500})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            set(response.data.keys()), {"count", "next", "previous", "results"}
        )
        self.assertEqual(response.data["count"], 3)
        self.assertEqual(len(response.data["results"]), 3)
        self.assertEqual(response.data["next"], None)

        from notifications.api import NotificationPagination

        self.assertEqual(NotificationPagination.max_page_size, 100)
        self.assertEqual(NotificationPagination.page_size, 20)
        self.assertEqual(NotificationPagination.page_size_query_param, "page_size")

    def test_second_page_returns_remaining_items(self):
        created = [self.make_notification() for _ in range(3)]
        response = self.client.get(NOTIFICATIONS_URL, {"page_size": 2, "page": 2})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([row["id"] for row in response.data["results"]], [created[0].id])

    def test_invalid_page_returns_400_invalid_page(self):
        self.make_notification()
        for value in ("abc", "0", "-1", "99"):
            with self.subTest(page=value):
                response = self.client.get(NOTIFICATIONS_URL, {"page": value})
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "invalid_page")
