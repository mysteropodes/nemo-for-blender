"""Raccourcis d'After. Ceux de la timeline marchent aussi quand la souris est sur la compo, comme dans After."""
import json
import bpy
from . import feuille_main, shortcuts, touches_after, touches_base, touches_menus, touches_muettes, touches_volets, vue_tournee
from .machine import CMD

KEYS = [("nemo_kit.comp_new", "N", (CMD,), {}), ("nemo_kit.comp_new", "N", (CMD, "alt"), {}), ("nemo_kit.comp_settings", "K", (CMD,), {}),
        ("nemo_kit.add_layer", "Y", (CMD,), {"kind": "SOLID"}),
        ("nemo_kit.add_layer", "T", (CMD, "alt", "shift"), {"kind": "TEXT"}),
        ("nemo_kit.add_layer", "Y", (CMD, "alt", "shift"), {"kind": "NULL"}),
        ("nemo_kit.add_layer", "Y", (CMD, "alt"), {"kind": "ADJUST"}), ("nemo_kit.show_effects", "F3", (), {}), ("nemo_kit.find", "SPACE", ("ctrl",), {}),
        ("nemo_kit.folder", "C", (CMD, "shift"), {"do": "NEW", "name": "Précomp"}), ("nemo_kit.folder", "G", (CMD,), {"do": "NEW"}), ("nemo_kit.folder", "G", (CMD, "shift"), {"do": "UNGROUP"}), ("nemo_kit.import_footage", "I", (CMD,), {}),
        ("nemo_kit.duplicate", "D", (CMD,), {}),
        *[("nemo_kit.press", k, m, {"do": d}) for d, k, m in (("COPY", "C", (CMD,)), ("LINK", "C", (CMD, "alt")), ("CUT", "X", (CMD,)), ("PASTE", "V", (CMD,)), ("PASTE_HEAD", "V", (CMD, "alt")))],
        ("nemo_kit.arrange", "F", (CMD, "alt"), {"action": "FIT"}),
        ("nemo_kit.arrange", "HOME", (CMD,), {"action": "CENTER"}),
        ("nemo_kit.arrange", "HOME", (CMD, "alt"), {"action": "ANCHOR"})]
KEYS += [("nemo_kit.next_layer", k, (CMD,) + m, {"d": d, "add": bool(m)}) for k, d in (("UP_ARROW", -1), ("DOWN_ARROW", 1)) for m in ((), ("shift",))]
KEYS += [("nemo_kit.time", "T", (CMD, "alt"), {"do": "REMAP"}), ("nemo_kit.time", "R", (CMD, "alt"), {"do": "REVERSE"}), ("nemo_kit.still", "S", (CMD, "alt"), {}), ("nemo_kit.solid", "Y", (CMD, "shift"), {}),
         ("nemo_kit.queue", "M", (CMD, "ctrl"), {"do": "ADD"}), ("nemo_kit.camera", "C", (CMD, "alt", "shift"), {})]
STEP = [("screen.frame_offset", k, (CMD,) + m, {"delta": d * n}) for k, d in (("RIGHT_ARROW", 1), ("LEFT_ARROW", -1)) for m, n in (((), 1), (("shift",), 10))]
GOTO = [("nemo_kit.goto", "I", (), {"out": False}), ("nemo_kit.goto", "O", (), {"out": True})]
# dans la compo seulement ; ailleurs la touche garde son rôle Blender
VIEW = [("nemo_kit.tool", "V", (), {"tool": "SELECT"}), ("nemo_kit.tool", "W", (), {"tool": "ROTATE"}), ("nemo_kit.tool", "Y", (), {"tool": "ANCHOR"}),
        ("nemo_kit.tool", "G", (), {"tool": "G"}), ("nemo_kit.tool", "G", ("shift",), {"tool": "POINTS"}), ("nemo_kit.tool", "Q", (), {"tool": "Q"}), ("nemo_kit.tool", "C", (), {"tool": "C"}), ("nemo_kit.tool", "H", (), {"tool": "H"}),
        ("nemo_kit.tool", "Z", (), {"tool": "ZOOM"}), ("nemo_kit.tool", "T", (CMD,), {"tool": "TEXT"}), ("nemo_kit.tool", "B", (CMD,), {"tool": "B"}),
        ("nemo_kit.tool", "W", ("alt",), {"tool": "ROTO"}), ("nemo_kit.tool", "P", (CMD,), {"tool": "P"}),
        ("nemo_kit.comp_nav", "COMMA", (), {"action": "OUT"}), ("nemo_kit.comp_nav", "PERIOD", (), {"action": "IN"}),
        ("nemo_kit.comp_nav", "SLASH", (), {"action": "FULL"}), ("nemo_kit.comp_nav", "SLASH", ("shift",), {"action": "FIT"}), ("nemo_kit.comp_nav", "SLASH", ("alt",), {"action": "FIT100"}), ("nemo_kit.apercu_joue", "NUMPAD_0", (), {}),
        ("object.select_all", "A", (CMD,), {"action": "SELECT"}), ("object.select_all", "A", (CMD, "shift"), {"action": "DESELECT"}),
        *[("nemo_kit.nudge", k, m, {"x": x * n, "y": y * n}) for k, x, y in (("LEFT_ARROW", -1, 0), ("RIGHT_ARROW", 1, 0), ("UP_ARROW", 0, -1), ("DOWN_ARROW", 0, 1))
          for m, n in (((), 1), (("shift",), 10))], *STEP, *GOTO]
