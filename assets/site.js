"use strict";
(function () {
  var $ = function (s) { return document.querySelector(s); };
  document.documentElement.classList.add("js");
  var burger = $(".burger"), nav = $("#nav"), find = $(".find"), q = $("#q"), hits = $("#hits"), pos = -1;
  burger.hidden = false;
  burger.addEventListener("click", function () {
    burger.setAttribute("aria-expanded", String(nav.classList.toggle("open")));
  });

  if (!window.AIDE) return;
  find.hidden = false;
  // sans accents ni majuscules, à longueur égale : une position trouvée ici vaut aussi dans le vrai texte
  var flat = function (s) {
    return Array.from(s, function (c) { return c.normalize("NFD")[0].toLowerCase()[0]; }).join("").replace(/[’]/g, "'");
  };
  var pages = window.AIDE.map(function (r) { return { url: r[0], page: r[1], title: r[2], text: r[3], p: flat(r[1]), t: flat(r[2]), x: flat(r[3]) }; });

  function search(words) {
    return pages.map(function (r) {
      var n = 0;
      for (var i = 0; i < words.length; i++) {
        var w = words[i], start = new RegExp("(^|[^a-z0-9])" + w.replace(/[^a-z0-9]/g, "\\$&"));
        var s = start.test(r.t) ? 12 : r.t.includes(w) ? 6 : start.test(r.p) ? 5 : start.test(r.x) ? 3 : r.x.includes(w) ? 1 : 0;
        if (!s) return null;
        n += s;
      }
      return { r: r, n: n };
    }).filter(Boolean).sort(function (a, b) { return b.n - a.n; }).slice(0, 12);
  }
  function add(parent, tag, text) {
    var e = document.createElement(tag); e.textContent = text; parent.appendChild(e); return e;
  }
  function show() {
    var words = flat(q.value).split(/\s+/).filter(Boolean);
    hits.textContent = ""; pos = -1; hits.hidden = !words.length;
    if (!words.length) return;
    var found = search(words);
    if (!found.length) add(hits, "p", q.dataset.none);
    found.forEach(function (f) {
      var r = f.r, a = add(hits, "a", ""), i = r.x.indexOf(words[0]), from = Math.max(0, i - 40);
      a.href = r.url;
      add(a, "b", r.title || r.page);
      if (r.title) add(a, "small", r.page);
      if (r.text) add(a, "small", (from ? "…" : "") + r.text.slice(from, from + 110) + (r.text.length > from + 110 ? "…" : ""));
    });
  }
  function shut() { hits.hidden = true; }
  q.addEventListener("input", show);
  q.addEventListener("focus", show);
  hits.addEventListener("click", shut);
  document.addEventListener("click", function (e) { if (!find.contains(e.target)) shut(); });
  find.addEventListener("focusout", function (e) { if (e.relatedTarget && !find.contains(e.relatedTarget)) shut(); });
  q.addEventListener("keydown", function (e) {
    var L = hits.querySelectorAll("a");
    if (e.key === "Escape") { shut(); q.value = ""; return; }
    if (e.key === "Enter" && L.length) { e.preventDefault(); L[Math.max(0, pos)].click(); return; }
    if ((e.key !== "ArrowDown" && e.key !== "ArrowUp") || !L.length) return;
    e.preventDefault();
    if (L[pos]) L[pos].classList.remove("on");
    pos = (pos + (e.key === "ArrowDown" ? 1 : -1) + L.length) % L.length;
    L[pos].classList.add("on");
    L[pos].scrollIntoView({ block: "nearest" });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "/" && !/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); }
  });
})();
