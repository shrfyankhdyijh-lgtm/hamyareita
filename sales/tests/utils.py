"""زیرساخت مشترک تست‌های API فروش."""
import datetime
import io
import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from sales.models import Order, Product

User = get_user_model()

PRODUCTS_URL = "/api/v1/sales/products/"
ORDERS_URL = "/api/v1/sales/orders/"
CUSTOMERS_URL = "/api/v1/sales/customers/"
SUMMARY_URL = "/api/v1/sales/summary/"


def image_bytes(fmt="PNG", size=(16, 16), noise=False):
    """تولید بایت‌های یک تصویر معتبر برای تست آپلود."""
    from PIL import Image

    image = Image.new("RGB", size, (255, 107, 0))
    if noise:
        import random

        pixels = image.load()
        for x in range(size[0]):
            for y in range(size[1]):
                pixels[x, y] = (
                    random.randint(0, 255),
                    random.randint(0, 255),
                    random.randint(0, 255),
                )
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    buffer.seek(0)
    return buffer.read()


class SalesApiTestCase(TestCase):
    """
    پایهٔ تست‌های API فروش: دو کاربر مستقل (برای اثبات مالکیت/AC-13)،
    کلاینت احراز هویت‌شده و پوشهٔ رسانهٔ موقت (فایل تست در مخزن نوشته نشود).
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp(prefix="hamyar-test-media-")
        cls.media_override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.media_override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        cls.user_a = User.objects.create_user(username="user_a", password="TestPass!1234")
        cls.user_b = User.objects.create_user(username="user_b", password="TestPass!1234")

    def setUp(self):
        self.client = self.client_for(self.user_a)
        self.client_b = self.client_for(self.user_b)

    @staticmethod
    def client_for(user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    # ------------------------------------------------------------- کمکی‌ها
    def make_product(self, owner=None, **kwargs):
        payload = {"name": "محصول آزمون", "price": Decimal("1000"), "stock": 5}
        payload.update(kwargs)
        return Product.objects.create(owner=owner or self.user_a, **payload)

    def make_order(self, owner=None, **kwargs):
        payload = {
            "customer_name": "مشتری آزمون",
            "product_name_snapshot": "کالای دستی",
            "unit_price_snapshot": Decimal("1000"),
            "quantity": 1,
        }
        payload.update(kwargs)
        return Order.objects.create(owner=owner or self.user_a, **payload)

    def order_payload(self, omit=(), **kwargs):
        """بدنهٔ پیش‌فرض ثبت سفارش بدون محصول؛ برای حذف فیلد از omit استفاده کنید."""
        payload = {
            "customer_name": "مشتری آزمون",
            "phone": "09121234567",
            "quantity": 1,
            "description": "",
            "product_name_snapshot": "کالای دستی",
            "unit_price_snapshot": "1000",
        }
        payload.update(kwargs)
        for key in omit:
            payload.pop(key, None)
        return payload

    # ---------------------------------------------- کمکی‌های ماه/بازهٔ مصرف
    @staticmethod
    def previous_period_start():
        """شروع ماه شمسی قبلی نسبت به بازهٔ جاری."""
        from subscriptions.periods import current_period_start, period_start_for

        return period_start_for(current_period_start() - datetime.timedelta(days=1))

    @staticmethod
    def backdate_orders(queryset, when):
        """
        انتقال زمان ثبت سفارش‌ها به گذشته (created_at با auto_now_add پر می‌شود).
        `when` می‌تواند `date` باشد (ساعت ۱۲ همان روز) یا `datetime` دقیق.
        """
        from django.utils import timezone

        if isinstance(when, datetime.datetime):
            aware = (
                when
                if timezone.is_aware(when)
                else timezone.make_aware(when, timezone.get_current_timezone())
            )
        else:
            naive = datetime.datetime.combine(when, datetime.time(hour=12))
            aware = timezone.make_aware(naive, timezone.get_current_timezone())
        queryset.update(created_at=aware)
