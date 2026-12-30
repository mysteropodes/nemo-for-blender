// Le langage d'expressions d'After : value, wiggle, loopOut, thisComp.layer("…"), effect("…")("…")…
var __H = function () { return JSON.parse(__host(JSON.stringify([].slice.call(arguments)))); };
var __run = null;                                      // calcul en cours : images, pas, graine
var __series = {}, __made = {}, __keys = {};

function __num(x) { x = __U(x); return Array.isArray(x) ? __U(x[0]) : Number(x); }
function __val(id, key, t, raw) {
  var R = __run, n = (t - R.t0) / R.dt, i = Math.round(n), k = id + "|" + key + (raw ? "|r" : "");
  if (Math.abs(n - i) < 1e-4 && i >= 0 && i < R.n) {
    var s = __series[k] || (__series[k] = __H("series", id, key, !!raw)), v = s[s.length === 1 ? 0 : i];
    return Array.isArray(v) ? v.slice() : v;
  }
  return __H("val", id, key, t, !!raw);
}
function __Key(k) { this.time = k[0]; this.value = k[1]; this.index = k[2]; }
__Key.prototype.valueOf = function () { return Array.isArray(this.value) ? NaN : this.value; };
Object.defineProperty(__Key.prototype, "__prop", {value: true});
for (var __i = 0; __i < 4; __i++) (function (i) { Object.defineProperty(__Key.prototype, i, {get: function () { return this.value[i]; }}); })(__i);

function __Marker(m, i) { this.time = m[0]; this.comment = m[1]; this.duration = m[2]; this.index = i; this.name = m[1]; this.protectedRegion = false; }
function __markers(id) {
  var M = null, get = function () { return M || (M = __H("marks", id).map(function (m, i) { return new __Marker(m, i + 1); })); };
  return {get numKeys() { return get().length; },
          key: function (k) { var r = typeof k === "string" ? get().filter(function (m) { return m.comment === k; })[0] : get()[__U(k) - 1]; if (!r) throw Error("marqueur introuvable : " + k); return r; },
          nearestKey: function (t) { return near(get(), __num(t)); }};
}
function near(K, t) { if (!K.length) throw Error("aucune image clé"); return K.reduce(function (a, b) { return Math.abs(b.time - t) < Math.abs(a.time - t) ? b : a; }); }

