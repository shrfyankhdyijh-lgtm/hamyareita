"""تست‌های محصول: AC-03، AC-04 و اعتبارسنجی ورودی/تصویر."""
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from sales.models import Order, Product
from sales.tests.utils import PRODUCTS_URL, SalesApiTestCase, image_bytes


class ProductCrudTests(SalesApiTestCase):
    def test_create_product_persists_and_is_returned_in_list(self):
        """AC-03: محصول ذخیره شود و پس از درخواست بعدی باقی بماند."""
        response = self.client.post(
            PRODUCTS_URL,
            {"name": "  کفش ورزشی  ", "price": "98000", "stock": 3},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["name"], "کفش ورزشی")
        self.assertEqual(int(Decimal(response.data["price"])), 98000)
        self.assertEqual(response.data["owner"], self.user_a.id)

        listing = self.client.get(PRODUCTS_URL)
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 1)
        self.assertEqual(listing.data["results"][0]["id"], response.data["id"])
        self.assertEqual(Product.objects.filter(owner=self.user_a).count(), 1)

    def test_create_product_rejects_negative_price(self):
        response = self.client.post(
            PRODUCTS_URL, {"name": "کالا", "price": "-1"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "validation_error")
        self.assertIn("price", response.data["fields"])
        self.assertEqual(Product.objects.count(), 0)

    def test_create_product_rejects_blank_name(self):
        response = self.client.post(
            PRODUCTS_URL, {"name": "   ", "price": "1000"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("name", response.data["fields"])

    def test_create_product_rejects_fractional_price(self):
        response = self.client.post(
            PRODUCTS_URL, {"name": "کالا", "price": "1000.5"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("price", response.data["fields"])

    def test_create_product_rejects_unknown_field(self):
        response = self.client.post(
            PRODUCTS_URL,
            {"name": "کالا", "price": "1000", "total_price": "5"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("total_price", response.data["fields"])

    def test_update_product_persists(self):
        """AC-04: ویرایش محصول ذخیره شود."""
        product = self.make_product(name="قلم", price=Decimal("500"))
        url = f"{PRODUCTS_URL}{product.id}/"
        response = self.client.patch(url, {"name": "قلم نو", "price": "750"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)

        product.refresh_from_db()
        self.assertEqual(product.name, "قلم نو")
        self.assertEqual(product.price, Decimal("750"))

        detail = self.client.get(url)
        self.assertEqual(detail.data["name"], "قلم نو")

    def test_toggle_deactivates_and_reactivates_product(self):
        """AC-04: غیرفعال‌سازی محصول."""
        product = self.make_product()
        url = f"{PRODUCTS_URL}{product.id}/toggle/"

        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["is_active"])
        product.refresh_from_db()
        self.assertFalse(product.is_active)

        response = self.client.post(url)
        self.assertTrue(response.data["is_active"])

    def test_inactive_product_is_rejected_for_new_order(self):
        """AC-04: محصول غیرفعال در سفارش جدید قابل انتخاب نباشد."""
        product = self.make_product(is_active=False)
        response = self.client.post(
            "/api/v1/sales/orders/",
            self.order_payload(product=product.id, quantity=2),
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["code"], "product_inactive")
        self.assertEqual(Order.objects.count(), 0)

    def test_delete_product_keeps_order_history(self):
        product = self.make_product(name="کتاب", price=Decimal("2000"))
        order = self.make_order(
            product=product,
            product_name_snapshot=product.name,
            unit_price_snapshot=product.price,
        )
        response = self.client.delete(f"{PRODUCTS_URL}{product.id}/")
        self.assertEqual(response.status_code, 204)

        order.refresh_from_db()
        self.assertIsNone(order.product)
        self.assertEqual(order.product_name_snapshot, "کتاب")
        self.assertEqual(order.unit_price_snapshot, Decimal("2000"))

    def test_product_list_is_empty_for_user_without_data(self):
        """AC-11: حالت بدون داده → لیست خالی، نه خطا."""
        response = self.client_b.get(PRODUCTS_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"count": 0, "next": None, "previous": None, "results": []})

    def test_products_can_be_filtered_by_active_state(self):
        self.make_product(name="فعال", is_active=True)
        self.make_product(name="غیرفعال", is_active=False)
        response = self.client.get(PRODUCTS_URL, {"is_active": "false"})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["name"], "غیرفعال")

    def test_products_can_be_searched(self):
        self.make_product(name="هدفون بلوتوثی")
        self.make_product(name="کیبورد")
        response = self.client.get(PRODUCTS_URL, {"q": "هدفون"})
        self.assertEqual(response.data["count"], 1)


class ProductImageTests(SalesApiTestCase):
    def test_valid_image_is_stored(self):
        upload = SimpleUploadedFile("product.png", image_bytes(), content_type="image/png")
        response = self.client.post(
            PRODUCTS_URL,
            {"name": "کالای تصویری", "price": "1000", "image": upload},
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        product = Product.objects.get(pk=response.data["id"])
        self.assertTrue(product.image.name.startswith("products/"))

    def test_image_with_wrong_extension_is_rejected(self):
        upload = SimpleUploadedFile("product.txt", image_bytes(), content_type="text/plain")
        response = self.client.post(
            PRODUCTS_URL,
            {"name": "کالا", "price": "1000", "image": upload},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("image", response.data["fields"])

    def test_image_that_is_not_a_real_image_is_rejected(self):
        upload = SimpleUploadedFile("fake.png", b"this is not an image", content_type="image/png")
        response = self.client.post(
            PRODUCTS_URL,
            {"name": "کالا", "price": "1000", "image": upload},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("image", response.data["fields"])

    @override_settings(PRODUCT_IMAGE_MAX_BYTES=1024)
    def test_oversized_image_is_rejected(self):
        upload = SimpleUploadedFile(
            "big.png", image_bytes(size=(256, 256), noise=True), content_type="image/png"
        )
        self.assertGreater(upload.size, 1024)
        response = self.client.post(
            PRODUCTS_URL,
            {"name": "کالا", "price": "1000", "image": upload},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("image", response.data["fields"])
