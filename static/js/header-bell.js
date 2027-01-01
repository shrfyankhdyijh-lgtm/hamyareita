/*
 * شمارندهٔ اعلان‌های خوانده‌نشده در هدر (فاز ۷الف).
 *
 * قواعد:
 *   * عدد از GET notifications/unread-count/ می‌آید.
 *   * صفر → نشان کاملاً مخفی؛ بیشتر از ۹۹ → «+99».
 *   * بدون polling پرشمار: فقط بارگذاری صفحه، pageshow/visibilitychange
 *     (با حداقل ۳۰ ثانیه فاصله از آخرین واکشی) و پس از هر اکشن خواندن
 *     (رویداد hamyar:notifications-changed). هیچ تایمر تکرارشونده‌ای وجود ندارد.
 *   * ۴۰۳ → نشان مخفی می‌ماند و هیچ پیام خطایی نمایش داده نمی‌شود.
 */
(function (global) {
  "use strict";

  var api = global.HamyarApi;
  var badge = document.querySelector("[data-bell-badge]");
  if (!api || !badge) {
    return;
  }

  var icon = document.querySelector("[data-bell-icon]");
  var iconIdle = icon ? icon.getAttribute("data-icon-idle") : "";
  var iconActive = icon ? icon.getAttribute("data-icon-active") : "";
  var MIN_INTERVAL_MS = 30000;
  var lastFetchAt = 0;
  var inFlight = false;

  function render(count) {
    var total = Number(count) || 0;
    if (total <= 0) {
      badge.hidden = true;
      badge.textContent = "";
      if (icon && iconIdle) {
        icon.src = iconIdle;
      }
      return;
    }
    badge.hidden = false;
    badge.textContent = total > 99 ? "+99" : String(total);
    if (icon && iconActive) {
      icon.src = iconActive;
    }
  }

  function refresh(force) {
    if (inFlight) {
      return Promise.resolve();
    }
    if (!force && Date.now() - lastFetchAt < MIN_INTERVAL_MS) {
      return Promise.resolve();
    }
    inFlight = true;
    return api.get("notifications/unread-count/").then(
      function (response) {
        inFlight = false;
        lastFetchAt = Date.now();
        render(response.data && response.data.unread);
      },
      function (error) {
        inFlight = false;
        lastFetchAt = Date.now();
        if (error && (error.status === 403 || error.status === 401)) {
          render(0);
        }
      }
    );
  }

  function onAuth(detail) {
    if (detail && detail.state === "authenticated") {
      refresh(true);
    } else {
      render(0);
    }
  }

  document.addEventListener("hamyar:auth", function (event) {
    onAuth(event.detail);
  });

  document.addEventListener("hamyar:notifications-changed", function () {
    refresh(true);
  });

  global.addEventListener("pageshow", function () {
    refresh(false);
  });

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) {
      refresh(false);
    }
  });

  // اگر وضعیت هویت پیش‌تر مشخص شده باشد (مثلاً اسکریپت دیرتر اجرا شود) از همان استفاده می‌شود
  if (global.HamyarAuth && global.HamyarAuth.state) {
    onAuth(global.HamyarAuth.state);
  }
})(window);
