"""
سرویس‌های دامنهٔ فرصت همکاری.

تنها مسیر مجاز تغییر وضعیت؛ قواعد از `Opportunity.STATUS_TRANSITIONS` خوانده
می‌شود تا منبع قواعد یکتا بماند (API و تست‌ها هر دو به همین تابع تکیه می‌کنند).
"""
from django.utils import timezone

from django.db import IntegrityError, transaction

from collaboration import errors
from collaboration.errors import invalid_status_transition
from collaboration.models import CollaborationRequest, Opportunity
from notifications import services as notification_services
from notifications.models import Notification

# نگاشت گذر وضعیت درخواست به نوع اعلان (فاز ۶ سند)
REQUEST_EVENT_KINDS = {
    CollaborationRequest.Status.ACCEPTED: Notification.Kind.REQUEST_ACCEPTED,
    CollaborationRequest.Status.REJECTED: Notification.Kind.REQUEST_REJECTED,
    CollaborationRequest.Status.CANCELLED: Notification.Kind.REQUEST_CANCELLED,
}


def _notify_request_event(*, collaboration_request, kind: str, recipient, actor) -> None:
    """
    ثبت اعلان یک رخداد درخواست همکاری در **همان تراکنش** عملیات جاری.

    متن اعلان سرورساخته است و هیچ متن آزاد کاربری (متن پیام درخواست، شمارهٔ
    تلفن، initData) در آن نمی‌نشیند؛ `payload` هم فقط شناسه‌ها را دارد
    (`request_id`, `opportunity_id`, `channel_id`, `status`). قرارداد یکتایی
    `collab_request:<request_id>:<kind>` است (`notifications/services.py`).
    """
    opportunity = collaboration_request.opportunity
    if kind == Notification.Kind.REQUEST_CREATED:
        title = "درخواست همکاری جدید"
        body = f"برای فرصت «{opportunity.title}» درخواست همکاری جدیدی ثبت شد."
    elif kind == Notification.Kind.REQUEST_ACCEPTED:
        title = "درخواست همکاری پذیرفته شد"
        body = f"درخواست شما برای فرصت «{opportunity.title}» پذیرفته شد."
    elif kind == Notification.Kind.REQUEST_REJECTED:
        title = "درخواست همکاری رد شد"
        body = f"درخواست شما برای فرصت «{opportunity.title}» رد شد."
    else:
        title = "درخواست همکاری لغو شد"
        body = f"درخواست همکاری برای فرصت «{opportunity.title}» لغو شد."

    notification_services.notify(
        recipient=recipient,
        actor=actor,
        kind=kind,
        title=title,
        body=body,
        payload={
            "request_id": collaboration_request.pk,
            "opportunity_id": collaboration_request.opportunity_id,
            "channel_id": opportunity.channel_id,
            "status": collaboration_request.status,
        },
        dedupe_key=notification_services.dedupe_key_for_request(
            collaboration_request.pk, kind
        ),
    )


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


# ------------------------------------------------------- درخواست همکاری (فاز ۵)
def active_request_exists(opportunity, sender) -> bool:
    """آیا درخواست «در انتظار پاسخ» برای همین (فرصت، فرستنده) وجود دارد؟"""
    return CollaborationRequest.objects.filter(
        opportunity=opportunity,
        sender=sender,
        status=CollaborationRequest.ACTIVE_STATUS,
    ).exists()


