"""Choisir et déplacer un trait rempli : le remplissage part avec, les traits fins d'un crayon aussi ; annuler laisse le Fond allumé ; un long geste rempli reste léger"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import time, types, numpy as np
from bl_ext.user_default.nemo_kit import brosses as br, bucket, paint, peinture as pe, pinceau_garde as pg, strokes2d as st, tools, trait_choisi as tc, trait_rempli as tr, traits_pose as tp
br.choix.name, br.choix.now, br.FILE = f"essai_brosses_{os.getpid()}.json", None, f"essai_mes_brosses_{os.getpid()}.json"
C = bpy.context; compo(480, 270, (1, 1, 1)); o = paint.new_layer(C); C.view_layer.objects.active = o; sc.ak_2d = True; q = sc.ak_flot
bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); tools.set_brush("gp_draw", "Pen"); b = sc.tool_settings.gpencil_paint.brush; pe.write(C, pe.FILL, (.9, .5, .1))
d = bucket.shown(o.data.layers[0], 1); go, home = tp.plane(o, sc); area = types.SimpleNamespace(tag_redraw=lambda: None)
class G(st.Geste): pass
def trace(nom, dx=0, n=60, tour=5.6, r=60):
    """Un geste entier, écrit au fur et à mesure → (son rang, ce que coûte un des derniers mouvements)"""
    br.pick(nom); g = G(); g.kind, g.shade, g.brush, g.home, g.wide, g.r, g.k, g.fr, g.new, g.rule, g.axes, g.closed, g.fini = "BRUSH", False, b, home, tp.PX, 5 / tp.PX, 1, 1, None, None, [], False, False
    c = types.SimpleNamespace(scene=sc, object=o, area=area, window_manager=C.window_manager, view_layer=C.view_layer); g.look, g.n, a = br.start(b), len(d.strokes), np.linspace(0, tour, n); g.remplit(c, d); k0 = g.debut()
    if not g.look: d.add_strokes([1]); d.set_types(type="POLY", indices=[g.n])
    X = [np.array((150 + dx + r * np.cos(t), 135 + r * np.sin(1.3 * t if tour > 7 else t))) for t in a]; T = []
    for k in [*range(3, n, max(1, n // 30)), *range(n - 5, n + 1)]:
        g.P, g.R, g.A, g.F, g.H = X[:k], [g.r] * k, [1.0] * k, [1.0] * k, list(a[:k]); t = time.perf_counter(); g.write(c); T.append(time.perf_counter() - t)
    g.n0 = k0; g.modal(c, types.SimpleNamespace(type="LEFTMOUSE", value="RELEASE")); return k0, np.median(T[-5:]) * 1000
def choisit(rows):
    a = d.attributes.get(tc.SEL)
    if a is not None and a.domain != "CURVE": d.attributes.remove(a); a = None
    a = a or d.attributes.new(tc.SEL, "BOOLEAN", "CURVE"); [setattr(x, "value", i in rows) for i, x in enumerate(a.data)]; o.data.update_tag(); C.view_layer.update()
pris = lambda: set(np.flatnonzero(tc.choisis(d)).tolist()); milieu = lambda i: tr.points(d, i).mean(0)
A, _t = trace("Encre"); B, _t = trace(next(n for n in br.every() if br.every()[n]["sorte"] == "HAIRS"), dx=180); N = len(d.strokes); gA, gB = set(range(A, B)), set(range(B, N)); ok("deux formes : à l'encre, et en plusieurs traits fins", len(gA) == 2 and len(gB) > 2, (gA, gB))
bpy.ops.object.mode_set(mode="EDIT"); sc.tool_settings.gpencil_selectmode_edit = "STROKE"
choisit({A + 1}); ok("choisir le contour prend le remplissage", pris() == gA, pris()); choisit({A}); ok("et l'inverse", pris() == gA, pris())
choisit({B + 1}); ok("un trait fin du crayon prend tout le crayon", pris() == gB, pris()); choisit({B + 2}); ok("recliquer dessus le garde en entier", pris() == gB, pris())
choisit(gB | {A + 1}); ok("Maj + clic en ajoute un", pris() == gA | gB, pris()); choisit(gB | {A}); ok("Maj + clic le retire, avec son remplissage", pris() == gB, pris()); choisit(gB - {B + 1}); ok("le crayon aussi se retire en entier", not pris(), pris()); choisit(set()); ok("rien de choisi : rien ne revient", not pris(), pris())
choisit({B + 1}); f0, l0, a0 = milieu(B), milieu(B + 1), milieu(A); bpy.ops.transform.translate(value=(.4, -.3, 0)); C.view_layer.update(); ok("déplacer : crayon et remplissage ensemble", np.allclose(milieu(B) - f0, (.4, -.3), atol=.001) and np.allclose(milieu(B + 1) - l0, (.4, -.3), atol=.001) and np.allclose(milieu(A), a0), (milieu(B) - f0, milieu(B + 1) - l0))
bpy.ops.transform.rotate(value=1.2, orient_axis="Z"); C.view_layer.update(); f1 = tr.points(d, B); bpy.ops.object.mode_set(mode="OBJECT"); bucket.refresh(C, o, 1); ok("tourné : le remplissage ne bouge plus en quittant l'outil", np.allclose(tr.points(d, B), f1, atol=1e-4), np.abs(tr.points(d, B) - f1).max())
bpy.ops.object.mode_set(mode="EDIT"); sc.tool_settings.gpencil_selectmode_edit = "POINT"; s = d.strokes[A + 1]; [setattr(p, "position", (p.position[0] + .2 * (i < 9), p.position[1], 0)) for i, p in enumerate(s.points)]; o.data.update_tag(); C.view_layer.update(); ok("point par point : le remplissage prend la forme tout de suite", np.allclose(tr.points(d, A), tr.points(d, A + 1), atol=1e-4))
bpy.ops.object.mode_set(mode="OBJECT"); f = lambda: (q.rempli, q.contour); q.rempli = q.contour = True; pg._avant(); q.rempli = False; pg._apres(); ok("annuler ne touche pas au Fond", f() == (True, True), f()); q.contour = False; pg._avant(); q.contour = True; q.rempli = False; pg._apres(); ok("ni au Contour barré", f() == (True, False), f()); q.contour = True
d.remove_strokes(indices=list(range(len(d.strokes))))
for nom in ("Encre", br.PLAIN, "Crayon d'animation"):
    q.rempli = False; _i, sans = trace(nom, n=1500, tour=60); q.rempli = True; _i, avec = trace(nom, n=1500, tour=60); print("MESURE", nom, round(sans, 2), round(avec, 2)); ok(f"{nom} : remplir un gribouillis de 1500 points coûte peu", avec - sans < 6, (round(sans, 2), round(avec, 2)))
print("FIN")
