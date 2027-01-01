"""تست‌های اپ اشتراک: بارگذاری پلن‌ها و منطق بازهٔ مصرف."""
import datetime
from decimal import Decimal

import jdatetime
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from subscriptions.models import Plan, Subscription
from subscriptions.periods import (
    current_period_start,
    local_midnight,
    next_period_start_for,
    period_end_for,
    period_start_for,
)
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
        """بازهٔ مصرف بر مبنای ماه **شمسی** است، نه اول ماه میلادی."""
        day = datetime.date(2027, 1, 1)  # ۱۴۰۵/۱۰/۱۱
        self.assertEqual(period_start_for(day), datetime.date(2026, 12, 22))  # ۱۴۰۵/۱۰/۰۱
        self.assertEqual(current_period_start(), period_start_for(timezone.localdate()))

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
        """شروع ماه شمسی قبلی نسبت به بازهٔ جاری."""
        return period_start_for(current_period_start() - datetime.timedelta(days=1))


class JalaliPeriodBoundaryTests(TestCase):
    """
    مرزهای بازهٔ مصرف بر مبنای ماه شمسی و ساعت محلی Asia/Tehran.
    تاریخ‌های میلادی معادل با jdatetime محاسبه شده‌اند.
    """

    def test_first_and_last_day_of_month_are_in_same_period(self):
        # ۱۴۰۳/۰۱/۰۱ = 2024-03-20 و ۱۴۰۳/۰۱/۳۱ = 2024-04-19
        first = datetime.date(2024, 3, 20)
        last = datetime.date(2024, 4, 19)
        self.assertEqual(period_start_for(first), first)
        self.assertEqual(period_start_for(last), first)
        self.assertEqual(period_end_for(first), last)

    def test_first_day_of_next_month_starts_a_new_period(self):
        # ۱۴۰۳/۰۲/۰۱ = 2024-04-20
        self.assertEqual(period_start_for(datetime.date(2024, 4, 20)), datetime.date(2024, 4, 20))
        self.assertEqual(
            next_period_start_for(datetime.date(2024, 3, 20)), datetime.date(2024, 4, 20)
        )

    def test_thirty_day_and_thirty_one_day_months(self):
        # ۱۴۰۳/۰۶/۳۱ = 2024-09-21 (ماه ۳۱ روزه) و ۱۴۰۳/۰۷/۰۱ = 2024-09-22
        self.assertEqual(period_end_for(datetime.date(2024, 9, 21)), datetime.date(2024, 9, 21))
        self.assertEqual(period_start_for(datetime.date(2024, 9, 22)), datetime.date(2024, 9, 22))

    def test_esfand_has_thirty_days_in_leap_year(self):
        # ۱۴۰۳ کبیسه است: ۱۴۰۳/۱۲/۳۰ = 2025-03-20 و شروع بازه ۱۴۰۳/۱۲/۰۱ = 2025-02-19
        self.assertTrue(jdatetime.date(1403, 1, 1).isleap())
        start = datetime.date(2025, 2, 19)
        self.assertEqual(period_start_for(datetime.date(2025, 3, 20)), start)
        self.assertEqual(period_end_for(start), datetime.date(2025, 3, 20))
        self.assertEqual(next_period_start_for(start), datetime.date(2025, 3, 21))  # ۱۴۰۴/۰۱/۰۱

    def test_esfand_has_twenty_nine_days_in_non_leap_year(self):
        # ۱۴۰۴ کبیسه نیست: ۱۴۰۴/۱۲/۲۹ = 2026-03-20 و ۱۴۰۴/۱۲/۳۰ وجود ندارد
        self.assertFalse(jdatetime.date(1404, 1, 1).isleap())
        with self.assertRaises(ValueError):
            jdatetime.date(1404, 12, 30)
        start = datetime.date(2026, 2, 20)  # ۱۴۰۴/۱۲/۰۱
        self.assertEqual(period_start_for(datetime.date(2026, 3, 20)), start)
        self.assertEqual(next_period_start_for(start), datetime.date(2026, 3, 21))  # ۱۴۰۵/۰۱/۰۱

    def test_midnight_boundary_uses_project_timezone(self):
        start_dt = local_midnight(datetime.date(2024, 3, 20))
        self.assertTrue(timezone.is_aware(start_dt))
        self.assertEqual(timezone.localtime(start_dt).date(), datetime.date(2024, 3, 20))
        self.assertEqual(timezone.localtime(start_dt).hour, 0)

    def test_local_midnight_is_idempotent_for_local_inputs(self):
        """اگر ورودی از پیش مرز محلی Tehran باشد، تبدیل دوباره شیفت نمی‌دهد."""
        boundary = local_midnight(datetime.date(2024, 3, 20))
        self.assertEqual(local_midnight(boundary), boundary)
        self.assertEqual(local_midnight(local_midnight(boundary)), boundary)
        self.assertEqual(
            timezone.localtime(local_midnight(boundary)).utcoffset(),
            datetime.timedelta(hours=3, minutes=30),
        )

    def test_utc_aware_datetime_snaps_to_tehran_calendar_day(self):
        """
        ورودی آگاه به UTC به «روز محلی Tehran» سقوط می‌کند؛ نه به روز UTC.
        (تهران از ۲۰۲۲ به بعد بدون ساعت تابستانی و با آفست ثابت ‎+03:30 است.)
        """
        # ۲۰۲۴-۰۳-۲۰ ۲۱:۳۰ UTC = ۲۰۲۴-۰۳-۲۱ ۰۱:۰۰ در Tehran → مرز روز ۲۱ مارس
        utc_late_evening = datetime.datetime(2024, 3, 20, 21, 30, tzinfo=datetime.timezone.utc)
        self.assertEqual(timezone.localtime(utc_late_evening).date(), datetime.date(2024, 3, 21))
        self.assertEqual(
            local_midnight(utc_late_evening), local_midnight(datetime.date(2024, 3, 21))
        )
        # همان ماه شمسی است: ۱۴۰۳/۰۱/۰۲ → شروع بازه ۱۴۰۳/۰۱/۰۱ = 2024-03-20
        self.assertEqual(period_start_for(utc_late_evening), datetime.date(2024, 3, 20))

        # ۲۰۲۴-۰۳-۲۰ ۲۰:۰۰ UTC = ۲۰۲۴-۰۳-۲۰ ۲۳:۳۰ در Tehran → همان روز محلی ۲۰ مارس
        utc_early_evening = datetime.datetime(2024, 3, 20, 20, 0, tzinfo=datetime.timezone.utc)
        self.assertEqual(
            local_midnight(utc_early_evening), local_midnight(datetime.date(2024, 3, 20))
        )
