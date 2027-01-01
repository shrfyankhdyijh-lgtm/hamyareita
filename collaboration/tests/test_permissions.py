"""ماتریس دسترسی و ایزولاسیون افقی فرصت‌های همکاری (فاز ۴ سند)."""
from collaboration.models import Opportunity
from collaboration.tests.utils import (
    MINE_URL,
    OPPORTUNITIES_URL,
    CollaborationApiTestCase,
)


class AccessMatrixTests(CollaborationApiTestCase):
    """ناشناس ۴۰۳، کاربر دیگر ۴۰۴، مالک ۲۰۰/۲۰۱/۲۰۴."""

    def test_read_routes_are_open_for_published_items(self):
        opportunity = self.make_published()
        self.assertEqual(self.anonymous.get(OPPORTUNITIES_URL).status_code, 200)
        self.assertEqual(self.anonymous.get(self.detail_url(opportunity)).status_code, 200)
        self.assertEqual(self.client_other.get(self.detail_url(opportunity)).status_code, 200)

    def test_anonymous_write_routes_are_rejected(self):
        opportunity = self.make_opportunity()
        requests = [
            ("post", OPPORTUNITIES_URL, {}),
            ("get", MINE_URL, None),
            ("patch", self.detail_url(opportunity), {"title": "دستکاری"}),
            ("delete", self.detail_url(opportunity), None),
            ("post", f"{self.detail_url(opportunity)}publish/", {}),
            ("post", f"{self.detail_url(opportunity)}archive/", {}),
        ]
        for method, url, body in requests:
            with self.subTest(method=method, url=url):
                if body is None:
                    response = getattr(self.anonymous, method)(url)
                else:
                    response = getattr(self.anonymous, method)(url, body, format="json")
                self.assertEqual(response.status_code, 403, response.data)

    def test_other_user_gets_404_on_every_write_route(self):
        opportunity = self.make_opportunity()
        self.assertEqual(
            self.client_other.patch(
                self.detail_url(opportunity), {"title": "دستکاری"}, format="json"
            ).status_code,
            404,
        )
        self.assertEqual(self.client_other.delete(self.detail_url(opportunity)).status_code, 404)
        self.assertEqual(self.publish(opportunity, client=self.client_other).status_code, 404)
        self.assertEqual(self.archive(opportunity, client=self.client_other).status_code, 404)

        opportunity.refresh_from_db()
        self.assertEqual(opportunity.title, "فرصت آزمون")
        self.assertEqual(opportunity.status, Opportunity.Status.DRAFT)

    def test_owner_full_lifecycle(self):
        created = self.client.post(OPPORTUNITIES_URL, self.payload(), format="json")
        self.assertEqual(created.status_code, 201, created.data)
        opportunity = Opportunity.objects.get(id=created.data["id"])

        self.assertEqual(self.client.get(self.detail_url(opportunity)).status_code, 200)
        patched = self.client.patch(
            self.detail_url(opportunity), {"title": "عنوان تازه"}, format="json"
        )
        self.assertEqual(patched.status_code, 200, patched.data)
        self.assertEqual(self.publish(opportunity).status_code, 200)
        self.assertEqual(self.archive(opportunity).status_code, 200)
        self.assertEqual(self.client.delete(self.detail_url(opportunity)).status_code, 204)
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_other_user_cannot_create_with_owner_channel(self):
        response = self.client_other.post(
            OPPORTUNITIES_URL, self.payload(channel=self.owner_channel.id), format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "channel_not_owned")
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_other_user_can_create_own_opportunity(self):
        body = self.payload(channel=self.other_channel.id, title="فرصت کاربر ب")
        response = self.client_other.post(OPPORTUNITIES_URL, body, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["owner"]["id"], self.other.id)
        self.assertEqual(Opportunity.objects.get().owner_id, self.other.id)


class HorizontalIsolationTests(CollaborationApiTestCase):
    """هیچ کاربری نباید فرصت draft/archived دیگری را در هیچ مسیری ببیند."""

    def test_foreign_drafts_do_not_leak_through_any_route(self):
        own = self.make_opportunity(title="پیش‌نویس من")
        foreign_draft = self.make_opportunity(owner=self.other, title="پیش‌نویس دیگری")
        foreign_archived = self.make_archived(owner=self.other, title="بایگانی دیگری")
        foreign_published = self.make_published(owner=self.other, title="منتشرشده دیگری")

        routes = [
            (OPPORTUNITIES_URL, {}),
            (OPPORTUNITIES_URL, {"q": "دیگری"}),
            (OPPORTUNITIES_URL, {"owner": self.other.id}),
            (MINE_URL, {}),
        ]
        for url, params in routes:
            with self.subTest(url=url, params=params):
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, 200)
                leaked = {
                    row["id"]
                    for row in response.data["results"]
                    if row["id"] in (foreign_draft.id, foreign_archived.id)
                }
                self.assertEqual(leaked, set(), response.data)

        # فهرست «مال من» فقط دارایی خود کاربر است
        mine_ids = {row["id"] for row in self.client.get(MINE_URL).data["results"]}
        self.assertEqual(mine_ids, {own.id})

        # منتشرشدهٔ کاربر دیگر در فهرست عمومی دیده می‌شود، اما نه پیش‌نویسش
        public_ids = {
            row["id"] for row in self.anonymous.get(OPPORTUNITIES_URL).data["results"]
        }
        self.assertEqual(public_ids, {foreign_published.id})

    def test_foreign_draft_detail_is_not_readable(self):
        draft = self.make_opportunity(owner=self.other, title="پیش‌نویس محرمانه")
        self.assertEqual(self.client.get(self.detail_url(draft)).status_code, 404)
        self.assertEqual(self.anonymous.get(self.detail_url(draft)).status_code, 404)

    def test_response_never_contains_sensitive_user_fields(self):
        opportunity = self.make_published()
        response = self.client.get(self.detail_url(opportunity))
        self.assertEqual(set(response.data["owner"].keys()), {"id", "display_name"})
        self.assertNotIn("init_data", str(response.data))
        self.assertNotIn("phone", str(response.data["owner"]))