// ---------------------------------------------------------------- une propriété
function Property(id, key, name, own) { this.__id = id; this.__key = key; this.__name = name; this.__own = !!own; }
var P_ = Property.prototype;
Object.defineProperty(P_, "__prop", {value: true});
P_.valueOf = function () { return this.value; };
P_.toString = function () { return String(this.value); };
P_.valueAtTime = function (t) { return __val(this.__id, this.__key, __num(t), this.__own); };
P_.velocityAtTime = function (t) { t = __num(t); var h = __run.fd / 100; return __mul(__sub(this.valueAtTime(t + h), this.valueAtTime(t - h)), .5 / h); };
P_.speedAtTime = function (t) { var v = this.velocityAtTime(t); return Array.isArray(v) ? length(v) : Math.abs(v); };
P_.__K = function () { var k = this.__id + "|" + this.__key; return __keys[k] || (__keys[k] = __H("keys", this.__id, this.__key).map(function (q) { return new __Key(q); })); };
P_.key = function (i) { var k = this.__K()[__U(i) - 1]; if (!k) throw Error("il n'y a pas d'image clé n° " + i); return k; };
P_.nearestKey = function (t) { return near(this.__K(), __num(t)); };
P_.propertyGroup = function (n) { return new Layer(this.__id); };
P_.wiggle = function (f, a, oct, mult, t) {
  t = t === undefined ? __run.time : __num(t); f = __num(f); oct = oct === undefined ? 1 : __num(oct); mult = mult === undefined ? .5 : __num(mult);
  var v = this.valueAtTime(t), A = __U(a), one = function (d) {
    var s = 0, amp = 1, q = f, x = t;
    for (var o = 0; o < Math.max(1, oct); o++) { s += amp * __noise1(x * q, __run.seed + d * 57 + o * 131); amp *= mult; q *= 2; }
    return s * 1.35 * (Array.isArray(A) ? A[d] || 0 : A);
  };
  return Array.isArray(v) ? v.map(function (x, d) { return x + one(d); }) : v + one(0);
};
P_.temporalWiggle = function (f, a, oct, mult, t) { t = t === undefined ? __run.time : __num(t); return this.valueAtTime(t + __noise1(t * __num(f), __run.seed + 7) * 1.35 * __num(a)); };
P_.smooth = function (w, n, t) {
  w = w === undefined ? .2 : __num(w); n = n === undefined ? 5 : __num(n); t = t === undefined ? __run.time : __num(t);
  var s = null; for (var i = 0; i < n; i++) { var v = this.valueAtTime(t - w / 2 + w * (n > 1 ? i / (n - 1) : .5)); s = s === null ? v : __add(s, v); } return __div(s, n);
};
function __loop(p, out, type, span, t) {
  var K = p.__K(), n = K.length, first = K[0], last = K[n - 1];
  type = String(type === undefined ? "cycle" : type).toLowerCase();
  if (n < 2) return p.valueAtTime(t);
  var a = out ? (span === null ? first.time : span.time) : first.time, b = out ? last.time : (span === null ? last.time : span.time), d = b - a;
  if (d <= 0 || (out ? t <= b : t >= a)) return p.valueAtTime(t);
  if (type === "continue") return out ? __add(p.valueAtTime(b), __mul(p.velocityAtTime(b - __run.fd / 50), t - b)) : __add(p.valueAtTime(a), __mul(p.velocityAtTime(a + __run.fd / 50), t - a));
  var k = Math.floor((t - a) / d + 1e-9), r = t - a - k * d;
  if (type === "pingpong" && Math.abs(k) % 2 === 1) r = d - r;
  var v = p.valueAtTime(a + r);
  return type === "offset" ? __add(v, __mul(__sub(p.valueAtTime(b), p.valueAtTime(a)), k)) : v;
}
P_.loopOut = function (type, num) { var K = this.__K(), n = num ? __num(num) : 0; return __loop(this, true, type, n > 0 && n < K.length ? K[K.length - 1 - n] : null, __run.time); };
P_.loopIn = function (type, num) { var K = this.__K(), n = num ? __num(num) : 0; return __loop(this, false, type, n > 0 && n < K.length ? K[n] : null, __run.time); };
P_.loopOutDuration = function (type, d) { var K = this.__K(); return __loop(this, true, type, d && K.length ? {time: K[K.length - 1].time - __num(d)} : null, __run.time); };
P_.loopInDuration = function (type, d) { var K = this.__K(); return __loop(this, false, type, d && K.length ? {time: K[0].time + __num(d)} : null, __run.time); };
P_.getValueAtTime = P_.valueAtTime;
P_[Symbol.iterator] = function () { var v = this.value; return (Array.isArray(v) || typeof v === "string" ? v : [v])[Symbol.iterator](); };      // const [x, y] = transform.position
var __pg = {value: function () { return this.valueAtTime(__run.time); }, numKeys: function () { return this.__K().length; }, velocity: function () { return this.velocityAtTime(__run.time); },
            speed: function () { return this.speedAtTime(__run.time); }, name: function () { return this.__name; }, length: function () { var v = this.value; return v.length; },
            propertyIndex: function () { return 1; }, marker: function () { return new Layer(this.__id).marker; }};
Object.keys(__pg).forEach(function (n) { Object.defineProperty(P_, n, {get: __pg[n], configurable: true}); });
[0, 1, 2, 3].forEach(function (i) { Object.defineProperty(P_, i, {get: function () { var v = this.value; return Array.isArray(v) ? v[i] : i ? undefined : v; }}); });
["map", "slice", "join", "concat", "forEach", "indexOf"].forEach(function (m) { P_[m] = function () { var v = this.value; return v[m].apply(v, arguments); }; });
["split", "toUpperCase", "toLowerCase", "replace", "substr", "substring", "charAt", "charCodeAt", "trim", "match", "toFixed", "padStart", "padEnd",
 "filter", "reduce", "find", "findIndex", "findLast", "some", "every", "includes", "at", "flat", "flatMap", "toSorted", "toReversed", "toSpliced", "with", "entries", "keys", "values", "replaceAll", "startsWith", "endsWith", "repeat", "matchAll"].forEach(function (m) { P_[m] = function () { var v = this.value; return v[m].apply(v, arguments); }; });

