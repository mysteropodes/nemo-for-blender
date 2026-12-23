"""Habillage de Blender aux couleurs de Nemo, avec sa police. Les réglages d'avant sont gardés pour pouvoir revenir."""
import json
import os
import bpy
from .style import ACCENT, ACCENT_HI, BG, DIM, FAINT, GUTTER, KEY, PANEL, PANEL2, PANEL3, TEXT, VIOLET

FONT = os.path.join(os.path.dirname(__file__), "fonts", "Manrope-Regular.ttf")
SPACES = ("view_3d", "graph_editor", "file_browser", "nla_editor", "dopesheet_editor", "image_editor", "sequence_editor",
          "properties", "text_editor", "node_editor", "outliner", "info", "preferences", "console", "clip_editor",
          "topbar", "statusbar", "spreadsheet")
WIDGETS = ("regular", "tool", "toolbar_item", "radio", "text", "option", "toggle", "num", "numslider", "box", "menu", "pulldown",
           "menu_back", "pie_menu", "tooltip", "menu_item", "scroll", "progress", "list_item", "tab")
UI = "user_interface."
VALUES = {}                                             # chemin → couleur hexadécimale (6 ou 8 chiffres) ou nombre
for s in SPACES:
    dark = s in {"topbar", "statusbar"}
    VALUES.update({f"{s}.space.header": (GUTTER if dark else PANEL2) + "FF", f"{s}.space.header_text": TEXT, f"{s}.space.header_text_hi": "FFFFFF",
                   f"{s}.space.title": TEXT, f"{s}.space.text": TEXT, f"{s}.space.text_hi": "FFFFFF"})
    if s != "view_3d":
        VALUES[f"{s}.space.back"] = GUTTER if dark else PANEL2
for w in WIDGETS:
    VALUES.update({f"{UI}wcol_{w}.roundness": .7, f"{UI}wcol_{w}.outline": "00000000", f"{UI}wcol_{w}.outline_sel": "00000000"})
    if w not in {"pulldown", "scroll", "tab", "box", "menu_back", "tooltip", "pie_menu", "text", "num", "numslider", "progress"}:
        VALUES[f"{UI}wcol_{w}.inner_sel"] = ACCENT + "FF"
    if w not in {"scroll", "numslider", "progress"}:
        VALUES[f"{UI}wcol_{w}.text"] = TEXT
for w in ("regular", "tool", "radio", "option", "toggle", "menu"):
    VALUES[f"{UI}wcol_{w}.inner"] = "2C2A31FF"
for w in ("text", "num", "numslider", "progress"):
    VALUES.update({f"{UI}wcol_{w}.inner": "121115FF", f"{UI}wcol_{w}.inner_sel": "0B0A0DFF"})
VALUES.update({
    UI + "wcol_toolbar_item.inner": PANEL2 + "FF", UI + "wcol_toolbar_item.inner_sel": "3F6BF566", UI + "wcol_text.outline_sel": ACCENT + "FF",
    UI + "wcol_num.item": ACCENT_HI + "FF", UI + "wcol_num.text": ACCENT_HI, UI + "wcol_numslider.item": ACCENT + "FF", UI + "wcol_numslider.text": TEXT,
    UI + "wcol_progress.item": ACCENT + "FF", UI + "wcol_scroll.item": "4A4852FF", UI + "wcol_scroll.inner": "00000000",
    UI + "wcol_box.inner": PANEL2 + "FF", UI + "wcol_menu_back.inner": PANEL + "FA", UI + "wcol_tooltip.inner": PANEL + "FA",
    UI + "wcol_tab.inner": PANEL2 + "FF", UI + "wcol_tab.inner_sel": PANEL3 + "FF", UI + "wcol_tab.text": DIM, UI + "wcol_tab.text_sel": TEXT,
    UI + "wcol_state.inner_anim": "3A3F6B", UI + "wcol_state.inner_anim_sel": ACCENT, UI + "wcol_state.inner_key": "5B49B8", UI + "wcol_state.inner_key_sel": VIOLET,
    UI + "editor_border": GUTTER, UI + "editor_outline": "00000000", UI + "editor_outline_active": "FFFFFF14",
    UI + "panel_roundness": .8, UI + "panel_header": PANEL + "FF", UI + "panel_back": PANEL + "FF", UI + "panel_sub_back": "17161A99",
    UI + "panel_outline": "00000000", UI + "panel_title": TEXT, UI + "panel_text": TEXT, UI + "panel_active": ACCENT + "FF",
    "view_3d.space.gradients.high_gradient": BG, "view_3d.space.gradients.gradient": BG, "view_3d.camera_passepartout": BG,
    "view_3d.object_active": ACCENT_HI, "view_3d.object_selected": ACCENT,
    "dopesheet_editor.grid": PANEL, "outliner.selected_highlight": "26305A", "outliner.active": "2F4391", "outliner.row_alternate": "00000000",
    "outliner.selected_object": TEXT, "outliner.active_object": "FFFFFF",
    "common.anim.playhead": ACCENT, "common.anim.keyframe": KEY, "common.anim.keyframe_selected": ACCENT_HI, "common.anim.preview_range": "3F6BF522",
    "common.anim.channels": PANEL2 + "FF", "common.anim.channels_sub": PANEL2 + "FF", "common.anim.channel": PANEL + "FF", "common.anim.channel_selected": "3F6BF544",
    "regions.scrubbing.back": PANEL2 + "FF", "regions.scrubbing.text": DIM, "regions.channels.back": BG, "regions.channels.text": TEXT, "regions.channels.text_selected": "FFFFFF",
    "regions.sidebars.back": PANEL2 + "FF", "regions.sidebars.tab_back": PANEL2 + "FF"})
