"""کمکی‌های قالب‌بندی خروجی بخش فروش."""
from decimal import Decimal, InvalidOperation


def money(value):
    """
    مبالغ تومانی در API به‌صورت رشتهٔ عدد صحیح برگردانده می‌شوند تا خطای
    شناوری (float) رخ ندهد و رابط کاربری بدون تغییر، همان عدد را نمایش دهد.
    """
    if value is None:
        value = Decimal(0)
    try:
        return str(int(Decimal(value).quantize(Decimal("1"))))
    except (InvalidOperation, TypeError, ValueError):
        return "0"
