(function () {
  "use strict";
  // One-tap answers fill the box; tapping again on a filled box adds the phrase on a new line.
  document.addEventListener("click", function (e) {
    var chip = e.target.closest("[data-fill]"); if (!chip) return;
    var box = document.getElementById(chip.dataset.fill); if (!box) return;
    var text = chip.dataset.text;
    if (box.value.indexOf(text) !== -1) { box.focus(); return; }
    box.value = box.value.trim() ? box.value.replace(/\s+$/, "") + "\n" + text : text;
    box.focus();
  });
  // Pressing Send twice must not send twice.
  var form = document.getElementById("client-form"), send = document.getElementById("client-send");
  if (form && send) {
    form.addEventListener("submit", function (e) {
      if (form.dataset.sending) { e.preventDefault(); return; }
      form.dataset.sending = "1"; send.disabled = true;
    });
    window.addEventListener("pageshow", function () { delete form.dataset.sending; send.disabled = false; });
  }
})();
