"""
سرویس‌های دامنهٔ فرصت همکاری.

تنها مسیر مجاز تغییر وضعیت؛ قواعد از `Opportunity.STATUS_TRANSITIONS` خوانده
می‌شود تا منبع قواعد یکتا بماند (API و تست‌ها هر دو به همین تابع تکیه می‌کنند).
"""
from django.utils import timezone

from collaboration.errors import invalid_status_transition
from collaboration.models import Opportunity


def change_status(opportunity: Opportunity, target: str) -> Opportunity:
    """
    وضعیت فرصت را به `target` می‌برد اگر انتقال مجاز باشد؛ در غیر این صورت
    خطای `invalid_status_transition` می‌دهد.

    قاعدهٔ زمان انتشار: فقط هنگام ورود به `published`، `published_at` با زمان
    فعلی سرور پر می‌شود. بایگانی‌کردن، `published_at` قبلی را پاک نمی‌کند تا
    سابقهٔ انتشار برای گزارش‌گیری باقی بماند.
    """
    current = opportunity.status
    allowed = Opportunity.STATUS_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise invalid_status_transition(
            Opportunity.Status(current).label,
            Opportunity.Status(target).label,
        )

    opportunity.status = target
    update_fields = ["status", "updated_at"]
    if target == Opportunity.Status.PUBLISHED:
        opportunity.published_at = timezone.now()
        update_fields.append("published_at")
    opportunity.save(update_fields=update_fields)
    return opportunity
