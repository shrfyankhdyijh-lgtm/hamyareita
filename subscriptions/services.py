"""سرویس‌های اشتراک: تعیین اشتراک مؤثر کاربر و کنترل سقف سفارش ماهانه."""
from django.db import transaction

from core.api import plan_limit_reached
from subscriptions.models import Plan, Subscription
from subscriptions.periods import current_period_start, local_midnight, next_period_start_for


def get_subscription(user):
    """
    اشتراک کاربر را برمی‌گرداند و در نبود آن، اشتراک پلن «رایگان» می‌سازد
    (کاربر بدون اشتراک = پلن رایگان). بازهٔ مصرف هم در همین فراخوانی تازه می‌شود.
    """
    subscription = (
        Subscription.objects.filter(user=user).select_related("plan").first()
    )
    if subscription is None:
        subscription = Subscription.objects.create(
            user=user,
            plan=free_plan(),
            usage_period_start=current_period_start(),
        )
        return subscription

    if subscription.refresh_usage_period():
        subscription.save(
            update_fields=["usage_period_start", "orders_this_month", "ai_credits_used"]
        )
    return subscription


def free_plan():
    """پلن رایگان؛ data migration تضمین می‌کند که همیشه وجود دارد."""
    return Plan.objects.get(code=Plan.Code.FREE)


def period_start_datetime(subscription):
    """آغاز بازهٔ مصرف (نیمه‌شب اول ماه شمسی) آگاه از منطقهٔ زمانی پروژه."""
    start = subscription.usage_period_start or current_period_start()
    return local_midnight(start)


def period_end_datetime(subscription):
    """پایان **انحصاری** بازه (نیمه‌شب اول ماه شمسی بعد)."""
    start = subscription.usage_period_start or current_period_start()
    return local_midnight(next_period_start_for(start))


def count_orders_in_period(subscription):
    """
    شمارش سفارش‌های بازهٔ جاری مستقیماً از پایگاه داده (منبع حقیقت).

    مبنای شمارش «زمان ثبت سفارش» (created_at) است، نه تاریخ دلخواهی که کاربر
    برای سفارش انتخاب می‌کند؛ چون سقف پلن دربارهٔ میزان استفاده از سرویس است.
    """
    from sales.models import Order

    start_dt = period_start_datetime(subscription)
    end_dt = period_end_datetime(subscription)
    return Order.objects.filter(
        owner_id=subscription.user_id,
        created_at__gte=start_dt,
        created_at__lt=end_dt,
    ).count()


@transaction.atomic
def consume_order_quota(subscription):
    """
    سقف سفارش ماهانه را در سرور کنترل و یک واحد از سهمیه را مصرف می‌کند (AC-12).

    این تابع باید پیش از ساخت سفارش و در همان تراکنش فراخوانی شود؛ در صورت
    خطا تراکنش برمی‌گردد و شمارنده نشت نمی‌کند.
    """
    locked = Subscription.objects.select_for_update().select_related("plan").get(
        pk=subscription.pk
    )
    if locked.refresh_usage_period():
        locked.save(
            update_fields=["usage_period_start", "orders_this_month", "ai_credits_used"]
        )

    used = count_orders_in_period(locked)
    if used >= locked.plan.max_orders_per_month:
        raise plan_limit_reached()

    # شمارندهٔ نمایشی (orders_this_month) آینهٔ شمارش پایگاه داده است.
    locked.orders_this_month = used + 1
    locked.save(update_fields=["orders_this_month", "updated_at"])
    return locked


def usage_snapshot(user):
    """خلاصهٔ مصرف کاربر برای نمایش در پروفایل (بدون افشای داده حساس)."""
    subscription = get_subscription(user)
    used = count_orders_in_period(subscription)
    if subscription.orders_this_month != used:
        subscription.orders_this_month = used
        subscription.save(update_fields=["orders_this_month", "updated_at"])

    plan = subscription.plan
    return {
        "plan": {
            "code": plan.code,
            "name": plan.name,
            "max_orders_per_month": plan.max_orders_per_month,
            "max_ai_credits_per_month": plan.max_ai_credits_per_month,
        },
        "usage": {
            "orders_this_month": subscription.orders_this_month,
            "ai_credits_used": subscription.ai_credits_used,
            "usage_period_start": subscription.usage_period_start,
        },
    }