// ---------------------------------------------------------------- un calque
var __TR = {position: "location", scale: "scale", rotation: "ROT", zRotation: "ROT", rotationZ: "ROT", xRotation: "ROTX", yRotation: "ROTY", rotationX: "ROTX", rotationY: "ROTY", opacity: "OPA", anchorPoint: "ANCHOR", xPosition: "POSX", yPosition: "POSY", zPosition: "POSZ"};
function Layer(id) {                                   // appelable : layer("A")("Effects")("Force")(1), layer("A")("Transform")("Position")
  if (__made[id]) return __made[id];
  var l = function (n) { return __pick(l, n); };
  Object.setPrototypeOf(l, L_); delete l.name; delete l.length;
  __made[id] = l; l.__id = id; l.__p = {}; return l;
}
var L_ = Layer.prototype, __SEL = {position: "position", scale: "scale", rotation: "rotation", opacity: "opacity", "anchor point": "anchorPoint", "adbe position": "position", "adbe scale": "scale", "adbe rotate z": "rotation", "adbe rotate x": "xRotation", "adbe rotate y": "yRotation", "adbe opacity": "opacity", "adbe anchor point": "anchorPoint", "z rotation": "rotation", "x rotation": "xRotation", "y rotation": "yRotation", "échelle": "scale", "opacité": "opacity", "point d'ancrage": "anchorPoint", "source text": "text", "texte source": "text", "adbe text document": "text", marker: "marker", "adbe marker": "marker"};
function __pick(l, n) {
  var q = String(__U(n)).toLowerCase();
  if (/^(effects?|effets?|adbe effect parade)$/.test(q)) return function (e) { return l.effect(e); };
  if (/^(transform(er)?|adbe transform group|text|texte|adbe text properties)$/.test(q)) return function (p) { return __pick(l, p); };
  if (__SEL[q] === "text") return l.text.sourceText;
  if (__SEL[q]) return l[__SEL[q]];
  return l.effect(n);
}
L_.__get = function (k, n) { var p = this.__p[k]; return p || (p = this.__p[k] = new Property(this.__id, k, n)); };
Object.keys(__TR).forEach(function (n) { Object.defineProperty(L_, n, {get: function () { return this.__get(__TR[n], n); }, configurable: true}); });
Object.defineProperty(L_, "transform", {get: function () { return this; }});
["name", "index", "width", "height", "inPoint", "outPoint", "startTime", "hasParent", "active", "enabled", "hasVideo", "hasAudio", "sampleImageOk"].forEach(function (n) { Object.defineProperty(L_, n, {get: function () { return __H("attr", this.__id, n, __run.time); }, configurable: true}); });
Object.defineProperty(L_, "parent", {get: function () { var p = __H("attr", this.__id, "parent", __run.time); if (p === null) throw Error("ce calque n'a pas de parent"); return new Layer(p); }, configurable: true});
Object.defineProperty(L_, "text", {get: function () { return {sourceText: this.__get("TEXT", "sourceText")}; }});
Object.defineProperty(L_, "marker", {get: function () { return __markers(this.__id); }});
Object.defineProperty(L_, "source", {get: function () { return {width: this.width, height: this.height, name: this.name}; }});
L_.sourceRectAtTime = function (t) { return __H("rect", this.__id, t === undefined ? __run.time : __num(t)); };
L_.sourceTime = function (t) { return (t === undefined ? __run.time : __num(t)) - this.startTime; };
L_.effect = function (n) {
  var id = this.__id, f = __H("fx", id, __U(n));
  if (!f) throw Error("effet introuvable : " + n);
  var g = function (q) {
    q = __U(q);
    var k = f.params.filter(function (p, i) { return typeof q === "number" ? i + 1 === q : p[1].some(function (w) { return w.toLowerCase() === String(q).toLowerCase(); }); })[0];
    if (!k && f.params.length === 1) k = f.params[0];
    if (!k) throw Error("réglage introuvable : " + q);
    if (k[2] === 2) return __H("data", id, k[0]);
    if (k[2] === 3) return __data(__H("data", id, k[0]));
    if (k[2] === 4) return __group(id, k[0], k[1][0]);
    if (k[2]) { var o = __H("target", id, k[0]); if (o === null) throw Error("aucun calque choisi dans « " + f.name + " »"); return new Layer(o); }
    return new Layer(id).__get(k[0], k[1][0]);
  };
  g.param = g; g.active = f.on; Object.defineProperty(g, "name", {value: f.name});
  return g;
};
L_.propertyGroup = function () { return this; };
function __group(id, keys, name) {                      // un point : ses réglages X, Y et Z en un seul tableau, avec leurs clés
  var l = new Layer(id), Q = keys.map(function (k) { return l.__get(k, name); }), g = new Property(id, keys.join(), name);
  g.valueAtTime = g.getValueAtTime = function (t) { return Q.map(function (q) { return q.valueAtTime(t); }); };
  g.__K = function () { var T = {}; Q.forEach(function (q) { q.__K().forEach(function (k) { T[k.time] = 1; }); }); return Object.keys(T).map(Number).sort(function (a, b) { return a - b; }).map(function (t, i) { return new __Key([t, g.valueAtTime(t), i + 1]); }); };
  return g;
}
// tableaux, objets et matrices : un texte lu par Acorn, dont rien n'est exécuté
var __datas = {};
function __no(why, n) { var e = Error(why); e.at = n.start; throw e; }
function __lit(n) {
  if (n.type === "UnaryExpression" && /^[-+]$/.test(n.operator) && typeof n.argument.value === "number") { var v = __lit(n.argument); return n.operator === "-" ? -v : v; }
  if (n.type === "Literal" && !n.regex && !n.bigint && (typeof n.value !== "number" || isFinite(n.value))) return n.value;
  if (n.type === "TemplateLiteral" && !n.expressions.length) return n.quasis[0].value.cooked;
  if (n.type === "ArrayExpression") return n.elements.map(function (e) { return e ? __lit(e) : __no("vide", n); });
  if (n.type === "ObjectExpression") { var o = {}; n.properties.forEach(function (p) { if (p.type !== "Property" || p.kind !== "init" || p.computed || p.method || p.shorthand) __no("valeur", p); Object.defineProperty(o, p.key.type === "Identifier" ? p.key.name : p.key.value, {value: __lit(p.value), enumerable: true, configurable: true, writable: true}); }); return o; }
  __no("valeur", n);
}
function __read(src) {
  if (__datas[src] === undefined) {
    var b = acorn.parse("(" + src + "\n)", {ecmaVersion: "latest"}).body;
    if (b.length !== 1 || b[0].type !== "ExpressionStatement") __no("valeur", {start: 0});
    if (Object.keys(__datas).length > 300) __datas = {};
    __datas[src] = JSON.stringify(__lit(b[0].expression));
  }
  return JSON.parse(__datas[src]);
}
function __data(src) {                                 // une copie neuve à chaque lecture ; .value marche aussi, par habitude
  var v = __read(src);
  if (v && typeof v === "object") ["value", "valueAtTime"].forEach(function (n, i) { if (!(n in v)) Object.defineProperty(v, n, {value: i ? function () { return v; } : v}); });
  return v;
}
["value", "valueAtTime"].forEach(function (n, i) { Object.defineProperty(String.prototype, n, {configurable: true, get: function () { var s = String(this); return i ? function () { return s; } : s; }}); });
function __check(kind, src) {
  var v, A = Array.isArray;
  try {
    v = __read(src);
    if (kind === "array" && !A(v)) throw Error("tableau");
    if (kind === "object" && (!v || typeof v !== "object" || A(v))) throw Error("objet");
    if (kind === "matrix") {
      if (!A(v) || !v.length || !v.every(function (r) { return A(r) && r.length && r.every(function (x) { return typeof x === "number"; }); })) throw Error("matrice");
      if (v.some(function (r) { return r.length !== v[0].length; })) throw Error("lignes");
    }
  } catch (e) { var at = e.at !== undefined ? e.at : e.pos; return JSON.stringify({err: String(e.message).replace(/ \(\d+:\d+\)$/, ""), at: at === undefined ? 0 : Math.max(1, Math.min(at, src.length))}); }
  return JSON.stringify({v: v});
}
function __pt(m, p) { p = __U(p); var x = p[0], y = p[1], z = p[2] || 0, o = [0, 1, 2].map(function (i) { return m[i][0] * x + m[i][1] * y + m[i][2] * z + m[i][3]; }); if (m[3]) { var w = Math.max(1e-4, m[3][0] * x + m[3][1] * y + m[3][2] * z + m[3][3]); o = o.map(function (v) { return v / w; }); } return p.length > 2 ? o : o.slice(0, 2); }
[["toComp", 0], ["fromComp", 1], ["toWorld", 0], ["fromWorld", 1], ["fromCompToSurface", 1]].forEach(function (q) { L_[q[0]] = function (p, t) { return __pt(__H("mat", this.__id, t === undefined ? __run.time : __num(t), q[1], q[0]), p); }; });
["toCompVec", "fromCompVec", "toWorldVec", "fromWorldVec"].forEach(function (n) { L_[n] = function (p, t) { var f = n.slice(0, -3); return __sub(this[f](p, t), this[f](__mul(p, 0), t)); }; });