PREFS = {"view.font_path_ui": FONT, "view.border_width": 4, "system.use_region_overlap": False,
         "view.use_translate_interface": True, "view.use_translate_tooltips": True, "view.use_translate_reports": True,
         "view.show_splash": False}


def _resolve(root, path):
    o = root
    *head, last = path.split(".")
    for h in head:
        o = getattr(o, h, None)
        if o is None:
            return None, last
    return (o, last) if hasattr(o, last) else (None, last)


def _roots():
    p = bpy.context.preferences
    return p.themes[0], p


def prefs():
    a = bpy.context.preferences.addons.get(__package__)
    return a.preferences if a else None


def _value(old, new):
    if isinstance(new, (list, tuple)):                  # une couleur gagne ou perd son alpha d'un Blender à l'autre
        return (tuple(new) + tuple(old)[len(new):])[:len(old)]
    if not isinstance(new, str) or isinstance(old, str):
        return new
    c = tuple(int(new[i:i + 2], 16) / 255 for i in range(0, len(new), 2))
    n = len(old)
    return (c + tuple(old)[len(c):])[:n]


def apply():
    p, before = prefs(), {}
    theme, pref = _roots()
    for root, table, tag in ((theme, VALUES, ""), (pref, PREFS, "@")):
        for path, new in table.items():
            o, k = _resolve(root, path)
            if o is None:
                continue
            old = getattr(o, k)
            before[tag + path] = old if isinstance(old, (int, float, str)) else tuple(old)
            setattr(o, k, _value(old, new))
    if p:       # une valeur déjà sauvegardée garde son origine
        p.theme_backup = json.dumps({**before, **json.loads(p.theme_backup or "{}")})
    return len(before)


def restore():
    p = prefs()
    if not p or not p.theme_backup:
        return 0
    data = json.loads(p.theme_backup)
    theme, pref = _roots()
    for path, v in data.items():
        o, k = _resolve(pref if path[0] == "@" else theme, path.lstrip("@"))
        if o is not None:
            setattr(o, k, _value(getattr(o, k), v) if isinstance(v, list) else v)
    p.theme_backup = ""
    return len(data)


class AK_OT_theme(bpy.types.Operator):
    "Habillage Nemo Kit, ou retour à l'apparence d'avant"
    bl_idname = "nemo_kit.theme"
    bl_label = "Habillage Nemo Kit"
    restore: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})

    def execute(self, context):
        restore() if self.restore else apply()
        return {"FINISHED"}


def keys():
    from . import keymap
    keymap.refresh()


class AK_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    theme_backup: bpy.props.StringProperty(options={"HIDDEN"})
    after_keys: bpy.props.BoolProperty(name="Raccourcis After Effects", default=True, update=lambda self, context: keys(),
                                       description="V, G, Q, C, P, S, R, T, U, J, K, Cmd+D… comme dans After, dans la compo et la timeline seulement. Sans l'option, le clavier reste celui de Blender")
    snapping: bpy.props.BoolProperty(name="Aligner pendant les gestes", description="Accroche les calques qu'on déplace aux autres calques, à la compo et aux repères. Cmd tenu pendant le geste inverse ce réglage")
    tl_follow: bpy.props.BoolProperty(name="Les clés suivent le calque", default=True, description="Quand son entrée ou sa sortie est amenée à la tête de lecture")
    tl_influence: bpy.props.FloatProperty(name="Influence des lissages (%)", default=33.33, min=.1, max=100)
    reader: bpy.props.BoolProperty(name="Modes de fusion exacts sans Nemo Kit", default=True,
                                   description="Un projet qui a des modes de fusion emporte un petit lecteur : sur un Blender sans Nemo Kit, un avertissement propose de l'autoriser, et la vue montre alors les modes exacts. Sans l'option, pas d'avertissement et des modes approchés dans la vue. Le rendu est juste dans les deux cas")

    def draw(self, context):
        from . import depart, updates
        if not depart.ready():
            depart.draw(self.layout)
        self.layout.prop(self, "after_keys")
        self.layout.prop(self, "tl_follow")
        self.layout.prop(self, "tl_influence")
        self.layout.prop(self, "reader")
        r = self.layout.row()
        r.operator("nemo_kit.theme", text="Habillage Nemo Kit")
        s = r.row()
        s.enabled = bool(self.theme_backup)
        s.operator("nemo_kit.theme", text="Apparence d'avant").restore = True
        updates.draw(self.layout)


classes = (AK_OT_theme, AK_Preferences)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
