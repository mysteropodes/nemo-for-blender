"""Les intervalles directs suivent la feuille : insérer, enlever, effacer, glisser une case, tenir et inverser, sans rien prévenir à la main."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, cases, tween
D = lambda: O("Dessin")
K = lambda: anim2d.keys(D())
fr = lambda f: next(q for q in D().data.layers[0].frames if q.frame_number == f).drawing
def x(f): P = fr(f).strokes[0].points; return round(sum(p.position[0] for p in P) / len(P), 2)
X = lambda: {f: x(f) for f, v in K().items() if v != "EMPTY"}
def op(nom, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(**k)
    return f
def poser():
    """Trois poses, à 0, 6 et 12 ; le trait avance de 3 à chaque fois"""
    o = D(); lay = o.data.layers[0]
    if o.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for i, k in enumerate((0, 6, 12)):
        dr = lay.frames.new(k).drawing; dr.add_strokes([14])
        for j, p in enumerate(dr.strokes[0].points): p.position = (i * 3 - 4 + j / 13, i % 2, 0); p.radius = .06; p.opacity = 1
    cases.span = None; o.ak_duree = False; o.update_tag()
def regulier():
    for k in (0, 6): tween.write(D(), k, {**tween.read(D(), k), "step": 1, "live": True, "curve": (0, 0, 1, 1), "sig": 0})
    tween.check(D())
calme = [rien] * 3 + [quand(lambda: not tween._todo, 6, 40)]                # le recalcul attend une pause
def cas(nom, geste_, juste, f=3): return [poser, rien, regulier, *calme, lambda: S().frame_set(f), rien, *geste_, *calme, lambda: ok(nom, juste(), X())]
T_ = lambda k, **m: [lambda: touche(k, **m), rien]
def fait(d, n=0): return [op("frames", do=d, n=n), rien]
def egal(a, b): return all(abs(p - q) < .06 for p, q in zip(a, b)) and len(a) == len(b)
def droit(k, e, n=1):
    """De k à e, un dessin toutes les n images, à pas égaux"""
    v = X(); F = [f for f in v if k <= f <= e]; return F == list(range(k, e + 1, n)) and egal([v[f] for f in F], [v[k] + (v[e] - v[k]) * (f - k) / (e - k) for f in F])
def xy(f, frac):
    a_, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "WINDOW")
    with bpy.context.temp_override(window=W(), area=a_, region=r): q = next(z for z in T.rows(bpy.context, r)[0] if z[1].name == "Dessin"); return r.x + T.x_of(r, f + frac), r.y + (q[2] + q[3]) / 2
def glisse(a, b, frac): return geste(lambda: (lambda p, q: tire(p[0], p[1], q[0] - p[0]))(xy(a, frac), xy(b, frac)))
def retouche():
    dr = fr(6)
    for p in dr.strokes[0].points: p.position = (p.position[0], p.position[1] + .5, 0)
    dr.tag_positions_changed(); D().data.update_tag()
def paire_a_la_main():
    for k, n in ((0, "ak_lien"), (6, "ak_lien_de")): (fr(k).attributes.get(n) or fr(k).attributes.new(n, "INT", "CURVE")).data[0].value = 1
    tween.check(D())
LL = [esc, op("mode2d", on=True), rien, rien, op("frames", do="LAYER"), rien, rien,
 *cas("témoin : pas égaux", [], lambda: droit(0, 6) and droit(6, 12)),
 *cas("F5 : l'intervalle s'étale sur sept images", T_("F5"), lambda: droit(0, 7) and droit(7, 13)),
 *cas("F5 deux fois", T_("F5") + T_("F5"), lambda: droit(0, 8) and droit(8, 14)),
 *cas("Maj+F5 : il se resserre", T_("F5", shift=True), lambda: droit(0, 5) and droit(5, 11)),
 *cas("Maj+F6 sur la pose du milieu : un seul intervalle", T_("F6", shift=True), lambda: droit(0, 12), 6),
 *cas("glisser la pose du milieu", [op("tool", tool="SELECT"), geste(lambda: tire(*xy(6, .5), 0)), rien, glisse(6, 8, .5), rien], lambda: droit(0, 8) and droit(8, 12)),
 *cas("tenir deux images : pas de dessins en plus", fait("STEP", 2), lambda: droit(0, 12, 2) and droit(12, 24, 2) and tween.read(D(), 0)["step"] == 2),
 *cas("inverser, puis retoucher : les intermédiaires restent", fait("REVERSE") + calme + [retouche], lambda: sorted(X()) == list(range(13)) and x(0) > x(6) > x(12) and egal([x(f) for f in range(13)], sorted(X().values(), reverse=True))),
 *cas("inverser un intervalle réglé à la main : il garde ses dessins, sans se refaire", [paire_a_la_main] + fait("REVERSE") + calme + [retouche], lambda: sorted(X()) == list(range(13)) and [tween.read(D(), k)["live"] for k in (0, 6)] == [True, False])]
deroule(LL, .1)
