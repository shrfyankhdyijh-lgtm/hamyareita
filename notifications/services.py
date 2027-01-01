"""
سرویس اعلان‌های درون‌برنامه‌ای (فاز ۶ سند).

تنها مسیر ساخت اعلان همین ماژول است؛ رخدادها از `collaboration.services` صدا
زده می‌شوند و در **همان تراکنش** عملیات اصلی ثبت می‌شوند (اگر عملیات اصلی
rollback شود، اعلان هم نمی‌ماند و برعکس).

متن اعلان‌ها **سرورساخته** است؛ هیچ ورودی خام کاربر (متن پیام درخواست، تلفن،
initData) در `title`/`body`/`payload` ذخیره نمی‌شود.
"""
from django.db import transaction
from django.utils import timezone

from notifications.models import (
    NOTIFICATION_BODY_MAX,
    NOTIFICATION_TITLE_MAX,
    Notification,
)

# قرارداد کلید یکتایی رخداد — مستندشده در `docs/api_notifications.md`
DEDUPE_KEY_TEMPLATE = "collab_request:{request_id}:{kind}"


def dedupe_key_for_request(request_id: int, kind: str) -> str:
    """
    کلید یکتایی یک رخداد همکاری: `collab_request:<request_id>:<kind>`.

    این قرارداد بخشی از API نیست ولی بخشی از مدل داده است: هر (درخواست، نوع
    رخداد) حداکثر یک اعلان می‌سازد و رخداد تکراری رکورد جدید نمی‌سازد.
    """
    return DEDUPE_KEY_TEMPLATE.format(request_id=request_id, kind=kind)


def _clip(value, limit: int) -> str:
    """بریدن متن سرورساخته به سقف فیلد (متن کاربر هرگز عیناً ذخیره نمی‌شود)."""
    return (value or "").strip()[:limit]


def notify(
    *,
    recipient,
    actor,
    kind: str,
    title: str,
    body: str = "",
    payload=None,
    dedupe_key: str,
):
    """
    ثبت یک اعلان در همان تراکنش عملیات جاری.

    قواعد:
        * `recipient` خالی → هیچ اعلانی ساخته نمی‌شود.
        * گیرنده همان «عامل رخداد» باشد (کاربر برای خودش) → اعلان ساخته نمی‌شود
          (نگهبان تدافعی).
        * تکرار `dedupe_key` → همان رکورد قبلی برگردانده می‌شود؛ بدون خطا و
          بدون رکورد تکراری (رفتار idempotent).
        * `title`/`body` به سقف ۱۲۰/۵۰۰ نویسه بریده می‌شوند و `payload` فقط
          شناسه‌ها را نگه می‌دارد.

    خطای احتمالی (مثلاً نقض قید یا خطای برنامه‌ای) به فراخواننده پرتاب می‌شود
    تا تراکنش عملیات اصلی هم rollback شود.
    """
    if recipient is None:
        return None
    actor_id = getattr(actor, "pk", None)
    if actor_id is not None and actor_id == recipient.pk:
        return None

    defaults = {
        "recipient": recipient,
        "actor": actor,
        "kind": kind,
        "title": _clip(title, NOTIFICATION_TITLE_MAX),
        "body": _clip(body, NOTIFICATION_BODY_MAX),
        "payload": dict(payload or {}),
    }
    with transaction.atomic():
        notification, _created = Notification.objects.get_or_create(
            dedupe_key=dedupe_key,
            defaults=defaults,
        )
    return notification


def mark_read(notification: Notification) -> Notification:
    """
    علامت‌گذاری یک اعلان به‌عنوان خوانده‌شده.

    idempotent است: اعلان خواندهٔ قبلی `read_at` خودش را نگه می‌دارد و
    زمان خواندن بازنویسی نمی‌شود.
    """
    if notification.read_at is not None:
        return notification
    notification.read_at = timezone.now()
    notification.save(update_fields=["read_at"])
    return notification


def mark_all_read(user) -> int:
    """
    خواندن همهٔ اعلان‌های خوانده‌نشدهٔ یک کاربر؛ خروجی تعداد رکوردهای تغییر‌یافته.

    اگر کاربر اعلان خوانده‌نشده نداشته باشد `0` برمی‌گردد (نه خطا).
    """
    return Notification.objects.filter(recipient=user, read_at__isnull=True).update(
        read_at=timezone.now()
    )


def unread_count(user) -> int:
    """شمارش اعلان‌های خوانده‌نشدهٔ یک کاربر."""
    return Notification.objects.filter(recipient=user, read_at__isnull=True).count()
