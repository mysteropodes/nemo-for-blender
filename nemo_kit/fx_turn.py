"""Dessin au curseur : les dessins d'un calque (une rotation, une bouche, un clignement) défilent avec un réglage animable, plus avec la
tête de lecture. Tout est natif, un décalage de temps piloté : le rendu marche sans Nemo Kit."""
import bpy
from . import fx_pile
from .reperes import T, in_comp

NAME = "Dessin au curseur"                              # sans « AK » : fx_geo refait tous ceux qui commencent ainsi
AUTRES = []                                             # f(calque) → vrai s'il s'en occupe : un jeu de dessins se sert du même modificateur (jeu_dessin.py)


def ends(o):
    """Première et dernière image dessinées du calque ; les cases vides ne comptent pas"""
    F = [f.frame_number for lay in o.data.layers for f in lay.frames if f.drawing and len(f.drawing.strokes)]
    return (min(F), max(F)) if F else (0, 0)


def start(o, i):
    """À la pose de l'effet : 0 % sur le premier dessin, 100 % sur le dernier ; on lâche le pinceau pour voir le réglage agir"""
    if o.mode != "OBJECT" and bpy.context.object == o:
        bpy.ops.object.mode_set(mode="OBJECT")
    a, b = ends(o)
    o[fx_pile.prop(i, "a")], o[fx_pile.prop(i, "b")] = float(a), float(b)


def build(o):
    if o.type != "GREASEPENCIL" or any([f(o) for f in AUTRES]):
        return
    m = o.modifiers.get(NAME)
    if m:
        o.driver_remove(f'modifiers["{NAME}"].offset')
        o.modifiers.remove(m)
    i = next((i for i, k, on in fx_pile.stack(o) if k == "turn" and on), None)
    if i is None:
        return
    m = o.modifiers.new(NAME, "GREASE_PENCIL_TIME")
    m.mode, m.show_expanded = "FIX", False
    o.modifiers.move(len(o.modifiers) - 1, 0)           # avant ce qui change la forme
    d = m.driver_add("offset").driver
    d.type = "SCRIPTED"
    for name, key in (("p", "pos"), ("a", "a"), ("b", "b")):
        v = d.variables.new()
        v.name = name
        v.targets[0].id, v.targets[0].data_path = o, fx_pile.path(i, key)
    if o.get(fx_pile.prop(i, "boucle"), 0) > .5:             # un tour entier = tous les dessins, puis on repart du premier
        d.expression = "a+floor((p/100-floor(p/100))*(b-a+1)+.0001)"
    else:
        d.expression = "floor(a+min(max(p/100,0),1)*(b-a)+.5)"
    hush(o)


def hush(o):
    """Pendant qu'on dessine, le calque montre la case de la tête de lecture : on voit ce qu'on trace"""
    m = o.modifiers.get(NAME)
    if m and m.show_viewport != (o.mode == "OBJECT"):
        m.show_viewport = o.mode == "OBJECT"


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    if T() and hasattr(scene, "objects") and in_comp(scene):
        o = bpy.context.view_layer.objects.active if bpy.context.view_layer else None
        if o is not None and o.type == "GREASEPENCIL":
            hush(o)


def register():
    bpy.app.handlers.depsgraph_update_post.append(_watch)


def unregister():
    if _watch in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_watch)
