"""
مدل «فرصت همکاری» (فاز ۴ سند: فرصت‌های همکاری بین کانال‌ها).

هر فرصت همکاری متعلق به یک کانالِ یک کاربر است؛ مالکیت دو لایه دارد:
`owner` (کاربر) و `channel` (کانال همان کاربر). هر دو با `PROTECT` محافظت
می‌شوند تا حذف کاربر/کانال، فرصت‌های همکاری را از بین نبرد و ناسازگاری
مالکیت رخ ندهد.

قواعد وضعیت (draft → published → archived) در `STATUS_TRANSITIONS` تعریف شده‌اند
و تنها منبع قواعد برای لایهٔ API (`collaboration.services`) هستند. هیچ
نرمال‌سازی مخفی در `save()` انجام نمی‌شود؛ تغییر فیلدها فقط از مسیر API ممکن است.
"""
from django.conf import settings
from django.db import models

# سقف طول فیلدها (اعتبارسنجی سمت مدل و سمت سریالایزر هر دو اعمال می‌شود)
OPPORTUNITY_TITLE_MAX = 120
OPPORTUNITY_DESCRIPTION_MAX = 2000
OPPORTUNITY_REQUIREMENTS_MAX = 1000
OPPORTUNITY_CATEGORY_MAX = 40
OPPORTUNITY_TYPE_MAX = 30
OPPORTUNITY_STATUS_MAX = 12


class Opportunity(models.Model):
    """فرصت همکاری کانال کاربر (تبادل محتوا، تبلیغ متقابل، معرفی کانال و ...)."""

    class Status(models.TextChoices):
        """وضعیت انتشار فرصت؛ کدها پایدار و برچسب‌ها فارسی‌اند."""

        DRAFT = "draft", "پیش‌نویس"
        PUBLISHED = "published", "منتشرشده"
        ARCHIVED = "archived", "بایگانی‌شده"

    class Category(models.TextChoices):
        """دستهٔ کانال؛ فهرست بسته (whitelist) و مقدار نامعتبر رد می‌شود."""

        TRAINING = "training", "آموزشی"
        STORE = "store", "فروشگاهی"
        ENTERTAINMENT = "entertainment", "سرگرمی"
        SERVICE = "service", "خدماتی"
        OTHER = "other", "سایر"

    class CollaborationType(models.TextChoices):
        """نوع همکاری درخواستی؛ فهرست بسته (whitelist)."""

        CONTENT_EXCHANGE = "content_exchange", "تبادل محتوا"
        CROSS_PROMOTION = "cross_promotion", "تبلیغ متقابل"
        CHANNEL_INTRO = "channel_intro", "معرفی کانال"
        OTHER = "other", "سایر"

    # انتقال‌های مجاز وضعیت — منبع واحد قواعد (در collaboration.services مصرف می‌شود):
    #   draft → published / archived
    #   published → archived
    #   archived → published
    STATUS_TRANSITIONS = {
        Status.DRAFT: {Status.PUBLISHED, Status.ARCHIVED},
        Status.PUBLISHED: {Status.ARCHIVED},
        Status.ARCHIVED: {Status.PUBLISHED},
    }

    DEFAULT_STATUS = Status.DRAFT

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="opportunities",
        verbose_name="مالک",
    )
    channel = models.ForeignKey(
        "core.Channel",
        on_delete=models.PROTECT,
        related_name="opportunities",
        verbose_name="کانال",
        help_text="فرصت همکاری همیشه به یک کانال از همان مالک وصل است.",
    )
    title = models.CharField("عنوان", max_length=OPPORTUNITY_TITLE_MAX)
    description = models.TextField("توضیحات", max_length=OPPORTUNITY_DESCRIPTION_MAX)
    category = models.CharField(
        "دسته",
        max_length=OPPORTUNITY_CATEGORY_MAX,
        choices=Category.choices,
    )
    collaboration_type = models.CharField(
        "نوع همکاری",
        max_length=OPPORTUNITY_TYPE_MAX,
        choices=CollaborationType.choices,
    )
    requirements = models.TextField(
        "شرایط همکاری",
        max_length=OPPORTUNITY_REQUIREMENTS_MAX,
        blank=True,
        default="",
    )
    status = models.CharField(
        "وضعیت",
        max_length=OPPORTUNITY_STATUS_MAX,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    published_at = models.DateTimeField("زمان انتشار", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "فرصت همکاری"
        verbose_name_plural = "فرصت‌های همکاری"
        ordering = ["-created_at", "-id"]
        indexes = [
            # فهرست عمومی: جدیدترین منتشرشده‌ها (status + مرتب‌سازی نزولی انتشار)
            models.Index(fields=["status", "-published_at"], name="collab_opp_status_pub_idx"),
            # فهرست «مال من»: وضعیت‌های کاربر
            models.Index(fields=["owner", "status"], name="collab_opp_owner_stat_idx"),
        ]

    def __str__(self):
        return self.title
