"""مدل‌های پلن اشتراک و اشتراک کاربر."""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Plan(models.Model):
    """
    پلن اشتراک. تعریف پلن‌ها در کد صفحات سخت‌کد نمی‌شود و از طریق
    data migration (0002_seed_plans) بارگذاری می‌گردد.
    """

    class Code(models.TextChoices):
        FREE = "free", "رایگان"
        BASIC = "basic", "پایه"
        PRO = "pro", "حرفه‌ای"
        MAX = "max", "مکس"

    code = models.CharField("کد پلن", max_length=16, unique=True, choices=Code.choices)
    name = models.CharField("نام نمایشی", max_length=64)
    max_orders_per_month = models.PositiveIntegerField("سقف سفارش در ماه")
    max_ai_credits_per_month = models.PositiveIntegerField("اعتبار AI در ماه")
    max_channels = models.PositiveIntegerField("حداکثر کانال/فروشگاه")
    max_users = models.PositiveIntegerField("حداکثر کاربر")
    features = models.TextField("ویژگی‌ها", blank=True, default="")
    price = models.DecimalField(
        "قیمت (تومان)",
        max_digits=12,
        decimal_places=0,
        default=0,
        validators=[MinValueValidator(0)],
        help_text="تا زمان انتخاب درگاه پرداخت، مقدار ۰ و برچسب «به‌زودی» است.",
    )
    is_featured = models.BooleanField(
        "پیشنهاد ویژه",
        default=False,
        help_text="در رابط کاربری با برچسب «پیشنهاد ویژه» برجسته می‌شود.",
    )
    is_active = models.BooleanField("فعال", default=True)
    sort_order = models.PositiveIntegerField("ترتیب نمایش", default=0)

    class Meta:
        verbose_name = "پلن"
        verbose_name_plural = "پلن‌ها"
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Subscription(models.Model):
    """
    اشتراک کاربر. کاربر بدون اشتراک به‌صورت مؤثر روی پلن «رایگان» قرار می‌گیرد
    (سرویس get_subscription در subscriptions/services.py).
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        INACTIVE = "inactive", "غیرفعال"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscription",
        verbose_name="کاربر",
    )
    plan = models.ForeignKey(
        Plan, on_delete=models.PROTECT, related_name="subscriptions", verbose_name="پلن"
    )
    status = models.CharField(
        "وضعیت", max_length=16, choices=Status.choices, default=Status.ACTIVE
    )
    start_at = models.DateTimeField("شروع", default=timezone.now)
    end_at = models.DateTimeField("پایان", null=True, blank=True)

    # شمارنده‌های مصرف در بازهٔ جاری (usage_period_start)
    orders_this_month = models.PositiveIntegerField("سفارش در بازه", default=0)
    ai_credits_used = models.PositiveIntegerField("اعتبار AI مصرف‌شده", default=0)
    usage_period_start = models.DateField("شروع بازهٔ مصرف", null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "اشتراک"
        verbose_name_plural = "اشتراک‌ها"

    def __str__(self):
        return f"{self.user} → {self.plan}"

    def refresh_usage_period(self, today=None):
        """
        اگر بازهٔ مصرف عوض شده باشد، شمارنده‌ها را صفر می‌کند.
        خروجی: True اگر بازه تغییر کرده باشد.
        """
        from subscriptions.periods import current_period_start, period_start_for

        start = current_period_start() if today is None else period_start_for(today)
        if self.usage_period_start != start:
            self.usage_period_start = start
            self.orders_this_month = 0
            self.ai_credits_used = 0
            return True
        return False
