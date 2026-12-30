// footage("tableau.csv") : un fichier de données du projet. Son texte est lu, jamais exécuté.
var __tables = {};                                     // empreinte → ce que contient le fichier, déjà découpé, en JSON
function __cells(s) {                                  // un CSV : lignes de cases ; une case entre guillemets garde ses virgules, ses retours à la ligne et ses zéros
  var out = [], row = [], cell = "", inside = false, was = false, seps = {",": 0, ";": 0, "\t": 0}, i, c, sep = ",";
  for (i = 0; i < s.length; i++) { c = s[i]; if (c === '"') inside = !inside; else if (!inside) { if (c === "\n") break; if (c in seps) seps[c]++; } }
  ["\t", ";", ","].forEach(function (k) { if (seps[k] > 0 && seps[k] >= seps[sep]) sep = k; });
  inside = false;
  var end = function () { row.push(was ? cell : __cell(cell.trim(), sep)); cell = ""; was = false; };
  for (i = 0; i < s.length; i++) {
    c = s[i];
    if (inside) { if (c !== '"') cell += c; else if (s[i + 1] === '"') { cell += c; i++; } else inside = false; }
    else if (c === '"' && !cell.trim()) { inside = was = true; cell = ""; }
    else if (c === sep) end();
    else if (c === "\n") { end(); out.push(row); row = []; }
    else if (!was) cell += c;
  }
  if (cell || was || row.length) { end(); out.push(row); }
  return out.filter(function (r) { return r.length > 1 || r[0] !== ""; });
}
function __cell(t, sep) {                              // « 12 », « -3.5 », et « 3,5 » quand la virgule ne sépare pas les cases ; « 01230 » reste un texte
  if (sep !== "," && /^[-+]?\d+,\d+$/.test(t)) t = t.replace(",", ".");
  return /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(t) && !/^[-+]?0\d/.test(t) ? Number(t) : t;
}
function __rows(s) {                                   // la première ligne donne le nom des colonnes
  var L = __cells(s), seen = {}, head = (L.shift() || []).map(function (h, i) {
    var n = String(h).trim() || "Colonne " + (i + 1), k = n, j = 2;
    while (Object.prototype.hasOwnProperty.call(seen, k)) k = n + " " + j++;
    seen[k] = 1; return k;
  });
  return {head: head, rows: L.map(function (r) { return head.map(function (_h, i) { return i < r.length ? r[i] : ""; }); })};
}
// ce qui peut changer un tableau en place : il en faut alors un neuf à chaque image. Sinon un seul sert à toutes, et un grand tableau reste rapide
var __writes = /\.\s*(sort|reverse|push|pop|shift|unshift|splice|fill|copyWithin)\b|\bdelete\b|\bassign\b|[\]\w]\s*([-+*\/%]|\*\*|\|\||&&|\?\?)=|(\]|\.\s*[\w$]+)\s*(=(?![=>])|\+\+|--)|(\+\+|--)\s*[\w$]+\s*[.\[]/;
function Footage(n) {
  this.__v = __H("table", n, false);
  if (this.__v === null) throw Error("tableau de données introuvable : " + n);
  this.name = n;
}
var F_ = Footage.prototype;
F_.__raw = function () {
  var q = __tables[this.__v];
  if (!q) {
    if (Object.keys(__tables).length > 20) __tables = {};
    q = __tables[this.__v] = {text: __H("table", this.name, true)};
  }
  return q;
};
F_.__json = function () { return /\.json$/i.test(this.name); };
F_.__parsed = function () {
  var q = this.__raw();
  if (q.json === undefined) {
    if (this.__json()) { try { JSON.parse(q.text); } catch (e) { throw Error("ce fichier JSON est mal écrit : " + this.name); } q.json = q.text; }
    else q.json = JSON.stringify(__rows(q.text));
  }
  var R = __run, k = this.__v, fresh = R.writes === undefined ? (R.writes = __writes.test(R.src || "=")) : R.writes;
  if (fresh) return JSON.parse(q.json);
  R.tables = R.tables || {};
  return R.tables[k] || (R.tables[k] = JSON.parse(q.json));
};
function __asrows(p) { return p.objects || (p.objects = p.rows.map(function (r) { var o = {}; p.head.forEach(function (h, i) { Object.defineProperty(o, h, {value: r[i], writable: true, enumerable: true, configurable: true}); }); return o; })); }
Object.defineProperty(F_, "sourceText", {get: function () { return this.__raw().text; }});
Object.defineProperty(F_, "sourceData", {get: function () { var v = this.__parsed(); return this.__json() ? v : __asrows(v); }});
F_.dataValue = function (path) {                       // CSV : [colonne, ligne], sans compter la ligne des noms ; JSON : la suite des rangs ou des noms
  var v = this.__parsed(); path = [].concat(__U(path));
  if (!this.__json()) { var c = v.head.indexOf(path[0]); v = (v.rows[path[1] || 0] || [])[c < 0 ? path[0] : c]; }
  else path.forEach(function (k) { if (v && typeof v === "object") v = !Array.isArray(v) && typeof k === "number" ? v[Object.keys(v)[k]] : v[k]; else v = undefined; });
  if (v === undefined) throw Error("rien à cette place dans " + this.name + " : [" + path.join(", ") + "]");
  return v;
};
function footage(n) { return new Footage(String(__U(n))); }
