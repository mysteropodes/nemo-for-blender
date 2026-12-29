"""Dégradé à étapes : droit et rond, sur le fond, le contour, un texte, un solide et un calque d'effets, mesuré au pixel ; clés, retournement, bande, export"""
import sys, os, math, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_degrade as D, fx_degrade_ui as U, fx_pile, tools
C, A = bpy.context, bpy.ops.nemo_kit
R, V, B = (1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)


def seul(o):
    for x in C.view_layer.objects: x.select_set(x == o)
    C.view_layer.objects.active = o
    return o


def rect(w=4.0, h=2.0):
    compo(); o = tools.new_shape(C, "RECT"); tools.write_shape(o.data, "RECT", w, h); return seul(o)


def image(nom, f=1):
    rendu(nom, f)
    i = bpy.data.images.load(sc.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"
    a = np.empty(480 * 270 * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i)
    return a.reshape(270, 480, 4)[..., :3]


def pose(o, L, **k):
    i = next(n for n, g, _on in fx_pile.stack(o) if g == "degrade")
    if L: D.write(o, i, L)
    for q in fx.FX["degrade"][3]:
        if q[0] in k: fx.set_param(o, i, q, k[q[0]])
    C.view_layer.update(); return i


def pres(a, x, y, c, t=.03): return bool(np.abs(a[y, x] - np.array(c[:3])).max() < t)


try:
    o = rect(); A.fx_add(kind="degrade")
    i = pose(o, [(0, R), (50, V), (100, B)])
    ok("d'un bord à l'autre", (o[f"fx{i}_dx"], o[f"fx{i}_fx"], o[f"fx{i}_dy"]) == (-168, 168, 0), (o[f"fx{i}_dx"], o[f"fx{i}_fx"]))
    pose(o, None, dx=-200, fx=200); a = image("droit")
    ok("droit : début, milieu, fin", pres(a, 42, 135, R) and pres(a, 240, 135, V) and pres(a, 437, 135, B), [a[135, x].round(2).tolist() for x in (42, 240, 437)])
    ok("droit : au quart, moitié rouge moitié vert tels qu'on les voit", pres(a, 140, 135, (.5, .5, 0)), a[135, 140].round(3).tolist())
    ok("droit : pareil en haut et en bas", np.abs(a[50, 45:435] - a[220, 45:435]).max() < .02)
    pose(o, None, fondu=0); a = image("net"); ok("sans fondu : des aplats", pres(a, 130, 135, R) and pres(a, 330, 135, V) and pres(a, 230, 135, R), [a[135, x].round(2).tolist() for x in (130, 230, 330)])
    pose(o, None, fondu=100, dx=0, dy=-100, fx=0, fy=100); a = image("vertical"); ok("vertical : y vers le bas", pres(a, 240, 232, R) and pres(a, 240, 37, B), [a[y, 240].round(2).tolist() for y in (232, 37)])
    pose(o, None, dx=0, dy=0, fx=80, fy=0, genre=1); a = image("rond"); ok("rond", pres(a, 240, 135, R, .05) and pres(a, 280, 135, V, .05) and pres(a, 240, 175, V, .05) and pres(a, 240, 50, B, .05), [a[135, 280].round(2).tolist(), a[175, 240].round(2).tolist()])
    huit = [(k * 100 / 7, (*[v ** 2.2 for v in __import__("colorsys").hsv_to_rgb(k / 8, 1, 1)], 1)) for k in range(8)]
    pose(o, huit, genre=0, dx=-200, fx=200); a = image("huit"); ok("huit couleurs", all(np.abs(a[135, min(437, 40 + round(400 * k / 7) + (2 if k == 0 else 0))] - np.array(__import__("colorsys").hsv_to_rgb(k / 8, 1, 1))).max() < .06 for k in range(8)))
    pose(o, [(0, R), (100, B)], opacite=0); a = image("vide"); ok("opacité à zéro : la couleur du calque", np.ptp(a[135, 50:430], axis=0).max() < .01); pose(o, None, opacite=100)
    A.degrade_edit(i=i, do="FLIP"); a = image("tourne"); ok("retourné", pres(a, 42, 135, B) and pres(a, 437, 135, R))
    # le grain : les deux couleurs se mêlent en points francs, plus serrés d'un côté que de l'autre
    pose(o, [(0, R), (100, B)], gforce=0); lisse = image("lisse"); pose(o, None, gpoint=9, gtirage=3); ok("sans grain, ses réglages ne changent rien", np.abs(image("lisse2") - lisse).max() < .005)
    pose(o, None, gforce=100, gpoint=12, gtirage=0); a = image("gros"); m = a[100:170, 60:420]; franc = np.minimum(m[..., 0], m[..., 2]); ok("grain à fond : des points francs", (franc < .2).mean() > .8, float((franc < .2).mean())); pose(o, None, gpoint=2); a = image("grain"); ok("et le même dégradé, de loin", a[100:170, 60:120, 0].mean() > .75 and a[100:170, 360:420, 0].mean() < .35 and .3 < a[100:170, 225:255, 0].mean() < .75, [float(a[100:170, x:x + 40, 0].mean()) for x in (60, 220, 380)])
    pose(o, None, gtirage=5); ok("un autre tirage change les points", np.abs(image("tirage") - a).mean() > .05); pose(o, None, gforce=0, gpoint=2, gtirage=0)
    # un projet d'avant le grain : ni les réglages ni les nœuds n'y sont, et le curseur marche quand même
    from bl_ext.user_default.nemo_kit import chrono, fx, fx_degrade as FD, fx_pile
    i, garde = next(n for n, k, _on in fx_pile.stack(o) if k == "degrade"), FD.scatter; FD.scatter = lambda *a: lambda f: f; fx.rebuild(o); FD.scatter = garde
    for k in ("gforce", "gpoint", "gtirage"): del o[fx_pile.prop(i, k)]
    lisse = image("vieux"); q = {q[0]: q for q in fx.FX["degrade"][3]}; fx.set_param(o, i, q["gforce"], 100); ok("projet d'avant : le grain marche dès le premier geste", np.abs(image("vieux2") - lisse).max() > .3 and o[fx_pile.prop(i, "gpoint")] == q["gpoint"][3]); fx.set_param(o, i, q["gforce"], 0)
    # clés : une couleur et une place
    p = fx_pile.path(i, "p2"); pose(o, [(0, R), (20, V), (100, B)]); o.keyframe_insert(p, frame=1); o[p[2:-2]] = 80.0; o.keyframe_insert(p, frame=21)
    x = lambda a: 40 + 4 * int(np.argmax(a[135, 40:440:4, 1])); m = (x(image("k1", 1)), x(image("k2", 21))); ok("place animée", abs(m[0] - 120) < 8 and abs(m[1] - 360) < 8, m)
    # Propriétés : fond, puis contour à part
    o = rect(2.0, 1.0); A.degrade_kind(to="LINE", part=1); s = U.of(o, 1); ok("Fond : dégradé droit", s and s[2])
    A.degrade_kind(to="RING", part=1); ok("Fond : rond, centré", o[f"fx{s[0]}_dx"] == 0 and o[f"fx{s[0]}_genre"] == 1, o[f"fx{s[0]}_dx"])
    A.degrade_kind(to="LINE", part=1); ok("retour au droit", o[f"fx{s[0]}_dx"] == -84)
    A.degrade_kind(to="FLAT", part=1); ok("retour à l'uni", not U.of(o, 1)[2])
    o = rect(2.0, 1.0); o.ak_line_on = True; o.ak_line_width = 30; A.degrade_kind(to="LINE", part=2); s = U.of(o, 2); D.write(o, s[0], [(0, R), (100, B)]); C.view_layer.update()
    a = image("contour"); ok("contour seul : son dégradé, le fond garde sa couleur", pres(a, 141, 135, R, .1) and pres(a, 339, 135, B, .1) and np.ptp(a[135, 170:310], axis=0).max() < .02 and a[135, 240].min() > .5, [a[135, x].round(2).tolist() for x in (141, 240, 339)])
    # calque d'effets, image et texte
    compo(color=(.5, .5, .5)); A.add_layer(kind="ADJUST"); o = C.object; A.fx_add(kind="degrade"); pose(o, [(0, R), (50, V), (100, B)], dx=-240, fx=240); a = image("effets"); ok("sur un calque d'effets", pres(a, 4, 135, R, .06) and pres(a, 240, 135, V, .06) and pres(a, 475, 135, B, .06), [a[135, x].round(2).tolist() for x in (4, 240, 475)])
    compo(); A.add_layer(kind="TEXT"); o = C.object; A.fx_add(kind="degrade"); pose(o, [(0, R), (100, B)]); a = image("texte"); on = np.nonzero(a.max(axis=2) > .5)[1]; ok("sur un texte", len(on) > 50 and a[:, on.min():on.min() + 6, 0].max() > .8 and a[:, on.max() - 6:on.max(), 2].max() > .8, (on.min(), on.max()) if len(on) else 0)
    # la bande : elle suit le calque, et le calque la suit
    o = rect(); A.fx_add(kind="degrade"); i = pose(o, [(0, R), (30, V), (100, B)]); U.agree(o.name, i); ok("la bande montre les étapes", [round(p) for p, _c in U.drawn(i)] == [0, 30, 100])
    E = U.ramp(i).elements; E[1].position = .6; U.agree(o.name, i); ok("tirer un repère de la bande", round(o[f"fx{i}_p2"]) == 60)
    e = U.ramp(i).elements.new(.8); e.color = (1, 1, 1, 1); U.agree(o.name, i); ok("ajouter un repère", o[f"fx{i}_n"] == 4 and round(o[f"fx{i}_p3"]) == 80)
    E = U.ramp(i).elements; E.remove(E[0]); U.agree(o.name, i); ok("retirer un repère", o[f"fx{i}_n"] == 3 and round(o[f"fx{i}_p1"]) == 60)
    for k in range(12): U.ramp(i).elements.new(k / 12)
    U.agree(o.name, i); ok("huit repères au plus", len(U.ramp(i).elements) == 8 == o[f"fx{i}_n"])
    U.agree(o.name, i); U.ramp(i).interpolation = "CONSTANT"; U.agree(o.name, i); net = o[f"fx{i}_fondu"]; U.ramp(i).interpolation = "LINEAR"; U.agree(o.name, i); ok("Constant dans la bande : sans fondu", (net, o[f"fx{i}_fondu"]) == (0, 100))
    # export
    f = OUT + "/degrade.svg"; pose(o, [(0, R), (50, V), (100, B)], dx=-200, fx=200); A.svg("EXEC_DEFAULT", True, filepath=f, suite=False, link=False); t = open(f).read()
    ok("export : un vrai dégradé à trois repères", t.count("<linearGradient") == 1 and t.count("<stop") == 3 and "<image" not in t and 'stop-color="#00ff00"' in t.lower(), t[:700])
    pose(o, None, gforce=100); A.svg("EXEC_DEFAULT", True, filepath=f, suite=False, link=False); t = open(f).read(); ok("export : un dégradé en pointillé part en image", "<image" in t and "<linearGradient" not in t, t[:300]); pose(o, None, gforce=0)
    pose(o, None, genre=1, dx=0, fx=80); A.svg("EXEC_DEFAULT", True, filepath=f, suite=False, link=False); t = open(f).read(); ok("export : rond", "<radialGradient" in t and 'r="80"' in t, t[:500])
except Exception:
    traceback.print_exc(); ok("sans erreur", False)
