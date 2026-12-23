// ExtendScript tolère des écritures que JavaScript refuse. On les remet d'aplomb, lexème par lexème, quand le script ne se lit pas.
function __repair(s) {
  s = s.replace(/"""([\s\S]*?)"""/g, function (_, t) { return JSON.stringify(t); });
  s = s.replace(/\.@(\w+)/g, ".$at_$1").replace(/=\s*(<(\w+)\b[^<>]*?(?:\/>|>[\s\S]*?<\/\2>))\s*;/g, function (_, t) { return "=XML(" + JSON.stringify(t) + ");"; });
  var T = [], it = acorn.tokenizer(s, {ecmaVersion: "latest"}), t; try { while ((t = it.getToken()).type !== acorn.tokTypes.eof) T.push([s.slice(t.start, t.end), t.start, t.end]); } catch (e) { return s; }
  var add = [], open = [], n = 0;
  T.forEach(function (q, i) {
    var a = i ? T[i - 1][0] : ";", b = i + 1 < T.length ? T[i + 1][0] : "";
    if (q[0] == "function" && b == "(" && (a == ";" || a == "}" || !i)) add.push([q[2], " __sans_nom" + (++n)]);       // fonction sans nom posée là
    if (q[0] == "else" && a != ";" && a != "}") add.push([q[1], ";"]);                                               // « x = 1 else »
    if (q[0] == "{") open.push(a == "try"); if (q[0] == "}" && open.pop() && b != "catch" && b != "finally") add.push([q[2], "catch(__e){}"]);   // try tout seul
  });
  add.sort(function (x, y) { return y[0] - x[0]; }).forEach(function (x) { s = s.slice(0, x[0]) + x[1] + s.slice(x[0]); }); return s;
}
