"""
مدل‌های اپ `core`: هویت کاربر (پروفایل ایتا)، هش مصرف‌شدهٔ initData و کانال.

هویت واقعی کاربر با شناسهٔ عددی ایتا (`eitaa_user_id`) شناخته می‌شود. طبق
`eitaa_docs/33_publishing_requirements.md` ورود/شناسایی با شمارهٔ تلفن مجاز نیست،
پس هیچ فیلد یا مسیری برای شمارهٔ تلفن در این مدل‌ها وجود ندارد.
"""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

# سقف طول فیلدهای کانال (اعتبارسنجی هم سمت مدل و هم سمت سریالایزر اعمال می‌شود)
CHANNEL_TITLE_MAX = 120
CHANNEL_DESCRIPTION_MAX = 280
CHANNEL_ID_MAX = 64


class Profile(models.Model):
    """
    پروفایل کاربر متصل به حساب ایتا.

    `eitaa_user_id` تنها شناسهٔ قابل‌اعتماد کاربر است و یکتا/ایندکس‌شده است.
    نگاشت به `auth.User` پیش‌فرض پروژه انجام شده است (کاربر سفارشی نداریم).
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="کاربر",
    )
    eitaa_user_id = models.BigIntegerField(
        "شناسهٔ کاربر ایتا",
        unique=True,
        db_index=True,
        validators=[MinValueValidator(1)],
        help_text="شناسهٔ عددی کاربر در ایتا؛ تنها شناسهٔ مبنای هویت.",
    )
    first_name = models.CharField("نام", max_length=64, blank=True, default="")
    last_name = models.CharField("نام خانوادگی", max_length=64, blank=True, default="")
    language_code = models.CharField("زبان", max_length=16, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_login_at = models.DateTimeField("آخرین ورود", null=True, blank=True)

    class Meta:
        verbose_name = "پروفایل"
        verbose_name_plural = "پروفایل‌ها"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"پروفایل {self.eitaa_user_id}"

    @property
    def display_name(self):
        """نام نمایشی: نام و نام خانوادگی ایتا، وگرنه برچسب عمومی."""
        full_name = f"{self.first_name} {self.last_name}".strip()
        return full_name or f"کاربر ایتا {self.eitaa_user_id}"


class UsedInitData(models.Model):
    """
    هر `hash` معتبر initData فقط یک‌بار قابل مصرف است (ضد بازپخش).

    یکتایی روی `hash` تضمین می‌کند ورود تکراری با همان داده به `replayed_init_data`
    برسد؛ ثبت در `transaction.atomic` و کنترل `IntegrityError` انجام می‌شود.
    """

    hash = models.CharField("هش initData", max_length=128, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "هش مصرف‌شدهٔ initData"
        verbose_name_plural = "هش‌های مصرف‌شدهٔ initData"

    def __str__(self):
        return self.hash[:16]


class Channel(models.Model):
    """
    کانال/فروشگاه کاربر در ایتا.

    هر کاربر می‌تواند چند کانال داشته باشد. `eitaa_channel_id` تا پیش از اتصال
    واقعی به ایتا خالی می‌ماند (nullable + unique؛ چند مقدار NULL مجاز است).
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="channels",
        verbose_name="مالک",
    )
    title = models.CharField("عنوان کانال", max_length=CHANNEL_TITLE_MAX)
    description = models.CharField(
        "معرفی کوتاه",
        max_length=CHANNEL_DESCRIPTION_MAX,
        blank=True,
        default="",
    )
    eitaa_channel_id = models.CharField(
        "شناسهٔ کانال در ایتا",
        max_length=CHANNEL_ID_MAX,
        null=True,
        blank=True,
        unique=True,
        default=None,
        help_text="تا پیش از اتصال واقعی ایتا خالی می‌ماند.",
    )
    is_active = models.BooleanField("فعال", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "کانال"
        verbose_name_plural = "کانال‌ها"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["owner", "is_active"]),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        """
        رشتهٔ خالی `eitaa_channel_id` به NULL تبدیل می‌شود.

        این نرمال‌سازی سمت مدل تضمین می‌کند کانال‌های «هنوز به ایتا وصل‌نشده» با
        مقدار خالی، یکتایی را نقض نکنند (NULL در قیدهای یکتا تکراری مجاز است).
        """
        if not self.eitaa_channel_id:
            self.eitaa_channel_id = None
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = list(set(update_fields) | {"eitaa_channel_id"})
        super().save(*args, **kwargs)