# Animation 2D : les touches de Nemo, les mêmes sur la compo et sur les cases
FLAT = [("INSERT", "F5", ()), ("REMOVE", "F5", ("shift",)), ("KEY", "F6", ()), ("CLEAR", "F6", ("shift",)), ("BLANK", "F7", ()), ("DUP", "D", ()), ("TWEEN", "T", ()), ("ONION", "O", ()),
        ("PREV", "J", ()), ("NEXT", "K", ()), ("BACK", "COMMA", ()), ("FORWARD", "PERIOD", ()), ("PLAY", "RET", ())]
FLAT_TL = [("COPY", "C", (CMD,)), ("CUT", "X", (CMD,)), ("PASTE", "V", (CMD,)), ("ERASE", "BACK_SPACE", ()), ("ERASE", "DEL", ())]
# La timeline, sa liste et l'éditeur de courbes de Blender
KEYED = [("nemo_kit.ease", "F9", (), {"mode": "BOTH"}), ("nemo_kit.ease", "F9", ("shift",), {"mode": "IN"}), ("nemo_kit.ease", "F9", (CMD, "shift"), {"mode": "OUT"}), ("nemo_kit.keys_speed", "K", (CMD, "shift"), {}),
         ("nemo_kit.keys_jump", "J", (), {"next": False}), ("nemo_kit.keys_jump", "K", (), {"next": True}), ("nemo_kit.tl_go", "HOME", (), {"end": "START"}), ("nemo_kit.tl_go", "END", (), {"end": "END"}),
         *[("nemo_kit.tl_go", k, m, {"by": d * n}) for k, d in (("PAGE_UP", -1), ("PAGE_DOWN", 1)) for m, n in (((), 1), (("shift",), 10))],
         *[("nemo_kit.layer_edge", k + "_BRACKET", m, {"mode": do + d}) for k, d in (("LEFT", "IN"), ("RIGHT", "OUT")) for m, do in (((), "MOVE_"), (("alt",), "TRIM_"))],
         *[("nemo_kit.layer_order", k + "_BRACKET", (CMD,) + m, {"direction": d}) for k, m, d in (("RIGHT", (), "UP"), ("LEFT", (), "DOWN"), ("RIGHT", ("shift",), "TOP"), ("LEFT", ("shift",), "BOTTOM"))],
         ("nemo_kit.layer_split", "D", (CMD, "shift"), {}), ("nemo_kit.work_fit", "B", (CMD, "alt"), {}), *[("nemo_kit.key_here", k, ("alt", "shift"), {"prop": k}) for k in "PSRT"],
         *[("nemo_kit.keys_nudge", k + "_ARROW", ("alt",) + m, {"frames": d * n}) for k, d in (("LEFT", -1), ("RIGHT", 1)) for m, n in (((), 1), (("shift",), 10))]]
GRAPH = ("nemo_kit.graph_switch", "F3", ("shift",), {})
# La timeline et sa liste seulement, et la compo par relais
LIST = [GRAPH, ("nemo_kit.work_area", "B", (), {"side": "START"}), ("nemo_kit.work_area", "N", (), {"side": "END"}), ("nemo_kit.help_keys", "F1", (), {}), ("nemo_kit.marker", "NUMPAD_ASTERIX", (), {}),
        ("nemo_kit.keys_menu", "K", (CMD, "alt"), {}), ("nemo_kit.keys_kind", "H", (CMD, "alt"), {"kind": "TOGGLE_HOLD"}), ("nemo_kit.layer_rename", "RET", (), {}), ("nemo_kit.erase", "DEL", (), {}), ("nemo_kit.erase", "BACK_SPACE", (), {}),
        *[("nemo_kit.reveal", k, m, {"prop": k, "extend": bool(m)}) for k in "PSRT" for m in ((), ("shift",))]]
