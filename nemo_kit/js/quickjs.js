// Chargé seulement avec QuickJS (Windows et Linux) : ce que le moteur du Mac a en plus.
Object.defineProperty(Error.prototype, "line", {configurable: true, get: function () { var m = /:(\d+):\d+\)?/.exec(this.stack || ""); return m ? +m[1] : 0; }, set: function (v) { Object.defineProperty(this, "line", {value: v, writable: true, configurable: true, enumerable: true}); }});
// Le message d'erreur, dit comme sur Mac : le reste du kit n'en connaît qu'une sorte. s : le code où l'erreur est arrivée
function __said(m, stack, s) {
  var q = /:(\d+):(\d+)\)?/.exec(stack || ""), row = q && ("" + (s || "")).split("\n")[q[1] - 1] || "", k = q ? q[2] - 1 : 0, w = (/[\w$.]*$/.exec(row.slice(0, k))[0] + /^[\w$.]*/.exec(row.slice(k))[0]).replace(/^\.+|\.+$/g, ""), p;
  m = ("" + m).replace(/(\S+) is not defined$/, "Can't find variable: $1").replace(/^(SyntaxError: )?unexpected/, "$1Unexpected");
  if (/(^|: )not a function$/.test(m)) return m.replace(/not a function$/, function () { return (w || "undefined") + " is not a function"; });
  return m.replace(/cannot (?:read|set) property '(.*)' of (undefined|null)$/, function (_, n, o) { p = ("." + w + ".").indexOf("." + n + "."); return o + " is not an object (evaluating '" + (p > 0 ? w.slice(0, p + n.length) : w ? w + "." + n : n) + "')"; });
}
