"""تست‌های رویت‌پذیری: فهرست عمومی، «مال من»، جزئیات و فیلتر/مرتب‌سازی/صفحه‌بندی."""
from django.utils import timezone

from collaboration.models import Opportunity
from collaboration.tests.utils import (
    MINE_URL,
    OPPORTUNITIES_URL,
    CollaborationApiTestCase,
)


class PublicListTests(CollaborationApiTestCase):
    """فهرست عمومی فقط `published` است؛ ناشناس هم می‌تواند بخواند."""

    def test_public_list_shows_only_published(self):
        published = self.make_published(title="فرصت منتشرشده")
        draft = self.make_opportunity(title="فرصت پیش‌نویس")
        archived = self.make_archived(title="فرصت بایگانی")

        response = self.anonymous.get(OPPORTUNITIES_URL)
        self.assertEqual(response.status_code, 200)
        ids = [row["id"] for row in response.data["results"]]
        self.assertEqual(ids, [published.id])
        self.assertNotIn(draft.id, ids)
        self.assertNotIn(archived.id, ids)
        self.assertEqual(response.data["count"], 1)

    def test_list_response_envelope_is_paginated(self):
        self.make_published()
        response = self.client.get(OPPORTUNITIES_URL)
        self.assertEqual(response.status_code, 200)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)

    def test_is_owner_field_is_present_only_for_authenticated_users(self):
        opportunity = self.make_published()
        anonymous = self.anonymous.get(OPPORTUNITIES_URL)
        self.assertNotIn("is_owner", anonymous.data["results"][0])

        mine = self.client.get(OPPORTUNITIES_URL)
        self.assertIn("is_owner", mine.data["results"][0])
        self.assertTrue(mine.data["results"][0]["is_owner"])

        other = self.client_other.get(OPPORTUNITIES_URL)
        self.assertFalse(other.data["results"][0]["is_owner"])

    def test_default_public_ordering_is_newest_published_first(self):
        older = self.make_opportunity(title="قدیمی‌تر")
        newer = self.make_opportunity(title="جدیدتر")
        self.publish(older)
        opportunity = Opportunity.objects.get(id=newer.id)
        opportunity.status = Opportunity.Status.PUBLISHED
        opportunity.published_at = timezone.now()
        opportunity.save(update_fields=["status", "published_at"])

        response = self.client.get(OPPORTUNITIES_URL)
        self.assertEqual([row["id"] for row in response.data["results"]], [newer.id, older.id])


class MineListTests(CollaborationApiTestCase):
    """فهرست «مال من» شامل همهٔ وضعیت‌ها و فقط دارایی خود کاربر."""

    def test_mine_lists_all_statuses_of_the_owner(self):
        draft = self.make_opportunity(title="پیش‌نویس من")
        published = self.make_published(title="منتشرشده من")
        archived = self.make_archived(title="بایگانی من")

        response = self.client.get(MINE_URL)
        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(ids, {draft.id, published.id, archived.id})
        self.assertEqual(response.data["count"], 3)

    def test_mine_never_contains_other_users_data(self):
        own = self.make_opportunity(title="مال من")
        foreign_draft = self.make_opportunity(owner=self.other, title="پیش‌نویس دیگری")
        foreign_published = self.make_published(owner=self.other, title="منتشرشده دیگری")

        response = self.client.get(MINE_URL)
        ids = {row["id"] for row in response.data["results"]}
        self.assertEqual(ids, {own.id})
        self.assertNotIn(foreign_draft.id, ids)
        self.assertNotIn(foreign_published.id, ids)

    def test_mine_requires_authentication(self):
        self.make_opportunity()
        response = self.anonymous.get(MINE_URL)
        self.assertEqual(response.status_code, 403, response.data)

    def test_mine_status_filter_accepts_every_valid_status(self):
        self.make_opportunity(title="پیش‌نویس")
        self.make_archived(title="بایگانی")
        response = self.client.get(MINE_URL, {"status": Opportunity.Status.ARCHIVED})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["status"], Opportunity.Status.ARCHIVED)

    def test_mine_status_filter_rejects_invalid_value(self):
        response = self.client.get(MINE_URL, {"status": "منتشر"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "validation_error")
        self.assertIn("status", response.data["fields"])


class DetailVisibilityTests(CollaborationApiTestCase):
    """جزئیات: published برای همه؛ draft/archived فقط مالک؛ غیر آن ۴۰۴."""

    def test_published_detail_is_visible_to_everyone(self):
        opportunity = self.make_published()
        self.assertEqual(self.anonymous.get(self.detail_url(opportunity)).status_code, 200)
        other_response = self.client_other.get(self.detail_url(opportunity))
        self.assertEqual(other_response.status_code, 200)
        self.assertFalse(other_response.data["is_owner"])

    def test_owner_sees_own_draft_and_archived(self):
        draft = self.make_opportunity()
        archived = self.make_archived()
        for opportunity in (draft, archived):
            with self.subTest(status=opportunity.status):
                response = self.client.get(self.detail_url(opportunity))
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.data["is_owner"])

    def test_other_user_gets_404_for_draft_and_archived(self):
        draft = self.make_opportunity()
        archived = self.make_archived()
        for opportunity in (draft, archived):
            with self.subTest(status=opportunity.status):
                self.assertEqual(
                    self.client_other.get(self.detail_url(opportunity)).status_code, 404
                )

    def test_anonymous_gets_404_for_non_published_detail(self):
        draft = self.make_opportunity()
        archived = self.make_archived()
        for opportunity in (draft, archived):
            with self.subTest(status=opportunity.status):
                self.assertEqual(
                    self.anonymous.get(self.detail_url(opportunity)).status_code, 404
                )


