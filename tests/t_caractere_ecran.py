"""Volet Caractère : Fond, Contour et épaisseur du texte, pour toute la sélection"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import peinture as P, teintes
C = bpy.context; F, L = P.FILL, P.LINE
def cree():
    with vue():
        for n, c, y in (("Un", (.9, .5, .1), 1.4), ("Deux", (.2, .5, .9), -1.4)): bpy.ops.nemo_kit.add_layer(kind="TEXT", color=c); o = C.object; o.name = n; o.data.body = n; o.location.y = y
def seul(*N):
    for o in S().objects: o.select_set(o.name in N)
    C.view_layer.objects.active = O(N[0])
def regle(): s = S(); s.ak_peint_contour_on = True; s.ak_peint_contour = (1, 1, 1); s.ak_peint_largeur = 10
T2 = [rien, rien]
deroule([cree, *T2, *T2, shot("1"), regle, *T2, *T2, shot("2"), lambda: ok("contour sur le texte choisi seulement", P.color(O("Deux"), L) and not P.color(O("Un"), L)), lambda: seul("Deux", "Un"), *T2, *T2, shot("3"), lambda: setattr(S(), "ak_peint_fond", (.1, .7, .3)), *T2, *T2, lambda: ok("les deux textes changent", all(teintes.close(P.color(O(n), F), (.1, .7, .3)) for n in ("Un", "Deux"))), shot("4")])
