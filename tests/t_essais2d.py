"""Outils de dessin : pinceau de remplissage (dessous, taille et couleur gardées), traits envoyés sur un autre calque, pelure calée"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import math, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, paint, pelure_calage, pinceau_fond, traits_calque as tc, traits_pose as tp, units
C, O, s = bpy.context, bpy.ops.nemo_kit, bpy.context.scene; compo(640, 360); s.ak_2d = True
def calque(nom, x=0, k=1.0): o = paint.new_layer(C, nom); o.location.x = x; o.scale = (k, k, 1); C.view_layer.update(); return o
def dessin(o, f): return bucket.shown(o.data.layers.active, f)
def trait(o, f, P, r=4, mat=0, col=(1, .2, .1)):
    if f not in anim2d.keys(o): anim2d.blank(o, f)
    dr = dessin(o, f); go, home = tp.plane(o, s); return tp.add(dr, {"sizes": [len(P)], "attrs": {"position": ("FLOAT_VECTOR", "POINT", np.c_[home(np.array(P, float)), np.zeros(len(P))].astype(np.float32)),
        "radius": ("FLOAT", "POINT", np.full((len(P), 1), r / tp.PX / o.scale.x, np.float32)), "opacity": ("FLOAT", "POINT", np.ones((len(P), 1), np.float32)), "vertex_color": ("FLOAT_COLOR", "POINT", np.full((len(P), 4), (*col, 1), np.float32)), "material_index": ("INT", "CURVE", np.array([[mat]], np.int32))}})
def lieu(o, f, i): return tp.plane(o, s)[0](tp.flat(dessin(o, f), i))
def gros(o, f, i): return dessin(o, f).strokes[i].points[0].radius * o.scale.x
n = lambda o, f: len(dessin(o, f).strokes) if dessin(o, f) else 0
A, B = calque("Trait"), calque("Couleur", 1.3, 2.0); C.view_layer.update(); L = [(100, 100), (200, 140), (300, 100)]; M = [(120, 220), (260, 220), (200, 300)]
for f in (1, 5, 9): trait(A, f, L); trait(A, f, M, mat=paint.FILL, col=(.1, .4, 1))
trait(B, 1, [(10, 10), (50, 50)]); s.frame_set(5); units.T().pick(C, [A]); C.view_layer.objects.active = A
O.traits_calque(to="Couleur", what="FILLS")
ok("l'aplat est parti", n(A, 5) == 1 and n(B, 5) == 2, (n(A, 5), n(B, 5))); ok("il n'a pas bougé à l'écran", np.allclose(lieu(B, 5, 1), M, atol=.01), lieu(B, 5, 1)); ok("même épaisseur, même couleur", abs(gros(B, 5, 1) * tp.PX - 4) < .01 and tuple(round(v, 2) for v in dessin(B, 5).strokes[1].points[0].vertex_color)[:3] == (.1, .4, 1))
ok("les autres images ne changent pas", [n(B, f) for f in (1, 4, 9, 12)] == [1, 1, 1, 1] and [n(A, f) for f in (1, 9)] == [2, 2], [n(B, f) for f in (1, 4, 5, 8, 9, 12)])
O.traits_calque(to=tc.NEW, what="LINES", every=True, copy=True); N = next(o for o in s.objects if o.name.startswith("Trait 2")); ok("tous les dessins, copiés sur un nouveau calque", [n(N, f) for f in (1, 5, 9)] == [1, 1, 1] and [n(A, f) for f in (1, 5, 9)] == [2, 1, 2] and C.object == A, [n(N, f) for f in (1, 5, 9)])
st = dessin(A, 9).strokes; s.frame_set(9); st[0].select = True; st[1].select = False; O.traits_calque(to="Couleur"); ok("seulement le trait choisi", n(A, 9) == 1 and n(B, 9) == 2 and np.allclose(lieu(B, 9, 1), L, atol=.01), (n(A, 9), n(B, 9)))
# pelure calée
Mx = lambda c: np.array(pelure_calage.matrix(s, A, c)); ok("sans calage, rien ne bouge", np.allclose(Mx("IN"), A.matrix_world))
s.ak_calage = (120, 30); ok("les dessins d'avant viennent de 120 et 30 pixels", np.allclose(Mx("IN")[:2, 3], (1.2, -.3), atol=1e-4), Mx("IN")[:, 3]); ok("ceux d'après, dans l'autre sens", np.allclose(Mx("OUT")[:2, 3], (-1.2, .3), atol=1e-4)); ok("le kit dessine alors sa pelure", s.ak_onion_hand)
s.ak_calage_miroir = False; ok("ou dans le même", np.allclose(Mx("OUT"), Mx("IN"))); s.ak_calage_apres = False; ok("ou pas du tout", np.allclose(Mx("OUT"), A.matrix_world)); s.ak_calage_angle = math.pi / 2; ok("tournée autour du calque", np.allclose(Mx("IN")[:2, :2], ((0, 1), (-1, 0)), atol=1e-4), Mx("IN"))
O.pelure_calage(zero=True); ok("remise à zéro", not pelure_calage.moved(s)); ok("le dessin n'a jamais bougé", np.allclose(lieu(A, 1, 0), L, atol=.01))
# pinceau
units.T().pick(C, [A]); C.view_layer.objects.active = A; bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); b = C.window_manager.ak_brosse
from bl_ext.user_default.nemo_kit import brosses
if brosses._brush() is None: print("DIT pas de pinceau sans fenêtre")
else:
    b.taille = 7; pinceau_fond.paints(C).color = (0, 0, 0); O.pinceau_fond(); ok("le fond : large, dessous", pinceau_fond.under(C) and b.taille == 90, b.taille); b.taille = 60; pinceau_fond.paints(C).color = (0, 1, 0)
    O.pinceau_fond(); ok("retour au trait : sa taille, sa couleur", not pinceau_fond.under(C) and b.taille == 7 and tuple(pinceau_fond.paints(C).color)[:3] == (0, 0, 0), b.taille); O.pinceau_fond(); ok("et le fond retrouve les siennes", b.taille == 60 and tuple(pinceau_fond.paints(C).color)[:3] == (0, 1, 0))