def create_request(*, opportunity, sender, message: str) -> CollaborationRequest:
    """
    ثبت درخواست همکاری برای یک فرصت **منتشرشده**.

    قواعد (همه سمت سرور):
        * فرصت ناموجود/منتشرنشده → ۴۰۴ (وجود رکورد افشا نمی‌شود).
        * فرصت خودِ کاربر → `cannot_request_own_opportunity` (۴۰۰).
        * درخواست فعال تکراری → `duplicate_active_request` (۴۰۹)؛ این حالت هم با
          بررسی اولیه و هم با `IntegrityError` قید یک‌تایی پوشش داده می‌شود تا
          برخورد هم‌زمان به ۵۰۰ تبدیل نشود.
        * `receiver` همیشه مالک فرصت است (هرگز از بدنهٔ درخواست).

    عملیات داخل `transaction.atomic` و با `select_for_update` روی فرصت انجام
    می‌شود تا دو درخواست هم‌زمان نتوانند قید یک‌تایی را دور بزنند.
    """
    if opportunity is None or opportunity.status != Opportunity.Status.PUBLISHED:
        raise errors.opportunity_not_available_for_request()
    if opportunity.owner_id == sender.pk:
        raise errors.cannot_request_own_opportunity()

    with transaction.atomic():
        locked = Opportunity.objects.select_for_update().get(pk=opportunity.pk)
        if locked.status != Opportunity.Status.PUBLISHED:
            raise errors.opportunity_not_available_for_request()
        if active_request_exists(locked, sender):
            raise errors.duplicate_active_request()
        try:
            with transaction.atomic():
                created = CollaborationRequest.objects.create(
                    opportunity=locked,
                    sender=sender,
                    receiver_id=locked.owner_id,
                    message=message,
                    status=CollaborationRequest.DEFAULT_STATUS,
                )
        except IntegrityError:
            # برخورد هم‌زمان با قید یک‌تایی «یک درخواست فعال» → همان ۴۰۹
            raise errors.duplicate_active_request()

        # اعلان گیرنده (مالک فرصت) در همان تراکنش؛ اگر اینجا خطا رخ دهد،
        # کل عملیات (از جمله خود درخواست) rollback می‌شود.
        _notify_request_event(
            collaboration_request=created,
            kind=Notification.Kind.REQUEST_CREATED,
            recipient=created.receiver,
            actor=created.sender,
        )
        return created


def respond_to_request(*, request_id: int, target: str) -> CollaborationRequest:
    """
    تغییر وضعیت درخواست (accept/reject/cancel) با قفل ردیف.

    وضعیت فعلی **داخل تراکنش و زیر `select_for_update`** دوباره خوانده می‌شود؛
    بنابراین دو عملیات هم‌زمان (accept+reject، دو accept، accept+cancel) یکی
    برنده می‌شود و دیگری `invalid_status_transition` می‌گیرد (نه به‌روزرسانی
    گم‌شده/500).

    زمان‌ها در سرور ثبت می‌شوند: پذیرش/رد → `responded_at`، لغو → `cancelled_at`.
    """
    with transaction.atomic():
        locked = (
            CollaborationRequest.objects.select_for_update()
            .select_related(
                "opportunity",
                "opportunity__channel",
                "sender",
                "receiver",
                "sender__profile",
                "receiver__profile",
            )
            .get(pk=request_id)
        )
        current = locked.status
        if target not in CollaborationRequest.STATUS_TRANSITIONS.get(current, set()):
            raise invalid_status_transition(
                CollaborationRequest.Status(current).label,
                CollaborationRequest.Status(target).label,
            )

        locked.status = target
        update_fields = ["status", "updated_at"]
        now = timezone.now()
        if target in CollaborationRequest.RESPONDED_STATUSES:
            locked.responded_at = now
            update_fields.append("responded_at")
        if target == CollaborationRequest.Status.CANCELLED:
            locked.cancelled_at = now
            update_fields.append("cancelled_at")
        locked.save(update_fields=update_fields)

        # اعلان رخداد در همان تراکنش: پذیرش/رد → فرستنده، لغو → گیرنده (مالک فرصت).
        if target == CollaborationRequest.Status.CANCELLED:
            recipient, actor = locked.receiver, locked.sender
        else:
            recipient, actor = locked.sender, locked.receiver
        _notify_request_event(
            collaboration_request=locked,
            kind=REQUEST_EVENT_KINDS[target],
            recipient=recipient,
            actor=actor,
        )
        return locked
