/*
 * لایهٔ ارتباط با API (فاز ۷الف).
 *
 * این تنها فایلی است که پیشوند مسیر API («/api/v1/») را می‌شناسد؛ بقیهٔ فایل‌های
 * JS فقط مسیر نسبی (مثل "auth/me/" یا "notifications/") را به apiGet/apiPost
 * می‌دهند. تست دامنه (core/tests.py) همین قاعده را تضمین می‌کند.
 *
 * قواعد:
 *   * هیچ توکن یا کلید محرمانه‌ای در این فایل نیست؛ احراز هویت فقط با کوکی session است.
 *   * credentials: 'same-origin' تا کوکی session و csrftoken همراه درخواست برود.
 *   * متدهای تغییریابنده هدر X-CSRFToken را از کوکی csrftoken می‌خوانند.
 *   * پاسخ 2xx → {ok: true, status, data}
 *   * پاسخ غیر 2xx → Promise ردشده با {status, code, message, fields}
 *   * خطای شبکه/abort → {status: 0, code: "network_error", message: NETWORK_ERROR_MESSAGE}
 *   * هیچ traceback یا JSON خام به کاربر نمایش داده نمی‌شود؛ فقط message فارسی.
 */
(function (global) {
  "use strict";

  var API_BASE = "/api/v1/";
  var NETWORK_ERROR_MESSAGE = "ارتباط با سرور برقرار نشد؛ دوباره تلاش کن";
  var DEFAULT_ERROR_MESSAGE = "خطای نامشخص رخ داد.";
  var SAFE_METHODS = { GET: true, HEAD: true, OPTIONS: true };

  function getCookie(name) {
    var parts = ("; " + document.cookie).split("; " + name + "=");
    if (parts.length !== 2) {
      return "";
    }
    return decodeURIComponent(parts.pop().split(";").shift() || "");
  }

  function buildUrl(path) {
    return API_BASE + String(path || "").replace(/^\/+/, "");
  }

  function parseJson(text) {
    if (!text) {
      return null;
    }
    try {
      return JSON.parse(text);
    } catch (error) {
      return null;
    }
  }

  function request(method, path, body) {
    var options = {
      method: method,
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" }
    };

    if (!SAFE_METHODS[method]) {
      var token = getCookie("csrftoken");
      if (token) {
        options.headers["X-CSRFToken"] = token;
      }
    }
    if (body !== undefined && body !== null) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }

    return fetch(buildUrl(path), options).then(
      function (response) {
        return response.text().then(function (text) {
          var data = parseJson(text);
          if (response.ok) {
            return { ok: true, status: response.status, data: data || {} };
          }
          throw {
            status: response.status,
            code: (data && typeof data.code === "string" && data.code) || "error",
            message:
              (data && typeof data.message === "string" && data.message) ||
              DEFAULT_ERROR_MESSAGE,
            fields: (data && data.fields) || null
          };
        });
      },
      function () {
        throw {
          status: 0,
          code: "network_error",
          message: NETWORK_ERROR_MESSAGE,
          fields: null
        };
      }
    );
  }

  function apiGet(path) {
    return request("GET", path, null);
  }

  function apiPost(path, body) {
    return request("POST", path, body === undefined ? {} : body);
  }

  global.apiGet = apiGet;
  global.apiPost = apiPost;
  global.HamyarApi = {
    get: apiGet,
    post: apiPost,
    networkErrorMessage: NETWORK_ERROR_MESSAGE
  };
})(window);
