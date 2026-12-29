"""Lumières et ombres entre calques 3D : la pleine couleur en face d'une lampe, l'ambiance sans elle, l'ombre d'un calque sur un autre, et tout qui revient comme avant"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import eclairage as E, fx, lampes as L, ombres, units
C, D, N, T = bpy.context, bpy.data, bpy.ops.nemo_kit, units.T()
def prend(*q): T.pick(C, q); C.view_layer.update()
def pixels(nom):
    rendu(nom); i = D.images.load(os.path.join(OUT, nom + ".png"), check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); D.images.remove(i); return np.round(a.reshape(h, w, 4)[::-1] * 255)
def solide(nom, c, x=0, y=0, z=0, k=1.0):
    N.add_layer(kind="SOLID", color=c); o = C.object; o.name = nom; prend(o); N.layer_3d(); o.location = x, y, z; o.scale = k, k, 1; return o
compo(480, 270, (.4, 0, 0)); ici = lambda a, x, y: tuple(int(v) for v in a[int(135 - y * 100), int(240 + x * 100), :3])
f = solide("Fond", (.8, .5, .2), k=.9); d = solide("Devant", (.1, .4, .9), z=1, k=.2); avant = pixels("avant"); ok("sans lampe, rien à calculer pour les ombres", ombres.inutiles(sc)); plein = ici(avant, 1.5, .8)
# une lampe
prend(f, d); N.lumiere(genre="SUN"); s = C.object; ok("une lampe, choisie, et les calques éclairés", s.type == "LIGHT" and E.est(f) and E.est(d) and not ombres.inutiles(sc)); s.rotation_euler = 0, 0, 0
a = pixels("face"); ok("en face, la pleine couleur : le fond rouge de la compo ne teinte pas", max(abs(p - q) for p, q in zip(ici(a, 1.5, .8), plein)) <= 2, (ici(a, 1.5, .8), plein))
s.rotation_euler = 0, -.6, 0; a = pixels("cote"); lin = lambda v: (v / 255 / 12.92 if v < 11 else ((v / 255 + .055) / 1.055) ** 2.4); ombre = min((ici(a, x / 20, 0) for x in range(-20, 21)), key=sum)
k = [lin(p) / lin(q) for p, q in zip(ombre, plein)]; ok("de côté, l'ombre du calque tombe sur le fond : il en reste l'ambiance", all(abs(v - .25) < .03 for v in k), (ombre, [round(v, 3) for v in k]))
prend(d); N.eclaire(do="SHADOW"); a = pixels("sans_ombre"); bleu = lambda c: c[2] > c[0]; reste = [ici(a, x / 20, 0) for x in range(-20, 21)]; ok("« Porte une ombre » décoché : plus d'ombre", not d.visible_shadow and all(bleu(c) or max(abs(p - q) for p, q in zip(c, ici(a, 1.5, .8))) < 4 for c in reste)); N.eclaire(do="SHADOW")
s.hide_render = True; a = pixels("eteinte"); k = [lin(p) / lin(q) for p, q in zip(ici(a, 1.5, .8), plein)]; ok("lampe éteinte : l'ambiance seule", all(abs(v - .25) < .02 for v in k), [round(v, 3) for v in k])
f.ak_ambiante = 60; a = pixels("ambiance"); k = lin(ici(a, 1.5, .8)[0]) / lin(plein[0]); ok("l'ambiance se règle", abs(k - .6) < .03, round(k, 3)); f.ak_ambiante = 25; s.hide_render = False; s.rotation_euler = 0, 0, 0
# les effets passent avant la lumière
prend(f); i = fx.add(C, f, "invert"); a = pixels("inverse"); m = next(b for b in f.active_material.node_tree.nodes if b.type == "BSDF_PRINCIPLED"); ok("un effet de couleur est éclairé lui aussi", m.inputs["Base Color"].is_linked and ici(a, 1.5, .8) != plein); L.eclaire([f], False); b = pixels("inverse_uni"); ok("éclairé de face ou non : même couleur", max(abs(p - q) for p, q in zip(ici(a, 1.5, .8), ici(b, 1.5, .8))) <= 2, (ici(a, 1.5, .8), ici(b, 1.5, .8))); fx.save(f, [])
prend(d); fx.add(C, d, "stroke"); L.eclaire([d], True); noms = {q.name for q in D.materials if E.SUR in q.name}; ok("le contour est éclairé avec son calque", bool(noms), noms); fx.save(d, [])
for genre in ("SPOT", "POINT"):
    D.objects.remove(L.lampes(sc)[0]); L.eclaire([f], False); prend(f); N.lumiere(genre=genre); o = C.object; o.location = 0, 0, 3; o.rotation_euler = 0, 0, 0; L.regle(o, 3); o.data.use_shadow = False; a = pixels(genre); c = ici(a, .6, 0); ok(f"{L.NOMS[genre]} : 100 % donne la pleine couleur à cette distance", max(abs(p - q) for p, q in zip(c, plein)) < 14, (c, plein))
o.location = 2, 1, 4; o.rotation_euler = 0, 0, 0; prend(d, o); L.vise(o, d); C.view_layer.update(); v = o.matrix_world.to_quaternion() @ __import__("mathutils").Vector((0, 0, -1)); ok("viser un calque", v.angle(d.matrix_world.translation - o.matrix_world.translation) < 1e-3)
# tout retirer
for q in L.lampes(sc): D.objects.remove(q)
L.eclaire([f, d], False); d.visible_shadow = True; b = pixels("retour"); ok("tout retiré : l'image d'avant, au pixel près", (b == avant).all() and ombres.inutiles(sc), int((b != avant).sum()))
