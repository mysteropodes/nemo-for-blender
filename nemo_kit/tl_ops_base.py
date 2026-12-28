"""Ce que partagent les commandes de la timeline : les réglages, d'où vient l'appel, les calques qu'on a le droit de toucher"""
import bpy
from . import decor_marques, dossier, matiere3d, tl_data
from .reperes import T

UNDO = {"REGISTER", "UNDO"}


# ---------------------------------------------------------------- réglages, et d'où vient l'appel
def prefs():
    a = bpy.context.preferences.addons.get(__package__)
    return a.preferences if a else None


def influence():
    p = prefs()
    return p.tl_influence if p else 33.33


def foreign(context, event):
    """Touche pressée là où notre timeline n'est pas : Blender garde la sienne. Un menu, un bouton ou un script passent toujours"""
    s = context.space_data
    if T().is_open(context) or s and s.type == "GRAPH_EDITOR" and context.scene.ak_timeline:
        return False
    return event.value == "PRESS" and event.type not in {"LEFTMOUSE", "NONE", "TIMER", "WINDOW_DEACTIVATE"}


def say(self, kind, text):
    """Un script peut appeler nos fonctions sans commande : alors rien à dire"""
    if self is not None:
        self.report({kind}, text)


class _Keyed:
    """Une commande qui a sa touche"""

    def invoke(self, context, event):
        return {"PASS_THROUGH"} if foreign(context, event) else self.ask(context, event)

    def ask(self, context, event):
        return self.execute(context)


def free(context, objs):
    return [o for o in objs if not o.hide_select]


def tops(context, objs):
    """Sans les calques dont le dossier est choisi aussi : il les emporte déjà"""
    scene = context.scene
    inside = {o for c in (dossier.folder(o, scene) for o in objs if dossier.is_ctl(o)) if c for o in c.all_objects}
    return [o for o in objs if o not in inside]


def opaque(o):
    """Ce calque a-t-il une opacité à montrer ?"""
    if decor_marques.ailleurs(o):                       # un objet 3D : lui, ou ce qu'il porte, se voit-il ?
        return bool(matiere3d.corps(o))
    return dossier.is_ctl(o) or o.type in tl_data.SOLID or tl_data.KEY in o
