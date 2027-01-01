"""
تعیین بازهٔ مصرف ماهانهٔ پلن (برای شمارش سفارش‌ها و اعتبار AI).

مرزهای بازه بر مبنای **تقویم هجری شمسی (جلالی)** و با ساعت محلی پروژه
(`TIME_ZONE = Asia/Tehran`) حساب می‌شوند. این ماژول نقطهٔ واحد تعریف بازه است؛
هر تغییر در قاعدهٔ بازه («ماه شمسی» به هر قاعدهٔ دیگر) فقط باید همین‌جا انجام شود.
"""
import datetime

import jdatetime
from django.utils import timezone


def to_jalali(day):
    """تبدیل تاریخ میلادی به تاریخ شمسی (روز محلی Asia/Tehran مبنای تبدیل است)."""
    return jdatetime.date.fromgregorian(date=to_local_date(day))


def to_gregorian(jalali_day):
    """تبدیل تاریخ شمسی به datetime.date میلادی."""
    return jalali_day.togregorian()


def to_local_date(value):
    """
    تبدیل `value` به «روز محلی» پروژه (Asia/Tehran).

    - `datetime.date` بدون تغییر برمی‌گردد.
    - `datetime` آگاه از منطقهٔ زمانی: با `timezone.localtime` به روز محلی
      Asia/Tehran تبدیل می‌شود (یک شیء از پیش Tehran دقیقاً همان روز می‌ماند،
      پس تبدیل idempotent است و شیفت دوباره رخ نمی‌دهد).
    - `datetime` ساده (naive): روز آن در نظر گرفته می‌شود (فرض محلی).
    """
    if isinstance(value, datetime.datetime):
        if timezone.is_aware(value):
            return timezone.localtime(value).date()
        return value.date()
    return value


def month_start(jalali_year, jalali_month):
    """اولین روز یک ماه شمسی به‌صورت تاریخ میلادی."""
    return to_gregorian(jdatetime.date(jalali_year, jalali_month, 1))


def period_start_for(day):
    """اولین روزِ ماه شمسی‌ای که `day` در آن قرار دارد."""
    jalali = to_jalali(day)
    return month_start(jalali.year, jalali.month)


def next_period_start_for(day):
    """اولین روزِ ماه شمسی بعد (شروع بازهٔ بعد) نسبت به `day`."""
    jalali = to_jalali(day)
    if jalali.month == 12:
        return month_start(jalali.year + 1, 1)
    return month_start(jalali.year, jalali.month + 1)


def period_end_for(day):
    """آخرین روزِ ماه شمسی جاری (شامل) — یک روز پیش از شروع بازهٔ بعد."""
    return next_period_start_for(day) - datetime.timedelta(days=1)


def current_period_start():
    """اولین روزِ بازهٔ مصرف جاری بر اساس تاریخ محلی پروژه (Asia/Tehran)."""
    return period_start_for(timezone.localdate())


def local_midnight(day):
    """
    آغازِ روز محلی `day` به‌صورت datetime آگاه از منطقهٔ زمانی پروژه.

    ورودی می‌تواند `datetime.date` یا `datetime` (آگاه/ساده) باشد؛ پیش از ساخت
    نیمه‌شب، با `to_local_date` به روز محلی Asia/Tehran تبدیل می‌شود. بنابراین
    تابع idempotent است: اگر ورودی از پیش نیمه‌شب محلی باشد، دوباره جابه‌جا نمی‌شود.
    """
    local_day = to_local_date(day)
    naive = datetime.datetime.combine(local_day, datetime.time.min)
    return timezone.make_aware(naive, timezone.get_current_timezone())
