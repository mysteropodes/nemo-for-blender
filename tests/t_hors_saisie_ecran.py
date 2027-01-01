"""Vraies touches et vrai clic droit pendant qu'on tape un texte : dans la vue elles copient des lettres, sur la timeline elles agissent sur le calque"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
act = lambda: bpy.context.view_layer.objects.active
mode = lambda: bpy.context.mode
def textes(): return sorted(o.data.body for o in S().objects if o.type == "FONT")
def corps():
    """Les lettres, telles qu'on les a tapées"""
    act().update_from_editmode(); return act().data.body
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="TEXT"); bpy.context.object.data.body = "La"; bpy.context.object.name = "Mot"; bpy.ops.ed.undo_push(message="pose")
def edite():
    with vue(): bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.font.select_all(); bpy.ops.ed.undo_push(message="écriture")
def dans_vue(k):
    r = G("VIEW_3D", "WINDOW"); return lambda: commande(r.x + r.width // 2, r.y + r.height // 2, k)
def sur_ligne(k): return lambda: commande(ligne("Mot")[0] + T.px(150), ligne("Mot")[1], k)
def menu(): clic(ligne("Mot")[0] + T.px(150), ligne("Mot")[1], "RIGHTMOUSE")
trois = (rien,) * 3
deroule([esc, esc, cree, *trois, edite, *trois,
    lambda: dans_vue("C")(), *trois, lambda: touche("RIGHT_ARROW"), rien, lambda: dans_vue("V")(), *trois,
    lambda: ok("dans la vue, Ctrl+C et Ctrl+V copient et collent des lettres", mode() == "EDIT_TEXT" and corps() == "LaLa" and len(textes()) == 1, (mode(), corps(), textes())),
    lambda: dans_vue("D")(), *trois, lambda: ok("dans la vue, Ctrl+D ne sort pas de l'écriture", mode() == "EDIT_TEXT" and len(textes()) == 1, (mode(), textes())),
    lambda: sur_ligne("C")(), *trois, lambda: ok("sur la timeline, Ctrl+C prend le calque", mode() == "OBJECT" and textes() == ["LaLa"], (mode(), textes())),
    lambda: sur_ligne("V")(), *trois, lambda: ok("et Ctrl+V en pose un deuxième", mode() == "OBJECT" and textes() == ["LaLa"] * 2, (mode(), textes())),
    lambda: dans_vue("Z")(), *trois, lambda: ok("annuler retire la copie, les lettres restent", len(textes()) == 1 and corps() == "LaLa" if act() else False, (mode(), textes())),
    lambda: bpy.context.mode == "OBJECT" and edite(), *trois, menu, *trois, shot("menu_en_ecrivant"), esc, *trois,
    lambda: sur_ligne("D")(), *trois, lambda: ok("Ctrl+D sur la timeline double le calque", mode() == "OBJECT" and textes() == ["LaLa"] * 2, (mode(), textes())),
    lambda: ok("rien de cassé", not skin._error, skin._error)])
