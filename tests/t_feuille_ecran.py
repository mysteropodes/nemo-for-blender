"""La feuille d'exposition, à la souris et au clavier : ouvrir, choisir une case, taper des numéros, tirer une tenue, déplacer des cases, défiler, les touches du dessin, le clic droit, les notes."""
import os, sys, math; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, cases, docking, feuille as F, feuille_dessin as D, sound, tween
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
calme = [rien] * 3 + [quand(lambda: not tween._todo, 4, 60), rien]
def rond(cx, cy, r, n=24): return [(cx + r * math.cos(i / n * 2 * math.pi), cy + r * math.sin(i / n * 2 * math.pi)) for i in range(n)]
def poses(nom, cles):
    """Des boules qui se ressemblent peu : k → leur place"""
    def f():
        o = bpy.context.object; o.name = nom; lay = o.data.layers[0]
        for q in [q.frame_number for q in lay.frames]: lay.frames.remove(q)
        for k, i in cles:
            dr = lay.frames.new(k).drawing; P = rond(-3 + i, math.sin(i) * 1.2, .5 + .1 * i)
            dr.add_strokes([len(P)]); s = dr.strokes[-1]; s.material_index, s.cyclic = 0, True
            for p, q in zip(s.points, P): p.position = (*q, 0); p.radius = .05; p.opacity = 1
            dr.set_types(type="POLY", indices=[0]); dr.tag_positions_changed()
        anim2d.touch(o); S().frame_set(0)
        with vue(): bpy.ops.ed.undo_push(message="poses")
    return f
