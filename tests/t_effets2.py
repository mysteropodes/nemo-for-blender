"""Effets ajoutés en 0.6.0 : chacun rendu et comparé, puis des mesures précises"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_time, blending
C = bpy.context
W_, H_ = 480, 270
a = np.zeros((135, 240, 4), np.float32); a[..., 3] = 1; a[:67, :120] = (1, 0, 0, 1); a[67:, :120] = (0, 1, 0, 1); a[:67, 120:] = (0, 0, 1, 1); a[67:, 120:] = (1, 1, 0, 1)
im = bpy.data.images.new("quatre", 240, 135); im.pixels.foreach_set(a.ravel()); im.filepath_raw = OUT + "/quatre.png"; im.file_format = "PNG"; im.save()
r = np.full((270, 480, 4), .7354, np.float32); r[..., 3] = 1; im = bpy.data.images.new("clair", 480, 270); im.pixels.foreach_set(np.power(r, 1).ravel()); im.filepath_raw = OUT + "/clair.png"; im.file_format = "PNG"; im.save()
def image(p):
    from bl_ext.user_default.nemo_kit.footage import add_image
    add_image(C, p); return C.object
def calque(k):
    if k == "IMG": return image(OUT + "/quatre.png")
    bpy.ops.nemo_kit.add_layer(kind=k, color=(.1, .5, .9)); o = C.object
    if k == "TEXT": o.data.body = "After"
    return o
def pose(o, kind, **v):
    i = fx.add(C, o, kind)
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    C.view_layer.update(); return i
def img(n, f=1): px = rendu(n, f); return px
def lum(c): return sum(c[:3])
part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part not in nom: return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
V = {"expo": {"expo": -1}, "seuil": {"niveau": 90}, "stores": {"fin": 50}, "pin": {"hgx": 60, "hgy": 30, "bdx": -50}, "tile": {"l": 40, "h": 40}, "rblur": {"zoom": 80, "rot": 20}, "echo": {}, "grain": {"quantite": 60}, "tri": {"clair": (1, 0, 0, 1)}, "postcol": {"niveaux": 2}, "sharp": {"total": 100}}
@essai("rendus")
def _():
    for k in ("TEXT", "ELLIPSE", "IMG", "ADJ"):
        ref = {}
        for kind in ("", "rblur", "sharp", "expo", "seuil", "postcol", "tri", "quatre", "grille", "damier", "stores", "pin", "tile", "grain"):
            w = "A" if k == "ADJ" else "I" if k == "IMG" else "F"
            if kind and w not in fx.FX[kind][2]: continue
            compo(W_, H_, (.02, .02, .05)); o = image(OUT + "/clair.png") if k == "IMG" and kind == "postcol" else calque("IMG" if k == "ADJ" else k)
            if k == "ADJ": bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.add_layer(kind="ADJUST"); o = C.object
            if kind: pose(o, kind, **V.get(kind, {}))
            rendu(f"{k}_{kind or '0'}"); i = bpy.data.images.load(OUT + f"/{k}_{kind or '0'}.png", check_existing=False); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i)
            if not kind: ref = p; continue
            d = float(np.abs(p - ref).mean()); ok(f"{fx.FX[kind][0]} sur {k}", d > .001, round(d, 4))
@essai("coins")
def _():
    compo(W_, H_); o = calque("IMG"); pose(o, "pin", hgx=-120, hgy=-67, hdx=120, hdy=-67, bgx=-120, bgy=68, bdx=120, bdy=68); p = rendu("pin_plein")
    ok("quatre coins : l'image remplit le cadre", all(proche(p(x, y), c, 6) for x, y, c in ((8, 8, (255, 0, 0, 255)), (470, 8, (0, 0, 255, 255)), (8, 260, (0, 255, 0, 255)), (470, 260, (255, 255, 0, 255)))), [p(8, 8), p(470, 8), p(8, 260), p(470, 260)])
    compo(W_, H_); o = calque("IMG"); pose(o, "pin", hgx=60, hdx=-60); p = rendu("pin_persp")
    # trapèze 240 en bas, 120 en haut : le milieu vrai (croisement des diagonales) est à 2/3 de la hauteur
    col = [p(200, y) for y in range(70, 200)]; k = next(i for i, c in enumerate(col) if c[1] > 128 and c[0] < 100) + 70
    ok("vraie perspective (milieu au croisement des diagonales)", abs(k - (67.5 + 135 * 2 / 3)) < 4, k)
    from bl_ext.user_default.nemo_kit import folders
    compo(W_, H_); a_ = calque("IMG"); b_ = calque("RECT")
    for x in (a_, b_): x.select_set(True)
    bpy.ops.nemo_kit.folder(do="NEW"); c = C.scene.collection.children[0]; from bl_ext.user_default.nemo_kit import precomp; kk = precomp.ctl(c)
    pose(kk, "pin", hdx=-240, bdx=-240); C.view_layer.update(); p = rendu("pin_dossier"); ok("quatre coins sur un dossier : tout suit", lum(p(300, 135)) == 0 and lum(p(100, 90)) > 0, (p(300, 135), p(100, 90)))
@essai("mosaique")
def _():
    compo(W_, H_); o = calque("IMG"); i = pose(o, "tile", sl=200, sh=200); p = rendu("tile_i")
    ok("mosaïque d'image", all(proche(p(x, y), c, 6) for x, y, c in ((30, 20, (255, 255, 0, 255)), (130, 80, (255, 0, 0, 255)), (300, 80, (0, 0, 255, 255)), (450, 250, (255, 0, 0, 255)))), [p(30, 20), p(130, 80), p(300, 80), p(450, 250)])
    fx.set_param(o, i, fx.FX["tile"][3][0], 60.0); C.view_layer.update(); p = rendu("tile_i2"); ok("défilement de 60 px", proche(p(170, 80), (0, 0, 255, 255), 6) and proche(p(210, 80), (255, 0, 0, 255), 6) and proche(p(330, 80), (0, 0, 255, 255), 6), (p(170, 80), p(210, 80), p(330, 80)))
    fx.set_param(o, i, fx.FX["tile"][3][0], 0.0); fx.set_param(o, i, fx.FX["tile"][3][6], 100.0); C.view_layer.update(); p = rendu("tile_i3"); ok("bords miroir", proche(p(30, 80), (255, 0, 0, 255), 6) and proche(p(100, 80), (255, 0, 0, 255), 6), (p(30, 80), p(100, 80)))
    compo(W_, H_); o = calque("RECT"); C.view_layer.update(); from bl_ext.user_default.nemo_kit import exprs; x, y, w, h = exprs.rect(o); o.scale = (80 / w, 60 / h, 1); pose(o, "tile", sl=300, sh=100, l=100); n = lambda p, y: [lum(p(x, y)) > 30 for x in range(480)]
    p = rendu("tile_f"); L = n(p, 135); ok("mosaïque de forme : trois largeurs", abs(sum(L) - 240) < 4, sum(L))
    compo(W_, H_); o = calque("TEXT"); i = pose(o, "tile", sl=300, sh=300); p = rendu("tile_t"); fx.set_param(o, i, fx.FX["tile"][3][0], 1000.0); C.view_layer.update(); rendu("tile_t2")
@essai("carte")
def _():
    compo(W_, H_); m = image(OUT + "/clair.png"); m.hide_render = True; o = calque("IMG"); i = pose(o, "disp", x=0, y=0); fx.set_param(o, i, fx.FX["disp"][3][0], m); C.view_layer.update()
    p0 = rendu("disp0"); fx.set_param(o, i, fx.FX["disp"][3][1], 60.0); C.view_layer.update(); p = rendu("disp1")
    edge = lambda p: next(x for x in range(100, 400) if p(x, 100)[2] > 128)
    vu = m.active_material and 255 * (.7354 if False else 1); e = edge(p) - edge(p0); ok("déplacement par carte sur image", 20 < e < 60, e)
    compo(W_, H_); m = image(OUT + "/clair.png"); m.hide_render = True; o = calque("RECT"); q0 = rendu("disp2"); i = pose(o, "disp", x=60, y=0); fx.set_param(o, i, fx.FX["disp"][3][0], m); C.view_layer.update(); q = rendu("disp3")
    left = lambda p: next(x for x in range(480) if lum(p(x, 135)) > 60); ok("déplacement par carte sur forme", abs(left(q) - left(q0) - e) < 4, (left(q) - left(q0), e))
@essai("echo")
def _():
    compo(W_, H_); o = calque("ELLIPSE"); o.scale = (.15, .15, 1); C.view_layer.update(); o.location.x = -2; o.keyframe_insert("location", index=0, frame=1); o.location.x = 2; o.keyframe_insert("location", index=0, frame=41)
    from bl_ext.user_default.nemo_kit.units import T
    for fc in T().curves_for(o, "location"):
        for k in fc.keyframe_points: k.interpolation = "LINEAR"
    pose(o, "echo", n=3, delai=8, decl=50); fx_time.settle(); C.view_layer.update()
    p = rendu("echo", 33); X = [240 + (-2 + 4 * (f - 1) / 40) * 100 for f in (33, 25, 17, 9, 1)]; v = [p(int(x), 135)[2] for x in X]
    ok("écho : copies aux bons endroits, de plus en plus pâles", v[0] > v[2] > v[3] > 5 and v[1] > 100 and v[4] < 5, (X, v))
    p = rendu("echo2", 4); g = lambda p: next(x for x in range(480) if p(x, 135)[2] > 20); a1 = g(p); fx.save(o, [[1, "echo", False]]); C.view_layer.update(); a2 = g(rendu("echo2b", 4)); fx.save(o, [[1, "echo", True]]); ok("pas d'écho avant le début", a1 == a2 and sc.frame_start == 0, (a1, a2, sc.frame_start))
    k = T().curves_for(o, "location")[0].keyframe_points[1]; k.co.y = 0; T().curves_for(o, "location")[0].update(); o.update_tag(); C.view_layer.update(); p = rendu("echo3", 33); ok("la trace suit quand on change une clé", p(int(240 + (-2 + 2 * 24 / 40) * 100), 135)[2] > 60, 0)
    q = o.copy(); q.data = o.data.copy(); C.collection.objects.link(q); C.view_layer.update(); fx_time.settle(); ok("un double a sa propre trace", q["ak_passe"] != o["ak_passe"])
    o.rotation_euler.z = 0; o.keyframe_insert("rotation_euler", index=2, frame=1); C.view_layer.update()
@essai("temps")
def _():
    from bl_ext.user_default.nemo_kit.units import T
    compo(W_, H_); o = calque("RECT"); o.location.x = 0; o.keyframe_insert("location", index=0, frame=0); o.location.x = 4.8; o.keyframe_insert("location", index=0, frame=48)
    for fc in T().curves_for(o, "location"):
        for k in fc.keyframe_points: k.interpolation = "LINEAR"
    i = pose(o, "poster", ips=5); fx_time.settle(); X = []
    for f in range(0, 11): sc.frame_set(f); X.append(round(o.matrix_world.translation.x, 3))
    ok("postérisation temporelle : 5 images par seconde", len(set(X)) == 3 and X[0] == X[4] and X[5] == X[9] != X[4] == 0, X)
    fx.set_param(o, i, fx.FX["poster"][3][0], 25.0); C.view_layer.update(); fx_time.settle(); X = []
    for f in range(0, 5): sc.frame_set(f); X.append(round(o.matrix_world.translation.x, 3))
    ok("à la cadence de la compo : plus de paliers", len(set(X)) == 5, X)
    bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=i); bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.add_layer(kind="ADJUST"); a_ = C.object; pose(a_, "poster", ips=5); C.view_layer.update(); fx_time.settle(); X = []
    for f in range(0, 5): sc.frame_set(f); X.append(round(o.matrix_world.translation.x, 3))
    ok("sur un calque d'effets : tout ce qui est dessous", len(set(X)) == 1, X)
    bpy.data.objects.remove(a_); C.view_layer.update(); fx_time.settle(); ok("calque d'effets supprimé : tout redevient fluide", not any(m.type == "STEPPED" for fc in T().curves_for(o, "location") for m in fc.modifiers))
print("FIN")
