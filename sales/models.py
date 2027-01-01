"""مدل‌های کسب‌وکاری بخش فروش: محصول و سفارش."""
import datetime
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from core.validators import validate_iran_mobile, validate_product_image

MAX_MONEY = Decimal("9999999999")


class Product(models.Model):
    """محصول فروشگاه کاربر. هر محصول مالک مشخص دارد (AC-13)."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="products",
        verbose_name="مالک",
    )
    name = models.CharField("نام محصول", max_length=120)
    price = models.DecimalField(
        "قیمت واحد (تومان)",
        max_digits=12,
        decimal_places=0,
        validators=[MinValueValidator(0), MaxValueValidator(MAX_MONEY)],
    )
    description = models.TextField("توضیحات", blank=True, default="")
    stock = models.PositiveIntegerField(
        "موجودی",
        default=0,
        validators=[MaxValueValidator(1_000_000)],
        help_text="۰ یعنی موجودی نامشخص است.",
    )
    image = models.ImageField(
        "تصویر",
        upload_to="products/%Y/%m/",
        null=True,
        blank=True,
        validators=[validate_product_image],
    )
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "محصول"
        verbose_name_plural = "محصول‌ها"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["owner", "is_active"])]

    def __str__(self):
        return self.name


class Order(models.Model):
    """
    سفارش. نام و قیمت واحد در لحظهٔ ثبت به‌صورت snapshot ذخیره می‌شوند تا
    تغییر بعدی محصول، سابقهٔ سفارش‌های قدیمی را تغییر ندهد (AC-05، AC-07).
    """

    class Status(models.TextChoices):
        NEW = "new", "جدید"
        PENDING = "pending", "در حال پیگیری"
        DONE = "done", "تکمیل‌شده"
        CANCELLED = "cancelled", "لغوشده"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orders",
        verbose_name="مالک",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
        verbose_name="محصول",
    )
    customer_name = models.CharField("نام مشتری", max_length=120)
    phone = models.CharField(
        "شماره تماس",
        max_length=11,
        blank=True,
        default="",
        validators=[validate_iran_mobile],
    )
    product_name_snapshot = models.CharField("نام کالا/شرح سفارش", max_length=120)
    unit_price_snapshot = models.DecimalField(
        "قیمت واحد زمان ثبت",
        max_digits=12,
        decimal_places=0,
        validators=[MinValueValidator(0), MaxValueValidator(MAX_MONEY)],
    )
    quantity = models.PositiveIntegerField(
        "تعداد",
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
    )
    total_price = models.DecimalField(
        "مبلغ کل",
        max_digits=12,
        decimal_places=0,
        validators=[MinValueValidator(0), MaxValueValidator(MAX_MONEY * 1000)],
        help_text="در سرور محاسبه می‌شود: قیمت واحد × تعداد.",
    )
    order_date = models.DateField("تاریخ سفارش", default=datetime.date.today)
    status = models.CharField(
        "وضعیت", max_length=16, choices=Status.choices, default=Status.NEW
    )
    description = models.TextField("توضیحات", blank=True, default="")
    completed_at = models.DateTimeField("زمان تکمیل", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "status"]),
            models.Index(fields=["owner", "order_date"]),
        ]

    def __str__(self):
        return f"{self.customer_name} - {self.product_name_snapshot}"

    def save(self, *args, **kwargs):
        """
        دو قاعدهٔ تغییرناپذیر در سطح مدل:
        1) مبلغ کل همیشه در سرور محاسبه می‌شود (قیمت واحد × تعداد).
        2) completed_at با ورود به وضعیت «تکمیل‌شده» پر و با خروج از آن خالی می‌شود.
        """
        self.total_price = (self.unit_price_snapshot or Decimal(0)) * self.quantity

        if self.status == self.Status.DONE:
            if self.completed_at is None:
                self.completed_at = timezone.now()
        else:
            self.completed_at = None

        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = list(set(update_fields) | {"total_price", "completed_at"})

        super().save(*args, **kwargs)
