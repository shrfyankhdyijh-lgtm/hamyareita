/*
 * صفحهٔ اعلان‌ها (فاز ۷الف) — /notifications/
 *
 * قواعد:
 *   * فهرست از GET notifications/ (بدون فیلتر، ترتیب پیش‌فرض)؛ «بارگذاری بیشتر»
 *     با پارامتر page تا تمام شدن next. هیچ حذف/بایگانی اعلانی وجود ندارد.
 *   * باز کردن صفحه به‌تنهایی هیچ اعلانی را خوانده نمی‌کند؛ خواندن فقط با کلیک.
 *   * هر اعلان فقط یک‌بار قابل علامت‌گذاری است؛ دکمه در حین درخواست غیرفعال است
 *     و پس از موفقیت با نشان «خوانده شد» جایگزین می‌شود.
 *   * متن‌ها با textContent نوشته می‌شوند؛ هیچ HTML خامی از دادهٔ سرور ساخته نمی‌شود.
 *   * هیچ پیشوند مسیر API در این فایل نیست؛ همه از HamyarApi می‌آید.
 */
(function (global) {
  "use strict";

  var api = global.HamyarApi;
  var page = document.querySelector("[data-notifications-page]");
  if (!api || !page) {
    return;
  }

  var listEl = page.querySelector("[data-notif-list]");
  var moreBtn = page.querySelector("[data-load-more]");
  var moreError = page.querySelector("[data-more-error]");
  var retryBtn = page.querySelector("[data-retry]");
  var readAllBtn = page.querySelector("[data-read-all]");
  var anonymousText = page.querySelector("[data-anonymous-text]");
  var errorText = page.querySelector("[data-error-text]");

  var iconClock = page.getAttribute("data-icon-clock") || "";
  var iconCheck = page.getAttribute("data-icon-check") || "";

  var STATE_NAMES = ["loading", "error", "empty", "anonymous"];
  var stateEls = {};
  STATE_NAMES.forEach(function (name) {
    stateEls[name] = page.querySelector('[data-state="' + name + '"]');
  });

  var nextPage = null;
  var busy = false;

  // ------------------------------------------------------------- نمایش حالت
  function showState(name) {
    STATE_NAMES.forEach(function (key) {
      var el = stateEls[key];
      if (el) {
        el.hidden = key !== name;
      }
    });
  }

  function setReadAllEnabled(enabled) {
    if (!readAllBtn) {
      return;
    }
    readAllBtn.disabled = !enabled;
    readAllBtn.setAttribute("aria-disabled", enabled ? "false" : "true");
  }

  function hasUnreadItems() {
    return Boolean(listEl.querySelector(".notif-item.is-unread"));
  }

  function notifyChanged() {
    try {
      document.dispatchEvent(new CustomEvent("hamyar:notifications-changed"));
    } catch (error) {
      /* بی‌اثر */
    }
  }

  // --------------------------------------------------------------- قالب‌بندی
  function formatDate(iso) {
    var date = new Date(iso);
    if (isNaN(date.getTime())) {
      return "";
    }
    try {
      return (
        date.toLocaleDateString("fa-IR") +
        " " +
        date.toLocaleTimeString("fa-IR", { hour: "2-digit", minute: "2-digit" })
      );
    } catch (error) {
      return date.toLocaleDateString("fa-IR");
    }
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined) {
      node.textContent = text;
    }
    return node;
  }

  function icon(src, className) {
    var img = document.createElement("img");
    img.src = src;
    img.alt = "";
    img.setAttribute("aria-hidden", "true");
    img.className = className;
    return img;
  }

  function readBadge() {
    return el("span", "notif-read-badge", "خوانده شد");
  }

  function buildReadButton(itemId, itemEl) {
    var button = el("button", "notif-read-btn");
    button.type = "button";
    button.setAttribute("data-read-btn", "");
    button.setAttribute("aria-label", "علامت‌گذاری به‌عنوان خوانده‌شده");
    button.appendChild(icon(iconCheck, "notif-btn-icon"));
    button.appendChild(el("span", null, "خوانده شد"));
    button.addEventListener("click", function () {
      markRead(itemId, button, itemEl);
    });
    return button;
  }

  function buildItem(item) {
    var isRead = Boolean(item.is_read);
    var itemEl = el("li", "notif-item " + (isRead ? "is-read" : "is-unread"));
    itemEl.setAttribute("data-notif-id", String(item.id));

    var top = el("div", "notif-item-top");
    top.appendChild(el("span", "notif-kind", item.kind_label || ""));
    if (!isRead) {
      var dot = el("span", "notif-unread-dot");
      dot.setAttribute("aria-label", "خوانده‌نشده");
      top.appendChild(dot);
    }
    itemEl.appendChild(top);

    itemEl.appendChild(el("h3", "notif-title", item.title || ""));
    if (item.body) {
      itemEl.appendChild(el("p", "notif-body", item.body));
    }

    var meta = el("div", "notif-meta");
    if (item.actor && item.actor.display_name) {
      meta.appendChild(el("span", "notif-actor", item.actor.display_name));
    }
    var time = el("span", "notif-time");
    time.appendChild(icon(iconClock, "notif-time-icon"));
    time.appendChild(document.createTextNode(formatDate(item.created_at)));
    meta.appendChild(time);
    itemEl.appendChild(meta);

    var action = el("div", "notif-action");
    action.appendChild(isRead ? readBadge() : buildReadButton(item.id, itemEl));
    itemEl.appendChild(action);

    return itemEl;
  }

  // ------------------------------------------------------------------ خواندن
  function applyRead(itemEl) {
    itemEl.classList.remove("is-unread");
    itemEl.classList.add("is-read");
    var dot = itemEl.querySelector(".notif-unread-dot");
    if (dot) {
      dot.remove();
    }
    var action = itemEl.querySelector(".notif-action");
    if (action) {
      action.textContent = "";
      action.appendChild(readBadge());
    }
  }

  function markRead(itemId, button, itemEl) {
    if (button.disabled) {
      return;
    }
    button.disabled = true;
    button.setAttribute("aria-disabled", "true");
    button.setAttribute("aria-busy", "true");
    button.classList.add("is-busy");

    api.post("notifications/" + itemId + "/read/", {}).then(
      function (response) {
        applyRead(itemEl);
        if (response && response.data) {
          itemEl.setAttribute("data-read-at", response.data.read_at || "");
        }
        setReadAllEnabled(hasUnreadItems());
        notifyChanged();
      },
      function (error) {
        button.disabled = false;
        button.removeAttribute("aria-disabled");
        button.removeAttribute("aria-busy");
        button.classList.remove("is-busy");
        if (moreError) {
          moreError.hidden = false;
          moreError.textContent = (error && error.message) || api.networkErrorMessage;
        }
      }
    );
  }

  function markAllRead() {
    if (!readAllBtn || readAllBtn.disabled) {
      return;
    }
    readAllBtn.disabled = true;
    readAllBtn.setAttribute("aria-disabled", "true");
    readAllBtn.setAttribute("aria-busy", "true");

    api.post("notifications/read-all/", {}).then(
      function () {
        readAllBtn.removeAttribute("aria-busy");
        notifyChanged();
        loadFirst();
      },
      function (error) {
        readAllBtn.removeAttribute("aria-busy");
        readAllBtn.disabled = false;
        readAllBtn.setAttribute("aria-disabled", "false");
        if (moreError) {
          moreError.hidden = false;
          moreError.textContent = (error && error.message) || api.networkErrorMessage;
        }
      }
    );
  }

  // ------------------------------------------------------------------ فهرست
  function pageFromNext(next) {
    if (!next) {
      return null;
    }
    try {
      var parsed = new URL(next, global.location.origin);
      var value = parsed.searchParams.get("page");
      var number = value ? parseInt(value, 10) : NaN;
      return isNaN(number) ? null : number;
    } catch (error) {
      return null;
    }
  }

  function updateMoreButton() {
    if (!moreBtn) {
      return;
    }
    moreBtn.hidden = nextPage === null;
    moreBtn.disabled = false;
    moreBtn.removeAttribute("aria-busy");
  }

  function fetchPage(pageNumber, reset) {
    if (busy) {
      return Promise.resolve();
    }
    busy = true;
    if (moreError) {
      moreError.hidden = true;
      moreError.textContent = "";
    }
    if (moreBtn && !reset) {
      moreBtn.disabled = true;
      moreBtn.setAttribute("aria-busy", "true");
    }

    var path = pageNumber > 1 ? "notifications/?page=" + pageNumber : "notifications/";
    return api.get(path).then(
      function (response) {
        busy = false;
        var data = response.data || {};
        var results = Array.isArray(data.results) ? data.results : [];
        if (reset) {
          listEl.textContent = "";
        }
        results.forEach(function (item) {
          listEl.appendChild(buildItem(item));
        });
        nextPage = pageFromNext(data.next);
        updateMoreButton();
        if (reset) {
          showState(listEl.children.length ? null : "empty");
          setReadAllEnabled(hasUnreadItems());
        }
      },
      function (error) {
        busy = false;
        var message = (error && error.message) || api.networkErrorMessage;
        if (reset) {
          listEl.textContent = "";
          nextPage = null;
          updateMoreButton();
          if (errorText) {
            errorText.textContent = message;
          }
          showState("error");
          setReadAllEnabled(false);
        } else {
          updateMoreButton();
          if (moreError) {
            moreError.hidden = false;
            moreError.textContent = message;
          }
        }
      }
    );
  }

  function loadFirst() {
    nextPage = null;
    if (moreBtn) {
      moreBtn.hidden = true;
    }
    showState("loading");
    return fetchPage(1, true);
  }

  // ------------------------------------------------------------------- رویداد
  if (moreBtn) {
    moreBtn.addEventListener("click", function () {
      if (nextPage === null) {
        return;
      }
      fetchPage(nextPage, false);
    });
  }

  if (retryBtn) {
    retryBtn.addEventListener("click", function () {
      loadFirst();
    });
  }

  if (readAllBtn) {
    readAllBtn.addEventListener("click", markAllRead);
  }

  setReadAllEnabled(false);

  function onAuth(detail) {
    var authenticated = Boolean(detail && detail.state === "authenticated");
    if (authenticated) {
      loadFirst();
      return;
    }
    listEl.textContent = "";
    nextPage = null;
    updateMoreButton();
    if (anonymousText) {
      anonymousText.textContent =
        (detail && detail.message) || "برای استفاده از حساب، برنامه را از داخل ایتا باز کنید";
    }
    showState("anonymous");
    setReadAllEnabled(false);
  }

  document.addEventListener("hamyar:auth", function (event) {
    onAuth(event.detail);
  });

  // اگر وضعیت هویت پیش‌تر مشخص شده باشد (مثلاً اسکریپت دیرتر اجرا شود) از همان استفاده می‌شود
  if (global.HamyarAuth && global.HamyarAuth.state) {
    onAuth(global.HamyarAuth.state);
  }
})(window);
