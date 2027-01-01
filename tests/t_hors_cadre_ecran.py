"""Voir autour de la compo : ce qui dépasse se montre, le fond s'arrête au cadre, le cadre ne change pas. Parties : simple, fusion, effet, tournee, 3d"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import lu, photo, dessine, AG, AL
from bl_ext.user_default.nemo_kit import canvas, comp, hors_cadre as H, hors_cadre_garde as HG
P = os.environ.get("PARTIE") or "simple"; VUE = lambda: A("VIEW_3D"); R3 = lambda: VUE().spaces.active.region_3d
def monte():
    compo(n=10, w=1280, h=720); ajoute("SOLID", "Fond", color=(.1, .12, .3)); S().eevee.taa_samples = 4
    ajoute("RECT", "Bord", color=(.9, .3, .1), s=.5, x=6.4, y=0); ajoute("ELLIPSE", "Dehors", color=(.1, .8, .5), s=.2, x=-7.4, y=-2); bpy.ops.object.select_all(action="DESELECT")
    bouge(O("Dehors"), "location", (0, (-7.4, -2, 0)), (9, (-7.4, 2.5, 0))); S().frame_set(0)
    if P == "fusion": O("Bord").active_material.ak_mode = "SCREEN"
    if P == "effet": effet(ajoute("ADJUST", "Réglage"), "tint")
    if P == "3d":
        o = O("Bord"); o.location.z = .5; comp.place_camera(S(), "3D")
def V(do, v=""):
    def f():
        with vue(): bpy.ops.nemo_kit.viewer(do=do, value=v)
    return f
def voit(q): return lambda: (VUE().tag_redraw(), dessine(20), photo(q))
def tourne(): R3().view_camera_roll = .25
def point(q, x, y):
    """La couleur vue en un point de la compo, en unités de la compo depuis son milieu"""
    r = G("VIEW_3D", "WINDOW"); i = lu(q); k = i.shape[1] / W().width; f = canvas.frame(bpy.context) if False else cadre(); t = canvas.Turn(R3(), f); u = (f[2] - f[0]) / 12.8
    X, Y = t.screen((f[0] + f[2]) / 2 + x * u, (f[1] + f[3]) / 2 + y * u); a, b = int((r.y + Y) * k), int((r.x + X) * k); return (i[a - 2:a + 3, b - 2:b + 3].mean((0, 1)) * 255).round()
def cadre():
    from types import SimpleNamespace as N
    return comp.frame(N(scene=S()), G("VIEW_3D", "WINDOW"), R3())
def pareil(a, b, seuil=12): return float(np.abs(a - b).max()) <= seuil
def juge():
    t = [round(v * 255) for v in bpy.context.preferences.themes[0].view_3d.camera_passepartout[:3]]; vide = point("autour", 0, 4.3); dedans, dehors = point("autour", 6.1, .4), point("autour", 6.75, .4); rond = point("autour", -7.4, -2)
    ok("le fond de la compo s'arrête au cadre", pareil(vide, t), (vide.tolist(), t)); ok("ce qui dépasse se voit", rond[1] > 150 > rond[0], rond.tolist())
    if P in {"simple", "tournee", "3d"}: ok("un calque à cheval sur le bord garde sa couleur des deux côtés", pareil(dedans, dehors), (dedans.tolist(), dehors.tolist()))
    else: ok("le calque à cheval se voit hors du cadre", dehors[0] > 150, (dedans.tolist(), dehors.tolist()))
    L = [(x, y) for x in (-5, -2, 1, 4) for y in (-3, 0, 3)]; e = max(float(np.abs(point("avant", *q) - point("autour", *q)).max()) for q in L); ok("dans le cadre, rien ne change", e <= 4, e)
def garde(): AG.reglages().apercu = True; S().use_preview_range, S().frame_preview_start, S().frame_preview_end = True, 0, 9
def lit(): AL.joue(bpy.context)
def juge_lecture():
    f = AL.image(); ok("l'aperçu lit", f is not None, f); photo("lecture"); g = AL.image(); i = [point("lecture", -7.4, -2 + .5 * k)[1] for k in range(10)]; AL.arrete()
    k = int(np.argmax(i)); ok("en lecture, ce qui est dehors bouge avec la compo", min(f, g) - 1.5 <= k <= max(f, g) + 1.5 and i[k] > 150, (f, g, k, i))
def compo_neuve():
    """Comme le bouton Nouvelle compo"""
    avant = set(bpy.data.scenes); ici = S()
    with vue(): bpy.ops.nemo_kit.comp_new()
    n = next(q for q in bpy.data.scenes if q not in avant); W().scene = ici; return n
def autre(): n = compo_neuve(); ok("une compo neuve s'ouvre pareil", H.montre(n)); H.bascule(S()); ok("le bouton referme partout", not H.montre(S()) and not H.montre(n))
R4 = [rien] * 4
lance([monte, rien, rien, V("zoom", "50"), *([tourne] if P == "tournee" else []), *R4, *R4, voit("avant"), V("wide"), *R4, *R4, voit("autour"), juge,
       *([garde, quand(lambda: len(HG.RESERVE) >= 10, 1, 90), lit, rien, rien, juge_lecture, *R4] if P == "simple" else []), autre] if P != "tournee" or canvas.READY else [lambda: print("A PART vue tournée | ce Blender ne sait pas tourner la vue d'une caméra", flush=True)], .25)
