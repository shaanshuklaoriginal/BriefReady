(function () {
  "use strict";
  var ta = document.getElementById("request_text");
  var counter = document.getElementById("counter");
  var form = document.getElementById("paste-form");
  var samples = JSON.parse(document.getElementById("samples-data").textContent);
  var max = Number(ta.getAttribute("maxlength"));
  var T = window.BR.t, toast = window.BR.toast;

  function update() { counter.textContent = ta.value.length + " / " + max; }
  ta.addEventListener("input", update);
  update();

  // Example requests
  document.getElementById("samples").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-index]");
    if (!b) return;
    ta.value = samples[Number(b.dataset.index)].text;
    update(); ta.focus();
  });

  // Clear
  document.getElementById("clear-btn").addEventListener("click", function () { ta.value = ""; update(); ta.focus(); });

  // Ctrl/Cmd + Enter sends the request; the button is disabled after one press
  ta.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); if (form.reportValidity()) form.requestSubmit(); }
  });
  form.addEventListener("submit", function () {
    var b = form.querySelector('button[type="submit"]');
    if (b) b.disabled = true;
  });

  function addText(text) {
    var joined = ta.value && !/\s$/.test(ta.value) ? ta.value + " " + text : ta.value + text;
    ta.value = joined.slice(0, max);
    update();
  }

  // Paste from clipboard (only where the browser allows reading it)
  var pasteBtn = document.getElementById("paste-btn");
  if (navigator.clipboard && navigator.clipboard.readText && window.isSecureContext) {
    pasteBtn.hidden = false;
    pasteBtn.addEventListener("click", function () {
      navigator.clipboard.readText().then(function (txt) {
        if (!txt || !txt.trim()) { toast(T("The clipboard is empty or blocked. Press and hold in the box, then paste.")); return; }
        ta.value = txt.slice(0, max); update(); toast(T("Pasted from clipboard")); ta.focus();
      }, function () { toast(T("The clipboard is empty or blocked. Press and hold in the box, then paste.")); });
    });
  }

  // Open a .txt file (read in the browser, never uploaded)
  document.getElementById("file-input").addEventListener("change", function (e) {
    var f = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!f) return;
    if (f.size > 200 * 1024) { toast(T("Please choose a .txt file smaller than 200 KB.")); return; }
    var r = new FileReader();
    r.onload = function () { ta.value = String(r.result).replace(/\u0000/g, "").slice(0, max); update(); toast(T("File loaded")); ta.focus(); };
    r.onerror = function () { toast(T("Could not read that file.")); };
    r.readAsText(f);
  });

  // Voice input (Chrome, Edge and Safari support it; the button stays hidden elsewhere)
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var voiceBtn = document.getElementById("voice-btn");
  if (SR && window.isSecureContext) {
    voiceBtn.hidden = false;
    var rec = null, listening = false;
    var locale = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" }[window.BR.lang] || "en-IN";
    voiceBtn.addEventListener("click", function () {
      if (listening && rec) { rec.stop(); return; }
      rec = new SR(); rec.lang = locale; rec.interimResults = false; rec.continuous = false;
      rec.onstart = function () { listening = true; voiceBtn.classList.add("primary"); toast(T("Listening... speak now"), 3000); };
      rec.onresult = function (ev) {
        var out = "";
        for (var i = ev.resultIndex; i < ev.results.length; i++) out += ev.results[i][0].transcript;
        if (out) addText(out.trim());
      };
      rec.onerror = function (ev) {
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed") toast(T("The microphone is blocked. Allow it in the browser settings."), 3500);
        else if (ev.error === "no-speech") toast(T("Nothing was heard. Try again."));
      };
      rec.onend = function () { listening = false; voiceBtn.classList.remove("primary"); };
      try { rec.start(); } catch (err) { listening = false; }
    });
  }
})();
