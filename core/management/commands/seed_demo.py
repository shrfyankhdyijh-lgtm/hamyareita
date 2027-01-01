"""
ساخت کاربر و داده آزمایشی توسعه (بدون هیچ ادعای اتصال واقعی به ایتا).

نمونه:
    python manage.py seed_demo
    python manage.py seed_demo --username demo_kanal --orders 8
    python manage.py seed_demo --reset

این دستور فقط برای توسعه است: کاربر نمونه می‌سازد، محصول و سفارش آزمایشی
وضعیت‌دار (جدید/در حال پیگیری/تکمیل‌شده/لغوشده) اضافه می‌کند و پلن رایگان
را روی حساب نمونه فعال می‌کند. بدون `--reset` هیچ داده‌ای حذف نمی‌شود.
"""
import datetime
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from sales.models import Order, Product
from subscriptions.services import get_subscription, usage_snapshot

User = get_user_model()

DEMO_PRODUCTS = [
    ("شال گردن پشمی", Decimal("185000"), 12),
    ("کیف چرم دست‌دوز", Decimal("620000"), 4),
    ("عطر جیبی", Decimal("95000"), 25),
    ("لباس کودک", Decimal("230000"), 0),
]

DEMO_CUSTOMERS = [
    ("سارا محمدی", "09121110000"),
    ("رضا کریمی", "09355550000"),
    ("مینا احمدی", ""),
]

DEMO_STATUSES = [Order.Status.NEW, Order.Status.PENDING, Order.Status.DONE, Order.Status.CANCELLED]


class Command(BaseCommand):
    help = "ساخت داده آزمایشی توسعه (کاربر نمونه، محصول و سفارش)."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo", help="نام کاربری نمونه (پیش‌فرض: demo)")
        parser.add_argument("--password", default="demo12345", help="رمز کاربر نمونه")
        parser.add_argument("--orders", type=int, default=6, help="تعداد سفارش نمونه")
        parser.add_argument(
            "--reset",
            action="store_true",
            help="حذف محصول/سفارش‌های قبلی همین کاربر نمونه و ساخت داده تازه",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help=(
                "اجرای --reset را در حالت DEBUG=False (محیط واقعی) تأیید می‌کند. "
                "بدون این پرچم، اجرای مخرب --reset در محیط واقعی متوقف می‌شود."
            ),
        )

    @transaction.atomic
    def handle(self, *args, **options):
        username = options["username"]
        password = options["password"]
        order_count = max(1, options["orders"])

        # این دستور ابزار توسعه است؛ در محیط واقعی (DEBUG=False) اجرای مخرب
        # --reset فقط با تأیید صریح کارفرما (--force) مجاز است.
        if options["reset"] and not settings.DEBUG and not options["force"]:
            raise CommandError(
                "اجرای `seed_demo --reset` در حالت DEBUG=False (محیط واقعی) مجاز نیست، "
                "چون دادهٔ موجود کاربر نمونه را حذف می‌کند. برای تأیید صریح از `--force` "
                "استفاده کنید."
            )

        user, created_user = User.objects.get_or_create(username=username)
        if created_user:
            user.set_password(password)
            user.save(update_fields=["password"])

        if options["reset"]:
            Order.objects.filter(owner=user).delete()
            Product.objects.filter(owner=user).delete()

        if Product.objects.filter(owner=user).exists():
            self.stdout.write(
                self.style.WARNING(
                    f"کاربر «{username}» از قبل محصول دارد؛ بدون --reset داده جدیدی ساخته نشد."
                )
            )
        else:
            products = [
                Product.objects.create(
                    owner=user, name=name, price=price, stock=stock, is_active=stock != 0
                )
                for name, price, stock in DEMO_PRODUCTS
            ]

            today = timezone.localdate()
            for index in range(order_count):
                product = products[index % len(products)]
                customer_name, phone = DEMO_CUSTOMERS[index % len(DEMO_CUSTOMERS)]
                quantity = 1 + (index % 3)
                order = Order(
                    owner=user,
                    product=product,
                    customer_name=customer_name,
                    phone=phone,
                    product_name_snapshot=product.name,
                    unit_price_snapshot=product.price,
                    quantity=quantity,
                    order_date=today - datetime.timedelta(days=index),
                    status=DEMO_STATUSES[index % len(DEMO_STATUSES)],
                    description="داده نمونه برای توسعه",
                )
                order.save()

            self.stdout.write(self.style.SUCCESS(f"{len(products)} محصول و {order_count} سفارش ساخته شد."))

        subscription = get_subscription(user)
        snapshot = usage_snapshot(user)
        if created_user:
            self.stdout.write(f"کاربر: {username} / رمز: {password}")
        else:
            self.stdout.write(
                f"کاربر: {username} (کاربر موجود بود؛ رمز تغییر نکرد. برای رمز تازه، "
                f"کاربر را با --username دیگری بسازید.)"
            )
        self.stdout.write(
            f"پلن: {snapshot['plan']['name']} — سفارش این بازه: "
            f"{snapshot['usage']['orders_this_month']} از {snapshot['plan']['max_orders_per_month']}"
        )
        self.stdout.write(
            f"محصول: {Product.objects.filter(owner=user).count()} — "
            f"سفارش: {Order.objects.filter(owner=user).count()} — "
            f"اشتراک: {subscription.plan.code}"
        )
        self.stdout.write(
            self.style.WARNING("این ورود آزمایشی توسعه است و هیچ تأیید حساب ایتا محسوب نمی‌شود.")
        )
