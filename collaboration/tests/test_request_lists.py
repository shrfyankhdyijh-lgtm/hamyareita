"""تست‌های فهرست received/sent، جزئیات، فیلتر/مرتب‌سازی و صفحه‌بندی درخواست‌ها."""
import uuid

from django.contrib.auth import get_user_model
from django.utils import timezone

from collaboration.models import CollaborationRequest, Opportunity
from collaboration.tests.utils import (
    REQUEST_MESSAGE,
    REQUESTS_RECEIVED_URL,
    REQUESTS_SENT_URL,
    CollaborationApiTestCase,
)

User = get_user_model()


class RequestListTests(CollaborationApiTestCase):
    def test_received_only_returns_requests_addressed_to_me(self):
        received = self.make_request()  # sender=A (self.owner)، receiver=B (self.other)
        sent_by_me = self.make_request(
            opportunity=self.make_published(owner=self.other, title="فرصت الف"),
            sender=self.owner,
        )
        foreign = self.make_request(
            opportunity=self.make_published(owner=self.owner, title="فرصت ب"),
            sender=self.other,
        )

        response = self.client_other.get(REQUESTS_RECEIVED_URL)
        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(len(ids), 2)
        self.assertIn(received.id, ids)
        self.assertIn(sent_by_me.id, ids)
        self.assertNotIn(foreign.id, ids)
        self.assertFalse(any(row["role"] != "receiver" for row in response.data["results"]))

    def test_sent_only_returns_my_own_requests(self):
        mine = self.make_request()
        foreign = self.make_request(
            opportunity=self.make_published(owner=self.owner, title="فرصت ب"),
            sender=self.other,
        )

        response = self.client.get(REQUESTS_SENT_URL)
        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(ids, {mine.id})
        self.assertNotIn(foreign.id, ids)
        self.assertTrue(all(row["role"] == "sender" for row in response.data["results"]))

    def test_lists_use_the_standard_pagination_envelope(self):
        self.make_request()
        for url in (REQUESTS_RECEIVED_URL, REQUESTS_SENT_URL):
            with self.subTest(url=url):
                client = self.client_other if url == REQUESTS_RECEIVED_URL else self.client
                response = client.get(url)
                self.assertEqual(
                    set(response.data.keys()), {"count", "next", "previous", "results"}
                )

    def test_lists_never_leak_other_users_messages(self):
        self.make_request(message="پیام محرمانهٔ الف")
        third = self.third_client()
        for url in (REQUESTS_RECEIVED_URL, REQUESTS_SENT_URL):
            with self.subTest(url=url):
                response = third.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["count"], 0)
                self.assertEqual(response.data["results"], [])
                self.assertNotIn("پیام محرمانهٔ الف", str(response.data))

    def test_lists_require_authentication(self):
        self.make_request()
        for url in (REQUESTS_RECEIVED_URL, REQUESTS_SENT_URL):
            with self.subTest(url=url):
                response = self.anonymous.get(url)
                self.assertEqual(response.status_code, 403, response.data)

    def test_status_filter_and_invalid_value(self):
        pending = self.make_request()
        rejected = self.make_request(
            opportunity=self.make_published(owner=self.owner, title="فرصت ب"),
            status=CollaborationRequest.Status.REJECTED,
        )

        accepted_filter = self.client_other.get(
            REQUESTS_RECEIVED_URL, {"status": CollaborationRequest.Status.ACCEPTED}
        )
        self.assertEqual(accepted_filter.data["count"], 0)

        pending_filter = self.client_other.get(
            REQUESTS_RECEIVED_URL, {"status": CollaborationRequest.Status.PENDING}
        )
        self.assertEqual([row["id"] for row in pending_filter.data["results"]], [pending.id])

        self.assertEqual(
            self.client.get(
                REQUESTS_SENT_URL, {"status": CollaborationRequest.Status.REJECTED}
            ).data["count"],
            1,
        )
        invalid = self.client.get(REQUESTS_SENT_URL, {"status": "پذیرفته"})
        self.assertEqual(invalid.status_code, 400, invalid.data)
        self.assertEqual(invalid.data["code"], "invalid_status_filter")
        self.assertEqual(rejected.status, CollaborationRequest.Status.REJECTED)

    def test_ordering_whitelist(self):
        first = self.make_request()
        second = self.make_request(
            opportunity=self.make_published(owner=self.other, title="فرصت ب")
        )
        ascending = self.client.get(REQUESTS_SENT_URL, {"ordering": "created_at"})
        self.assertEqual(
            [row["id"] for row in ascending.data["results"]], [first.id, second.id]
        )

        invalid = self.client.get(REQUESTS_SENT_URL, {"ordering": "status"})
        self.assertEqual(invalid.status_code, 400, invalid.data)
        self.assertEqual(invalid.data["code"], "validation_error")
        self.assertIn("ordering", invalid.data["fields"])

    def test_invalid_page_is_400_and_page_size_is_capped(self):
        now = timezone.now()
        CollaborationRequest.objects.bulk_create(
            [
                CollaborationRequest(
                    opportunity=self.make_opportunity(
                        owner=self.other,
                        title=f"فرصت {index}",
                        status=Opportunity.Status.PUBLISHED,
                        published_at=now,
                    ),
                    sender=self.owner,
                    receiver=self.other,
                    message=f"پیام {index}",
                    status=CollaborationRequest.Status.REJECTED,
                    responded_at=now,
                )
                for index in range(120)
            ]
        )

        capped = self.client.get(REQUESTS_SENT_URL, {"page_size": 1000})
        self.assertEqual(capped.status_code, 200)
        self.assertEqual(capped.data["count"], 120)
        self.assertEqual(len(capped.data["results"]), 100)

        invalid_page = self.client.get(REQUESTS_SENT_URL, {"page": "abc"})
        self.assertEqual(invalid_page.status_code, 400, invalid_page.data)
        self.assertEqual(invalid_page.data["code"], "invalid_page")


class RequestDetailTests(CollaborationApiTestCase):
    def test_both_parties_can_read_detail_with_their_role(self):
        collaboration_request = self.make_request()

        sender_view = self.client.get(self.request_detail_url(collaboration_request))
        self.assertEqual(sender_view.status_code, 200)
        self.assertEqual(sender_view.data["role"], "sender")
        self.assertFalse(sender_view.data["is_owner"])

        receiver_view = self.client_other.get(self.request_detail_url(collaboration_request))
        self.assertEqual(receiver_view.status_code, 200)
        self.assertEqual(receiver_view.data["role"], "receiver")
        self.assertTrue(receiver_view.data["is_owner"])
        self.assertEqual(receiver_view.data["message"], "پیشنهاد همکاری")
        self.assertEqual(
            set(receiver_view.data["opportunity"].keys()), {"id", "title", "status", "channel"}
        )

    def test_third_user_and_anonymous_get_404_or_auth_error(self):
        collaboration_request = self.make_request()
        self.assertEqual(
            self.third_client().get(self.request_detail_url(collaboration_request)).status_code,
            404,
        )
        response = self.anonymous.get(self.request_detail_url(collaboration_request))
        self.assertEqual(response.status_code, 403, response.data)

    def test_missing_request_is_404(self):
        self.assertEqual(
            self.client.get("/api/v1/collaboration/requests/999999/").status_code, 404
        )
