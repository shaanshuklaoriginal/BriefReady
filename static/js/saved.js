(function () {
  "use strict";
  var T = window.BR.t;
  var search = document.getElementById("saved-search");
  var list = document.getElementById("saved-list");
  var none = document.getElementById("saved-none");
  if (search && list) {
    search.addEventListener("input", function () {
      var q = search.value.trim().toLowerCase(), shown = 0;
      list.querySelectorAll("li").forEach(function (li) {
        var hit = !q || (li.dataset.search || "").indexOf(q) !== -1;
        li.hidden = !hit; if (hit) shown++;
      });
      if (none) none.hidden = shown !== 0;
    });
  }
  document.addEventListener("submit", function (e) {
    var f = e.target.closest("form[data-confirm]");
    if (f && !window.confirm(f.dataset.confirm || T("Delete this saved brief?"))) e.preventDefault();
  });
})();
