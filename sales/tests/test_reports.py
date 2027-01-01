"""تست‌های گزارش: AC-09، AC-10، AC-11 و تجمیع مشتریان."""
from decimal import Decimal

from sales.models import Order
from sales.tests.utils import CUSTOMERS_URL, SUMMARY_URL, SalesApiTestCase


class SummaryTests(SalesApiTestCase):
    def test_revenue_counts_only_completed_orders(self):
        """AC-09: فقط سفارش‌های تکمیل‌شده در مجموع فروش لحاظ شوند."""
        self.make_order(status=Order.Status.NEW, unit_price_snapshot=Decimal("1000"), quantity=1)
        self.make_order(status=Order.Status.PENDING, unit_price_snapshot=Decimal("2000"), quantity=1)
        self.make_order(status=Order.Status.CANCELLED, unit_price_snapshot=Decimal("4000"), quantity=1)
        self.make_order(status=Order.Status.DONE, unit_price_snapshot=Decimal("5000"), quantity=2)

        response = self.client.get(SUMMARY_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["revenue"]["completed_total"], "10000")
        self.assertEqual(response.data["revenue"]["completed_orders"], 1)
        self.assertEqual(response.data["counts"]["done"], 1)
        self.assertEqual(response.data["counts"]["total"], 4)

    def test_bestsellers_use_only_completed_orders(self):
        """AC-10: رتبه‌بندی پرفروش‌ها فقط از سفارش‌های تکمیل‌شده."""
        product = self.make_product(name="پرفروش واقعی")
        self.make_order(
            status=Order.Status.DONE,
            product=product,
            product_name_snapshot="پرفروش واقعی",
            unit_price_snapshot=Decimal("1000"),
            quantity=3,
        )
        self.make_order(
            status=Order.Status.NEW,
            product_name_snapshot="پرحجم ولی لغو‌نشده",
            unit_price_snapshot=Decimal("1000"),
            quantity=50,
        )

        response = self.client.get(SUMMARY_URL)
        names = [row["name"] for row in response.data["bestsellers"]]
        self.assertEqual(names, ["پرفروش واقعی"])
        self.assertEqual(response.data["bestsellers"][0]["quantity"], 3)
        self.assertEqual(response.data["bestsellers"][0]["revenue"], "3000")

    def test_bestsellers_skip_cancelled_orders(self):
        self.make_order(
            status=Order.Status.CANCELLED,
            product_name_snapshot="لغوشده",
            unit_price_snapshot=Decimal("1000"),
            quantity=10,
        )
        response = self.client.get(SUMMARY_URL)
        self.assertEqual(response.data["bestsellers"], [])
        self.assertEqual(response.data["revenue"]["completed_total"], "0")

    def test_empty_summary_has_zero_values(self):
        """AC-11: در نبود داده، پاسخ صفر/خالی و بدون خطا."""
        response = self.client.get(SUMMARY_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["counts"]["total"], 0)
        self.assertEqual(response.data["revenue"]["completed_total"], "0")
        self.assertEqual(response.data["bestsellers"], [])


class CustomerTests(SalesApiTestCase):
    def test_customers_are_aggregated_from_orders(self):
        self.make_order(
            customer_name="سارا",
            phone="09121110000",
            status=Order.Status.DONE,
            unit_price_snapshot=Decimal("1000"),
            quantity=2,
        )
        self.make_order(
            customer_name="سارا",
            phone="09121110000",
            status=Order.Status.NEW,
            unit_price_snapshot=Decimal("500"),
            quantity=1,
        )
        self.make_order(customer_name="رضا", phone="09350000000", status=Order.Status.DONE)

        response = self.client.get(CUSTOMERS_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)

        rows = {row["customer_name"]: row for row in response.data["results"]}
        self.assertEqual(rows["سارا"]["orders_count"], 2)
        self.assertEqual(rows["سارا"]["completed_total"], "2000")
        self.assertEqual(rows["رضا"]["orders_count"], 1)

    def test_customers_are_isolated_between_users(self):
        """تجمیع مشتریان فقط از سفارش‌های مالک درخواست‌کننده."""
        self.make_order(customer_name="مشتری الف")
        self.make_order(owner=self.user_b, customer_name="مشتری ب")

        response = self.client.get(CUSTOMERS_URL)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["customer_name"], "مشتری الف")

    def test_customers_empty_state(self):
        response = self.client_b.get(CUSTOMERS_URL)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(response.data["results"], [])
