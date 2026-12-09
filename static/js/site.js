(function () {
  "use strict";
  var data = {};
  try { data = JSON.parse(document.getElementById("i18n-data").textContent); } catch (e) {}

  // Translated strings for scripts. Falls back to the English key.
  function t(key, vars) {
    var s = data[key] || key;
    if (vars) Object.keys(vars).forEach(function (k) { s = s.split("{" + k + "}").join(vars[k]); });
    return s;
  }
  var toastEl = document.getElementById("toast");
  var toastTimer;
  function toast(msg, ms) {
    if (!toastEl) return;
    toastEl.textContent = msg; toastEl.hidden = false;
    clearTimeout(toastTimer); toastTimer = setTimeout(function () { toastEl.hidden = true; }, ms || 2200);
  }
  window.BR = { t: t, toast: toast, lang: document.documentElement.lang || "en" };

  // ---- Theme (light / dark), remembered in this browser ----
  var root = document.documentElement;
  var btn = document.getElementById("theme-toggle");
  var COLORS = { light: "#eef1f7", dark: "#0a0f1e" };
  function applyMeta() {
    var metas = document.querySelectorAll('meta[name="theme-color"]');
    metas.forEach(function (m, i) { if (i) m.remove(); });
    if (metas[0]) { metas[0].removeAttribute("media"); metas[0].setAttribute("content", COLORS[root.dataset.theme] || COLORS.light); }
  }
  function label() {
    if (btn) btn.setAttribute("aria-label", t(root.dataset.theme === "dark" ? "Switch to light mode" : "Switch to dark mode"));
  }
  if (btn) {
    btn.addEventListener("click", function () {
      var next = root.dataset.theme === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      try { localStorage.setItem("br_theme", next); } catch (e) {}
      label(); applyMeta();
    });
  }
  label(); applyMeta();
  try {
    var mq = window.matchMedia("(prefers-color-scheme: dark)");
    var follow = function (e) {
      var saved = null;
      try { saved = localStorage.getItem("br_theme"); } catch (err) {}
      if (saved !== "light" && saved !== "dark") { root.dataset.theme = e.matches ? "dark" : "light"; label(); applyMeta(); }
    };
    if (mq.addEventListener) mq.addEventListener("change", follow);
  } catch (e) {}

  // ---- Language menu: close on outside click or Escape ----
  var menu = document.getElementById("lang-menu");
  if (menu) {
    document.addEventListener("click", function (e) { if (menu.open && !menu.contains(e.target)) menu.open = false; });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && menu.open) { menu.open = false; menu.querySelector("summary").focus(); }
    });
  }
})();
