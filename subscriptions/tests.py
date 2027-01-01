"""تست‌های اپ اشتراک: بارگذاری پلن‌ها و منطق بازهٔ مصرف."""
import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from subscriptions.models import Plan, Subscription
from subscriptions.periods import current_period_start, period_start_for
from subscriptions.services import get_subscription, usage_snapshot

User = get_user_model()


class PlanSeedTests(TestCase):
    """پلن‌ها با data migration بارگذاری شده‌اند، نه با کد سخت‌کدشده در قالب‌ها."""

    def test_four_plans_are_loaded_with_document_limits(self):
        expected = {
            "free": ("رایگان", 30, 10, 1, 1, False),
            "basic": ("پایه", 200, 100, 1, 1, False),
            "pro": ("حرفه‌ای", 1000, 500, 1, 3, True),
            "max": ("مکس", 5000, 1500, 3, 10, False),
        }
        plans = {plan.code: plan for plan in Plan.objects.all()}
        self.assertEqual(set(plans), set(expected))
        for code, (name, orders, credits, channels, users, featured) in expected.items():
            plan = plans[code]
            self.assertEqual(plan.name, name)
            self.assertEqual(plan.max_orders_per_month, orders)
            self.assertEqual(plan.max_ai_credits_per_month, credits)
            self.assertEqual(plan.max_channels, channels)
            self.assertEqual(plan.max_users, users)
            self.assertEqual(plan.is_featured, featured)
            self.assertEqual(plan.price, Decimal("0"))

    def test_pro_plan_is_marked_as_featured(self):
        self.assertTrue(Plan.objects.get(code=Plan.Code.PRO).is_featured)


class UsagePeriodTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="period_user", password="TestPass!1234")

    def test_period_start_is_first_day_of_month(self):
        day = datetime.date(2027, 3, 18)
        self.assertEqual(period_start_for(day), datetime.date(2027, 3, 1))
        self.assertEqual(current_period_start(), timezone.localdate().replace(day=1))

    def test_subscription_is_created_lazily_on_free_plan(self):
        subscription = get_subscription(self.user)
        self.assertEqual(subscription.plan.code, Plan.Code.FREE)
        self.assertEqual(subscription.usage_period_start, current_period_start())

    def test_refresh_resets_counters_when_period_changes(self):
        subscription = get_subscription(self.user)
        subscription.orders_this_month = 12
        subscription.ai_credits_used = 5
        subscription.usage_period_start = self.previous_start()
        subscription.save()

        changed = subscription.refresh_usage_period()
        self.assertTrue(changed)
        self.assertEqual(subscription.orders_this_month, 0)
        self.assertEqual(subscription.ai_credits_used, 0)
        self.assertEqual(subscription.usage_period_start, current_period_start())

    def test_refresh_is_idempotent_within_same_period(self):
        subscription = get_subscription(self.user)
        subscription.orders_this_month = 3
        subscription.save()
        self.assertFalse(subscription.refresh_usage_period())
        self.assertEqual(subscription.orders_this_month, 3)

    def test_usage_snapshot_shape(self):
        snapshot = usage_snapshot(self.user)
        self.assertEqual(
            set(snapshot.keys()), {"plan", "usage"}
        )
        self.assertEqual(snapshot["usage"]["orders_this_month"], 0)
        self.assertEqual(snapshot["plan"]["code"], "free")

    @staticmethod
    def previous_start():
        first = current_period_start()
        return (first - datetime.timedelta(days=1)).replace(day=1)