class FilterAndOrderingTests(CollaborationApiTestCase):
    def test_category_type_and_search_filters(self):
        target = self.make_published(
            title="تبادل محتوا در حوزه پوشاک",
            category=Opportunity.Category.STORE,
            collaboration_type=Opportunity.CollaborationType.CONTENT_EXCHANGE,
        )
        self.make_published(
            title="معرفی کانال آموزشی",
            category=Opportunity.Category.TRAINING,
            collaboration_type=Opportunity.CollaborationType.CHANNEL_INTRO,
        )

        by_category = self.client.get(OPPORTUNITIES_URL, {"category": Opportunity.Category.STORE})
        self.assertEqual([row["id"] for row in by_category.data["results"]], [target.id])

        by_type = self.client.get(
            OPPORTUNITIES_URL,
            {"collaboration_type": Opportunity.CollaborationType.CHANNEL_INTRO},
        )
        self.assertEqual(by_type.data["count"], 1)
        self.assertNotEqual(by_type.data["results"][0]["id"], target.id)

        by_title = self.client.get(OPPORTUNITIES_URL, {"q": "پوشاک"})
        self.assertEqual([row["id"] for row in by_title.data["results"]], [target.id])

    def test_search_reaches_description_too(self):
        target = self.make_published(
            title="عنوان بی‌ربط",
            description="دنبال همکاری در حوزه صنایع دستی هستم.",
        )
        response = self.client.get(OPPORTUNITIES_URL, {"q": "صنایع دستی"})
        self.assertEqual([row["id"] for row in response.data["results"]], [target.id])

    def test_channel_filter(self):
        own = self.make_published()
        foreign = self.make_published(owner=self.other)
        response = self.client.get(OPPORTUNITIES_URL, {"channel": foreign.channel_id})
        self.assertEqual([row["id"] for row in response.data["results"]], [foreign.id])
        self.assertNotIn(own.id, [row["id"] for row in response.data["results"]])

    def test_owner_filter_returns_only_published_items_of_that_owner(self):
        published = self.make_published(owner=self.other)
        draft = self.make_opportunity(owner=self.other, title="پیش‌نویس دیگری")

        response = self.anonymous.get(OPPORTUNITIES_URL, {"owner": self.other.id})
        self.assertEqual([row["id"] for row in response.data["results"]], [published.id])
        self.assertNotIn(draft.id, [row["id"] for row in response.data["results"]])

    def test_public_status_filter_must_be_published(self):
        self.make_published()
        for value in (Opportunity.Status.DRAFT, Opportunity.Status.ARCHIVED, "منتشر"):
            with self.subTest(value=value):
                response = self.anonymous.get(OPPORTUNITIES_URL, {"status": value})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.data["code"], "invalid_status_filter")

        allowed = self.anonymous.get(OPPORTUNITIES_URL, {"status": Opportunity.Status.PUBLISHED})
        self.assertEqual(allowed.status_code, 200)

    def test_invalid_filter_values_are_rejected(self):
        cases = [
            {"category": "دستهٔ نامعتبر"},
            {"collaboration_type": "نوع نامعتبر"},
            {"channel": "الف"},
            {"owner": "ب"},
            {"ordering": "total_price"},
        ]
        for params in cases:
            with self.subTest(params=params):
                response = self.client.get(OPPORTUNITIES_URL, params)
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "validation_error")

    def test_ordering_whitelist_works(self):
        first = self.make_published(title="الف فرصت")
        second = self.make_published(title="ب فرصت")
        sorted_response = self.client.get(OPPORTUNITIES_URL, {"ordering": "title"})
        self.assertEqual(
            [row["title"] for row in sorted_response.data["results"]],
            ["الف فرصت", "ب فرصت"],
        )
        self.assertEqual({first.id, second.id}, {row["id"] for row in sorted_response.data["results"]})

        created_response = self.client.get(OPPORTUNITIES_URL, {"ordering": "created_at"})
        self.assertEqual(
            [row["id"] for row in created_response.data["results"]], [first.id, second.id]
        )


class PaginationTests(CollaborationApiTestCase):
    def setUp(self):
        super().setUp()
        now = timezone.now()
        Opportunity.objects.bulk_create(
            [
                Opportunity(
                    owner=self.owner,
                    channel=self.owner_channel,
                    title=f"فرصت شمارهٔ {index}",
                    description="توضیح فرصت آزمون برای صفحه‌بندی.",
                    category=Opportunity.Category.OTHER,
                    collaboration_type=Opportunity.CollaborationType.OTHER,
                    status=Opportunity.Status.PUBLISHED,
                    published_at=now,
                )
                for index in range(120)
            ]
        )

    def test_page_size_is_capped_at_one_hundred(self):
        response = self.client.get(OPPORTUNITIES_URL, {"page_size": 1000})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 120)
        self.assertEqual(len(response.data["results"]), 100)

    def test_second_page_returns_remaining_items(self):
        response = self.client.get(OPPORTUNITIES_URL, {"page": 2, "page_size": 100})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 20)
        self.assertIsNotNone(response.data["previous"])

    def test_invalid_page_returns_400(self):
        for value in ("abc", 0, 999):
            with self.subTest(page=value):
                response = self.client.get(OPPORTUNITIES_URL, {"page": value})
                self.assertEqual(response.status_code, 400, response.data)
                self.assertEqual(response.data["code"], "invalid_page")
