"use strict";
(function () {
  var $ = function (s) { return document.querySelector(s); };
  document.documentElement.classList.add("js");
  var burger = $(".burger"), nav = $("#nav"), find = $(".find"), q = $("#q"), hits = $("#hits"), pos = -1;
  burger.hidden = false;
  burger.addEventListener("click", function () {
    burger.setAttribute("aria-expanded", String(nav.classList.toggle("open")));
  });

  // petites vidéos : chacune joue quand elle est à l'écran, et s'arrête d'un clic
  var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var french = document.documentElement.lang === "fr";
  document.querySelectorAll("video.clip").forEach(function (v) {
    var box = document.createElement("div"), b = document.createElement("button"), stopped = calm, seen = false;
    box.className = "film"; b.type = "button";
    v.controls = false; v.muted = true;
    v.parentNode.insertBefore(box, v); box.appendChild(v); box.appendChild(b);
    function label() {
      b.className = v.paused ? "play" : "pause";
      b.setAttribute("aria-label", (french ? (v.paused ? "Lire" : "Arrêter") : (v.paused ? "Play" : "Pause")) + (french ? " : " : ": ") + v.getAttribute("aria-label"));
    }
    function play() { var p = v.play(); if (p) p.catch(function () { label(); }); }
    function flip() { stopped = !v.paused; if (stopped) v.pause(); else play(); }
    var big = document.createElement("button"), full = v.requestFullscreen || v.webkitEnterFullscreen;
    if (full) {
      big.type = "button"; big.className = "big";
      big.setAttribute("aria-label", (french ? "Agrandir : " : "Full screen: ") + v.getAttribute("aria-label"));
      big.addEventListener("click", function () { full.call(v); });
      box.appendChild(big);
    }
    b.addEventListener("click", flip);
    v.addEventListener("click", function () { if (document.fullscreenElement !== v) flip(); });  // en grand, le lecteur du navigateur s'en charge
    v.addEventListener("play", label);
    v.addEventListener("pause", label);
    label();
    if (window.IntersectionObserver) new IntersectionObserver(function (e) {
      seen = e[e.length - 1].isIntersecting;
      if (!seen) v.pause(); else if (!stopped) play();
    }, { threshold: 0.5 }).observe(v);
  });

  // lexique des expressions : copier un exemple, filtrer les effets
  document.querySelectorAll("pre.copy").forEach(function (p) {
    var box = document.createElement("div"), b = document.createElement("button"), said = french ? ["Copier", "Copié"] : ["Copy", "Copied"], wait;
    box.className = "snip"; b.type = "button"; b.textContent = said[0]; b.setAttribute("aria-live", "polite");
    p.parentNode.insertBefore(box, p); box.appendChild(p); box.appendChild(b);
    b.addEventListener("click", function () {
      var done = function () { b.textContent = said[1]; clearTimeout(wait); wait = setTimeout(function () { b.textContent = said[0]; }, 1600); };
      var pick = function () { var r = document.createRange(), s = getSelection(); r.selectNodeContents(p); s.removeAllRanges(); s.addRange(r); if (document.execCommand("copy")) done(); };
      if (navigator.clipboard) navigator.clipboard.writeText(p.textContent).then(done, pick); else pick();
    });
  });
  var sift = $("#sift");
  if (sift) {
    var plain = function (s) { return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }, told = sift.parentNode.querySelector("p");
    var lots = Array.from(document.querySelectorAll(".lot"), function (l) {
      return { e: l, d: Array.from(l.querySelectorAll("details"), function (d) { return { e: d, t: plain(d.querySelector("summary").textContent), r: Array.from(d.querySelectorAll("tbody tr"), function (r) { return { e: r, t: plain(r.cells[0].textContent + " " + r.cells[1].textContent) }; }) }; }) };
    });
    sift.parentNode.hidden = false;
    sift.addEventListener("input", function () {
      var w = plain(sift.value).split(/\s+/).filter(Boolean), n = 0;
      lots.forEach(function (l) {
        var any = false;
        l.d.forEach(function (d) {
          var rows = 0, title = w.every(function (x) { return d.t.includes(x); });
          d.r.forEach(function (r) { var hit = w.every(function (x) { return r.t.includes(x) || d.t.includes(x); }); r.e.hidden = !!w.length && !title && !hit; rows += hit; });
          d.e.hidden = !!w.length && !rows && !title; d.e.open = !!w.length && !d.e.hidden; any = any || !d.e.hidden; n += !d.e.hidden;
        });
        l.e.hidden = !any;
      });
      told.textContent = n ? "" : told.dataset.none;
    });
  }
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
