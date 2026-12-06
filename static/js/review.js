(function () {
  "use strict";
  var root = document.getElementById("review");
  var original = JSON.parse(document.getElementById("original-data").textContent).text;
  var generated = JSON.parse(document.getElementById("generated-data").textContent);
  var briefId = root.dataset.briefId || "";
  var fields = {
    brief: document.getElementById("brief-text"),
    checklist: document.getElementById("checklist-text"),
    questions: document.getElementById("questions-text")
  };
  var toastEl = document.getElementById("toast");
  var saveState = document.getElementById("save-state");

  function toast(msg) {
    toastEl.textContent = msg; toastEl.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(function () { toastEl.hidden = true; }, 1800);
  }

  // ---- Tabs ----
  var tabs = Array.prototype.slice.call(document.querySelectorAll("[role=tab]"));
  function selectTab(tab) {
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
  }
  tabs.forEach(function (t, i) {
    t.addEventListener("click", function () { selectTab(t); });
    t.addEventListener("keydown", function (e) {
      var n = null;
      if (e.key === "ArrowRight") n = tabs[(i + 1) % tabs.length];
      if (e.key === "ArrowLeft") n = tabs[(i + tabs.length - 1) % tabs.length];
      if (n) { e.preventDefault(); selectTab(n); n.focus(); }
    });
  });

  // ---- Filters ----
  document.querySelector(".filters").addEventListener("click", function (e) {
    var b = e.target.closest("[data-filter]"); if (!b) return;
    var f = b.dataset.filter;
    document.querySelectorAll(".filters .chip").forEach(function (c) { c.classList.toggle("on", c === b); });
    document.querySelectorAll(".item").forEach(function (it) { it.hidden = !(f === "all" || it.dataset.status === f); });
    document.querySelectorAll("[data-group]").forEach(function (g) {
      g.hidden = !g.querySelector(".item:not([hidden])");
    });
  });

  // ---- Highlight <-> item linking ----
  function flash(el) { el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash"); }
  document.getElementById("original").addEventListener("click", function (e) {
    var m = e.target.closest("mark[data-item]"); if (!m) return;
    selectTab(document.getElementById("tab-review"));
    var item = document.getElementById("item-" + m.dataset.item);
    if (item) { item.hidden = false; item.scrollIntoView({ behavior: "smooth", block: "center" }); flash(item); }
  });
  document.getElementById("panel-review").addEventListener("click", function (e) {
    var it = e.target.closest(".item"); if (!it) return;
    var m = document.querySelector('mark[data-item="' + it.dataset.item + '"]');
    if (m) { m.scrollIntoView({ behavior: "smooth", block: "center" }); flash(m); }
  });

  // ---- Copy / download / reset ----
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise(function (res, rej) {
      var t = document.createElement("textarea"); t.value = text; t.style.position = "fixed"; t.style.opacity = "0";
      document.body.appendChild(t); t.select();
      try { document.execCommand("copy") ? res() : rej(); } catch (err) { rej(err); }
      document.body.removeChild(t);
    });
  }
  document.addEventListener("click", function (e) {
    var c = e.target.closest("[data-copy]");
    if (c) {
      copyText(document.getElementById(c.dataset.copy).value).then(function () { toast("Copied"); }, function () { toast("Copy failed. Select the text and copy manually."); });
      return;
    }
    var d = e.target.closest("[data-download]");
    if (d) {
      var blob = new Blob([document.getElementById(d.dataset.download).value], { type: "text/plain;charset=utf-8" });
      var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = d.dataset.name;
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 500);
      return;
    }
    var r = e.target.closest("[data-reset]");
    if (r && window.confirm("Replace your edits with the generated text?")) {
      fields[r.dataset.reset].value = generated[r.dataset.reset];
      persist(); toast("Reset");
    }
  });

  // ---- Local autosave (unsaved results only) ----
  function hash(s) { var h = 5381; for (var i = 0; i < s.length; i++) { h = ((h << 5) + h + s.charCodeAt(i)) | 0; } return String(h); }
  var key = "briefready:" + hash(original);
  function persist() {
    if (briefId) return;
    try { localStorage.setItem(key, JSON.stringify({ brief: fields.brief.value, checklist: fields.checklist.value, questions: fields.questions.value })); } catch (e) {}
  }
  if (!briefId) {
    try {
      var stored = JSON.parse(localStorage.getItem(key) || "null");
      if (stored) {
        var restored = false;
        Object.keys(fields).forEach(function (k) {
          if (typeof stored[k] === "string" && stored[k] !== fields[k].value) { fields[k].value = stored[k]; restored = true; }
        });
        if (restored) toast("Restored your earlier edits");
      }
    } catch (e) {}
  }
  Object.keys(fields).forEach(function (k) {
    fields[k].addEventListener("input", function () { persist(); saveState.textContent = briefId ? "Unsaved changes" : ""; });
  });

  // ---- Save to the database ----
  var token = root.querySelector("input[name=csrfmiddlewaretoken]").value;
  document.getElementById("save-btn").addEventListener("click", function () {
    saveState.textContent = "Saving...";
    fetch(root.dataset.saveUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": token },
      body: JSON.stringify({ id: briefId, text: original, brief: fields.brief.value, checklist: fields.checklist.value, questions: fields.questions.value })
    }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        if (!res.ok) { saveState.textContent = res.j.error || "Could not save."; return; }
        briefId = String(res.j.id);
        try { localStorage.removeItem(key); } catch (e) {}
        history.replaceState(null, "", res.j.url);
        saveState.textContent = "Saved";
        toast("Saved to this browser's list");
      })
      .catch(function () { saveState.textContent = "Could not save. Check your connection."; });
  });
})();
