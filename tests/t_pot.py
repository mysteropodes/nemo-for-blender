"""Pot de peinture d'Animation 2D : zones, trous, dégradés, ordre, calques, report sur les autres dessins"""
DIT = {"ouverte": ("open", "闭合"), " à ": (" at ", "设为 ")}
import sys, os, traceback, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import paint, bucket, fill2d, anim2d, tween
C = bpy.context; W_, H_ = 480, 270
part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part != nom: return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
def trait(dr, P, r=.03, col=None):
    P = np.asarray(P, float) / 100; dr.add_strokes([len(P)]); s = dr.strokes[-1]
    for p, c in zip(s.points, P): p.position, p.radius, p.opacity = (c[0], c[1], 0), r, 1
    dr.set_types(type="POLY", indices=[len(dr.strokes) - 1]); s.material_index = 0; return s
def rond(cx, cy, r, trou=0, n=80):
    t = np.linspace(0, 2 * np.pi - trou / r, n) + trou / r / 2; return np.c_[cx + np.cos(t) * r, cy + np.sin(t) * r]
def calque(nom="Dessin"):
    o = paint.new_layer(C, nom); dr = o.data.layers[0].frames[0].drawing; return o, dr
def pot(**k):
    s = sc.ak_pot
    for n, v in dict(dict(gap=24, grow=0, kind="FLAT", place="BACK", lines="LAYER", frames="ONE", color2=(0, 0, 1, 1)), **k).items(): setattr(s, n, v)
def couleur(*c):
    ts = sc.tool_settings
    if ts.gpencil_paint is None or ts.gpencil_paint.brush is None:
        bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); bpy.ops.object.mode_set(mode="OBJECT")
    b = ts.gpencil_paint.brush
    if b: b.color = c; b.strength = 1
    return b is not None
def clic(o, x, y, l=None):
    r = bucket.pour(C, o, (x / 100, y / 100), l and tuple((a / 100, b / 100) for a, b in l)); C.view_layer.update(); return r
px = lambda p, x, y: p(240 + x, 135 + y)[:3]
rouge = lambda c: c[0] > 200 and c[1] < 60 and c[2] < 60
noir = lambda c: max(c) < 20
@essai("zones")
def _():
    compo(W_, H_); o, dr = calque(); ok("pinceau", couleur(1, 0, 0)); trait(dr, rond(0, 0, 90)); trait(dr, rond(0, 0, 30)); pot()
    t = time.time(); r = clic(o, 60, 0); ok("anneau rempli", r[0], (r, round(time.time() - t, 2))); p = rendu("anneau"); ok("rouge dans l'anneau, vide au centre et dehors", rouge(px(p, 60, 0)) and noir(px(p, 0, 0)) and noir(px(p, 110, 0)), (px(p, 60, 0), px(p, 0, 0))); ok("derrière le trait", min(px(p, 90, 0)) > 150, px(p, 90, 0)); ok("va jusque sous le trait", all(max(px(p, x, 0)) > 60 for x in range(33, 90)), [px(p, x, 0) for x in (32, 33, 34, 86, 87)])
    couleur(0, 1, 0); clic(o, 60, 0); G = bucket.groups(o.data.layers[0].frames[0].drawing); ok("recliquer change la couleur, sans empiler", len(G) == 1); p = rendu("recolore"); ok("vert", px(p, 60, 0)[1] > 200 and px(p, 60, 0)[0] < 60, px(p, 60, 0))
    couleur(0, 0, 1); clic(o, 0, 0); p = rendu("centre"); ok("deux aplats voisins", px(p, 0, 0)[2] > 200 and px(p, 60, 0)[1] > 200); r = clic(o, 200, 0); ok("dehors : refusé avec un mot", not r[0] and "ouverte" in r[1], r)
    pot(place="FRONT"); couleur(1, 0, 0); compo(W_, H_); o, dr = calque(); trait(dr, rond(0, 0, 90), .06); pot(place="FRONT", grow=6); clic(o, 0, 0); p = rendu("devant"); ok("devant tout", rouge(px(p, 86, 0)), px(p, 86, 0))
