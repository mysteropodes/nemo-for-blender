"""Les gestes d'After qui passent devant les touches de Blender et celles du reste du kit : inscrits en dernier par keymap, donc prioritaires"""
from . import calques_temps, marqueurs_numeros, texte_touches, touches_base
from .machine import CMD

RES = ("viewer", "J", (CMD,), {"do": "res", "value": "1"}), ("viewer", "J", (CMD, "shift"), {"do": "res", "value": "2"}), ("viewer", "J", (CMD, "alt", "shift"), {"do": "res", "value": "4"})
# partout : la compo et la timeline
BOTH = [*RES, *texte_touches.TOUCHES, ("snap", "SEMI_COLON", (CMD, "shift"), {}), ("fx_edit", "E", (CMD, "shift"), {"do": "CLEAR"}),
        *[("channel_key", k, ("alt",), {"value": v}) for k, v in (("ONE", "R"), ("TWO", "G"), ("THREE", "B"), ("FOUR", "A"))]]
# à lancer dans la timeline, d'où que vienne la touche
TIME = [("tl_whole", "SEMI_COLON", (), {}), ("columns", "F4", (), {"do": "SWAP"}), ("keys_all", "A", (CMD, "alt"), {}), ("tl_find", "F", (CMD,), {}), ("anchor_key", "A", ("alt", "shift"), {}), ("tl_go", "HOME", ("shift",), {"end": "WORK_IN"}), ("tl_go", "END", ("shift",), {"end": "WORK_OUT"}),
        *[(op, k, (CMD,) + m if op == "tl_go" else m, p) for op, k, m, p in calques_temps.TOUCHES]]
ZOOM = [("tl_scroll", k, (), {"zoom": d}) for k, d in (("EQUAL", 1), ("MINUS", -1))]      # la timeline les a déjà


def _maps(kc, *names):
    return [kc.keymaps.new(name=n, space_type={"3D View": "VIEW_3D", "Dopesheet": "DOPESHEET_EDITOR"}.get(n, "EMPTY")) for n in names]


def mouse(kc, items):
    """La souris dans la compo, avec ou sans les raccourcis d'After. Hors d'une compo, chaque commande laisse passer"""
    add = lambda km, op, *k, **n: touches_base.add(items, km, "nemo_kit." + op, *k, **n)
    vue3d, frames, view = _maps(kc, "3D View", "Frames", "Object Mode")
    for km, m in ((vue3d, ()), (frames, ("alt",))):     # Alt+molette change d'image dans Blender, et « Frames » y passe en premier
        add(km, "comp_nav", "WHEELUPMOUSE", m, {"action": "NEAR"})
        add(km, "comp_nav", "WHEELDOWNMOUSE", m, {"action": "FAR"})
    add(vue3d, "comp_nav", "TRACKPADZOOM", props={"action": "PINCH"}, value="ANY")
    tweak = kc.keymaps.new(name="3D View Tool: Tweak (fallback)", space_type="VIEW_3D", region_type="WINDOW", tool=True)      # l'outil Sélection : son glisser avale tout, même dans le vide
    for m in ((), ("shift",)):
        add(tweak, "view_box", "LEFTMOUSE", m, value="CLICK_DRAG")
    add(view, "view_menu", "RIGHTMOUSE")


def put(kc, items):
    """Les touches d'After, quand l'option est cochée"""
    add = lambda km, op, *k, **n: touches_base.add(items, km, "nemo_kit." + op, *k, **n)
    via = lambda km, op, key, mods, props, tl: touches_base.via(items, km, "nemo_kit." + op, key, mods, props, tl)
    vue3d, frames, view, loose, dope, chan = _maps(kc, "3D View", "Frames", "Object Mode", "Object Non-modal", "Dopesheet", "Animation Channels")
    touches_base.add(items, kc.keymaps.new(name="Window", space_type="EMPTY"), "wm.save_mainfile", "S", (CMD, "alt", "shift"), {"incremental": True})
    add(frames, "space_hand", "SPACE")                  # ce jeu est lu avant tous les autres, dans la compo comme dans la timeline
    for km in (view, vue3d):                            # « 3D View » vaut pour tous les modes : plume, pinceau, dessin
        for k in BOTH:
            via(km, *k, False)
        for k in TIME + ZOOM:
            via(km, *k, True)
    for km in (dope, chan):
        for k in BOTH + TIME:
            add(km, *k)
    for k in texte_touches.ECRIT:
        add(kc.keymaps.new(name="Font", space_type="EMPTY"), *k)
    marqueurs_numeros.keys(items, (view,), (dope, chan, *_maps(kc, "Animation")))      # Blender lit « Animation » avant la timeline
    for k, d in (("RIGHT_ARROW", 1), ("LEFT_ARROW", -1)):   # Blender sautait d'une seconde
        for m, n in (((), 1), (("shift",), 10)):
            add(frames, "tl_go", k, (CMD,) + m, {"by": d * n})
    add(kc.keymaps.new(name="Animation", space_type="EMPTY"), "in_view", "HOME", (CMD,), {"op": "nemo_kit.arrange", "args": '{"action": "CENTER"}'})      # Blender y déplaçait le début de la compo
    for km in (loose, dope, chan):
        add(km, "flow", "TAB")
    for km in (vue3d, dope, chan):                      # clavier français : le signe compte, pas la touche
        add(km, "sign", "TEXTINPUT", any=True, value="ANY")
