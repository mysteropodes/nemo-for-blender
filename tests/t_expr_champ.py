"""Champ d'expression, sans fenêtre : le texte et le curseur, les propositions, le JavaScript récent, la faute de frappe qui ne fait pas sauter l'image."""
GARDE = "Rond|Carré|Source|Suit|Fond bleu"
import os, sys, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import expr_complete as C, expr_field as X, expr_dessin, expr_saisie, exprs, expr_commandes, fx, js, links, text_field as F, units
T = units.T(); compo(1920, 1080); ops = bpy.ops.nemo_kit
sc.frame_start, sc.frame_end = 1, 50
P, S_, R_, A_ = "location", "scale", units.ROT, units.OPA


# ---------------------------------------------------------------- texte
def tape(f, s): [f.newline() if c == "\n" else f.type(c) for c in s]; return f
def champ(s="", b=None, a=None): f = F.Field(s); f.go(len(s) if b is None else b); f.a = f.b if a is None else a; return f
f = tape(champ(), "wiggle(2, 30)"); ok("parenthèse fermée, retapée par-dessus", f.text == "wiggle(2, 30)" and f.b == 13, (f.text, f.b))
f = tape(champ(), 'effect("Force")("Curseur")'); ok("guillemets", f.text == 'effect("Force")("Curseur")' and f.b == 26, f.text)
f = tape(champ(), "l'été d'août // c'est (ça"); ok("apostrophe dans un mot ou un commentaire", f.text == "l'été d'août // c'est (ça", f.text)
f = tape(champ(), "if (a) {\nb"); ok("retrait après une accolade", f.text == "if (a) {\n  b\n}" and f.spot(f.b) == (1, 3), repr(f.text))
f = champ("abc def", 7, 4); f.type("("); ok("sélection mise entre parenthèses", f.text == "abc (def)" and f.picked == "def", f.text)
f = tape(champ(), "("); f.erase(-1); ok("effacer la paire", f.text == "", f.text)
f = tape(champ(), "`a ${b"); ok("gabarit", f.text == "`a ${b}`", f.text)
f = champ("a\nb\nc", 3, 0); f.tab(); n = f.text; f.tab(True); ok("Tab sur plusieurs lignes", n == "  a\n  b\nc" and f.text == "a\nb\nc", (n, f.text))
f = champ("ligne une\nx\nligne trois", 7); f.rise(1); f.rise(1); ok("la colonne revient", f.spot(f.b) == (2, 7), f.spot(f.b))
f = champ("un deux.trois", 13); f.erase(-1, "word"); n = f.text; f.erase(-1, "word"); ok("effacer un mot", n == "un deux." and f.text == "un deux", (n, f.text))
f = champ("  x = 1", 7); f.move(-1, "line"); n = f.b; f.move(-1, "line"); ok("début de ligne", (n, f.b) == (2, 0), (n, f.b))
f = tape(champ(), "abc def"); f.undo(); n = f.text; f.redo(); ok("annuler par mots, rétablir", n in ("abc ", "abc") and f.text == "abc def", n)
f = tape(champ("x", 1), "yz"); f.insert("été\r\nfin"); f.undo(); f.undo(); ok("coller puis annuler", f.text == "x", f.text)
f = champ("Position é 日本 e\u0301"); ok("accents composés, chinois", f.text.endswith("é") and F.cells("é日") == 3 and f.where(len(f.text))[1] == 17, (len(f.text), f.where(len(f.text))))
ok("parenthèses qui se répondent", F.match("a(b[1], ')')", 1) == (1, 11), F.match("a(b[1], ')')", 1))
G = [(t, k) for t, k in (lambda s: [(s[a:b], k) for a, b, k in F.tokens(s)])('// é\nMath.sin(2.5) / `x${y}` + "a" / 2; return')]
ok("couleurs", G[:4] == [("// é", "com"), ("Math", "word"), (".", "op"), ("sin", "fun")] and ("2.5", "num") in G and ("`x", "str") in G and ("y", "word") in G and G[-1] == ("return", "key"), G)
import random; random.seed(3); bad = 0
for _ in range(3000):
    f = champ("a(b)\n  c", random.randint(0, 8))
    for _ in range(12):
        random.choice([lambda: f.type(random.choice("a(\"')}]{` é1.")), f.newline, f.tab, lambda: f.tab(True), lambda: f.erase(random.choice((-1, 1)), random.choice(("char", "word", "line"))), lambda: f.move(random.choice((-1, 1)), random.choice(("char", "word", "line", "all")), random.random() < .5), lambda: f.rise(random.choice((-1, 1)), random.random() < .5), f.undo, f.redo])()
        bad += not (0 <= f.a <= len(f.text) and 0 <= f.b <= len(f.text)); F.painted(f.text)