// ---------------------------------------------------------------- la compo
function Comp(name) { this.__c = name; }
var C_ = Comp.prototype;
["name", "width", "height", "duration", "frameDuration", "numLayers", "pixelAspect", "displayStartTime"].forEach(function (n) { Object.defineProperty(C_, n, {get: function () { return __H("comp", this.__c, n); }}); });
Object.defineProperty(C_, "bgColor", {get: function () { return __H("comp", this.__c, "bgColor"); }});
Object.defineProperty(C_, "marker", {get: function () { return __markers(null); }});
Object.defineProperty(C_, "activeCamera", {get: function () { return this.layer(__H("comp", this.__c, "camera")); }});
C_.layer = function (n, rel) {
  n = n instanceof Layer ? n.index + __num(rel || 0) : __U(n);
  var id = __H("layer", this.__c, n);
  if (id === null) throw Error("calque introuvable : " + n);
  return new Layer(id);
};

// ---------------------------------------------------------------- fonctions
function add(a, b) { return __add(a, b); } function sub(a, b) { return __sub(a, b); } function mul(a, b) { return __mul(a, b); } function div(a, b) { return __div(a, b); }
function clamp(v, a, b) { v = __U(v); a = __U(a); b = __U(b); if (!Array.isArray(a) && !Array.isArray(b) && a > b) { var t = a; a = b; b = t; } var f = function (x, i) { var lo = Array.isArray(a) ? a[i] : a, hi = Array.isArray(b) ? b[i] : b; return Math.min(hi, Math.max(lo, x)); }; return Array.isArray(v) ? v.map(f) : f(v, 0); }
function dot(a, b) { a = __U(a); b = __U(b); return a.reduce(function (s, x, i) { return s + x * (b[i] || 0); }, 0); }
function cross(a, b) { a = __U(a); b = __U(b); return [a[1] * (b[2] || 0) - (a[2] || 0) * b[1], (a[2] || 0) * b[0] - a[0] * (b[2] || 0), a[0] * b[1] - a[1] * b[0]]; }
function length(a, b) { a = __U(a); if (b !== undefined) a = __sub(a, b); return Array.isArray(a) ? Math.sqrt(dot(a, a)) : Math.abs(a); }
function normalize(a) { var l = length(a); return l ? __div(a, l) : __U(a); }
function lookAt(a, b) { var d = __sub(b, a), z = d[2] || 0; return [Math.atan2(-d[1], Math.sqrt(d[0] * d[0] + z * z)) * 180 / Math.PI, Math.atan2(d[0], z) * 180 / Math.PI, 0]; }
function degreesToRadians(d) { return __num(d) * Math.PI / 180; } function radiansToDegrees(r) { return __num(r) * 180 / Math.PI; }
function __bez(x1, y1, x2, y2) {
  var f = function (a, b, s) { return ((1 - 3 * b + 3 * a) * s + (3 * b - 6 * a)) * s * s + 3 * a * s; };
  return function (x) { var lo = 0, hi = 1; for (var i = 0; i < 30; i++) { var m = (lo + hi) / 2; if (f(x1, x2, m) < x) lo = m; else hi = m; } return f(y1, y2, (lo + hi) / 2); };
}
function __ramp(curve) {
  return function (t, a, b, c, d) {
    if (c === undefined) { c = a; d = b; a = 0; b = 1; } else if (d === undefined) { throw Error("il faut 3 ou 5 valeurs"); }
    t = __num(t); a = __num(a); b = __num(b); c = __U(c); d = __U(d);
    if (a > b) { var q = a; a = b; b = q; q = c; c = d; d = q; }
    if (t <= a) return c; if (t >= b) return d;
    return __add(c, __mul(__sub(d, c), curve((t - a) / (b - a))));
  };
}
var linear = __ramp(function (x) { return x; }), ease = __ramp(__bez(.333, 0, .667, 1)), easeIn = __ramp(__bez(.333, 0, .833, .833)), easeOut = __ramp(__bez(.167, .167, .667, 1));
function __h(n) { n = Math.imul((n ^ (n >>> 15)) | 0, 0x2c1b3c6d); n = Math.imul(n ^ (n >>> 12), 0x297a2d39); return ((n ^ (n >>> 15)) >>> 0) / 4294967296; }
function __noise1(x, s) {                              // bruit lisse entre -1 et 1
  var i = Math.floor(x), f = x - i, g = function (k) { return __h(Math.imul(k, 374761393) + Math.imul(Math.floor(s * 1000), 668265263)) * 2 - 1; };
  var a = g(i - 1), b = g(i), c = g(i + 1), d = g(i + 2);
  return (b + .5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))) * .8;
}
function noise(v) { v = __U(v); if (!Array.isArray(v)) return __noise1(v, 11); var s = 0; v.forEach(function (x, i) { s += __noise1(x, 11 + i * 17); }); return s / v.length; }
var __rnd = {seed: 0, still: false, n: 0};
function __r() { return __h(Math.imul(__rnd.n++, 0x9e3779b1) + Math.floor((__run.seed + __rnd.seed * 7.31) * 1000) + (__rnd.still ? 0 : Math.round(__run.time / __run.fd) * 7919)); }
function seedRandom(s, still) { __rnd.seed = __num(s); __rnd.still = !!still; __rnd.n = 0; }
function __spread(one) {
  return function (a, b) {
    a = __U(a); b = __U(b);
    if (a === undefined) return one();
    if (b === undefined) { b = a; a = Array.isArray(b) ? b.map(function () { return 0; }) : 0; }
    if (Array.isArray(a) || Array.isArray(b)) return (Array.isArray(a) ? a : b).map(function (_x, i) { var lo = Array.isArray(a) ? a[i] : a, hi = Array.isArray(b) ? b[i] : b; return lo + (hi - lo) * one(); });
    return a + (b - a) * one();
  };
}
var __ecart = .304;                                    // neuf tirages sur dix entre les deux bornes, comme After ; .2 pour une expression plus vieille
var random = __spread(__r), gaussRandom = __spread(function () { return .5 + Math.sqrt(-2 * Math.log(1 - __r())) * Math.cos(2 * Math.PI * __r()) * __ecart; });
function hexToRgb(h) { h = String(h).replace("#", ""); return [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16) / 255; }).concat(h.length > 6 ? parseInt(h.substr(6, 2), 16) / 255 : 1); }
function rgbToHsl(c) { c = __U(c); var r = c[0], g = c[1], b = c[2], M = Math.max(r, g, b), m = Math.min(r, g, b), d = M - m, l = (M + m) / 2, s = d ? d / (1 - Math.abs(2 * l - 1)) : 0, h = !d ? 0 : M === r ? ((g - b) / d + 6) % 6 : M === g ? (b - r) / d + 2 : (r - g) / d + 4; return [h / 6, s, l, c[3] === undefined ? 1 : c[3]]; }
function hslToRgb(c) { c = __U(c); var h = (c[0] - (__vieux ? 0 : Math.min(0, Math.floor(c[0])))) * 6, C = (1 - Math.abs(2 * c[2] - 1)) * c[1], x = C * (1 - Math.abs(h % 2 - 1)), m = c[2] - C / 2, q = [[C, x, 0], [x, C, 0], [0, C, x], [0, x, C], [x, 0, C], [C, 0, x]][Math.floor(h) % 6]; return q.map(function (v) { return v + m; }).concat(c[3] === undefined ? 1 : c[3]); }
function timeToFrames(t, fps) { return Math.floor((t === undefined ? __run.time : __num(t)) * (fps || 1 / __run.fd) + 1e-6); }
function framesToTime(f, fps) { return __num(f) / (fps || 1 / __run.fd); }
function timeToTimecode(t, fps) { var f = timeToFrames(t, __vieux ? undefined : fps); fps = Math.round(fps || 1 / __run.fd); var p = function (x) { return (x < 10 ? "0" : "") + x; }; return p(Math.floor(f / fps / 3600)) + ":" + p(Math.floor(f / fps / 60) % 60) + ":" + p(Math.floor(f / fps) % 60) + ":" + p(f % fps); }
var timeToCurrentFormat = timeToTimecode;
function comp(n) { return new Comp(String(n)); }