ALL = [("nemo_kit.layers_all", "A", (CMD,), {"deselect": False}), ("nemo_kit.layers_all", "A", (CMD, "shift"), {"deselect": True}), ("nemo_kit.tl_escape", "ESC", (), {})]
_items = []


def _add(km, op, key, mods=(), props=None, value="PRESS", **k):
    touches_base.add(_items, km, op, key, mods, props, value, **k)


def _via(km, op, key, mods, props, tl=False):
    touches_base.via(_items, km, op, key, mods, props, tl)


def refresh():
    """À refaire quand l'option change"""
    unregister()
    register()


def _timeline(kc, view, dope, chan, after):
    """La timeline, sa liste, l'éditeur de courbes, puis les commandes de calque communes à la vue"""
    for km in (dope, chan):                             # d'abord la timeline : Blender donne la priorité au dernier inscrit, les touches du kit passent donc devant
        for k in KEYED + LIST + ALL if after else [k for k in LIST if k[0] == "nemo_kit.erase"]:
            _add(km, *k)
    for k in KEYED + [GRAPH] if after else ():
        _add(kc.keymaps.new(name="Graph Editor", space_type="GRAPH_EDITOR"), *k)
    if after:                                           # Blender lit ces deux jeux de touches avant celui de la timeline
        for name in ("Markers", "Animation"):
            for k in KEYED + LIST:
                _add(kc.keymaps.new(name=name, space_type="EMPTY"), *k)
    if after:
        for km in (view, dope, chan):
            for k in KEYS:
                _add(km, *k)
        for k in VIEW + shortcuts.CAM + [("nemo_kit.rulers", "R", (CMD,), {"do": "RULERS"}), ("nemo_kit.rulers", "SEMI_COLON", (CMD,), {"do": "GUIDES"})]:
            _via(view, *k)
            if k[0] in ("nemo_kit.tool", "nemo_kit.comp_nav", "nemo_kit.rulers"):       # la souris est sur la timeline : l'outil change dans la compo
                for km in (dope, chan, kc.keymaps.new(name="Animation", space_type="EMPTY")):
                    _add(km, "nemo_kit.in_view", *k[1:3], {"op": k[0], "args": json.dumps(k[3])})
        _via(view, "nemo_kit.viewer", "F5", ("shift",), {"do": "shot"})
        _via(view, "nemo_kit.viewer", "F5", (), {"do": "see"})
        nla = kc.keymaps.new(name="NLA Generic", space_type="NLA_EDITOR")                 # la souris sur le volet Effets
        for k in KEYS:
            if k[0] == "nemo_kit.press":
                _add(nla, *k)
        for k in ("DEL", "BACK_SPACE"):
            _add(nla, "nemo_kit.fx_drop", k)
            _add(nla, "nemo_kit.project_delete", k)     # ajoutée après, donc lue avant : sur le panneau Projet ; ailleurs, elle passe son tour
        for k in ("RET", "NUMPAD_ENTER"):
            _add(nla, "nemo_kit.project_rename", k)


def _outils(kc, view, dope, chan, after):
    """Double-clic, rendu, et de quoi passer d'un outil à l'autre depuis la plume et la peinture"""
    _add(view, "nemo_kit.edit_text", "LEFTMOUSE", value="DOUBLE_CLICK")
    _add(view, "nemo_kit.fx_forget", "LEFTMOUSE", any=True)
    _add(kc.keymaps.new(name="Font", space_type="EMPTY"), "nemo_kit.edit_text", "ESC", props={"leave": True})
    for m in ((), ("ctrl",), (CMD,)):                   # les touches de rendu de Blender, qui passent par les modes de fusion
        _add(kc.keymaps.new(name="Screen", space_type="EMPTY"), "nemo_kit.render_now", "F12", m, {"animation": bool(m)})
    pen = kc.keymaps.new(name="Curve", space_type="EMPTY")
    for k in ("V", "ESC"):                              # termine la forme dessinée à la plume
        _via(pen, "nemo_kit.tool", k, (), {"tool": "SELECT"})
    for k in VIEW + shortcuts.CAM if after else ():     # depuis la plume ou le pinceau, chaque outil garde sa touche
        if k[0] in ("nemo_kit.tool", "nemo_kit.comp_nav") and k[1] != "V":
            for name in ("Curve", "Grease Pencil Draw Mode", "Grease Pencil Edit Mode", "Image Paint"):
                _via(kc.keymaps.new(name=name, space_type="EMPTY"), *k)
    for name in ("Grease Pencil Draw Mode", "Grease Pencil Edit Mode", "Image Paint"):       # peinture : mêmes sorties, Cmd+B passe au pinceau, au tampon ou à la gomme
        km = kc.keymaps.new(name=name, space_type="EMPTY")
        for k in ("V", "ESC"):
            _via(km, "nemo_kit.tool", k, (), {"tool": "SELECT"})
        _via(km, "nemo_kit.tool", "G", ("shift",), {"tool": "POINTS"})
        _via(km, "nemo_kit.tool", "B", (CMD,), {"tool": "B"})
        if after:
            _add(km, "nemo_kit.import_footage", "I", (CMD,))
        if name == "Grease Pencil Draw Mode":
            _via(km, "nemo_kit.tool", "Q", (), {"tool": "Q"})
            _via(km, "nemo_kit.tool", "A", (), {"tool": "STROKES"})
            _add(km, "nemo_kit.frames", "V", (CMD,), {"do": "PASTE"})       # un SVG copié ailleurs, ou les dessins copiés dans la timeline
            _add(km, "nemo_kit.bucket", "LEFTMOUSE")
            _add(km, "nemo_kit.bucket", "LEFTMOUSE", ("alt",))
        for k in ("DEL", "BACK_SPACE") if name == "Grease Pencil Edit Mode" else ():      # efface ce qui est choisi, sans le menu de Blender
            _via(km, "grease_pencil.delete", k, (), {})
        if name == "Image Paint":
            _add(km, "view3d.cursor3d", "LEFTMOUSE", ("alt",))


