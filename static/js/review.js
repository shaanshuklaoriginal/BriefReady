(function () {
  "use strict";
  var root = document.getElementById("review");
  var original = JSON.parse(document.getElementById("original-data").textContent).text;
  var generated = JSON.parse(document.getElementById("generated-data").textContent);
  var variants = JSON.parse(document.getElementById("variants-data").textContent);
  var briefId = root.dataset.briefId || "";
  var lang = root.dataset.lang || "en";
  var T = window.BR.t, toast = window.BR.toast;
  var fields = {
    brief: document.getElementById("brief-text"),
    checklist: document.getElementById("checklist-text"),
    questions: document.getElementById("questions-text")
  };
  var saveState = document.getElementById("save-state");
  var dirty = false;

  // ---- Tabs ----
  var tabs = Array.prototype.slice.call(document.querySelectorAll("[role=tab]"));
  var tablist = document.querySelector(".tabs");
  // On narrow screens the tab row scrolls sideways; fade its right edge while more tabs are hidden.
  function fadeTabs() { tablist.classList.toggle("more", tablist.scrollWidth - tablist.clientWidth - tablist.scrollLeft > 4); }
  tablist.addEventListener("scroll", fadeTabs, { passive: true });
  window.addEventListener("resize", fadeTabs);
  fadeTabs();
  function selectTab(tab) {
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
    var left = tab.offsetLeft - 12, right = tab.offsetLeft + tab.offsetWidth + 12;
    if (left < tablist.scrollLeft) tablist.scrollLeft = left;
    else if (right > tablist.scrollLeft + tablist.clientWidth) tablist.scrollLeft = right - tablist.clientWidth;
  }
  tabs.forEach(function (t, i) {
    t.addEventListener("click", function () { selectTab(t); });
    t.addEventListener("keydown", function (e) {
      var n = null;
      if (e.key === "ArrowRight") n = tabs[(i + 1) % tabs.length];
      if (e.key === "ArrowLeft") n = tabs[(i + tabs.length - 1) % tabs.length];
      if (e.key === "Home") n = tabs[0];
      if (e.key === "End") n = tabs[tabs.length - 1];
      if (n) { e.preventDefault(); selectTab(n); n.focus(); }
    });
  });

  // ---- The original request folds on small screens and is always open on wide ones ----
  var fold = document.getElementById("original-fold");
  var wide = window.matchMedia("(min-width: 1000px)");
  if (!wide.matches) fold.open = false;
  var syncFold = function () { if (wide.matches) fold.open = true; };
  if (wide.addEventListener) wide.addEventListener("change", syncFold);

  // ---- Filters ----
  function applyFilter(f) {
    document.querySelectorAll(".filters .chip").forEach(function (c) { c.classList.toggle("on", c.dataset.filter === f); });
    document.querySelectorAll(".item").forEach(function (it) { it.hidden = !(f === "all" || it.dataset.status === f); });
    document.querySelectorAll("[data-group]").forEach(function (g) { g.hidden = !g.querySelector(".item:not([hidden])"); });
  }
  document.querySelector(".filters").addEventListener("click", function (e) {
    var b = e.target.closest("[data-filter]"); if (b) applyFilter(b.dataset.filter);
  });

  // ---- Highlight <-> item linking, and the readiness strip ----
  function flash(el) { el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash"); }
  document.getElementById("original").addEventListener("click", function (e) {
    var m = e.target.closest("mark[data-item]"); if (!m) return;
    selectTab(document.getElementById("tab-review"));
    applyFilter("all");
    var item = document.getElementById("item-" + m.dataset.item);
    if (item) { item.scrollIntoView({ behavior: "smooth", block: "center" }); flash(item); }
  });
  document.getElementById("panel-review").addEventListener("click", function (e) {
    var it = e.target.closest(".item"); if (!it) return;
    var m = document.querySelector('mark[data-item="' + it.dataset.item + '"]');
    if (m) { fold.open = true; m.scrollIntoView({ behavior: "smooth", block: "center" }); flash(m); }
  });
  document.querySelector(".strip").addEventListener("click", function (e) {
    var a = e.target.closest("a[data-group-link]"); if (!a) return;
    e.preventDefault();
    selectTab(document.getElementById("tab-review"));
    applyFilter("all");
    var g = document.getElementById("group-" + a.dataset.groupLink);
    if (g) { g.scrollIntoView({ behavior: "smooth", block: "start" }); flash(g); }
  });

  // ---- Question styles (standard / email / chat) ----
  var style = "standard", onlyHigh = false;
  var subjectRow = document.getElementById("subject-row");
  var subjectInput = document.getElementById("mail-subject");
  var onlyHighBox = document.getElementById("only-high");
  function variant() { return variants[style][onlyHigh ? "high" : "all"]; }
  var lastGenerated = variant().text;
  generated.questions = lastGenerated;
  subjectInput.value = variants.email.all.subject;

  function questionsEdited() { return fields.questions.value !== lastGenerated; }
  function setStyle(newStyle, newOnly) {
    if (questionsEdited() && !window.confirm(T("Switching the message style will replace your edits. Continue?"))) return false;
    style = newStyle; onlyHigh = newOnly;
    var v = variant();
    lastGenerated = v.text; generated.questions = v.text;
    fields.questions.value = v.text; subjectInput.value = v.subject;
    subjectRow.hidden = style !== "email";
    document.querySelectorAll("[data-style]").forEach(function (c) { c.classList.toggle("on", c.dataset.style === style); });
    persist();
    return true;
  }
  document.querySelector(".styles").addEventListener("click", function (e) {
    var b = e.target.closest("[data-style]"); if (b && b.dataset.style !== style) setStyle(b.dataset.style, onlyHigh);
  });
  onlyHighBox.addEventListener("change", function () {
    if (!setStyle(style, onlyHighBox.checked)) onlyHighBox.checked = onlyHigh;
  });
  document.getElementById("wa-btn").addEventListener("click", function () {
    window.open("https://wa.me/?text=" + encodeURIComponent(fields.questions.value), "_blank", "noopener");
  });
  document.getElementById("mail-btn").addEventListener("click", function () {
    var subject = style === "email" ? subjectInput.value : variant().subject;
    window.location.href = "mailto:?subject=" + encodeURIComponent(subject) + "&body=" + encodeURIComponent(fields.questions.value);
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
      copyText(document.getElementById(c.dataset.copy).value).then(
        function () { toast(T("Copied")); },
        function () { toast(T("Copy failed. Select the text and copy manually.")); });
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
    if (r && window.confirm(T("Replace your edits with the generated text?"))) {
      fields[r.dataset.reset].value = generated[r.dataset.reset];
      markDirty(); persist(); toast(T("Reset"));
    }
  });

  // ---- Local autosave (unsaved results only). The key includes the language, so edits made in one
  //      language are never restored over text generated in another. ----
  function hash(s) { var h = 5381; for (var i = 0; i < s.length; i++) { h = ((h << 5) + h + s.charCodeAt(i)) | 0; } return String(h); }
  var key = "briefready:" + lang + ":" + hash(original);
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
        if (restored) toast(T("Restored your earlier edits"));
      }
    } catch (e) {}
  }
  function markDirty() { dirty = true; if (briefId) saveState.textContent = T("Unsaved changes"); }
  Object.keys(fields).forEach(function (k) {
    fields[k].addEventListener("input", function () { markDirty(); persist(); });
  });

  // Would leaving this page (new language, new reply) throw away the visitor's edits?
  function hasEdits() {
    if (briefId) return dirty;
    return fields.brief.value !== generated.brief || fields.checklist.value !== generated.checklist || questionsEdited();
  }
  var langForm = document.getElementById("lang-form");
  if (langForm) langForm.addEventListener("submit", function (e) {
    if (hasEdits() && !window.confirm(T("Changing the language rebuilds the brief, checklist and questions in that language, and your edits to them are lost. Continue?"))) e.preventDefault();
  });
  var replyForm = document.getElementById("reply-form");
  replyForm.addEventListener("submit", function (e) {
    if (hasEdits() && !window.confirm(T("Checking the reply rebuilds the brief, checklist and questions, and your edits to them are lost. Continue?"))) { e.preventDefault(); return; }
    document.getElementById("reply-btn").disabled = true;
  });

  // ---- Save to the database ----
  var token = root.querySelector("input[name=csrfmiddlewaretoken]").value;
  var saveBtn = document.getElementById("save-btn");
  var saving = null;
  // Saves the review; resolves true when it is stored (also used before a client link is made).
  function saveBrief() {
    if (saving) return saving;
    saveBtn.disabled = true;
    saveState.textContent = T("Saving...");
    saving = fetch(root.dataset.saveUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": token },
      body: JSON.stringify({ id: briefId, text: original, brief: fields.brief.value, checklist: fields.checklist.value, questions: fields.questions.value, source: root.dataset.source || "" })
    }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        saving = null; saveBtn.disabled = false;
        if (!res.ok) { saveState.textContent = res.j.error || T("Could not save."); toast(saveState.textContent, 3200); return false; }
        briefId = String(res.j.id); dirty = false;
        try { localStorage.removeItem(key); } catch (e) {}
        history.replaceState(null, "", res.j.url);
        // From now on a language change reloads the saved brief instead of re-analysing the text.
        if (langForm) {
          var rt = langForm.querySelector('input[name="request_text"]'); if (rt) rt.remove();
          var nx = langForm.querySelector('input[name="next"]'); if (nx) nx.value = res.j.url;
        }
        // The reply form now belongs to this saved brief, so the next reply becomes a new version of it.
        var rb = document.getElementById("reply-brief-id"); if (rb) rb.value = briefId;
        var vl = document.getElementById("versions-link"), vc = document.getElementById("version-count");
        if (vl) { vl.href = res.j.versions_url; vl.hidden = false; }
        if (vc) vc.textContent = res.j.version;
        saveState.textContent = res.j.created ? T("Saved as version {n}", { n: res.j.version }) : T("No changes since version {n}", { n: res.j.version });
        toast(saveState.textContent);
        return true;
      })
      .catch(function () {
        saving = null; saveBtn.disabled = false;
        saveState.textContent = T("Could not save. Check your connection."); toast(saveState.textContent, 3200); return false;
      });
    return saving;
  }
  saveBtn.addEventListener("click", saveBrief);

  // ---- Client link: the review is saved first, then the link is made for the saved brief ----
  var shareForm = document.getElementById("share-form");
  if (shareForm) {
    var shareBtn = document.getElementById("share-btn");
    shareForm.addEventListener("submit", function (e) {
      if (shareForm.dataset.sending) { e.preventDefault(); return; }
      if (briefId) {
        shareForm.action = shareForm.dataset.urlTemplate.replace("/0/", "/" + briefId + "/");
        shareForm.dataset.sending = "1"; shareBtn.disabled = true; return;
      }
      e.preventDefault();
      shareForm.dataset.sending = "1"; shareBtn.disabled = true;
      saveBrief().then(function (ok) {
        if (!ok) { delete shareForm.dataset.sending; shareBtn.disabled = false; return; }
        shareForm.action = shareForm.dataset.urlTemplate.replace("/0/", "/" + briefId + "/");
        shareForm.submit();
      });
    });
    window.addEventListener("pageshow", function () { delete shareForm.dataset.sending; shareBtn.disabled = false; });
  }

  // ---- Print: show the (possibly edited) text of every editor as plain text ----
  function preparePrint() {
    document.querySelectorAll(".editor").forEach(function (ed) {
      var pre = ed.nextElementSibling;
      if (!pre || !pre.classList.contains("print-copy")) {
        pre = document.createElement("pre"); pre.className = "print-copy"; ed.insertAdjacentElement("afterend", pre);
      }
      pre.textContent = ed.value;
    });
  }
  function cleanPrint() { document.querySelectorAll(".print-copy").forEach(function (p) { p.remove(); }); }
  window.addEventListener("beforeprint", preparePrint);
  window.addEventListener("afterprint", cleanPrint);
  document.getElementById("print-btn").addEventListener("click", function () { preparePrint(); window.print(); });
})();
