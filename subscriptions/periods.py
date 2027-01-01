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
    """تبدیل تاریخ میلادی (datetime.date) به تاریخ شمسی."""
    return jdatetime.date.fromgregorian(date=day)


def to_gregorian(jalali_day):
    """تبدیل تاریخ شمسی به datetime.date میلادی."""
    return jalali_day.togregorian()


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
    """آغاز `day` به‌صورت datetime آگاه از منطقهٔ زمانی پروژه."""
    naive = datetime.datetime.combine(day, datetime.time.min)
    return timezone.make_aware(naive, timezone.get_current_timezone())