def region(): return next(r for a in bpy.context.screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI" and r.as_pointer() in D.vues)
V = lambda: D.vues[region().as_pointer()]
def case(nom, f, bas=False):
    """Où est la case de ce calque à cette image, à l'écran ; bas : le bout de son trait"""
    r, v = region(), V(); x = next((a + b) / 2 for o, a, b in v.cols if o.name == nom)
    return r.x + x, r.y + (v.y(f + 1) + 2 * v.u if bas else v.y(f) - v.h / 2)
def aller(nom, f, **m): return [lambda: clic(*case(nom, f), **m), rien, rien]
def tape(*L):
    """Des touches, la souris sur la feuille"""
    N = dict(zip("0123456789", ("ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE")))
    def une(k, v):
        def f():
            x, y = case("Corps", V().f0 + 1); simule(W(), type=N.get(k, k), value=v, x=int(x), y=int(y), **({"unicode": k} if k in N and v == "PRESS" else {}))
        return f
    return [e for k in L for e in (une(k, "PRESS"), une(k, "RELEASE"), rien)]
def tire(a, b, **m):
    """Un vrai glissé, d'un point à l'autre"""
    P = [None, None]
    def debut(): P[0], P[1] = a(), b(); ev(*P[0], **m); ev(*P[0], "LEFTMOUSE", "PRESS", **m)
    def pas(t): return lambda: ev(*(p + (q - p) * t for p, q in zip(*P)), **m)
    return [debut, rien, pas(.3), pas(.7), pas(1), rien, pas(1), lambda: ev(*P[1], "LEFTMOUSE", "RELEASE", **m), rien, *calme]
num = lambda n="Corps": F.numeros(O(n))
cles = lambda n="Corps": anim2d.keys(O(n))
LL = [esc, op("mode2d", on=True), rien, rien, lambda: setattr(S(), "frame_end", 71), op("frames", do="LAYER"), rien, rien, poses("Corps", [(0, 0), (4, 1), (8, 2), (12, 3)]), op("frames", do="LAYER"), rien, rien, poses("Bouche", [(0, 4), (6, 5)]), op("tool", tool="SELECT"), rien,
 op("feuille", do="OUVRE"), rien, rien, rien, rien, rien, lambda: ok("la feuille est à l'écran, une colonne par calque", D.vues and [c[0].name for c in V().cols] == ["Corps", "Bouche"], [[c[0].name for c in v.cols] for v in D.vues.values()]), shot("ouverte"),
 lambda: ok("elle remplit son volet", V().lignes >= 18, V().lignes), lambda: ok("on ouvre, rien n'est écrit", "ak_numeros" not in O("Corps").data),
 # choisir une case
 *aller("Corps", 9), lambda: ok("un clic va à l'image et choisit le calque", S().frame_current == 9 and bpy.context.object == O("Corps") and cases.span == (("Corps",), 9, 9), (S().frame_current, bpy.context.object, cases.span)), lambda: ok("un clic n'écrit rien", "ak_numeros" not in O("Corps").data),
 # taper
 *tape("1", "RET"), *calme, lambda: ok("1, Entrée : le dessin 1 en 9, tenu jusqu'au suivant", num() == {0: "1", 4: "2", 8: "3", 9: "1", 12: "4"}, num()), lambda: ok("la case suivante attend la frappe", S().frame_current == 10 and cases.span[1:] == (10, 10), cases.span),
 *tape("2", "DOWN_ARROW", "3", "DOWN_ARROW"), *calme, lambda: ok("les numéros s'enchaînent", num() == {0: "1", 4: "2", 8: "3", 9: "1", 10: "2", 11: "3", 12: "4"}, num()), shot("tapes"),
 *tape("X"), *calme, lambda: ok("X : rien à montrer", cles()[12] == "EMPTY" and 12 not in num(), (cles(), num())),
 *tape("1", "2"), shot("frappe"), *tape("ESC"), lambda: ok("Échap laisse la case", D.saisie["t"] is None and "12" not in num().values(), num()), *tape("1", "2", "RET"), *calme, lambda: ok("un numéro neuf attend son dessin", num().get(13) == "12" and cles()[13] == "EMPTY", (num(), cles())),
 lambda: clic(*case("Corps", 3), t="Z", oskey=True), lambda: ev(*case("Corps", 3), {"oskey": "OSKEY", "ctrl": "LEFT_CTRL"}[machine.CMD], "RELEASE"), *calme, lambda: ok("Cmd+Z l'enlève", 13 not in num(), num()),
 # glisser : choisir, puis taper pour toute la plage
 *tire(lambda: case("Bouche", 2), lambda: case("Bouche", 4)), lambda: ok("glisser choisit des cases", cases.span == (("Bouche",), 2, 4), cases.span), *tape("2", "RET"), *calme,
 lambda: ok("un numéro pour toute la plage, la suite gardée", num("Bouche") == {0: "1", 2: "2", 5: "1", 6: "2"}, num("Bouche")), lambda: ok("la plage descend d'autant", cases.span[1:] == (5, 7), cases.span), shot("plage"),
 *tire(lambda: case("Corps", 1), lambda: case("Bouche", 3)), lambda: ok("sur deux colonnes", cases.span == (("Corps", "Bouche"), 1, 3), cases.span),
 # tirer une tenue
 *aller("Bouche", 0), *tire(lambda: case("Corps", 3, True), lambda: tuple(p - (0, 2 * V().h)[i] for i, p in enumerate(case("Corps", 3, True)))), lambda: ok("tirer le bas du trait : tenu deux images de plus, la suite recule", sorted(cles())[:3] == [0, 6, 10] and num()[6] == "2", (cles(), num())),
 # déplacer
 *aller("Corps", 10), *tire(lambda: case("Corps", 10), lambda: case("Corps", 8)), lambda: ok("glisser la case choisie la déplace, avec son numéro", num().get(8) == "3" and 10 not in num(), num()),
 *tire(lambda: case("Corps", 8), lambda: case("Corps", 20), alt=True), lambda: ok("Alt : une copie", 20 in cles() and 8 in cles(), (cles(), num())), shot("copie"),
 # défiler
 *aller("Corps", 0), lambda: clic(*case("Corps", 4), t="WHEELDOWNMOUSE"), rien, rien, lambda: ok("la molette défile", V().f0 == 3, V().f0), lambda: clic(*case("Corps", 4), t="WHEELUPMOUSE"), rien, rien, lambda: ok("et revient", V().f0 == 0, V().f0),
 lambda: S().frame_set(65), rien, rien, rien, lambda: ok("elle suit la tête de lecture", V().f0 <= 65 < V().f0 + V().lignes, (V().f0, V().lignes)), lambda: S().frame_set(0), rien, rien, rien, lambda: ok("jusqu'au début", V().f0 == 0, V().f0),
 lambda: clic(*case("Corps", 4), t="WHEELDOWNMOUSE", alt=True), lambda: ev(*case("Corps", 4), "LEFT_ALT", "RELEASE"), rien, rien, lambda: ok("Alt et la molette : des lignes plus basses", D.PAS[0] == 14, D.PAS), lambda: D.PAS.__setitem__(0, 16), rien,
 # les touches du dessin
 *aller("Corps", 2), *tape("F6"), *calme, lambda: ok("F6 : une image clé", 2 in cles(), cles()), *tape("DOWN_ARROW"), lambda: ok("flèche bas : l'image suivante", S().frame_current == 3, S().frame_current), *tape("RIGHT_ARROW"), lambda: ok("flèche droite : le calque d'à côté", bpy.context.object == O("Bouche"), bpy.context.object),
 # les noms, la marge
 lambda: clic(region().x + sum(V().cols[0][1:]) / 2, region().y + V().y1 + 8), rien, lambda: ok("un clic sur un nom choisit le calque", bpy.context.object == O("Corps"), bpy.context.object),
 *tire(lambda: (region().x + V().x0 + 10, case("Corps", 2)[1]), lambda: (region().x + V().x0 + 10, case("Corps", 14)[1])), lambda: ok("glisser sur les numéros d'image fait défiler le film", S().frame_current == 14, S().frame_current),
 lambda: bpy.ops.nemo_kit.feuille_note(image=5, texte="Oh !"), rien, rien, *aller("Corps", 6), lambda: clic(*case("Corps", 6), t="RIGHTMOUSE"), rien, rien, rien, shot("menu"), esc, rien, rien,
 # le son en marge, et plus de calques que de place
 lambda: sound.new(bpy.context, os.environ["S"] + "/snd/" + "bip.wav"), *[rien] * 8, lambda: ok("le son a sa colonne, et ce n'est pas un calque de dessin", V().cols[0][1] - V().xs > 15 and len(V().cols) == 2, (V().xs, V().cols[0][1])), shot("son"),
 *[e for i in range(8) for e in (op("frames", do="LAYER"), rien)], *aller("Corps", 0), lambda: ok("trop de calques : une partie se voit", V().apres > 0 and V().avant == 0 and len(V().cols) + V().apres == 10, (V().avant, len(V().cols), V().apres)), shot("large"),
 lambda: clic(*case("Corps", 4), t="WHEELDOWNMOUSE", shift=True), lambda: ev(900, 700, "LEFT_SHIFT", "RELEASE"), rien, rien, lambda: ok("Maj et la molette : les suivants", V().avant == 1, V().avant),
 # le mode Motion
 op("mode2d", on=False), rien, rien, rien, lambda: ok("en mode Motion, elle s'efface", not D.vues, D.vues), shot("motion")]
deroule(LL, .13)
