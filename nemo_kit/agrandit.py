"""Agrandir le volet sous la souris à toute la fenêtre, et revenir : la touche au-dessus de Tab, ou un double-clic sur un onglet, un titre ou le vide d'un en-tête."""
import bpy
from . import dock_onglets, docking, etapes, units

TOUCHES = {"@", "²", "§", "^", "#", "œ", "`", "º", "|"}  # ce qu'écrit, sans Maj, la touche au-dessus de Tab selon les claviers ; Blender ne lui donne pas toujours un nom


def bascule(w, a):
    """Blender garde l'écran d'avant de côté : revenir le rend tel quel"""
    with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
        bpy.ops.screen.screen_full_area(use_hide_panels=False)


def _sous(context, event):
    return next((a for a in context.window.screen.areas if a.x <= event.mouse_x < a.x + a.width and a.y <= event.mouse_y < a.y + a.height), None)


class AK_OT_maximize(bpy.types.Operator):
    "Agrandir le volet sous la souris à toute la fenêtre ; une deuxième fois : revenir"
    bl_idname = "nemo_kit.maximize"
    bl_label = "Agrandir le volet sous la souris"
    bl_options = {"INTERNAL"}
    par: bpy.props.EnumProperty(items=[("TOUCHE", "Touche", ""), ("TEXTE", "Touche sans nom", ""), ("DOUBLE", "Double-clic", ""), ("VIDE", "Double-clic dans le vide d'un en-tête", "")], options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.window is not None and units.at_space(context.window.workspace)

    def invoke(self, context, event):
        a, w = _sous(context, event), context.window
        if a is None or etapes.occupe() or a.type in {"TEXT_EDITOR", "CONSOLE"} or context.mode == "EDIT_TEXT":       # là, on écrit
            return {"PASS_THROUGH"}
        if self.par == "TEXTE" and (event.unicode not in TOUCHES or event.type not in {"", "NONE"} or event.ctrl or event.oskey or event.alt):
            return {"PASS_THROUGH"}
        if self.par in {"DOUBLE", "VIDE"}:
            x, y = event.mouse_region_x, event.mouse_region_y
            k = dock_onglets.titre(context, x, y)
            q = dock_onglets.quoi(context, x, y)
            if q is None and k is None and (self.par == "DOUBLE" or dock_onglets.tete(context) is None):      # sur un bouton d'en-tête, il n'est pas pour nous
                return {"PASS_THROUGH"}
            if k and q is None:                         # le premier clic a replié le volet : on le remet comme il était
                docking.commit(docking.plie(docking.a_jour(), k))
        etapes.fais(lambda: bascule(w, a))
        return {"FINISHED"}

    def execute(self, context):                         # par la recherche : la compo, faute de souris
        a = next((a for a in context.window.screen.areas if a.type == "VIEW_3D"), None)
        if a is None or etapes.occupe():
            return {"CANCELLED"}
        w = context.window
        etapes.fais(lambda: bascule(w, a))
        return {"FINISHED"}


FIND = [("Agrandir le volet sous la souris", "plein écran, maximize panel, maximiser", "nemo_kit.maximize", {}, 0)]
_keys = []


def register():
    bpy.utils.register_class(AK_OT_maximize)
    # « Screen Editing » passe avant les menus que Blender ouvre avec « ` » dans chaque éditeur
    kc = None if bpy.app.background else bpy.context.window_manager.keyconfigs.addon
    for n, t, v, par in (("Screen Editing", "ACCENT_GRAVE", "PRESS", "TOUCHE"), ("Screen", "TEXTINPUT", "ANY", "TEXTE"), ("Screen Editing", "LEFTMOUSE", "DOUBLE_CLICK", "DOUBLE"), ("Region Context Menu", "LEFTMOUSE", "DOUBLE_CLICK", "VIDE")) if kc else ():
        km = kc.keymaps.new(name=n, space_type="EMPTY")
        i = km.keymap_items.new("nemo_kit.maximize", t, v)
        i.properties.par = par
        _keys.append((km, i))


def unregister():
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    bpy.utils.unregister_class(AK_OT_maximize)
