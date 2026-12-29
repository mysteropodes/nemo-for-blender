"""Camembert (part, anneau, jauge, morceaux) et coins un par un : surfaces justes, contour, clés, passage d'un rayon à quatre, relu sans l'extension"""
import sys, os, math, subprocess; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import coins_angles, fx, fx_pile, fx_rope
C, O, T = bpy.context, bpy.ops.nemo_kit, fx_rope.T
def pose(kind, x=0, dessin="ELLIPSE"):
    O.add_layer("EXEC_DEFAULT", kind=dessin, color=(1, .75, .1)); o = C.object; C.view_layer.update(); s = 2 / max(o.dimensions[:2]); o.scale = (s, s, 1); o.location = (x, 0, 0)
    T().pick(C, [o]); C.view_layer.objects.active = o; C.view_layer.update()
    if kind: O.fx_add(kind=kind)
    return o
def regle(o, **v):
    i, k, _ = fx_pile.stack(o)[0]
    for q in v: fx.set_param(o, i, next(p for p in fx.FX[k][3] if p[0] == q), v[q])
    C.view_layer.update()
def surface(o):
    """La surface remplie, et le cadre qu'elle occupe autour du centre du calque"""
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); m = e.to_mesh()
    if m is None: return 0.0, []
    s2 = o.scale.x * o.scale.y
    r = sum(p.area for p in m.polygons) * s2; V = [(v.co.x * o.scale.x, v.co.y * o.scale.y) for v in m.vertices]; e.to_mesh_clear()
    return r, V
proche = lambda a, b, tol=.012: abs(a - b) <= tol * max(1, abs(b))
compo(480, 270, (.01, .01, .02)); o = pose("camembert"); pi = math.pi
r, V = surface(o); ok("trois quarts d'un disque de rayon 1", proche(r, .75 * pi), r); ok("le quart vide est en haut à gauche", not any(x < -.05 and y > .05 for x, y in V))
regle(o, ouvre=25); r, V = surface(o); ok("un quart : en haut à droite", proche(r, pi / 4) and all(x > -.02 and y > -.02 for x, y in V), r)
regle(o, depart=90); r, V = surface(o); ok("début à 90° : en bas à droite", all(x > -.02 and y < .02 for x, y in V))
regle(o, depart=0, ouvre=60, trou=50); r, _ = surface(o); ok("anneau à 60 %", proche(r, .6 * pi * .75), r)
regle(o, ouvre=100); r, V = surface(o); ok("tour complet : un anneau entier", proche(r, pi * .75), r)
regle(o, trou=0); r, _ = surface(o); ok("sans trou : le disque", proche(r, pi), r)
regle(o, ouvre=0); r, V = surface(o); ok("rien à zéro", r < 1e-6 and not V, (r, len(V)))
regle(o, ouvre=100, trou=60, parts=10, ecart=12); r, _ = surface(o); ok("dix parts, un tiers d'écart", proche(r, pi * .64 * 2 / 3), r)
regle(o, parts=1, ouvre=50, rond=500); a, _ = surface(o); regle(o, rond=0); b, _ = surface(o); ok("bouts tout ronds : quatre coins en moins", proche(b - a, .4 ** 2 * (1 - pi / 4), .02) or 0 < b - a < .06, (a, b))
regle(o, rond=12, ouvre=1, trou=20); r, V = surface(o); ok("une part très fine ne se retourne pas", 0 < r < .04 and all(x * x + y * y < 1.01 for x, y in V), r)
regle(o, ouvre=0, rond=0, trou=55); o.keyframe_insert(fx.path(1, "ouvre"), frame=1); regle(o, ouvre=80); o.keyframe_insert(fx.path(1, "ouvre"), frame=21)
S = []
for f in (1, 6, 11, 21): sc.frame_set(f); S.append(surface(o)[0])
ok("la jauge se remplit avec deux clés", S[0] < 1e-6 and S == sorted(S) and proche(S[-1], .8 * pi * (1 - .55 ** 2)), S)
q = pose(None, 1.8, "RECT"); q.ak_round = 60; plein = surface(q)[0]; O.coins_angles(); i = fx_pile.stack(q)
ok("un rayon → quatre pareils, même surface", [k for _n, k, _ in i] == ["angles"] and proche(surface(q)[0], plein, .002), (i, plein, surface(q)[0]))
def coin(o, sx, sy): return max((x * sx + y * sy) for x, y in surface(o)[1])
regle(q, hg=0, hd=60, bd=0, bg=20); ok("chaque angle a le sien", [round(coin(q, *s), 2) for s in ((-1, 1), (1, -1))] == [2, 2] and coin(q, 1, 1) < coin(q, -1, -1) < 2, [coin(q, *s) for s in ((-1, 1), (1, 1), (1, -1), (-1, -1))])
f = os.path.join(OUT, "parts.blend"); rendu("p_ici", 12); bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
O.coins_angles(); ok("retour à un seul rayon, le plus grand", [k for _n, k, _ in fx_pile.stack(q)] == ["corner"] and abs(q.ak_round - 60) < .01, q.ak_round)
subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", *__import__("carte").pareille(), f, "--python-expr", f"import bpy;s=bpy.context.scene;s.frame_set(12);s.render.filepath={os.path.join(OUT, 'p_nu.png')!r};bpy.ops.render.render(write_still=True)"], capture_output=True, timeout=200)
def pix(n): x = bpy.data.images.load(os.path.join(OUT, n), check_existing=False); return list(x.pixels)
A, B = pix("p_ici.png"), pix("p_nu.png"); ok("rouvert sans l'extension : mêmes pixels", len(A) == len(B) and max(abs(a - b) for a, b in zip(A, B)) < .02)
