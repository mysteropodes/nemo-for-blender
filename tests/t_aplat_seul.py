"""Un calque de dessin qui n'a que de la couleur, sans un trait : posé dans une autre compo, ou filmé, il garde sa couleur"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import comp_layer, fx, folders, layers, paint
from bl_ext.user_default.nemo_kit.comp import setup
C, D = bpy.context, bpy.data
FOND = (.1, .1, .1)


def trait(o, P, sorte):
    d = o.data.layers[0].frames[0].drawing; d.add_strokes([len(P)]); s = d.strokes[-1]; s.material_index = sorte
    for q, (x, y) in zip(s.points, P): q.position, q.radius, q.opacity = (x, y, 0), .06, 1.0
    if sorte == paint.FILL: s.cyclic, s.fill_opacity, s.fill_color, s.hide_stroke = True, 1.0, (1, .1, .05, 1), True
    else:
        for q in s.points: q.vertex_color = (.05, .3, 1, 1)


def dessin(quoi):
    o = paint.new_layer(C, quoi); x = -.9 if quoi == "trait" else .3
    if quoi in ("aplat", "les deux"): trait(o, [(x, -.5), (x + .8, -.5), (x + .8, .5), (x, .5)], paint.FILL)
    if quoi in ("deux aplats", "aplats et contour"): [trait(o, [(x, -.5), (x + .5, -.5), (x + .5, .5), (x, .5)], paint.FILL) for x in (-.9, .1)]
    if quoi in ("trait", "les deux"): trait(o, [(x, -.6), (x, .6)], paint.LINE)
    o.data.update_tag()
    if quoi == "aplats et contour": fx.add(C, o, "stroke")
    return o


def image(nom, s):
    commun.sc = C.window.scene = s; folders.settle(s); layers.sync_stack(s); C.view_layer.update(); rendu(nom); i = D.images.load(f"{OUT}/{nom}.png", check_existing=False); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); D.images.remove(i)
    return p.reshape(270, 480, 4)[..., :3] * 255


for n, quoi in enumerate(("aplat", "deux aplats", "aplats et contour", "trait", "les deux")):
    compo(480, 270, FOND); fille = commun.sc = C.scene; fille.name = f"Fille {n}"; dessin(quoi); a = image(f"as{n}_seule", fille)
    ok(f"{quoi} : se voit dans sa compo", np.abs(a - a[0, 0]).max() > 60, float(np.abs(a - a[0, 0]).max()))
    mere = D.scenes.new(f"Mere {n}"); setup(mere, 480, 270, 25, 2, FOND, "2D", 1); mere.eevee.taa_render_samples = 8; C.window.scene = mere; k = comp_layer.place(C, fille)
    comp_layer.settle(mere); b = image(f"as{n}_posee", mere); ok(f"{quoi} : pareil dans la compo posée", np.abs(a - b).mean() < .5, float(np.abs(a - b).mean()))
    k.ak_par_camera = True; comp_layer.settle(mere); b = image(f"as{n}_filmee", mere); ok(f"{quoi} : pareil dans la compo filmée", np.abs(a - b).mean() < .5, float(np.abs(a - b).mean())); C.window.scene = commun.sc = D.scenes[f"Fille {n}"]
print("FIN")
