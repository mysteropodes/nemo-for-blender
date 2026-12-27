"""La souris dans le panneau Projet : ce qu'elle survole, ce qu'un clic fait de chaque chose dessinée par projet_dessin.py"""
import bpy
from bpy.props import BoolProperty
from . import peek, projet_dessin as D, projet_ligne as V, projet_lu as P, projet_range, projet_zones as Z
from .shortcuts import prefs


def ours(context):
    r = context.region
    return r is not None and r.type == "UI" and context.area.type == "NLA_EDITOR" and peek.panel(r, "AK_PT_project") is not None


def refresh():
    V.redraw()


# ---------------------------------------------------------------- le survol
class AK_OT_project_hover(bpy.types.Operator):
    "Éclaire ce qui est sous la souris"
    bl_idname = "nemo_kit.project_hover"
    bl_label = "Survol du projet"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if ours(context):
            r = context.region
            kind, arg = Z.hit(r, event.mouse_region_x, event.mouse_region_y)
            was = Z.over["region"], Z.over["kind"], Z.over["arg"]
            Z.over.update(region=r.as_pointer(), kind=kind, arg=arg, rect=(context.window.as_pointer(), r.x, r.y, r.x + r.width, r.y + r.height))
            if was != (r.as_pointer(), kind, arg):
                r.tag_redraw()
        return {"PASS_THROUGH"}


class AK_OT_project_leave(bpy.types.Operator):
    "Éteint tout quand la souris s'en va"
    bl_idname = "nemo_kit.project_leave"
    bl_label = "Sortie du projet"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return Z.over["rect"] is not None

    def invoke(self, context, event):
        w, x0, y0, x1, y1 = Z.over["rect"]
        if context.window.as_pointer() != w or not (x0 <= event.mouse_x < x1 and y0 <= event.mouse_y < y1):
            Z.clear()
            refresh()
        return {"PASS_THROUGH"}


# ---------------------------------------------------------------- les clics
def go(home):
    """Entre dans un dossier, en grille"""
    bpy.context.window_manager.ak_projet_ici = home
    V.chosen.clear()


def sort(k):
    bpy.context.window_manager.ak_projet_tri = k


def show(k):
    w = bpy.context.window_manager
    w.ak_projet_vue = "ALL" if k == w.ak_projet_vue else k


def mode(k):
    p = prefs()
    if p:
        p.projet_grille = k == "GRID"
        bpy.context.preferences.is_dirty = True
    L = V.picked()
    bpy.context.window_manager.ak_projet_ici = L[-1].home if L and k == "GRID" else ""      # l'élément choisi reste sous les yeux


def label(k):
    if k not in V.chosen:
        V.chosen[:] = [k]
    bpy.ops.wm.call_menu(name="AK_MT_project_label")


def tool(k):
    """Le True demande à Blender l'étape d'annulation : une commande lancée par une autre n'en a pas sans cela"""
    A = bpy.ops.nemo_kit
    {"IMPORT": lambda: A.import_footage("INVOKE_DEFAULT", alone=True), "COMP": lambda: A.comp_new("INVOKE_DEFAULT"),
     "FOLDER": lambda: A.project("INVOKE_DEFAULT", True, do="FOLDER"), "TIDY": lambda: A.project_tidy("INVOKE_DEFAULT", True)}[k]()


DO = {"CHIP": show, "SORT": sort, "HOME": go, "UP": go, "MODE": mode, "LABEL": label, "TOOL": tool, "FOLD": lambda k: bpy.ops.nemo_kit.project_fold("INVOKE_DEFAULT", key=k),
      "ADD": lambda k: bpy.ops.nemo_kit.project_add("INVOKE_DEFAULT", True, key=k), "FLOOR": lambda _k: V.chosen.clear(), "WATCH": lambda k: bpy.ops.nemo_kit.preview_media("INVOKE_DEFAULT", key=k), "FIND": lambda _k: bpy.ops.nemo_kit.project_find("INVOKE_DEFAULT")}


class AK_OT_project_click(bpy.types.Operator):
    "Un clic dans le panneau Projet"
    bl_idname = "nemo_kit.project_click"
    bl_label = "Cliquer dans le projet"
    bl_options = {"INTERNAL"}
    menu: BoolProperty()

    def invoke(self, context, event):
        if not ours(context):
            return {"PASS_THROUGH"}
        r = context.region
        kind, arg = Z.hit(r, event.mouse_region_x, event.mouse_region_y)
        if not kind:
            return {"PASS_THROUGH"}
        if self.menu:
            return self.right(kind, arg)
        if kind == "ROW":
            bpy.ops.nemo_kit.project_row("INVOKE_DEFAULT", key=arg, more=event.ctrl or event.oskey, upto=event.shift)
        elif kind == "ZOOM":
            self.track = D.now["track"][r.as_pointer()]
            self.zoom(event.mouse_region_x)
            context.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        elif kind in DO:
            DO[kind](arg)
            refresh()
        return {"FINISHED"}

    def right(self, kind, arg):
        """Clic droit : le menu de la ligne, ou celui du projet"""
        if kind in {"ROW", "FOLD", "LABEL", "ADD", "WATCH"}:
            if arg not in V.chosen:
                V.chosen[:] = [arg]
                refresh()
            bpy.ops.wm.call_menu(name="AK_MT_project_item")
        elif kind != "BAR":
            bpy.ops.wm.call_menu(name="AK_MT_project")
        return {"FINISHED"}

    def zoom(self, x):
        a, b = self.track
        p = prefs()
        if p:
            p.projet_taille = min(1.0, max(0.0, (x - a) / (b - a)))
            bpy.context.preferences.is_dirty = True
        refresh()

    def modal(self, _context, event):
        if event.type == "MOUSEMOVE":
            self.zoom(event.mouse_x - _context.region.x)
        elif event.type in {"LEFTMOUSE", "ESC", "RIGHTMOUSE"}:
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


classes, _keys = (AK_OT_project_hover, AK_OT_project_leave, AK_OT_project_click), []


def register():
    for c in classes:
        bpy.utils.register_class(c)
    kc = None if bpy.app.background else bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    km = kc.keymaps.new(name="NLA Generic", space_type="NLA_EDITOR")
    for k, menu in (("LEFTMOUSE", False), ("RIGHTMOUSE", True)):
        i = km.keymap_items.new("nemo_kit.project_click", k, "PRESS", any=not menu)
        i.properties.menu = menu
        _keys.append((km, i))
    _keys.append((km, km.keymap_items.new("nemo_kit.project_hover", "MOUSEMOVE", "ANY", any=True)))
    km = kc.keymaps.new(name="Window", space_type="EMPTY")
    _keys.append((km, km.keymap_items.new("nemo_kit.project_leave", "MOUSEMOVE", "ANY", any=True)))


def unregister():
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    Z.clear()