@essai("trous")
def _():
    compo(W_, H_); o, dr = calque(); couleur(1, 0, 0); trait(dr, rond(0, 0, 90, 30)); pot(gap=0); r = clic(o, 0, 0); ok("trou de 30 : refusé sans fermeture, réglage proposé", not r[0] and "px" in r[1], r); n = int(r[1].split(" à ")[1].split()[0]); ok("réglage proposé juste", 28 <= n <= 45, n)
    pot(gap=n); r = clic(o, 0, 0); ok("avec ce réglage : rempli", r[0], r); p = rendu("trou"); ok("plein, sans fuite", rouge(px(p, 0, 0)) and noir(px(p, 105, 0)) and rouge(px(p, 80, 0)), (px(p, 80, 0), px(p, 105, 0)))
    compo(W_, H_); o, dr = calque(); trait(dr, [(-80, -60), (80, -60)]); trait(dr, [(90, -52), (90, 60)]); trait(dr, [(82, 70), (-80, 66)]); trait(dr, [(-88, 60), (-88, -50)]); pot(gap=24); r = clic(o, 0, 0); p = rendu("boite"); ok("quatre traits qui ne se touchent pas", r[0] and rouge(px(p, 0, 0)) and noir(px(p, 110, 0)), r)
    compo(W_, H_); o, dr = calque(); trait(dr, rond(0, 0, 90, 80)); pot(gap=10); ok("grand trou : refusé", not clic(o, 0, 0)[0]); a, b = rond(0, 0, 90, 80)[[0, -1]]; bucket.shut(C, o, [tuple(a / 100), (1.0, 0), tuple(b / 100)]); r = clic(o, 0, 0); ok("fermé d'un trait invisible", r[0], r); p = rendu("ferme"); ok("la fermeture ne se voit pas", rouge(px(p, 95, 0)) and noir(px(p, 104, 0)), (px(p, 95, 0), px(p, 104, 0)))
    compo(W_, H_); a_, da = calque("Trait"); trait(da, rond(0, 0, 70)); o, dr = calque("Couleur"); pot(lines="LAYER"); ok("calque vide : refusé", not clic(o, 0, 0)[0]); pot(lines="ALL"); r = clic(o, 0, 0); p = rendu("calques"); ok("colorier sur un calque à part, d'après les traits d'un autre", r[0] and rouge(px(p, 0, 0)), r)
@essai("degrade")
def _():
    compo(W_, H_); o, dr = calque(); couleur(1, 0, 0); trait(dr, [(-100, -50), (100, -50), (100, 50), (-100, 50), (-100, -50)]); pot(kind="LINEAR"); r = clic(o, 0, 0, ((-90, 0), (90, 0))); p = rendu("lineaire"); L = [px(p, x, 0) for x in (-92, -45, 0, 45, 92)]
    ok("linéaire : rouge → bleu, sans trou noir au milieu", r[0] and rouge(L[0]) and L[4][2] > 200 and L[4][0] < 60 and L[1][0] > L[2][0] > L[3][0] and 100 < L[2][0] < 160 and abs(L[2][0] - L[2][2]) < 30, L); ok("droit : même teinte en haut et en bas", all(abs(a - b) < 6 for a, b in zip(px(p, 0, 40), px(p, 0, -40))))
    pot(kind="RADIAL", color2=(0, 0, 1, 0)); clic(o, 0, 0, ((0, 0), (45, 0))); p = rendu("radial"); ok("radial vers le transparent", rouge(px(p, 0, 0)) and noir(px(p, 60, 0)) and all(abs(a - b) < 12 for a, b in zip(px(p, 22, 0), px(p, 0, 22))), (px(p, 0, 0), px(p, 22, 0), px(p, 0, 22), px(p, 60, 0)))
@essai("report")
def _():
    compo(W_, H_); o, dr = calque(); lay = o.data.layers[0]; f0 = lay.frames[0].frame_number; couleur(1, 0, 0); K = [f0 + 4 * i for i in range(4)]
    for i, k in enumerate(K):
        d = dr if i == 0 else lay.frames.new(k).drawing; trait(d, rond(-90 + i * 55, i * 8, 50 + i * 6, 8)); trait(d, rond(-90 + i * 55, i * 8, 18))
    sc.frame_set(f0); pot(frames="ALL", kind="LINEAR"); r = clic(o, -55, 0); ok("rempli sur les quatre dessins", r[0] and "4" in r[1], r)
    P = [rendu(f"report{i}", k) for i, k in enumerate(K)]; ok("chaque dessin a son aplat, trou compris", all(max(px(p, -90 + i * 55 + 35, i * 8)) > 100 and noir(px(p, -90 + i * 55, i * 8)) for i, p in enumerate(P)))
    clic(o, -55, 0); ok("refaire ne double rien", all(len(bucket.groups(f.drawing)) == 1 for f in lay.frames), [len(bucket.groups(f.drawing)) for f in lay.frames])
    d = lay.frames[0].drawing; i = next(i for i, s in enumerate(d.strokes) if s.material_index == 0 and not s.cyclic)
    for q in d.strokes[i].points: q.position = (q.position[0] * 1.2 + .1, q.position[1] * 1.2, 0)
    sc.frame_set(f0); r = bucket.refresh(C, o, f0); ok("un trait bouge : l'aplat suit", r == (1, 0), r); p = rendu("suivi", f0); a = fill2d.area(bucket.outline(lay.frames[0].drawing, next(iter(bucket.groups(lay.frames[0].drawing).values())))[0]); ok("à la nouvelle taille", 1.05 < abs(a) < 1.3, a)
    tween.compute(o, K[1], K[2], dict(step=1, live=True, curve=(.25, .25, .75, .75), arc=0.0, sig=0)); ks = anim2d.keys(o); ok("intermédiaires calculés avec leurs aplats", [k for k, v in ks.items() if v == "TWEEN"] == [K[1] + 1, K[1] + 2, K[1] + 3] and all(len(bucket.groups(f.drawing)) == 1 for f in lay.frames), (ks, [len(bucket.groups(f.drawing)) for f in lay.frames])); rendu("inter", K[1] + 2)
print("FIN")
