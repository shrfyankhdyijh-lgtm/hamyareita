"""تست‌های امنیت: دسترسی ناشناس و ایزولاسیون مالکیت (AC-13)."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from sales.tests.utils import CUSTOMERS_URL, ORDERS_URL, PRODUCTS_URL, SUMMARY_URL, SalesApiTestCase

User = get_user_model()


class AnonymousAccessTests(SalesApiTestCase):
    """کاربر ناشناس نباید به هیچ‌کدام از endpointهای این فاز دسترسی داشته باشد."""

    ROUTES = [
        ("get", PRODUCTS_URL),
        ("post", PRODUCTS_URL),
        ("get", ORDERS_URL),
        ("post", ORDERS_URL),
        ("get", CUSTOMERS_URL),
        ("get", SUMMARY_URL),
    ]

    def test_anonymous_is_rejected_everywhere(self):
        anonymous = APIClient()
        for method, url in self.ROUTES:
            with self.subTest(method=method, url=url):
                response = getattr(anonymous, method)(url, {}, format="json")
                self.assertIn(response.status_code, (401, 403))

    def test_anonymous_detail_routes_are_rejected(self):
        product = self.make_product()
        order = self.make_order()
        anonymous = APIClient()
        for url in [
            f"{PRODUCTS_URL}{product.id}/",
            f"{PRODUCTS_URL}{product.id}/toggle/",
            f"{ORDERS_URL}{order.id}/",
            f"{ORDERS_URL}{order.id}/status/",
        ]:
            with self.subTest(url=url):
                response = anonymous.get(url)
                self.assertIn(response.status_code, (401, 403))


class OwnershipIsolationTests(SalesApiTestCase):
    """کاربر ب نباید به داده کاربر الف دسترسی داشته باشد (پاسخ ۴۰۴)."""

    def setUp(self):
        super().setUp()
        self.product_a = self.make_product(owner=self.user_a, name="محصول الف")
        self.order_a = self.make_order(owner=self.user_a, customer_name="سفارش الف")

    def test_other_user_cannot_read_product_or_order(self):
        self.assertEqual(self.client_b.get(f"{PRODUCTS_URL}{self.product_a.id}/").status_code, 404)
        self.assertEqual(self.client_b.get(f"{ORDERS_URL}{self.order_a.id}/").status_code, 404)

    def test_other_user_cannot_modify_product_or_order(self):
        patch = self.client_b.patch(
            f"{PRODUCTS_URL}{self.product_a.id}/", {"name": "دستکاری"}, format="json"
        )
        self.assertEqual(patch.status_code, 404)
        delete = self.client_b.delete(f"{ORDERS_URL}{self.order_a.id}/")
        self.assertEqual(delete.status_code, 404)
        toggle = self.client_b.post(f"{PRODUCTS_URL}{self.product_a.id}/toggle/")
        self.assertEqual(toggle.status_code, 404)
        status = self.client_b.post(
            f"{ORDERS_URL}{self.order_a.id}/status/", {"status": "done"}, format="json"
        )
        self.assertEqual(status.status_code, 404)

        self.product_a.refresh_from_db()
        self.order_a.refresh_from_db()
        self.assertEqual(self.product_a.name, "محصول الف")
        self.assertEqual(self.order_a.status, "new")

    def test_other_user_data_is_not_visible_in_lists(self):
        created = self.client_b.post(ORDERS_URL, self.order_payload(), format="json")
        self.assertEqual(created.status_code, 201)

        response = self.client_b.get(ORDERS_URL)
        self.assertEqual(response.data["count"], 1)
        response_products = self.client_b.get(PRODUCTS_URL)
        self.assertEqual(response_products.data["count"], 0)
        response_summary = self.client_b.get(SUMMARY_URL)
        self.assertEqual(response_summary.data["counts"]["total"], 1)

    def test_order_cannot_reference_other_users_product(self):
        response = self.client_b.post(
            ORDERS_URL,
            self.order_payload(product=self.product_a.id),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "product_not_found")
        self.assertEqual(self.user_b.orders.count(), 0)

    def test_deleting_own_product_does_not_touch_other_user_orders(self):
        product_b = self.make_product(owner=self.user_b, name="محصول ب")
        order_b = self.make_order(
            owner=self.user_b,
            product=product_b,
            product_name_snapshot=product_b.name,
            unit_price_snapshot=product_b.price,
        )
        self.client.delete(f"{PRODUCTS_URL}{self.product_a.id}/")

        order_b.refresh_from_db()
        self.assertEqual(order_b.product_id, product_b.id)