// ---------------------------------------------------------------- ce que voit l'expression
var __base = {};
function __def(n, get) { Object.defineProperty(__base, n, {configurable: true, get: get, set: function (v) { Object.defineProperty(this, n, {value: v, writable: true, configurable: true, enumerable: true}); }}); }
__def("time", function () { return __run.time; });
__def("value", function () { return __run.prop.valueAtTime(__run.time); });
__def("thisProperty", function () { return __run.prop; }); __def("thisLayer", function () { return __run.layer; }); __def("thisComp", function () { return new Comp(null); });
__def("colorDepth", function () { return 32; });
["velocity", "speed", "numKeys"].forEach(function (n) { __def(n, function () { return __run.prop[n]; }); });
["valueAtTime", "velocityAtTime", "speedAtTime", "key", "nearestKey", "wiggle", "temporalWiggle", "smooth", "loopOut", "loopIn", "loopOutDuration", "loopInDuration", "propertyGroup"].forEach(function (n) { __def(n, function () { var p = __run.prop; return function () { return p[n].apply(p, arguments); }; }); });
["name", "index", "width", "height", "inPoint", "outPoint", "startTime", "hasParent", "active", "enabled", "parent", "transform", "text", "marker", "source", "hasVideo", "hasAudio"].concat(Object.keys(__TR)).forEach(function (n) { __def(n, function () { return __run.layer[n]; }); });
["effect", "sourceRectAtTime", "sourceTime", "toComp", "fromComp", "toWorld", "fromWorld", "toCompVec", "fromCompVec", "toWorldVec", "fromWorldVec", "fromCompToSurface"].forEach(function (n) { __def(n, function () { var l = __run.layer; return function () { return l[n].apply(l, arguments); }; }); });
__def("posterizeTime", function () { return function (f) { f = __num(f); if (f > 0) { __run.time = Math.floor(__run.time * f + 1e-6) / f; __run.step = f; } return __run.time; }; });
__def("layer", function () { var c = new Comp(null); return function (a, b) { return c.layer(a, b); }; });

