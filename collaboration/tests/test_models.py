"""تست‌های مدل فرصت همکاری: choices، پیش‌فرض‌ها، جدول انتقال و ایندکس‌ها."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from collaboration.models import Opportunity
from core.models import Channel

User = get_user_model()


class OpportunityModelTests(TestCase):
    """قواعد سطح مدل (بدون API)."""

    def setUp(self):
        self.user = User.objects.create_user(username="model_user", password="TestPass!1234")
        self.channel = Channel.objects.create(title="کانال مدل", owner=self.user)

    def test_status_choices_are_the_stable_whitelist(self):
        self.assertEqual(
            set(Opportunity.Status.values), {"draft", "published", "archived"}
        )
        self.assertEqual(
            {value: label for value, label in Opportunity.Status.choices},
            {
                "draft": "پیش‌نویس",
                "published": "منتشرشده",
                "archived": "بایگانی‌شده",
            },
        )

    def test_category_whitelist_covers_required_persian_labels(self):
        labels = {label for _value, label in Opportunity.Category.choices}
        self.assertEqual(labels, {"آموزشی", "فروشگاهی", "سرگرمی", "خدماتی", "سایر"})

    def test_collaboration_type_whitelist_covers_required_persian_labels(self):
        labels = {label for _value, label in Opportunity.CollaborationType.choices}
        self.assertEqual(labels, {"تبادل محتوا", "تبلیغ متقابل", "معرفی کانال", "سایر"})

    def test_status_transitions_match_documented_rules(self):
        """جدول انتقال‌ها منبع واحد قواعد است (docs/api_collaboration.md)."""
        self.assertEqual(
            Opportunity.STATUS_TRANSITIONS,
            {
                Opportunity.Status.DRAFT: {
                    Opportunity.Status.PUBLISHED,
                    Opportunity.Status.ARCHIVED,
                },
                Opportunity.Status.PUBLISHED: {Opportunity.Status.ARCHIVED},
                Opportunity.Status.ARCHIVED: {Opportunity.Status.PUBLISHED},
            },
        )
        # وضعیت‌های بدون گذر (published → draft و archived → draft) در جدول نیستند
        self.assertNotIn(Opportunity.Status.DRAFT, Opportunity.STATUS_TRANSITIONS[Opportunity.Status.PUBLISHED])
        self.assertNotIn(Opportunity.Status.DRAFT, Opportunity.STATUS_TRANSITIONS[Opportunity.Status.ARCHIVED])

    def test_indexes_and_field_lengths_match_spec(self):
        names = {index.name for index in Opportunity._meta.indexes}
        self.assertIn("collab_opp_status_pub_idx", names)
        self.assertIn("collab_opp_owner_stat_idx", names)

        self.assertEqual(Opportunity._meta.get_field("title").max_length, 120)
        self.assertEqual(Opportunity._meta.get_field("description").max_length, 2000)
        self.assertEqual(Opportunity._meta.get_field("requirements").max_length, 1000)
        self.assertEqual(Opportunity._meta.get_field("category").max_length, 40)
        self.assertEqual(Opportunity._meta.get_field("collaboration_type").max_length, 30)
        self.assertEqual(Opportunity._meta.get_field("status").max_length, 12)
        self.assertEqual(Opportunity._meta.get_field("status").default, Opportunity.Status.DRAFT)
        self.assertTrue(Opportunity._meta.get_field("published_at").null)

    def test_stored_values_are_not_silently_normalized(self):
        """هیچ نرمال‌سازی مخفی در save نیست؛ فقط لایهٔ API فاصله‌ها را strip می‌کند."""
        raw = Opportunity.objects.create(
            owner=self.user,
            channel=self.channel,
            title="  فرصت با فاصله  ",
            description="  توضیح  ",
            category=Opportunity.Category.OTHER,
            collaboration_type=Opportunity.CollaborationType.OTHER,
        )
        raw.refresh_from_db()
        self.assertEqual(raw.title, "  فرصت با فاصله  ")
        self.assertEqual(raw.status, Opportunity.Status.DRAFT)
        self.assertIsNone(raw.published_at)