ok("36 000 gestes au hasard", not bad, bad)
g = "x = [1, 2].map(v => v * 2); // note\n" * 300; t = time.perf_counter(); F.painted(g); t = (time.perf_counter() - t) * 1000; ok("300 lignes colorées", t < 120, f"{t:.0f} ms")

# ---------------------------------------------------------------- propositions
def neuf(kind="RECT", nom=None):
    ops.add_layer(kind=kind); o = bpy.context.object
    if nom: o.name = nom
    bpy.context.view_layer.update(); return o
a, b = neuf(nom="Carré"), neuf("ELLIPSE", "Fond bleu"); fx.add(bpy.context, a, "slider"); fx.add(bpy.context, a, "blur")
T.pick(bpy.context, [b])
e = X.Edit(a, A_)
def prop(s, n=0): e.f = champ(s); e.look(); L = [q[0] for q in e.pop[1]] if e.pop else []; return L[:n] if n else L
def pris(s, k=0): prop(s); e.take(k); return e.f.text, e.f.b
ok("fonctions", prop("wig", 1) == ["wiggle("] and "loopOut(" in prop("loop"), prop("wig"))
ok("noms de calques", set(prop('thisComp.layer("')) >= {"Carré", "Fond bleu"} and prop('thisComp.layer("fon') == ["Fond bleu"], prop('thisComp.layer("'))
E1 = prop('effect("'); ok("noms d'effets", len(E1) == 2 and prop('thisComp.layer("Fond bleu").effect("') == [], E1)
ok("réglages d'un effet", len(prop(f'effect("{E1[0]}")("')) >= 1 and len(prop(f'thisComp.layer("Carré").effect("{E1[1]}")("')) >= 1, prop(f'effect("{E1[1]}")("'))
ok("selon ce qui précède", "layer(" in prop("thisComp.") and "position" in prop("transform.") and "layer(" not in prop("transform.") and "sin(" in prop("Math."), "")
ok("rien dans un commentaire ni un nom déjà complet", prop("// wig") == [] == prop("wiggle") == prop("12."), "")
ok("accepter", pris("wig") == ("wiggle()", 7) and pris('thisComp.layer("fon') == ('thisComp.layer("Fond bleu"', 26), (pris("wig"), pris('thisComp.layer("fon')))