// « “Bonjour” » se lit comme "Bonjour" ; dans un texte déjà entre guillemets droits, l'apostrophe typographique reste ce qu'elle est
function __quotes(s) {
  if (!/[\u2018\u2019\u201c\u201d]/.test(s)) return s;
  var t = s.replace(/(\/\/[^\n]*|\/\*[\s\S]*?\*\/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|[\u201c\u201d]((?:\\.|[^\u201c\u201d\\\n])*)[\u201c\u201d]|[\u2018\u2019]((?:\\.|[^\u2018\u2019\\\n])*)[\u2018\u2019]/g, function (m, keep, d, q) { return keep ? m : '"' + (d === undefined ? q : d).replace(/"/g, '\\"') + '"'; });
  try { if (!__vieux) { __rewrite(t); return t; } } catch (e) {}
  return s.replace(/[\u201c\u201d]/g, '"').replace(/[\u2018\u2019]/g, "'");
}
var __codes = {};
function __code(src) {
  var k = (__vieux ? "-" : "+") + src;
  if (__codes[k] === undefined) {
    if (Object.keys(__codes).length > 300) __codes = {};
    var s = __quotes(src.replace(/\r\n?/g, "\n"));
    try { s = __rewrite(s); } catch (e) { try { new Function(s); } catch (_) { throw e; } }      // plus récent que notre lecteur, mais le moteur le comprend : tel quel, sans calcul sur les tableaux
    __codes[k] = s;
  }
  return __codes[k];
}
function __eval(__s, __c) { with (__s) { return eval(__c); } }
function __compute(src, id, key, dims, t0, dt, n, seed, fd) {
  __series = {}; __made = {}; __keys = {}; __rnd = {seed: 0, still: false, n: 0};
  var out = [], prop, code;
  __run = {t0: t0, dt: dt, n: n, fd: fd, seed: seed, time: t0, src: src};
  __run.prop = prop = new Property(id, key, key, true); __run.layer = new Layer(id);
  try { code = __code(src); } catch (e) { return JSON.stringify({err: String(e.message).replace(/ \(\d+:\d+\)$/, ""), line: e.loc ? e.loc.line : 0}); }
  for (var i = 0; i < n; i++) {
    __run.time = t0 + i * dt; __rnd.seed = 0; __rnd.still = false; __rnd.n = 0;
    try {
      var v = __U(__eval(Object.create(__base), code));
      if (v instanceof Layer || typeof v === "function" || v === undefined || v === null) throw Error("l'expression ne donne pas de valeur");
      if (typeof v === "object" && !Array.isArray(v) && typeof v[Symbol.iterator] === "function") v = Array.from(v);      // itérateur, Set, tableau typé
      if (dims === "text") v = Array.isArray(v) ? v.join(",") : String(v);
      else if (dims) {
        if (!Array.isArray(v)) throw Error("il faut " + dims + " valeurs, par exemple [x, y], pas une seule");
        v = v.map(__num); while (v.length < dims) v.push(prop.valueAtTime(__run.time)[v.length]);
        v = v.slice(0, dims);
      } else { v = __num(typeof v === "boolean" ? +v : v); }
      if (dims !== "text" && (Array.isArray(v) ? !v.every(isFinite) : !isFinite(v))) throw Error("le résultat n'est pas un nombre");
      out.push(v);
    } catch (e) { var m = String(e.message || e); if (typeof __said == "function" && e && e.stack) m = __said(m, e.stack, code); return JSON.stringify({err: m, line: e.line <= src.split("\n").length ? e.line : 0, at: __run.time}); }
  }
  return JSON.stringify({v: out});
}

// ---------------------------------------------------------------- chaque expression repart d'un langage intact
var __all = Function("return this")();
var __names = Object.getOwnPropertyNames, __is = Object.is, __call = Function.prototype.call, __apply = Function.prototype.apply;       // gardés à part : une expression peut les réécrire aussi
var __own = __call.bind(Object.prototype.hasOwnProperty), __cut = __call.bind(String.prototype.slice), __do = __call.bind(__apply);
function __globals() { var q = {__proto__: null}, L = __names(__all); for (var i = 0; i < L.length; i++) if (__cut(L[i], 0, 2) !== "__") q[L[i]] = __all[L[i]]; return q; }
function __put(q) {                                    // « random = 5 » sans « var » remplaçait la fonction pour tous les calques
  var L = __names(__all), i, n;
  for (i = 0; i < L.length; i++) if (__cut(L[i], 0, 2) !== "__" && !__own(q, L[i])) delete __all[L[i]];
  for (n in q) if (!__is(__all[n], q[n])) __all[n] = q[n];
}
var __clean = __globals();
function __bake() {                                    // les arguments de __compute, puis : écrite avant la 0.8.7 ? depuis la correction de gaussRandom ?
  var old = __vieux, ecart = __ecart, run = __run, series = __series, made = __made, keys = __keys, rnd = __rnd, was = __globals(), r;      // une expression peut en demander une autre au milieu de son calcul
  __put(__clean); __vieux = !!arguments[9]; __ecart = arguments[10] ? .304 : .2;
  r = __do(__compute, null, arguments);
  __put(was); __vieux = old; __ecart = ecart;
  __run = run; __series = series; __made = made; __keys = keys; __rnd = rnd;
  return r;
}
