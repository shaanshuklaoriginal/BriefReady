(function () {
  var ta = document.getElementById("request_text");
  var counter = document.getElementById("counter");
  var samples = JSON.parse(document.getElementById("samples-data").textContent);
  var max = ta.getAttribute("maxlength");
  function update() { counter.textContent = ta.value.length + " / " + max; }
  ta.addEventListener("input", update);
  document.getElementById("samples").addEventListener("click", function (e) {
    var b = e.target.closest("button[data-index]");
    if (!b) return;
    ta.value = samples[Number(b.dataset.index)].text;
    update();
    ta.focus();
  });
  update();
})();
