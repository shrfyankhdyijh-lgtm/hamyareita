"""
آدرس دارایی‌های تصویری.

طبق تصمیم کارفرما در گام ۱، تصاویر و لوگوی موجود روی میزبان uupload.ir
دست‌نخورده می‌مانند: هیچ تصویری دانلود یا به پوشه static منتقل نمی‌شود.
این ماژول فقط برای پرهیز از تکرار مسیرهای بلند و پرخطا در ویوهاست و
مسیرها را عیناً همان مقادیر فایل‌های HTML اصلی نگه می‌دارد.
"""

_SITE_PATH = (
    "files/hamidkanoon/"
    "برنامک%20دستیار%20فروش%20و%20مدریت%20کانال%20های%20ایتا"
)


def asset(host: str, folder: str, filename: str) -> str:
    """ساخت آدرس کامل یک دارایی روی میزبان مشخص، بدون تغییر مسیر فعلی."""
    return f"https://{host}.uupload.ir/{_SITE_PATH}/{folder}/{filename}"


# لوگوی برند
BRAND_LOGO_HOME = asset("s31", "خانه", "brand_logo.jpeg")
BRAND_LOGO_ANALYTICS = asset("s23", "رشد%20و%20تحلیل", "brand_logo.jpeg")

# آواتار هدر (هر صفحه تصویر خودش را داشت و همان حفظ می‌شود)
AVATAR_HOME = asset("s31", "خانه", "02_avatar_placeholder.png")
AVATAR_SALES = asset("s31", "مدریت%20فروش", "02_avatar_placeholder.png")
AVATAR_ANALYTICS = asset("s23", "رشد%20و%20تحلیل", "02_avatar_placeholder.png")
AVATAR_CONTENT = asset("s41", "تولید%20محتوا", "01_avatar_profile.png")
AVATAR_COLLABORATION = asset("s21", "همکاری", "01_profile_avatar.png")

# دکمه بازگشت صفحه پروفایل
BACK_CHEVRON = asset("s31", "مدریت%20فروش", "10_chevron_orange.png")
