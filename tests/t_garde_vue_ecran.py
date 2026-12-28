# Garder la transparence du dessous : la vue montre ce que le rendu donne ; et les touches du texte, frappées pendant l'écriture
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import garde_dessous as G
def fond(on):                                           # sans le solide : la mire et le texte ne couvrent plus toute la compo
    for x in S().objects:
        if x.active_material and x.name not in {"Fondu", "Dessous", "Dessus"} and x != C["mire"] and x.type == "MESH": x.ak_visible = on
def met(mode, oui=True): C["B"].active_material.ak_mode = mode; G.change(C["B"].active_material, oui); lisse()
def ecrit():
    sel(C["t"]); C["t"].data.body = "Bonjour"; C["z"], C["e"] = C["t"].data.size, C["t"].data.space_character
    with vue(): bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.font.select_all()
def frappe(k, **m): return lambda: touche(k, **m)
CMD = {"oskey": True} if sys.platform == "darwin" else {"ctrl": True}
def plus(): d = C["t"].data; ok("Cmd+Maj+flèche : la taille du texte qu'on écrit", abs(d.size - C["z"] - .01) < 1e-4, (d.size, C["z"]))
def ecart(): d = C["t"].data; ok("Alt+droite : l'écartement", abs(d.space_character - C["e"] - .02) < 1e-4, (d.space_character, C["e"]))
def centre(): ok("Cmd+Maj+C : centré, toujours en écriture", C["t"].data.align_x == "CENTER" and C["t"].mode == "EDIT", (C["t"].data.align_x, C["t"].mode))
def fini():
    with vue(): bpy.ops.object.mode_set(mode="OBJECT")
lance([debut, cadre, rien, lambda: fond(False), lambda: met("NORMAL"), rien, rien, lambda: compare("gardée"), lambda: met("ADD"), rien, rien, lambda: compare("gardée, Addition"), lambda: met("MULTIPLY"), rien, rien, lambda: compare("gardée, Produit"),
       lambda: shot("garde"), lambda: C.update(t=ajoute("TEXT")), rien, ecrit, rien, frappe("UP_ARROW", shift=True, **CMD), rien, rien, plus, frappe("RIGHT_ARROW", alt=True), rien, rien, ecart, frappe("C", shift=True, **CMD), rien, rien, centre, fini, rien], .4)
