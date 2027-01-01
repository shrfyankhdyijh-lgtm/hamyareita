"""تست‌های سقف پلن (AC-12)."""
import datetime

from sales.models import Order
from sales.tests.utils import ORDERS_URL, SalesApiTestCase
from subscriptions.models import Plan, Subscription
from subscriptions.periods import current_period_start
from subscriptions.services import count_orders_in_period, get_subscription, period_end_datetime


class PlanLimitTests(SalesApiTestCase):
    def test_free_plan_allows_thirty_orders_and_rejects_the_thirty_first(self):
        """AC-12: سقف سفارش ماهانه در سرور کنترل شود."""
        free = Plan.objects.get(code=Plan.Code.FREE)
        self.assertEqual(free.max_orders_per_month, 30)

        for index in range(free.max_orders_per_month):
            self.make_order(customer_name=f"مشتری {index}")

        response = self.client.post(ORDERS_URL, self.order_payload(), format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "plan_limit_reached")
        self.assertIn("سقف سفارش", response.data["message"])
        self.assertEqual(self.user_a.orders.count(), free.max_orders_per_month)

    def test_counter_resets_when_usage_period_changes(self):
        """AC-12: با عوض‌شدن ماه، شمارنده صفر و سفارش جدید مجاز شود."""
        subscription = get_subscription(self.user_a)
        previous_start = self.previous_period_start()

        for _index in range(30):
            self.make_order()
        self.backdate_orders(Order.objects.filter(owner=self.user_a), previous_start)

        subscription.usage_period_start = previous_start
        subscription.orders_this_month = 30
        subscription.save(update_fields=["usage_period_start", "orders_this_month"])

        response = self.client.post(ORDERS_URL, self.order_payload(), format="json")
        self.assertEqual(response.status_code, 201, response.data)

        subscription.refresh_from_db()
        self.assertEqual(subscription.orders_this_month, 1)
        self.assertEqual(subscription.usage_period_start, current_period_start())

    def test_period_bounds_exclude_first_moment_of_next_jalali_month(self):
        """
        مرز ماه شمسی: سفارش در آخرین لحظهٔ بازهٔ جاری شمرده می‌شود و سفارش در
        نخستین لحظهٔ ماه بعد از بازهٔ جاری بیرون است.
        """
        subscription = get_subscription(self.user_a)
        end_dt = period_end_datetime(subscription)

        self.make_order()
        self.backdate_orders(
            Order.objects.filter(owner=self.user_a), end_dt - datetime.timedelta(seconds=1)
        )
        self.assertEqual(count_orders_in_period(subscription), 1)

        self.backdate_orders(Order.objects.filter(owner=self.user_a), end_dt)
        self.assertEqual(count_orders_in_period(subscription), 0)

    def test_user_without_subscription_is_treated_as_free_plan(self):
        user_c = self.__class__.user_b  # کاربر ب هنوز اشتراکی ندارد
        self.assertFalse(Subscription.objects.filter(user=user_c).exists())

        response = self.client_b.post(ORDERS_URL, self.order_payload(), format="json")
        self.assertEqual(response.status_code, 201, response.data)

        subscription = Subscription.objects.get(user=user_c)
        self.assertEqual(subscription.plan.code, Plan.Code.FREE)
        self.assertEqual(subscription.orders_this_month, 1)

    def test_subscription_counters_are_synced_with_database(self):
        from subscriptions.services import usage_snapshot

        self.make_order()
        self.make_order()
        snapshot = usage_snapshot(self.user_a)
        self.assertEqual(snapshot["usage"]["orders_this_month"], 2)
        self.assertEqual(snapshot["plan"]["max_orders_per_month"], 30)

    def test_manual_orders_outside_api_are_counted(self):
        """شمارش سقف از پایگاه داده است، نه از شمارندهٔ نمایشی."""
        for _index in range(30):
            self.make_order()
        subscription = get_subscription(self.user_a)
        self.assertEqual(subscription.orders_this_month, 0)

        response = self.client.post(ORDERS_URL, self.order_payload(), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "plan_limit_reached")
