"""Contrôles pour expressions dans le volet Effets et la timeline : captures, chronomètre, valeur tirée, liste ouverte."""
GARDE = "Réglages|Zoé|Vert"
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import tl_valeurs
from bl_ext.user_default.nemo_kit import fx, panes
o = lambda: O("Réglages"); Q = []; pas = lambda *F: Q.extend(F); trois = (rien,) * 5
i_ = lambda k: next(i for i, s, _on in fx.stack(o()) if s == k)
def vu():
    r = next(r for a in W().screen.areas if panes.side_of(a) == "L" for r in a.regions if r.type == "UI"); return r
def cree(*L):
    def f():
        with vue():
            for x in [x for x in S().objects if x.type != "CAMERA"]: bpy.data.objects.remove(x)
            bpy.ops.nemo_kit.add_layer(kind="NULL"); bpy.context.object.name = "Réglages"
            for k in L: bpy.ops.nemo_kit.fx_add(kind=k)
        S().frame_set(10); touche("E")
    return f
def met(k, v, n=0): fx.set_param(o(), i_(k), fx.FX[k][3][n], v)
def ligne_(k, cle, x): return lambda: col("Réglages", x, fx.path(i_(k), cle))
pas(cree("menu", "check", "integer", "point3"), lambda: met("menu", "Rouge\nVert\nBleu un peu trop long pour la case", 1), lambda: met("menu", 2), lambda: met("integer", 7), *trois, shot("c_liste"))
def elements():
    with vue(): bpy.ops.nemo_kit.fx_items(do="OPEN", i=i_("menu"))
pas(elements, *trois, shot("c_elements"))
pas(lambda: ok("les réglages sont dans la timeline", {fx.path(i_("menu"), "choix"), fx.path(i_("integer"), "entier"), fx.path(i_("point3"), "pz")} <= set(T.shown(o())), T.shown(o())))
pas(ligne_("menu", "choix", tl_places.WATCH), *trois, ligne_("check", "case", tl_places.WATCH), *trois, lambda: S().frame_set(30), lambda: met("menu", 3), lambda: tl_valeurs.key_if_animated(bpy.context, o(), fx.path(i_("menu"), "choix"), None), rien,
    lambda: ok("chronomètre : clés tenues", [(k.co.x, k.co.y, k.interpolation) for fc in T.curves_for(o(), fx.path(i_("menu"), "choix")) for k in fc.keyframe_points] == [(10, 2, "CONSTANT"), (30, 3, "CONSTANT")] and T.curves_for(o(), fx.path(i_("check"), "case"))[0].keyframe_points[0].interpolation == "CONSTANT"))
def tire():
    x0, y = ligne("Réglages", fx.path(i_("integer"), "entier")); x = x0 + T.px(tl_places.VALUE + 4); ev(x, y); ev(x, y, "LEFTMOUSE", "PRESS"); [ev(x + k * 5, y) for k in range(1, 5)]; ev(x + 20, y, "LEFTMOUSE", "RELEASE")
pas(tire, *trois, lambda: ok("tirer la valeur : un entier plus grand", type(o()[fx.prop(i_("integer"), "entier")]) is int and o()[fx.prop(i_("integer"), "entier")] > 7, o()[fx.prop(i_("integer"), "entier")]), shot("c_timeline"))
pas(cree("string", "array", "object", "matrix"), lambda: met("string", "Un texte libre, assez long pour voir"), lambda: met("object", "{nom: 'Zoé', taille: 12}"), *trois, shot("c_donnees"))
pas(lambda: setattr(o(), f"ak_t{i_('object')}", "{nom: Zoé}"), lambda: setattr(o(), f"ak_t{i_('array')}", "[1, 2"), *trois, shot("c_erreurs"), lambda: ok("saisie fausse : l'ancienne valeur reste", o()[fx.prop(i_("object"), "objet")] == "{nom: 'Zoé', taille: 12}"))
pas(lambda: met("matrix", "[[1, 0, 0, 0, 0], [0, 1.5, 0, 0, 0], [0, 0, 1, 0, 0], [-12.25, 0, 0, 1, 0], [0, 0, 0, 0, 1]]"), *trois, shot("c_matrice5"))
deroule(Q, .2)
