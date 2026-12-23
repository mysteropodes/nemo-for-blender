"""Pendant qu'on écrit, tirer une poignée du cadre : le texte repasse à la ligne ; un clic dans le texte pose toujours le curseur"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import texte_cadre, texte_poignees as P

R = {}
act = lambda: bpy.context.view_layer.objects.active


def cree():
    with vue():
        o = texte_cadre.new(bpy.context, Vector((-4, 2, 0)), Vector((2, -1, 0)))
        o.data.body = "Un texte assez long pour passer plusieurs fois à la ligne"
        o.data.size = .8
        o.data.text_boxes[0].y = -.8
        texte_cadre.write(bpy.context, o)


def poignee(i):
    r = G("VIEW_3D", "WINDOW")
    with vue():
        p = P.spots(bpy.context, act())[i]
    return r.x + p.x, r.y + p.y


def tire_de(i, dx, dy, fin="LEFTMOUSE", **m):
    """Appuyer sur la poignée, tirer, relâcher (ou Échap)"""
    def prend():
        R["p"], R["E"], R["taille"] = poignee(i), P.edges(act()), act().data.size
        ev(*R["p"])
    a = lambda k: (R["p"][0] + dx * k, R["p"][1] + dy * k)
    return [prend, rien, lambda: ev(*R["p"], "LEFTMOUSE", "PRESS", **m), *[lambda k=k: ev(*a(k), **m) for k in (.3, .6, 1, 1)], rien,
            lambda: ev(*a(1), fin, "PRESS" if fin == "ESC" else "RELEASE", **m), rien, *([lambda: ev(*a(1), "LEFTMOUSE", "RELEASE")] if fin == "ESC" else []), rien]


def bouge(veut):
    """Quels bords ont bougé : gauche, bas, droite, haut"""
    E = P.edges(act())
    return "".join("1" if abs(x - y) > .05 else "0" for x, y in zip(E, R["E"])) == veut and act().data.size == R["taille"] and bpy.context.mode == "EDIT_TEXT"


dit = lambda nom, veut: lambda: ok(nom, bouge(veut), (R["E"], P.edges(act()), bpy.context.mode))
deroule([esc, cree, rien, rien, rien, lambda: ok("on écrit dans un cadre", bpy.context.mode == "EDIT_TEXT" and P.framed(act()) is not None), shot("avant"),
         *tire_de(5, -120, 0), dit("le côté droit suit la souris, lui seul", "0010"), shot("apres"),
         *tire_de(0, 40, -60), dit("coin bas gauche : gauche et bas", "1100"),
         *tire_de(5, 80, 0, oskey=True), dit("Cmd : autour du centre", "1010"),
         *tire_de(5, 80, 0, fin="ESC"), dit("Échap pendant le geste : comme avant, et on écrit toujours", "0000"),
         lambda: ev(*poignee(5)), rien, lambda: ok("encore prêt à taper", bpy.context.mode == "EDIT_TEXT"), esc, rien, rien, lambda: ok("Échap termine l'écriture", bpy.context.mode == "OBJECT", bpy.context.mode), shot("fini"),
         lambda: ok("plus de poignées de cadre hors de l'écriture", P.ours(bpy.context) is None), lambda: ok("dessin sans erreur", not skin._error, skin._error)])