def _vue(kc, view, dope, chan, after):
    """Naviguer dans la compo, dans tous les modes"""
    for name in ("Object Mode", "Curve", "Font", "Grease Pencil Draw Mode", "Grease Pencil Edit Mode", "Image Paint"):
        km = kc.keymaps.new(name=name, space_type="EMPTY")
        _add(km, "nemo_kit.comp_nav", "TRACKPADPAN", props={"action": "ZOOM"}, value="ANY")
        _add(km, "nemo_kit.comp_nav", "TRACKPADPAN", ("shift",), {"action": "PAN"}, value="ANY")
        _add(km, "nemo_kit.comp_nav", "MIDDLEMOUSE", props={"action": "PAN"})
        _add(km, "nemo_kit.vue3d_tour", "LEFTMOUSE", alt=True)
        if vue_tournee.READY:
            for v in ("PRESS", "DOUBLE_CLICK"):
                _add(km, "nemo_kit.canvas_turn", "LEFTMOUSE", value=v, alt=True, shift=-1)
            _add(km, "nemo_kit.canvas_turn", "MOUSEROTATE", value="ANY", any=True)


def _souris(kc, view, dope, chan, after):
    """La souris dans la timeline"""
    rule = kc.keymaps.new(name="Time Scrub", space_type="EMPTY")
    _add(rule, "nemo_kit.tl_gesture", "LEFTMOUSE", ("alt",))
    for m in ((), ("shift",)):
        _add(rule, "nemo_kit.head", "LEFTMOUSE", m)
    for v in ("PRESS", "DOUBLE_CLICK"):
        _add(dope, "nemo_kit.tl_gesture", "LEFTMOUSE", value=v, any=True)
    _add(dope, "nemo_kit.tl_hover", "MOUSEMOVE", value="ANY", any=True)
    for k in ("LEFT_ALT", "RIGHT_ALT"):                 # montre les points de lien dans le temps
        for v in ("PRESS", "RELEASE"):
            _add(dope, "nemo_kit.tl_hover", k, value=v, any=True)
    for km in (dope, chan):
        for k in STEP + GOTO + [k for k in VIEW if k[0] == "nemo_kit.nudge"] if after else ():
            _add(km, *k)
        for v in ("PRESS", "DOUBLE_CLICK"):
            _add(km, "nemo_kit.tl_click", "LEFTMOUSE", value=v, any=True)
            if km == dope:                              # éditeur de graphes : passe avant les gestes de la timeline
                _add(km, "nemo_kit.graph", "LEFTMOUSE", value=v, any=True)
        if after:
            _add(km, "nemo_kit.reveal_sound", "L")
            _add(km, "nemo_kit.columns", "F4", props={"do": "SWAP"})
        _add(km, "nemo_kit.context_menu", "RIGHTMOUSE")
        for w, d in (("EQUAL", 1), ("NUMPAD_PLUS", 1), ("MINUS", -1), ("NUMPAD_MINUS", -1)) if after else ():
            _add(km, "nemo_kit.tl_scroll", w, props={"zoom": d})
    flat = kc.keymaps.new(name="View2D", space_type="EMPTY")        # Blender y traite la molette avant de regarder la timeline
    _add(flat, "nemo_kit.tl_scroll", "TRACKPADPAN", value="ANY", any=True)
    _add(flat, "nemo_kit.graph", "MIDDLEMOUSE")
    for w, d in (("WHEELUPMOUSE", -1), ("WHEELDOWNMOUSE", 1)):
        _add(flat, "nemo_kit.tl_scroll", w, props={"wheel": d}, any=True)


