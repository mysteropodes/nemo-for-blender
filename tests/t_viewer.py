"""La barre sous la compo : chaque bouton, vérifié sur les pixels de la vue."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import gpu
from bl_ext.user_default.nemo_kit import viewer
P = {}
def V(do, v=""):
    with vue(): bpy.ops.nemo_kit.viewer(do=do, value=v)
def sonde():
    """Couleurs lues dans une capture de l'écran, en fractions du cadre de la compo"""
    q = OUT + "/px.png"; [(bpy.ops.screen.screenshot(filepath=q), bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)) for _ in range(2)]; bpy.ops.screen.screenshot(filepath=q); im = bpy.data.images.load(q, check_existing=False); w, h = im.size
    g = G("VIEW_3D", "WINDOW"); f = viewer.frame(bpy.context, g, A("VIEW_3D").spaces.active.region_3d); P["f"] = f; k = w / 1800
    import numpy as np
    px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    for n, (x, y) in {"rouge": (.33, .55), "vide": (.85, .8), "vide2": (.862, .8)}.items():
        P["vide_sol"] = [float(v) for v in px[int((g.y + f[1] + .8 * (f[3] - f[1])) * k), int((g.x + f[0] + .8 * (f[2] - f[0])) * k):int((g.x + f[0] + .9 * (f[2] - f[0])) * k)].max(0)[:3]]
        P[n] = [float(v) for v in px[int((g.y + f[1] + y * (f[3] - f[1])) * k), int((g.x + f[0] + x * (f[2] - f[0])) * k)]]
    bpy.data.images.remove(im)
def prep():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID")
    o = bpy.context.object; o.name = "Rouge"; o.scale = (.5, .5, 1)
    for n in o.active_material.node_tree.nodes:
        if n.type == "RGB": n.outputs[0].default_value = (.8, .1, .02, 1)
    o.select_set(False)
r = lambda n: [round(v, 2) for v in P.get(n, (9, 9, 9, 9))[:3]]
def note(k): return lambda: P.update({k: (r("rouge"), r("vide"), r("vide2"))})
def barre():
    ok("la couleur de départ est rouge", r("rouge")[0] - r("rouge")[1] > .3, r("rouge"))
    h = G("VIEW_3D", "TOOL_HEADER"); ok("la barre est en bas", h.alignment == "BOTTOM" and h.height > 15, (h.alignment, h.height))
    ok("le zoom est lu", 10 < viewer.percent(bpy.context, G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active.region_3d) < 200)
def pct(): return viewer.percent(bpy.context, G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active.region_3d)
def zoom(z): return lambda: V("zoom", z)
def ok_zoom(z): return lambda: ok(f"zoom {z} %", abs(pct() - z) < .6, round(pct(), 2))
def ch(k, i):
    def t():
        a, b = P["base"][0], r("rouge"); ok(f"couche {k}", max(b) - min(b) < .02 and abs(b[0] - a[i]) < .03, (a, b))
    return t
def alpha(): ok("couche alpha", r("rouge")[0] > .97 and r("vide")[0] < .03, (r("rouge"), r("vide")))
def damier():
    import itertools
    ok("damier dans le vide", abs(r("vide")[0] - .22) < .02 or abs(r("vide")[0] - .34) < .02, r("vide")); ok("damier : le calque ne change pas", max(abs(a - b) for a, b in zip(r("rouge"), P["base"][0])) < .03, (r("rouge"), P["base"][0]))
def expo(): 
    a, b = P["base"][0], r("rouge"); ok("exposition +1", abs(b[0] - min(1, a[0] * 2 ** (1 / 2.2))) < .03 and b[1] > a[1], (a, b))
def bouge(d): return lambda: setattr(O("Rouge"), "location", (O("Rouge").location.x + d, 0, 0))
def vu(): ok("instantané affiché", max(abs(a - b) for a, b in zip(r("rouge"), P["base"][0])) < .03, r("rouge"))
def pas_vu(): ok("retour au direct", max(abs(a - b) for a, b in zip(r("rouge"), P["base"][0])) > .1, r("rouge"))
def reps():
    s = S(); c = s.camera.data
    for k in ("safe", "thirds", "center", "grid"): V("guide", k)
    ok("repères affichés", c.show_safe_areas and c.show_composition_thirds and c.show_composition_center and s.ak_grid)
def reps_off():
    for k in ("safe", "thirds", "center", "grid"): V("guide", k)
    ok("repères retirés", not (S().camera.data.show_safe_areas or S().ak_grid))
