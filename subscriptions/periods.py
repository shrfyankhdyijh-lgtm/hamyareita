"""
تعیین بازهٔ مصرف ماهانهٔ پلن (برای شمارش سفارش‌ها و اعتبار AI).

TODO(فاز بعد): مرزهای بازه در حال حاضر بر مبنای تقویم میلادی است تا هیچ
وابستگی تقویمی به پروژه اضافه نشود. اگر کارفرما بازهٔ «ماه شمسی» را تأیید کند،
فقط همین ماژول باید تغییر کند (نقطهٔ واحد تعریف بازه).
"""
from django.utils import timezone


def period_start_for(day):
    """اولین روز بازهٔ مصرف که `day` در آن قرار دارد."""
    return day.replace(day=1)


def current_period_start():
    """اولین روز بازهٔ مصرف جاری بر اساس تاریخ محلی پروژه (Asia/Tehran)."""
    return period_start_for(timezone.localdate())