# ---------------------------------------------------------------- JavaScript récent
def lu(o, champ, f=1): sc.frame_set(f); return round(getattr(o, champ), 2)
def E(o, p, t, **k): r = expr_commandes.put(o, p, t, **k); bpy.context.view_layer.update(); return r
N = {"flèches et const": ("const f = (x, k = 2) => x * k; f(21)", 42), "?. et ??": ("const o = null; o?.a?.b ?? 7", 7), "??=, ||= et &&=": ("let a = null; a ??= 4; a ||= 5; a &&= 6; a", 6), "déstructuration": ("const [x, ...r] = [1, 2, 3]; const {y = 4} = {}; Math.max(...r) + y", 7),
     "classes privées": ("class V { #k = 2; static z = 3; constructor(p) { this.p = p } get d() { return this.p * this.#k + V.z } } new V(10).d", 23), "bloc static": ("class A { static { this.x = 11 } } A.x", 11), "toSorted et at": ("[3, 1, 2].toSorted()[0] + [1, 2, 3].at(-1)", 4),
     "findLast, with, toReversed": ("[1, 2, 3].findLast(x => x < 3) + [1, 2].with(0, 9)[0] + [1, 2].toReversed()[0]", 13), "Object.groupBy": ('Object.groupBy([1, 2, 3, 4], x => x % 2 ? "i" : "p").p.length', 2), "Map.groupBy": ("Map.groupBy([1, 2, 3], x => x % 2).get(1).length", 2),
     "itérateurs": ("[5, 6, 7].values().filter(x => x > 5).map(x => x * 2).toArray()[0]", 12), "Set.union": ("new Set([1, 2]).union(new Set([3])).size", 3), "nombres 1_000, 0b11, 2n ** 3n": ("1_000 / 0b10100 + Number(2n ** 3n)", 58), "gabarits": ("`${[1, 2] + [3, 4]}`.length", 3),
     "regex nommées, drapeau v": (r'Number(/(?<n>\d+)/v.exec("ab12").groups.n)', 12), "replaceAll, padStart": ('"a-b-a".replaceAll("a", "cc").padStart(9, "x").length', 9), "générateurs": ("function* g() { yield 4; yield 2 } [...g()].length", 2), "catch sans nom, étiquettes": ("n = 0; try { throw 1 } catch { n = 9 } b: for (;;) break b; n", 9),
     "Object.fromEntries": ("Object.fromEntries(Object.entries({a: 1}).map(([k, v]) => [k, v * 3])).a", 3), "anciennes : sans var ni point-virgule": ("x = 3\ny = x + 1\ny", 4), "anciennes : if en dernier": ("if (time < 0) { 1 } else { 2 }", 2)}
for n, (t, v) in N.items(): r = E(b, A_, t); ok("JavaScript : " + n, r is None and lu(b, "ak_opacity") == v, (r, lu(b, "ak_opacity")))
V = {"[10, 20] + [5, 5]": (15, 25), "const f = v => v * 2 + [1, 1]; f([10, 20])": (21, 41), "const f = (a, b = [1, 2] + [3, 4]) => a + b; f([10, 20])": (14, 26), "[...[1, 2] + [3, 4]]": (4, 6), "const {a = [1, 2] + [1, 1]} = {}; a": (2, 3), "let v = [7, 8]; v += [1, 1]; v": (8, 9), "o = {p: [1, 2]}; o.p += [1, 1]; o.p": (2, 3),
     "class K { s = [1, 1] + [2, 2] } new K().s": (3, 3), "const [x, y] = transform.position; [y, x]": (540, 960), "[5, 6].values().map(x => x * 2)": (10, 12), "new Float32Array([1, 2])": (1, 2), "transform.position.map(x => x / 2)": (480, 270), "`${1}` == 1 ? [1, 2] + [1, 1] : 0": (2, 3)}
for t, v in V.items(): r = E(b, S_, t); ok("tableaux : " + t, r is None and (lu(b, "ak_sx"), lu(b, "ak_sy")) == v, (r, lu(b, "ak_sx"), lu(b, "ak_sy")))