def sol(): V("floor"); o = A("VIEW_3D").spaces.active.overlay; ok("grille 3D affichée", o.show_floor and o.show_axis_x and o.show_ortho_grid)
def sol_vu():
    v, d = P["vide_sol"], P["base"][1]; ok("grille 3D visible dans la compo 2D", max(v) > max(d) + .15, (v, d))
def sol_off(): V("floor"); o = A("VIEW_3D").spaces.active.overlay; ok("grille 3D masquée", not (o.show_floor or o.show_axis_x or o.show_ortho_grid))
def options():
    s, sp = S(), A("VIEW_3D").spaces.active
    V("res", "2"); ok("résolution demi", s.render.preview_pixel_size == "2"); V("res", "AUTO")
    V("fast", "DRAFT"); ok("brouillon", s.eevee.taa_samples == 1); V("fast", "WIRE"); ok("fil de fer", sp.shading.type == "WIREFRAME"); V("fast", "FULL"); ok("qualité finale", sp.shading.type == "MATERIAL" and s.eevee.taa_samples == 16)
    v = sp.overlay.show_overlays; V("paths"); ok("tracés masqués", sp.overlay.show_overlays != v); V("paths")
    c = s.camera.data; v = c.show_passepartout; V("wide"); ok("hors cadre", c.show_passepartout != v); V("wide")
    v = s.ak_frames; V("frames"); ok("numéros d'image", s.ak_frames != v); V("frames")
def roi1():
    h = G("VIEW_3D", "WINDOW"); f = P["f"]
    with vue(): bpy.ops.nemo_kit.viewer("INVOKE_DEFAULT", do="roi")
def roi(): 
    h = G("VIEW_3D", "WINDOW"); f = P["f"]; return tire(h.x + f[0] + 100, h.y + f[1] + 100, 400, 200)
def roi_ok(): b = S().render; ok("zone cible dessinée", b.use_border and b.border_max_x - b.border_min_x > .2, (b.use_border, round(b.border_min_x, 2), round(b.border_max_x, 2)))
def rendu():
    from bl_ext.user_default.nemo_kit import export
    s = S(); V("alpha"); s.render.resolution_percentage = 25; s.frame_start = s.frame_end = 0
    export.configure(s, "PNG", OUT + "/rendu"); viewer.before_render(s); ok("le rendu ignore la zone cible", not s.render.use_border)
    bpy.ops.render.render("EXEC_DEFAULT", animation=True)
def apres(): ok("après le rendu, la zone cible revient", S().render.use_border and "ak_avant" not in S()); V("roi"); ok("zone cible retirée", not S().render.use_border); V("alpha"); S().frame_end = 249
def touches(k, **m): return lambda: touche(k, **m)
def f5(v): return lambda: ok(f"F5 {'montre' if v else 'cache'} l'instantané", S().ak_see_shot == v)
w = rien
def lit(*L):
    out = []
    for f in L: out += [w, w, sonde, f]
    return out
def rouge(): sonde(); return r("rouge")[0] - r("rouge")[1] > .3
deroule([esc, prep, w, w, quand(rouge, 2, 240),      # sans carte graphique, la matière met plusieurs secondes à se préparer : la première lecture donnait le gris du fond
 *lit(barre, note("base")), shot("a"),
 zoom("100"), w, w, ok_zoom(100), zoom("50"), w, w, ok_zoom(50), zoom("FIT"), w, w,
 lambda: V("channel", "R"), *lit(ch("rouge", 0)), lambda: V("channel", "G"), *lit(ch("verte", 1)), lambda: V("channel", "B"), *lit(ch("bleue", 2)), lambda: V("channel", "A"), w, *lit(alpha), lambda: V("channel", "RGB"),
 lambda: V("alpha"), w, *lit(damier), shot("b"), lambda: V("alpha"), w, w,
 lambda: setattr(S(), "ak_exposure", 1), *lit(expo), lambda: V("expo0"), w, w,
 touches("F5", shift=True), w, w, w, bouge(20), w, *lit(pas_vu), touches("F5"), w, *lit(f5(True), vu), touches("F5"), w, *lit(f5(False), pas_vu), bouge(-20),
 sol, w, w, w, w, *lit(rien, sol_vu), shot("sol"), sol_off, reps, w, w, shot("c"), reps_off, options, w, w, roi1, w, geste(roi), w, w, roi_ok, shot("d"), rendu, w, w, w, w, w, apres, w, w, shot("e")], .12)
