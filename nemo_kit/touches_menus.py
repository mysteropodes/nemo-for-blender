"""Les raccourcis écrits dans les menus du haut. Blender n'y cherche que les touches de la fenêtre, or celles du kit vivent dans la vue et la timeline.
Chacune est donc recopiée dans la fenêtre avec la valeur « NOTHING », qu'aucun appui ne porte : elle se lit dans les menus, elle ne se déclenche jamais"""
from . import touches_base


def put(kc, items, direct, time, view):
    """direct : lancées telles quelles ; time, view : par nemo_kit.key, dans la timeline ou dans la compo"""
    km = kc.keymaps.new(name="Window", space_type="EMPTY")
    for op, key, mods, props in direct:
        touches_base.add(items, km, op, key, mods, props, "NOTHING")
    for L, tl in ((time, True), (view, False)):
        for op, key, mods, props in L:
            touches_base.via(items, km, op, key, mods, props, tl, "NOTHING")
