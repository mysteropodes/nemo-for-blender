"""Habillage de Blender aux couleurs de Nemo, avec sa police : les couleurs du thème, la police et la largeur des bordures, rien d'autre. Les valeurs d'avant sont gardées pour pouvoir revenir.
Elles reviennent aussi quand on désactive ou désinstalle le kit. Blender prévient de la même façon quand il se ferme ou met le kit à jour : seule la suite les distingue, voir adieu()."""
import json
import os
import bpy
from . import rangement
from .style import ACCENT, ACCENT_HI, BG, DIM, FONT, GUTTER, KEY, PANEL, PANEL2, PANEL3, TEXT, VIOLET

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
    UI + "wcol_num.item": ACCENT_HI + "FF", UI + "wcol_num.text": ACCENT_HI, UI + "wcol_numslider.item": "3650B4FF", UI + "wcol_numslider.text": TEXT,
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
POLICE = "view.font_path_ui"                            # une copie : Blender garde ce fichier ouvert
PREFS = {POLICE: FONT, "view.border_width": 4}
AVANT = {"system.use_region_overlap": False, "view.use_translate_interface": True, "view.use_translate_tooltips": True, "view.use_translate_reports": True, "view.show_splash": False}      # réglés par l'habillage jusqu'à la 0.8.3 : on ne sait plus que les remettre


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
            if path == POLICE:
                new = rangement.copie_de("police", new)
            old = getattr(o, k)
            before[tag + path] = old if isinstance(old, (int, float, str)) else tuple(old)
            setattr(o, k, _value(old, new))
    if p:       # une valeur déjà sauvegardée garde son origine
        p.theme_backup = json.dumps({**before, **json.loads(p.theme_backup or "{}")})
    return len(before)


def _du_kit(path, ici):
    """Cette valeur est-elle encore celle de l'habillage ? Sinon, l'utilisateur l'a changée depuis"""
    if path == "@" + POLICE:
        return ici.endswith(os.path.basename(FONT))     # celle du dossier du kit, ou sa copie
    new = {**PREFS, **AVANT}.get(path[1:]) if path[0] == "@" else VALUES.get(path)
    if new is None:
        return False
    new = _value(ici, new)
    if isinstance(ici, (bool, int, float)):
        return abs(ici - new) < 1e-3
    return len(ici) == len(new) and all(abs(a - b) < 3e-3 for a, b in zip(ici, new))      # Blender arrondit une couleur à un 255e


def remet(sauvegarde, tout=True):
    """Remet les valeurs d'avant. tout=False : seulement celles que l'utilisateur n'a pas changées depuis"""
    data, n = json.loads(sauvegarde), 0
    theme, pref = _roots()
    for path, v in data.items():
        o, k = _resolve(pref if path[0] == "@" else theme, path.lstrip("@"))
        if o is not None and (tout or _du_kit(path, getattr(o, k))):
            setattr(o, k, _value(getattr(o, k), v) if isinstance(v, list) else v)
            n += 1
    return n


def restore():
    p = prefs()
    if not p or not p.theme_backup:
        return 0
    n = remet(p.theme_backup)
    p.theme_backup = ""
    return n


def adieu():
    """Le kit s'arrête. Un instant plus tard, s'il n'est plus dans les préférences, c'est qu'on l'a désactivé ou désinstallé : l'apparence d'avant revient.
    Une mise à jour ou un rechargement l'y laisse, et Blender qui se ferme n'attend pas cet instant : l'habillage reste"""
    p, nom = prefs(), __package__
    sauvegarde = p.theme_backup if p else ""
    if not sauvegarde:
        return

    def ensuite():
        c = bpy.context.preferences
        if nom not in c.addons and remet(sauvegarde, False):
            c.is_dirty = True
    bpy.app.timers.register(ensuite, first_interval=.1, persistent=True)


class AK_OT_theme(bpy.types.Operator):
    "Habillage Nemo Kit, ou retour à l'apparence d'avant"
    bl_idname = "nemo_kit.theme"
    bl_label = "Habillage Nemo Kit"
    restore: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})

    def execute(self, context):
        restore() if self.restore else apply()
        return {"FINISHED"}


classes = (AK_OT_theme,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
