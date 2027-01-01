"""تست‌های سفارش: AC-05 تا AC-08 و اعتبارسنجی/فیلترها."""
import datetime
from decimal import Decimal

from django.utils import timezone

from sales.models import Order
from sales.tests.utils import ORDERS_URL, SalesApiTestCase


class OrderCreateTests(SalesApiTestCase):
    def test_order_with_product_uses_server_side_snapshot(self):
        """AC-05: قیمت زمان ثبت و مبلغ کل درست ذخیره شوند."""
        product = self.make_product(name="کوله پشتی", price=Decimal("5000"))
        response = self.client.post(
            ORDERS_URL,
            self.order_payload(
                product=product.id,
                quantity=3,
                # مقدار قیمت دستی کلاینت باید نادیده گرفته شود
                unit_price_snapshot="1",
                product_name_snapshot="نام جعلی",
            ),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["product_name_snapshot"], "کوله پشتی")
        self.assertEqual(int(Decimal(response.data["unit_price_snapshot"])), 5000)
        self.assertEqual(int(Decimal(response.data["total_price"])), 15000)

        order = Order.objects.get(pk=response.data["id"])
        self.assertEqual(order.total_price, Decimal("15000"))
        self.assertEqual(order.status, Order.Status.NEW)

    def test_order_without_product_accepts_manual_name_and_price(self):
        """AC-06: سفارش بدون محصول با نام و قیمت دستی ذخیره شود."""
        response = self.client.post(
            ORDERS_URL,
            self.order_payload(
                product_name_snapshot="  سفارش دستی  ",
                unit_price_snapshot="12000",
                quantity=2,
            ),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNone(response.data["product"])
        self.assertEqual(response.data["product_name_snapshot"], "سفارش دستی")
        self.assertEqual(int(Decimal(response.data["total_price"])), 24000)

    def test_order_without_product_requires_name_and_price(self):
        """AC-06: نبود فیلد ضروری → خطای ۴۰۰."""
        response = self.client.post(
            ORDERS_URL,
            self.order_payload(product_name_snapshot="", quantity=1),
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "validation_error")
        self.assertIn("product_name_snapshot", response.data["fields"])

        response = self.client.post(
            ORDERS_URL,
            self.order_payload(product_name_snapshot="کالا", omit=["unit_price_snapshot"]),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("unit_price_snapshot", response.data["fields"])

    def test_product_price_change_does_not_affect_existing_order(self):
        """AC-07: تغییر قیمت محصول، سفارش قدیمی را تغییر ندهد."""
        product = self.make_product(name="جامدادی", price=Decimal("3000"))
        response = self.client.post(
            ORDERS_URL,
            self.order_payload(product=product.id, quantity=2),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        order_id = response.data["id"]

        self.client.patch(
            f"/api/v1/sales/products/{product.id}/", {"price": "9000"}, format="json"
        )

        detail = self.client.get(f"{ORDERS_URL}{order_id}/")
        self.assertEqual(int(Decimal(detail.data["unit_price_snapshot"])), 3000)
        self.assertEqual(int(Decimal(detail.data["total_price"])), 6000)

    def test_changing_order_product_refreshes_snapshot(self):
        """AC-07: با تغییر محصولِ سفارش، snapshot تازه ثبت شود."""
        first = self.make_product(name="محصول یک", price=Decimal("1000"))
        second = self.make_product(name="محصول دو", price=Decimal("4000"))
        order = self.make_order(
            product=first,
            product_name_snapshot=first.name,
            unit_price_snapshot=first.price,
        )
        response = self.client.patch(
            f"{ORDERS_URL}{order.id}/", {"product": second.id}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["product_name_snapshot"], "محصول دو")
        self.assertEqual(int(Decimal(response.data["unit_price_snapshot"])), 4000)

    def test_same_product_price_is_not_overwritten_on_unrelated_patch(self):
        """اگر محصول تغییر نکرده باشد، قیمت ثبت‌شدهٔ سفارش دست‌نخورده می‌ماند."""
        product = self.make_product(name="محصول", price=Decimal("2500"))
        order = self.make_order(
            product=product,
            product_name_snapshot=product.name,
            unit_price_snapshot=Decimal("2000"),
        )
        self.client.patch(
            f"/api/v1/sales/products/{product.id}/", {"price": "7000"}, format="json"
        )
        response = self.client.patch(
            f"{ORDERS_URL}{order.id}/",
            {"product": product.id, "customer_name": "مشتری جدید"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(int(Decimal(response.data["unit_price_snapshot"])), 2000)

    def test_manual_order_patch_recalculates_total(self):
        order = self.make_order(
            product_name_snapshot="کالا", unit_price_snapshot=Decimal("1000"), quantity=1
        )
        response = self.client.patch(
            f"{ORDERS_URL}{order.id}/",
            {"quantity": 4, "unit_price_snapshot": "2500"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(int(Decimal(response.data["total_price"])), 10000)


class OrderStatusTests(SalesApiTestCase):
    def test_status_change_sets_and_clears_completed_at(self):
        """AC-08: وضعیت جدید ذخیره و completed_at درست مدیریت شود."""
        order = self.make_order()
        url = f"{ORDERS_URL}{order.id}/status/"

        response = self.client.post(url, {"status": "done"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.DONE)
        self.assertIsNotNone(order.completed_at)
        self.assertEqual(response.data["status_label"], "تکمیل‌شده")

        response = self.client.post(url, {"status": "new"}, format="json")
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.NEW)
        self.assertIsNone(order.completed_at)

    def test_invalid_status_is_rejected(self):
        """AC-08: وضعیت نامعتبر رد شود."""
        order = self.make_order()
        response = self.client.post(
            f"{ORDERS_URL}{order.id}/status/", {"status": "archived"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "validation_error")
        self.assertIn("status", response.data["fields"])
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.NEW)

    def test_status_cannot_be_changed_through_patch(self):
        order = self.make_order()
        response = self.client.patch(
            f"{ORDERS_URL}{order.id}/", {"status": "done"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.NEW)

    def test_client_cannot_override_total_price(self):
        product = self.make_product(price=Decimal("1000"))
        response = self.client.post(
            ORDERS_URL,
            self.order_payload(product=product.id, quantity=1, total_price="9999999"),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("total_price", response.data["fields"])


class OrderValidationTests(SalesApiTestCase):
    def test_quantity_zero_is_rejected(self):
        response = self.client.post(
            ORDERS_URL, self.order_payload(product_name_snapshot="کالا", quantity=0), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("quantity", response.data["fields"])

    def test_quantity_above_limit_is_rejected(self):
        response = self.client.post(
            ORDERS_URL,
            self.order_payload(product_name_snapshot="کالا", quantity=1001),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("quantity", response.data["fields"])

    def test_non_numeric_quantity_is_rejected(self):
        response = self.client.post(
            ORDERS_URL, self.order_payload(product_name_snapshot="کالا", quantity="دو"), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("quantity", response.data["fields"])

    def test_invalid_phone_is_rejected(self):
        response = self.client.post(
            ORDERS_URL, self.order_payload(product_name_snapshot="کالا", phone="12345"), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("phone", response.data["fields"])

    def test_blank_phone_is_allowed(self):
        response = self.client.post(
            ORDERS_URL, self.order_payload(product_name_snapshot="کالا", phone=""), format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["phone"], "")

    def test_future_order_date_is_rejected(self):
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        response = self.client.post(
            ORDERS_URL,
            self.order_payload(product_name_snapshot="کالا", order_date=tomorrow.isoformat()),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("order_date", response.data["fields"])

    def test_order_date_defaults_to_today(self):
        response = self.client.post(
            ORDERS_URL, self.order_payload(product_name_snapshot="کالا"), format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["order_date"], timezone.localdate().isoformat())


class OrderListTests(SalesApiTestCase):
    def test_empty_list_returns_empty_results(self):
        """AC-11: حالت بدون داده."""
        response = self.client.get(ORDERS_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])
        self.assertEqual(response.data["count"], 0)

    def test_filter_by_status(self):
        self.make_order(customer_name="الف", status=Order.Status.NEW)
        self.make_order(customer_name="ب", status=Order.Status.DONE)
        response = self.client.get(ORDERS_URL, {"status": "done"})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["customer_name"], "ب")

        bad = self.client.get(ORDERS_URL, {"status": "unknown"})
        self.assertEqual(bad.status_code, 400)
        self.assertIn("status", bad.data["fields"])

    def test_filter_by_product(self):
        product = self.make_product()
        self.make_order(product=product, product_name_snapshot=product.name)
        self.make_order(product_name_snapshot="دستی")
        response = self.client.get(ORDERS_URL, {"product": product.id})
        self.assertEqual(response.data["count"], 1)

        bad = self.client.get(ORDERS_URL, {"product": "abc"})
        self.assertEqual(bad.status_code, 400)

    def test_search_covers_customer_phone_and_product_name(self):
        self.make_order(customer_name="سارا محمدی", phone="09121110000")
        self.make_order(customer_name="رضا", product_name_snapshot="شال گردن")
        self.make_order(customer_name="مینا", phone="09355550000")

        by_customer = self.client.get(ORDERS_URL, {"q": "سارا"})
        self.assertEqual(by_customer.data["count"], 1)

        by_phone = self.client.get(ORDERS_URL, {"q": "0935"})
        self.assertEqual(by_phone.data["count"], 1)

        by_product = self.client.get(ORDERS_URL, {"q": "شال"})
        self.assertEqual(by_product.data["count"], 1)

    def test_search_by_order_id(self):
        order = self.make_order(customer_name="شناسه‌دار", phone="")
        response = self.client.get(ORDERS_URL, {"q": str(order.id)})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], order.id)

    def test_ordering_is_validated(self):
        self.make_order(product_name_snapshot="الف")
        self.make_order(product_name_snapshot="ب")
        ok = self.client.get(ORDERS_URL, {"ordering": "order_date"})
        self.assertEqual(ok.status_code, 200)
        bad = self.client.get(ORDERS_URL, {"ordering": "hack"})
        self.assertEqual(bad.status_code, 400)
        self.assertIn("ordering", bad.data["fields"])

    def test_pagination_shape(self):
        for index in range(25):
            self.make_order(customer_name=f"مشتری {index}")
        response = self.client.get(ORDERS_URL)
        self.assertEqual(response.data["count"], 25)
        self.assertEqual(len(response.data["results"]), 20)
        self.assertIsNotNone(response.data["next"])
        second = self.client.get(ORDERS_URL, {"page": 2})
        self.assertEqual(len(second.data["results"]), 5)
        self.assertIsNone(second.data["next"])
