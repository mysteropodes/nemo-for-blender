// After autorise [10, 20] + [5, 5] et value * 2 sur un tableau : on réécrit les opérateurs en appels, grâce à l'arbre d'Acorn (MIT).
var __vieux = false;                                  // une expression écrite avant la 0.8.7 se calcule comme avant : un vieux projet garde son image (voir expr_commandes.put)
var __ops = {"+": "__add", "-": "__sub", "*": "__mul", "/": "__div"};
function __U(x) { return x && x.__prop ? x.value : x; }
function __zip(a, b, f) {
  if (Array.isArray(a)) {
    if (Array.isArray(b)) { var n = Math.max(a.length, b.length), o = []; for (var i = 0; i < n; i++) o.push(f(i < a.length ? __U(a[i]) : 0, i < b.length ? __U(b[i]) : 0)); return o; }
    return a.map(function (x) { return f(__U(x), b); });
  }
  return b.map(function (x) { return f(a, __U(x)); });
}
function __bin(f, s) {
  return function (a, b) {
    if (typeof a === "number" && typeof b === "number") return f(a, b);
    a = __U(a); b = __U(b);
    var A = Array.isArray(a), B = Array.isArray(b);
    if (!A && !B) return f(a, b);
    if (s === "+" && (typeof a === "string" || typeof b === "string")) return String(a) + String(b);
    if (s === "+" || s === "-") {                     // un nombre seul s'ajoute à la première dimension, comme dans After
      if (!A) a = [a]; if (!B) b = [b];
    }
    return __zip(a, b, f);
  };
}
var __add = __bin(function (a, b) { return a + b; }, "+"), __sub = __bin(function (a, b) { return a - b; }, "-"),
    __mul = __bin(function (a, b) { return a * b; }, "*"), __div = __bin(function (a, b) { return a / b; }, "/");
function __upd(o, k, f, v) { return o[k] = f(o[k], v); }          // « a[i++] += x » : l'indice ne se calcule qu'une fois
function __neg(a) { a = __U(a); return Array.isArray(a) ? a.map(function (x) { return -x; }) : -a; }

function __text(n) { return n.type === "Literal" && typeof n.value === "string" || n.type === "BinaryExpression" && n.operator === "+" && (__text(n.left) || __text(n.right)); }
// loose : pour un script entier, on laisse les collages de texte et les « x.y += 1 » tels quels
function __rewrite(src, loose) {
  var tree = acorn.parse(src, {ecmaVersion: "latest", sourceType: "script", allowReturnOutsideFunction: true, allowHashBang: true}), cuts = [];
  var put = function (at, text, after) { cuts.push([at, after ? 1 : 0, cuts.length, text]); };
  var del = function (a, b, text) { cuts.push([a, 2, cuts.length, text, b]); };
  function gap(a, b, sign) {                         // le signe, entre deux morceaux, sans toucher aux commentaires ni aux retours à la ligne
    var s = src.slice(a, b), i = 0;
    while (i < s.length) {
      if (s.substr(i, 2) === "//") { while (i < s.length && s[i] !== "\n") i++; continue; }
      if (s.substr(i, 2) === "/*") { i = s.indexOf("*/", i) + 2; continue; }
      if (s.substr(i, sign.length) === sign) return a + i;
      i++;
    }
  }
  var soft = function (n) {                          // if (effect("Case")(1)), switch, === : la valeur du réglage, et non le réglage lui-même, qui compte toujours pour vrai
    if (loose || !n) return;
    if (n.type === "LogicalExpression") { soft(n.left); soft(n.right); } else if (/^(Call|Member|Chain)Expression$|^Identifier$/.test(n.type)) { put(n.start, "__U("); put(n.end, ")", true); }
  };
  function walk(n) {
    if (!n || typeof n !== "object") return;
    if (Array.isArray(n)) { n.forEach(walk); return; }
    if (typeof n.type !== "string") return;
    if (/^(If|While|DoWhile|For)Statement$|^ConditionalExpression$/.test(n.type)) soft(n.test);
    else if (n.type === "SwitchStatement") soft(n.discriminant);
    else if (n.type === "UnaryExpression" && n.operator === "!") soft(n.argument);
    else if (n.type === "BinaryExpression" && /^[!=]==$/.test(n.operator)) { soft(n.left); soft(n.right); }
    if (n.type === "BinaryExpression" && __ops[n.operator] && !(n.left.type === "Literal" && n.right.type === "Literal") && !(loose && __text(n))) {
      var g = gap(n.left.end, n.right.start, n.operator);
      put(n.start, __ops[n.operator] + "(");
      del(g, g + 1, ",");
      put(n.end, ")", true);
    } else if (n.type === "AssignmentExpression" && __ops[n.operator[0]] && n.operator.length === 2 && !(loose && (n.left.type !== "Identifier" || n.right.type === "Literal" || __text(n.right)))) {
      if (!__vieux && n.left.computed && /\+\+|--|=|\(/.test(__plain(src, n.left.property))) {
        put(n.start, "__upd("); del(n.left.object.end, n.left.property.start, ","); del(n.left.property.end, n.right.start, "," + __ops[n.operator[0]] + ","); put(n.end, ")", true);
        walk(n.left.object); walk(n.left.property); walk(n.right); return;
      }
      var h = gap(n.left.end, n.right.start, n.operator);
      del(h, h + 2, "=" + __ops[n.operator[0]] + "(" + __plain(src, n.left) + ",");
      put(n.end, ")", true);
    } else if (n.type === "UnaryExpression" && n.operator === "-" && n.argument.type !== "Literal") {
      del(n.start, n.start + 1, "__neg(");
      put(n.end, ")", true);
    }
    for (var k in n) if (k !== "type" && k !== "start" && k !== "end" && k !== "loc") walk(n[k]);
  }
  if (!loose && !__vieux) tree.body.forEach(function (n) {      // « function position(t) {…} » : sinon, la propriété du même nom passerait devant
    if (n.type === "FunctionDeclaration" && typeof __base === "object" && n.id.name in __base) { put(n.start, "var " + n.id.name + " = "); put(n.end, ";", true); }
  });
  walk(tree);
  // au même endroit : d'abord ce qui se ferme (le plus intérieur en premier), puis ce qui s'ouvre (le plus extérieur en premier)
  cuts.sort(function (a, b) { return a[0] - b[0] || (b[1] === 1) - (a[1] === 1) || (a[1] === 1 ? b[2] - a[2] : a[2] - b[2]); });
  var out = "", at = 0;
  cuts.forEach(function (c) { if (c[0] > at) { out += src.slice(at, c[0]); at = c[0]; } out += (!__vieux && /[\w$]$/.test(out) && /^[\w$]/.test(c[3]) ? " " : "") + c[3]; if (c[1] === 2) at = c[4]; });
  return out + src.slice(at);
}
function __plain(src, n) { return src.slice(n.start, n.end); }