# ---------------------------------------------------------------- pendant la frappe
exprs.remove(b, S_); exprs.remove(b, A_); b.ak_opacity = 80
E(b, A_, "transform.opacity"); ok("sa propre valeur ne change rien", lu(b, "ak_opacity") == 80, lu(b, "ak_opacity"))
E(b, A_, "transform.opacity / 2"); v = [lu(b, "ak_opacity")]; [exprs.bake(b, A_) for _ in range(3)]; bpy.context.view_layer.update(); v.append(lu(b, "ak_opacity", 2)); ok("elle ne s'accumule pas d'un calcul à l'autre", v == [40, 40], v)
r = E(b, A_, "transform.opacity / (", hold=True); q = exprs.rec(b, A_); ok("faute de frappe : l'image garde le dernier bon résultat", r and q["err"] and lu(b, "ak_opacity") == 40 and exprs.on(b, A_), (r, lu(b, "ak_opacity")))
r = E(b, A_, "transform.opacity / 4", hold=True); ok("corrigée : elle suit", r is None and lu(b, "ak_opacity") == 20, (r, lu(b, "ak_opacity")))
E(b, A_, "xx.yy", hold=True); r = E(b, A_, "xx.yy"); ok("validée avec une faute : valeur d'avant, comme dans After", r and lu(b, "ak_opacity") == 80 and not exprs.on(b, A_), (r, lu(b, "ak_opacity")))
e = X.Edit(b, A_, "50"); e.f.set("30"); expr_saisie.live = e; ok("aperçu", e.attempt() and lu(b, "ak_opacity") == 30, lu(b, "ak_opacity")); X.close(False); ok("Échap : l'ancienne revient", exprs.rec(b, A_)["t"] == "xx.yy" and lu(b, "ak_opacity") == 80 and expr_saisie.live is None, exprs.rec(b, A_))
exprs.remove(b, A_); e = expr_saisie.live = X.Edit(b, A_); ok("texte de départ, tout choisi", e.f.text == "transform.opacity" == e.f.picked, e.f.text)
e.f.insert("25"); e.attempt(); X.close(False); ok("Échap sur une neuve : plus rien", exprs.rec(b, A_) is None and lu(b, "ak_opacity") == 80 and not X.has(b, A_), lu(b, "ak_opacity"))
e = expr_saisie.live = X.Edit(b, A_); e.f.insert("35"); X.close(); ok("valider", exprs.rec(b, A_)["t"] == "35" and lu(b, "ak_opacity") == 35 and X.is_open(b, A_) and X.height(b, A_) > 0, lu(b, "ak_opacity"))
e = expr_saisie.live = X.Edit(b, A_); e.f.insert(""); X.close(); ok("texte vidé : expression retirée", not X.has(b, A_) and not X.is_open(b, A_) and lu(b, "ak_opacity") == 80, X.folds(b))
# anciennes expressions : lien du pickwhip et tremblement, écrits comme dans After
class Moi:
    def report(self, *a): pass
ops.expression(kind="WIGGLE", path=P); c = bpy.context.object
ok("tremblement d'un menu : lisible dans le champ", X.has(c, P) and X.source(c, P).startswith("wiggle("), X.source(c, P))
def lien(o, p, ci, t, src=None, sp=None, sci=None):
    """Ce que montre le champ pour un ancien lien doit donner, une fois écrit pour de bon, la même valeur"""
    r = links.put(o, p, ci, t, src, sp, sci); bpy.context.view_layer.update(); K = ("ak_x", "ak_y", "ak_sx", "ak_sy", "ak_r", "ak_opacity"); V = [lu(o, k, 5) for k in K]; s = X.source(o, p); q = E(o, p, s); W = [lu(o, k, 5) for k in K]
    ok("ancien lien : " + t, r is None and q is None and all(abs(x - y) < .05 for x, y in zip(V, W)), (r, q, s, V, W)); links.remove(o, p)
c = neuf(nom="Source"); c.ak_x, c.ak_y, c.rotation_euler[2] = 300, 200, -.5; d = neuf(nom="Suit")
lien(d, P, None, "valeur", c, P); lien(d, P, None, "valeur * 2 + 10", c, P); lien(d, R_, None, "valeur + sin(time)", c, R_); lien(d, P, None, "[valeur[1], valeur]", c, P); lien(d, S_, None, "valeur / 3", c, R_); lien(d, A_, None, "valeur / 10", c, P, 0)
E(b, R_, "time * 90"); X.fold(b, R_, True, post=True); T.pick(bpy.context, [b]); L = expr_dessin.results(bpy.context, 1, 26); ok("graphe après expression", len(L) == 1 and len(L[0][1]) == 27 - 0 and abs(L[0][1][25][1] - 90) < .5, (len(L), L and L[0][1][25]))
