/*
 * نوار ناوبری پایین مشترک — رفتار پیشرونده (Progressive enhancement).
 *
 * تشخیص تب فعال به‌صورت پیش‌فرض در سمت سرور انجام می‌شود
 * (کلاس active روی آیتم مربوطه و aria-current="page").
 * این فایل فقط fallback است: اگر در خروجی رندرشده تب فعالی وجود نداشت
 * (مثلاً هنگام مشاهده فایل HTML پیش از مهاجرت به Django)، تب فعال
 * از روی مسیر فعلی صفحه تشخیص داده می‌شود.
 */
(function () {
  "use strict";

  var nav = document.querySelector(".bottom-nav");
  if (!nav) {
    return;
  }

  var items = nav.querySelectorAll(".nav-item");
  if (!items.length) {
    return;
  }

  // سرور تب فعال را تعیین کرده است؛ این فایل دخالت نمی‌کند.
  if (nav.querySelector(".nav-item.active")) {
    return;
  }

  var routes = {
    "/": "home",
    "/sales/": "sales",
    "/analytics/": "analytics",
    "/content/": "content",
    "/collaboration/": "collaboration",
    // مسیرهای قدیمی (پیش از ریدایرکت به مسیرهای Django)
    "index.html": "home",
    "sales.html": "sales",
    "analytics.html": "analytics",
    "content.html": "content",
    "collaboration.html": "collaboration",
  };

  var path = window.location.pathname;
  // برای مسیرهایی مثل /profile/ مقدار pop خالی است؛ نباید به index.html برگردد.
  var fileName = path.split("/").pop();
  var key =
    routes[path] ||
    routes[path.replace(/\/$/, "") + "/"] ||
    (fileName ? routes[fileName] : undefined);

  if (!key) {
    // صفحه پروفایل آیتم ناوبری ندارد؛ هیچ تبی فعال نمی‌شود.
    return;
  }

  var list = Array.prototype.slice.call(items);
  var index = list.findIndex(function (item) {
    return item.dataset.nav === key;
  });

  if (index < 0) {
    return;
  }

  var activeItem = list[index];
  activeItem.classList.add("active");
  activeItem.setAttribute("aria-current", "page");

  // حذف خط جداکننده آیتم سمت راست تب فعال (هم‌رفتار با منطق سمت سرور)
  if (index > 0) {
    list[index - 1].classList.add("hide-divider");
  }
})();
