"""
بارگذاری اولیهٔ چهار پلن اشتراک (data migration).

اعداد سقف‌ها عیناً از جدول «پلن‌های اشتراک» سند نیازمندی MVP گرفته شده‌اند:
سفارش در ماه ۳۰/۲۰۰/۱۰۰۰/۵۰۰۰ و اعتبار AI در ماه ۱۰/۱۰۰/۵۰۰/۱۵۰۰،
تعداد فروشگاه/کانال ۱/۱/۱/۳ و تعداد کاربران ۱/۱/۳/۱۰.
پلن «حرفه‌ای» با برچسب «پیشنهاد ویژه» مشخص شده است.
"""
from django.db import migrations

PLANS = [
    {
        "code": "free",
        "name": "رایگان",
        "max_orders_per_month": 30,
        "max_ai_credits_per_month": 10,
        "max_channels": 1,
        "max_users": 1,
        "features": "مدیریت یک کانال/فروشگاه\nثبت محصول و سفارش\nگزارش‌های پایه",
        "price": 0,
        "is_featured": False,
        "is_active": True,
        "sort_order": 1,
    },
    {
        "code": "basic",
        "name": "پایه",
        "max_orders_per_month": 200,
        "max_ai_credits_per_month": 100,
        "max_channels": 1,
        "max_users": 1,
        "features": "مدیریت یک کانال/فروشگاه\nسقف سفارش بالاتر\nاعتبار بیشتر تولید محتوا",
        "price": 0,
        "is_featured": False,
        "is_active": True,
        "sort_order": 2,
    },
    {
        "code": "pro",
        "name": "حرفه‌ای",
        "max_orders_per_month": 1000,
        "max_ai_credits_per_month": 500,
        "max_channels": 1,
        "max_users": 3,
        "features": "مدیریت یک کانال/فروشگاه\nتا ۳ کاربر\nگزارش‌های کامل فروش و رشد",
        "price": 0,
        "is_featured": True,
        "is_active": True,
        "sort_order": 3,
    },
    {
        "code": "max",
        "name": "مکس",
        "max_orders_per_month": 5000,
        "max_ai_credits_per_month": 1500,
        "max_channels": 3,
        "max_users": 10,
        "features": "تا ۳ کانال/فروشگاه\nتا ۱۰ کاربر\nبیشترین سقف سفارش و اعتبار AI",
        "price": 0,
        "is_featured": False,
        "is_active": True,
        "sort_order": 4,
    },
]


def load_plans(apps, schema_editor):
    Plan = apps.get_model("subscriptions", "Plan")
    for payload in PLANS:
        Plan.objects.update_or_create(code=payload["code"], defaults=payload)


def unload_plans(apps, schema_editor):
    Plan = apps.get_model("subscriptions", "Plan")
    Plan.objects.filter(code__in=[plan["code"] for plan in PLANS]).delete()


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0001_initial")]

    operations = [migrations.RunPython(load_plans, unload_plans)]
