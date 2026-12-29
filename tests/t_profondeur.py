"""Le flou de profondeur entre calques 3D : le calque du point reste net au pixel près, les autres non, et tout revient comme avant"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import profondeur as P, units
C, D, N, T = bpy.context, bpy.data, bpy.ops.nemo_kit, units.T()
def prend(*q): T.pick(C, q); C.view_layer.update()
def pixels(nom):
    rendu(nom); i = D.images.load(os.path.join(OUT, nom + ".png"), check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); D.images.remove(i); return np.round(a.reshape(h, w, 4)[::-1] * 255)
def solide(nom, c, x=0, y=0, z=0, k=1.0):
    N.add_layer(kind="SOLID", color=c); o = C.object; o.name = nom; prend(o); N.layer_3d(); o.location = x, y, z; o.scale = k, k, 1; return o
compo(480, 270, (.4, 0, 0));
f = solide("Fond", (.8, .5, .2), k=.9); d = solide("Devant", (.1, .4, .9), z=1, k=.2); avant = pixels("p_avant")
# le flou de profondeur
sc.eevee.taa_render_samples = 32; d.location.z = 1.5; net = lambda a: int(np.abs(np.diff(a[135, 150:330, 2])).max()); a = pixels("sans_flou"); base = net(a)
prend(d); N.profondeur(do="HERE"); c = P.camera(sc).data; c.ak_flou = 8; a = pixels("net_devant"); ok("le calque du point reste net", net(a) == base and c.dof.focus_object == d, (net(a), base)); bord = lambda a: int(((a[:40, 240, 0] != a[2, 240, 0]) & (a[:40, 240, 0] != a[60, 240, 0])).sum()); g = bord(a); ok("celui de derrière est flou", g > 3, g)
prend(f); N.profondeur(do="HERE"); a = pixels("net_fond"); ok("le point change de calque : l'autre devient flou", net(a) < base * .6 and bord(a) < g, (net(a), base, bord(a), g)); ok("la force garde son nombre", abs(c.ak_flou - 8) < .1, c.ak_flou)
N.profondeur(do="FREE"); ok("distance libre : le point reste où il était", c.dof.focus_object is None and abs(c.dof.focus_distance - (P.camera(sc).matrix_world.translation.z)) < .02, c.dof.focus_distance)
sc.eevee.taa_render_samples = 16; P.regle(sc, "VITE"); v = sc.eevee.taa_render_samples; c.ak_flou = 12; P.regle(sc, "AUTO"); ok("à l'export, assez de calculs pour un flou large", v == 16 and sc.eevee.taa_render_samples > 100, sc.eevee.taa_render_samples)
sc.eevee.taa_render_samples = 8; d.location.z = 1; N.profondeur(do="OFF"); b = pixels("p_fin"); ok("flou retiré : l'image d'avant", int(np.abs(b - avant).max()) <= 1, float(np.abs(b - avant).max()))