def _relais(kc, view, dope, chan, after):
    """La souris est sur la compo : la timeline répond quand même"""
    if after:
        for k in KEYED + LIST:                          # la souris est sur la compo : la timeline répond quand même
            _via(view, *k, True)
        _via(view, "nemo_kit.reveal_sound", "L", (), {}, True)
        for k in shortcuts.KEYS:
            for km in (view, dope, chan):
                _via(km, *k) if km == view else _add(km, *k)
        for k in shortcuts.TL:
            for km in (view, dope, chan):
                _via(km, *k, True) if km == view else _add(km, *k)


def _dossiers_et_cases(kc, view, dope, chan, after):
    """Dossier choisi, puis touches du dessin image par image"""
    for km in (view, dope, chan):                       # un dossier choisi : Entrée le renomme, Suppr l'efface
        for k in ("RET", "NUMPAD_ENTER") if after else ():
            _add(km, "nemo_kit.folder_key", k, props={"do": "RENAME"})
        for k in ("DEL", "BACK_SPACE"):
            _add(km, "nemo_kit.folder_key", k, props={"do": "DELETE"})
    if after:                                           # Blender lit ces deux jeux de touches avant celui de la timeline
        for name in ("Markers", "Animation"):
            km = kc.keymaps.new(name=name, space_type="EMPTY")
            for k in shortcuts.TL:
                _add(km, *k)
        for name, L in (("Frames", VIEW), ("View2D", shortcuts.KEYS)):
            for k in L:
                if k[0] in ("nemo_kit.nudge", "nemo_kit.turn"):
                    _add(kc.keymaps.new(name=name, space_type="EMPTY"), *k)
    for name, space in (("Object Mode", "EMPTY"), ("Grease Pencil Draw Mode", "EMPTY"), ("Grease Pencil Edit Mode", "EMPTY"), ("Dopesheet", "DOPESHEET_EDITOR"), ("Animation Channels", "EMPTY"),
                        ("Markers", "EMPTY"), ("Animation", "EMPTY")):      # ces deux-là passent avant la timeline et portent aussi les touches du mode Motion
        km = kc.keymaps.new(name=name, space_type=space)      # sans effet hors du mode Animation 2D ; en dernier, donc prioritaires
        for do, k, m in FLAT + (FLAT_TL if name in ("Dopesheet", "Animation Channels", "Markers", "Animation") else []):
            _add(km, "nemo_kit.frames", k, m, {"do": do})
        _add(km, "nemo_kit.flip", "F")
        if name in ("Object Mode", "Grease Pencil Draw Mode", "Grease Pencil Edit Mode"):
            _add(km, "nemo_kit.lasso_touche", "L", props={"do": "PRENDRE"})


def _muettes(kc, view, dope, chan, after):
    """D'abord : ce que Blender ferait dans une compo et qu'After ne fait pas"""
    if after:
        touches_muettes.put(kc, _items)


def _gestes(kc, view, dope, chan, after):
    """Les gestes d'After qui ont leur table à part, prioritaires"""
    touches_after.mouse(kc, _items)
    if after:
        touches_after.put(kc, _items)
        time = KEYED + LIST + ALL + shortcuts.TL
        touches_menus.put(kc, _items, KEYS + shortcuts.KEYS, time, VIEW)
        touches_volets.put(kc, _items, time, KEYS + shortcuts.KEYS + VIEW)
    feuille_main.touches(kc, _items, FLAT + FLAT_TL)


def register():
    kc = bpy.context.window_manager.keyconfigs.addon
    if not kc:
        return
    view = kc.keymaps.new(name="Object Mode", space_type="EMPTY")
    dope, chan = kc.keymaps.new(name="Dopesheet", space_type="DOPESHEET_EDITOR"), kc.keymaps.new(name="Animation Channels", space_type="EMPTY")
    after = shortcuts.wanted()                          # l'option « Raccourcis motion design »
    for f in (_muettes, _timeline, _outils, _vue, _souris, _relais, _dossiers_et_cases, _gestes):      # l'ordre compte : Blender donne la priorité au dernier inscrit
        f(kc, view, dope, chan, after)


def unregister():
    touches_base.clear(_items)
