/* Theme before painting: the saved choice, else the phone/browser setting (prefers-color-scheme).
   ?tema=claro|oscuro forces one for screenshots only (not saved). Keep web/estaticos/tema.js identical (a test checks it). */
function ponerColorBarra() {
  try {
    var page = getComputedStyle(document.documentElement).getPropertyValue("--page").trim();
    if (!page) return;
    var metas = document.querySelectorAll('meta[name="theme-color"]');
    for (var i = 0; i < metas.length; i++) metas[i].setAttribute("content", page);
  } catch (e) {}
}
(function () {
  var t = "dark";
  try {
    var q = /[?&]tema=(claro|oscuro)/.exec(location.search);
    var g = localStorage.getItem("tema");
    var sistemaClaro = !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches);
    if (q) t = q[1] === "claro" ? "light" : "dark";
    else if (g === "light" || g === "dark") t = g;
    else t = sistemaClaro ? "light" : "dark";
  } catch (e) {}
  document.documentElement.setAttribute("data-theme", t);
  var esquema = document.querySelector('meta[name="color-scheme"]');
  if (esquema) esquema.setAttribute("content", t);
  document.addEventListener("DOMContentLoaded", ponerColorBarra);
})();
