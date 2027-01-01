"""
مدل اعلان درون‌برنامه‌ای (فاز ۶ سند).

اعلان‌ها فقط **درون‌برنامه‌ای** هستند: هیچ پیامی به ایتا یا سرویس بیرونی فرستاده
نمی‌شود. متن اعلان همیشه در **سرور** ساخته می‌شود (`notifications.services`) و
هرگز از ورودی خام کاربر ساخته نمی‌شود؛ بنابراین `title`/`body` کوتاه و بدون
دادهٔ حساس‌اند (نه متن کامل پیام درخواست، نه تلفن/ایمیل/initData).

`payload` هم فقط شناسه‌ها را نگه می‌دارد (`request_id`, `opportunity_id`,
`channel_id`, `status`) و هیچ متن آزاد کاربری در آن ذخیره نمی‌شود.

یکتایی روی `dedupe_key` تضمین می‌کند یک رخداد مشخص (مثل «پذیرش درخواست ۱۲»)
دقیقاً یک اعلان بسازد؛ حتی اگر همان رخداد دو بار پردازش شود
(`notifications.services.notify` با `get_or_create` رفتار idempotent دارد).

هیچ نرمال‌سازی مخفی در `save()` انجام نمی‌شود.
"""
from django.conf import settings
from django.db import models

# سقف طول فیلدها (اعتبارسنجی هم سمت مدل و هم سمت سرویس اعمال می‌شود)
NOTIFICATION_KIND_MAX = 32
NOTIFICATION_TITLE_MAX = 120
NOTIFICATION_BODY_MAX = 500
NOTIFICATION_DEDUPE_KEY_MAX = 120


class Notification(models.Model):
    """اعلان درون‌برنامه‌ای برای یک کاربر (گیرنده)."""

    class Kind(models.TextChoices):
        """نوع رخداد؛ کدها پایدار و برچسب‌ها فارسی و قابل‌نمایش در UI."""

        REQUEST_CREATED = "request_created", "درخواست جدید"
        REQUEST_ACCEPTED = "request_accepted", "درخواست پذیرفته شد"
        REQUEST_REJECTED = "request_rejected", "درخواست رد شد"
        REQUEST_CANCELLED = "request_cancelled", "درخواست لغو شد"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="notifications",
        verbose_name="گیرنده",
        help_text="اعلان همیشه فقط برای همین کاربر قابل مشاهده است.",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
        verbose_name="عامل رخداد",
        help_text="کاربری که رخداد را ایجاد کرده (اگر وجود داشته باشد).",
    )
    kind = models.CharField(
        "نوع اعلان",
        max_length=NOTIFICATION_KIND_MAX,
        choices=Kind.choices,
        db_index=True,
    )
    title = models.CharField("عنوان", max_length=NOTIFICATION_TITLE_MAX)
    body = models.CharField("متن", max_length=NOTIFICATION_BODY_MAX, blank=True, default="")
    payload = models.JSONField("دادهٔ ساختاری", default=dict, blank=True)
    read_at = models.DateTimeField("زمان خواندن", null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    dedupe_key = models.CharField(
        "کلید یکتایی رخداد",
        max_length=NOTIFICATION_DEDUPE_KEY_MAX,
        unique=True,
        help_text="قرارداد: `collab_request:<request_id>:<kind>` (docs/api_notifications.md).",
    )

    class Meta:
        verbose_name = "اعلان"
        verbose_name_plural = "اعلان‌ها"
        ordering = ["-created_at", "-id"]
        indexes = [
            # فهرست «خوانده‌نشده‌های من» و شمارش اعلان‌های خوانده‌نشده
            models.Index(fields=["recipient", "read_at"], name="notif_recipient_read_idx"),
            # فهرست پیش‌فرض «اعلان‌های من» (جدیدترین‌ها اول)
            models.Index(
                fields=["recipient", "-created_at"],
                name="notif_recipient_created_idx",
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} → {self.recipient_id}"

    @property
    def is_read(self) -> bool:
        """آیا اعلان خوانده شده است (`read_at` پر باشد)."""
        return self.read_at is not None
