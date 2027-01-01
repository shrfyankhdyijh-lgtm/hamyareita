/*
 * bootstrap هویت کاربر در هر صفحه (فاز ۷الف).
 *
 * جریان (مطابق docs/auth.md و docs/ui_wiring.md):
 *   1) GET auth/me/ — اگر ۲۰۰ شد، کاربر وارد است.
 *   2) اگر ۴۰۳/۴۰۱ بود و initData در دسترس بود → POST auth/eitaa/ با {init_data}.
 *   3) اگر initData نبود (مثلاً مرورگر دسکتاپ) هیچ هویت جعلی ساخته نمی‌شود؛
 *      حالت «ناشناس» اعلام می‌شود تا صفحه پیام مناسب را نشان دهد.
 *
 * منبع initData طبق eitaa_docs/06_jssdk_reference.md: شیء `window.Eitaa.WebApp`
 * (فیلد `initData`). ترتیب بررسی: Eitaa.WebApp → EitaaWebApp → Telegram.WebApp →
 * پارامتر query به نام initData.
 *
 * مقدار localStorage (مثل eitaa_user) هیچ‌گاه مبنای هویت سروری نیست؛ فقط برای
 * نمایش اولیهٔ نام استفاده می‌شود و هیچ کلید جدیدی برای دادهٔ سروری ساخته نمی‌شود.
 */
(function (global) {
  "use strict";

  var api = global.HamyarApi;
  if (!api) {
    return;
  }

  var MESSAGES = {
    no_init_data: "برای استفاده از حساب، برنامه را از داخل ایتا باز کنید",
    login_failed: "ورود به حساب انجام نشد؛ برنامه را دوباره از ایتا باز کنید",
    network_error: api.networkErrorMessage
  };

  function readInitData() {
    var readers = [
      function () {
        return global.Eitaa && global.Eitaa.WebApp && global.Eitaa.WebApp.initData;
      },
      function () {
        return global.EitaaWebApp && global.EitaaWebApp.initData;
      },
      function () {
        return global.Telegram && global.Telegram.WebApp && global.Telegram.WebApp.initData;
      },
      function () {
        return new URLSearchParams(global.location.search).get("initData");
      }
    ];

    for (var index = 0; index < readers.length; index += 1) {
      try {
        var value = readers[index]();
        if (typeof value === "string" && value) {
          return value;
        }
      } catch (error) {
        /* این منبع در دسترس نیست؛ منبع بعدی بررسی می‌شود. */
      }
    }
    return "";
  }

  function setDisplayName(name) {
    var nodes = document.querySelectorAll("[data-user-name]");
    for (var index = 0; index < nodes.length; index += 1) {
      nodes[index].textContent = name || "";
    }
  }

  function announce(state, user, reason) {
    var detail = {
      state: state,
      user: user || null,
      reason: reason || null,
      message: reason ? MESSAGES[reason] || "" : ""
    };
    HamyarAuth.state = detail;
    try {
      document.dispatchEvent(new CustomEvent("hamyar:auth", { detail: detail }));
    } catch (error) {
      /* مرورگرهای قدیمی بدون CustomEvent: بی‌اثر */
    }
    return detail;
  }

  function loginWithInitData() {
    var initData = readInitData();
    if (!initData) {
      return Promise.resolve(announce("anonymous", null, "no_init_data"));
    }
    return api.post("auth/eitaa/", { init_data: initData }).then(
      function (response) {
        var user = (response.data && response.data.user) || null;
        setDisplayName(user && user.display_name);
        return announce("authenticated", user, null);
      },
      function (error) {
        var reason = error && error.status === 0 ? "network_error" : "login_failed";
        return announce("anonymous", null, reason);
      }
    );
  }

  function bootstrap() {
    return api.get("auth/me/").then(
      function (response) {
        var user = (response.data && response.data.user) || null;
        setDisplayName(user && user.display_name);
        return announce("authenticated", user, null);
      },
      function (error) {
        if (error && (error.status === 403 || error.status === 401)) {
          return loginWithInitData();
        }
        return announce("anonymous", null, "network_error");
      }
    );
  }

  var HamyarAuth = {
    ready: null,
    state: null,
    readInitData: readInitData,
    messages: MESSAGES
  };
  global.HamyarAuth = HamyarAuth;

  HamyarAuth.ready = bootstrap();
})(window);
