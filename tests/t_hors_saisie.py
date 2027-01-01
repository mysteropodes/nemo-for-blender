"""Copier, coller, dupliquer… pendant l'écriture d'un texte, les points d'une forme ou le dessin : rien n'est grisé, le travail en cours est gardé, et les lettres tapées suivent dans la copie"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from types import SimpleNamespace as N
from commun import *
from bl_ext.user_default.nemo_kit import commands, hors_saisie, paint, press
from bl_ext.user_default.nemo_kit.reperes import T

C, K = bpy.context, bpy.ops.nemo_kit
MENUS = ("AK_MT_layer", "AK_MT_edit", "AK_MT_transform", "AK_MT_remap", "AK_MT_index", "AK_MT_parents", "AK_MT_matte_layer", "AK_MT_time", "AK_MT_layers_time")


class Faux:
    """Une mise en page qui note les commandes qu'un menu propose"""
    def __init__(self): self.vus = []
    def operator(self, nom, **_k):
        self.vus.append(nom); return N()
    def __getattr__(self, k): return lambda *a, **q: self if k in {"row", "column", "box", "split"} else N()


def actives():
    """Les commandes des menus du calque qu'on peut cliquer"""
    out = set()
    for m in MENUS:
        l = Faux(); getattr(bpy.types, m).draw(N(layout=l), C)
        out |= {n for n in l.vus if getattr(getattr(bpy.ops, n.split(".")[0]), n.split(".")[1]).poll()}
    return out


def mode(m): bpy.ops.object.mode_set(mode=m)
def textes(): return sorted(o.data.body for o in C.scene.objects if o.type == "FONT")
def ecrit(o, mots):
    """On double-clique sur le texte et on tape, sans en sortir"""
    T().pick(C, [o]); mode("EDIT"); bpy.ops.font.select_all(); bpy.ops.font.delete(type="PREVIOUS_OR_SELECTION"); bpy.ops.font.text_insert(text=mots)
def neuf():
    compo(320, 180); K.add_layer(kind="TEXT"); return C.object


# rien de grisé
neuf()
for nom, pose, m in (("un texte", lambda: None, "EDIT"), ("les points d'une forme", lambda: K.add_layer(kind="RECT"), "EDIT"), ("un dessin, au pinceau", lambda: paint.new_layer(C, "D"), "PAINT_GREASE_PENCIL"), ("les traits d'un dessin", lambda: None, "EDIT")):
    pose(); avant = actives(); mode(m); la = C.mode; gris = avant - actives(); mode("OBJECT")
    ok("rien de grisé pendant : " + nom, la != "OBJECT" and not gris and "nemo_kit.press" in avant, (la, gris))

# les lettres tapées suivent
o = neuf(); ecrit(o, "Refrain"); K.duplicate()
ok("dupliquer : la copie a les lettres qu'on vient de taper", C.mode == "OBJECT" and textes() == ["Refrain"] * 2, textes())
o = neuf(); ecrit(o, "Couplet"); K.press(do="COPY")
ok("copier : sort de l'écriture et garde les lettres", C.mode == "OBJECT" and textes() == ["Couplet"], textes())
K.press(do="PASTE"); ok("puis coller", textes() == ["Couplet"] * 2, textes())
o = neuf(); avant = textes(); K.press(do="COPY"); ecrit(o, "Pont"); K.press(do="PASTE")
ok("coller pendant l'écriture : un calque de plus, pas des lettres", C.mode == "OBJECT" and textes() == sorted(["Pont", *avant]), textes())
o = neuf(); ecrit(o, "Fin"); K.press(do="CUT"); coupe = textes(); K.press(do="PASTE")
ok("couper puis coller", coupe == [] and textes() == ["Fin"], (coupe, textes()))
o = neuf(); ecrit(o, "Vers"); C.scene.frame_set(20); K.layer_split()
ok("scinder : les deux moitiés ont les lettres tapées", C.mode == "OBJECT" and textes() == ["Vers"] * 2, textes())
o = neuf(); ecrit(o, "Rien"); K.erase(); ok("supprimer", C.mode == "OBJECT" and textes() == [], textes())
o = neuf(); ecrit(o, "Logo"); K.svg(to="CLIP"); ok("copier en SVG : sort de l'écriture", C.mode == "OBJECT" and textes() == ["Logo"], (C.mode, textes()))

# un autre calque choisi sans sortir de l'écriture
o = neuf(); K.add_layer(kind="RECT"); r = C.object; ecrit(o, "Oublié"); T().pick(C, [r, o]); C.view_layer.objects.active = r; K.duplicate()
ok("un texte resté ouvert derrière un autre calque", textes() == ["Oublié"] * 2 and all(x.mode == "OBJECT" for x in C.scene.objects), textes())

# le dessin
compo(320, 180); d = paint.new_layer(C, "D"); mode("PAINT_GREASE_PENCIL")
ok("supprimer et scinder laissent le pinceau en main", not hors_saisie.termine(None, C, dessin=False) and C.mode == "PAINT_GREASE_PENCIL", C.mode)
K.duplicate(); ok("dupliquer un dessin, pinceau en main", sum(x.type == "GREASEPENCIL" for x in C.scene.objects) == 2 and C.mode == "OBJECT", C.mode)

# les touches
def touche(cls, type, zone="VIEW_3D", mode="EDIT_TEXT", region="WINDOW", ctrl=True):
    """Ce que répond la commande à cet événement, sans rien terminer pour de vrai"""
    c = N(mode=mode, area=N(type=zone), region=N(type=region), scene={})
    return cls.invoke(N(execute=lambda _c: {"FINISHED"}), c, N(type=type, ctrl=ctrl, oskey=False))
for cls, t in ((press.AK_OT_press, "C"), (press.AK_OT_press, "V"), (press.AK_OT_press, "X"), (commands.AK_OT_duplicate, "D")):
    ok(f"Ctrl+{t} en tapant dans la vue : la touche reste au texte", touche(cls, t) == {"PASS_THROUGH"})
ok("la même touche au-dessus de la timeline : le calque", touche(press.AK_OT_press, "C", "DOPESHEET_EDITOR") == {"FINISHED"})
ok("un clic dans un menu ouvert sur la vue : le calque", touche(press.AK_OT_press, "LEFTMOUSE", ctrl=False) == {"FINISHED"})
ok("hors de l'écriture, comme avant", touche(press.AK_OT_press, "C", mode="OBJECT") == {"FINISHED"})
print("FIN")
