"""Volets détachables, comme dans After : chacun peut être ancré, dans sa propre fenêtre, ou fermé (menu Fenêtre)."""
import bpy
from bpy.props import EnumProperty
from . import kease, machine, panes, units

#        type d'éditeur, nom, où il s'ancre : (zone à partager, part gardée par le volet, à gauche ?)
PANES = {"L": ("NLA_EDITOR", "Projet et effets", ("VIEW_3D", 300, True)), "R": ("NLA_EDITOR", "Propriétés", ("VIEW_3D", 308, False)),
         "KEASE": ("NODE_EDITOR", "Kease", ("DOPESHEET_EDITOR", 350, False)),
         "VIEW": ("VIEW_3D", "Composition", None), "TIME": ("DOPESHEET_EDITOR", "Timeline", None)}
_todo = []                                             # étapes à jouer l'une après l'autre : Blender ne place les zones qu'au dessin suivant


def is_pane(a, key):
    if a.type != PANES[key][0]:
        return False
    if key == "KEASE":
        return a.ui_type == kease.TREE
    return key not in "LR" or panes.side_of(a) == key


def title(key):
    """Le nom de la fenêtre d'un volet ; « F:onglet » : celle d'un seul onglet"""
    return PANES[key][1] if key in PANES else key[2:]


def pane(w):
    """Le volet que montre cette fenêtre, ou «»"""
    q = w.screen.get("ak_volet", "")
    return q if q in PANES or str(q).startswith("F:") else ""


def main():
    return bpy.context.window_manager.windows[0]


def docked(key):
    return next((a for a in main().screen.areas if is_pane(a, key)), None)


def floating(key):
    return next((w for w in bpy.context.window_manager.windows[1:] if w.parent and w.screen.get("ak_volet") == key), None)


def state(key):
    return "FLOAT" if floating(key) else "DOCK" if docked(key) else ""


def ctx(w, a, kind="WINDOW"):
    return bpy.context.temp_override(window=w, screen=w.screen, area=a, region=next(r for r in a.regions if r.type == kind))


# ---------------------------------------------------------------- étapes
_frames = [0]


def _refresh():
    """Plusieurs images de suite : sinon une zone garde celle de son ancien éditeur jusqu'au prochain mouvement de souris"""
    _frames[0] -= 1
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()
        try:
            with bpy.context.temp_override(window=w):
                bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        except RuntimeError:
            pass
    return .15 if _frames[0] > 0 else None


def _run():
    while _todo:
        f = _todo.pop(0)
        try:
            f()
        except (RuntimeError, StopIteration, ReferenceError) as e:
            print("Nemo Kit, fenêtres :", e)
            _todo.clear()
        if _todo:
            return .12
    _frames[0] = 3
    if not bpy.app.timers.is_registered(_refresh):
        bpy.app.timers.register(_refresh, first_interval=.05)
    panes.reset()                                      # les colonnes se recalent une fois tout en place
    return None


def _do(*steps):
    _todo.extend(steps)
    if not bpy.app.timers.is_registered(_run):
        bpy.app.timers.register(_run, first_interval=.01)


def _detach(key, name=None):
    a, w = docked(key), main()
    if a is None:
        return
    old = {q.as_pointer() for q in bpy.context.window_manager.windows}
    with ctx(w, a):
        bpy.ops.screen.area_dupli("INVOKE_DEFAULT")
    new = next(q for q in bpy.context.window_manager.windows if q.as_pointer() not in old)
    new.screen["ak_volet"] = key if name is None else name
    new.screen.name = title(new.screen["ak_volet"])
    hold()


def window(name, key):
    """Un seul onglet dans sa fenêtre, taillée sur la colonne d'où il vient"""
    _detach(key, name)


def _remove(key):
    """Rend la place du volet ancré à son voisin"""
    a, w = docked(key), main()
    if a is None or not PANES[key][2]:
        return
    kind = PANES[key][2][0]
    v = panes.beside(w.screen, a, kind)
    if v is None:                                      # disposition modifiée par l'utilisateur : Blender choisit le voisin
        with ctx(w, a):
            bpy.ops.screen.area_close()
        return
    y = a.y + a.height // 2
    with ctx(w, v):
        bpy.ops.screen.area_join("EXEC_DEFAULT", source_xy=(v.x + v.width // 2, y), target_xy=(a.x + a.width // 2, y))


def _left(key):
    from . import docking
    return docking._now.get("kease") == "L" if key == "KEASE" else PANES[key][2][2]


def _split(key):
    kind, size, left = PANES[key][2][0], PANES[key][2][1], _left(key)
    w = main()
    if docked(key):
        return
    v = max((a for a in w.screen.areas if a.type == kind), key=lambda a: a.width * a.height, default=None)
    if v is None:
        return
    k = min(.45, size * bpy.context.preferences.system.ui_scale / v.width)
    old = {q.as_pointer() for q in w.screen.areas}
    with ctx(w, v):
        bpy.ops.screen.area_split("EXEC_DEFAULT", direction="VERTICAL", factor=k if left else 1 - k)
    new = next((q for q in w.screen.areas if q.as_pointer() not in old), None)
    _pair[:] = [v, new] if new else []


_pair = []


def _fill(key):
    """Une fois les deux moitiés placées, donne le volet à celle du bon côté"""
    if len(_pair) != 2:
        return
    a = sorted(_pair, key=lambda q: q.x)[0 if _left(key) else 1]
    _pair.clear()
    if key == "KEASE":
        a.ui_type = kease.TREE
        sp = a.spaces.active
        sp.show_region_ui = sp.show_region_toolbar = False
        return
    a.type = "NLA_EDITOR"
    sp = a.spaces.active
    sp.show_region_ui, sp.show_region_header = True, False
    for k in ("show_region_channels", "show_region_footer"):
        if hasattr(sp, k):
            setattr(sp, k, False)


_tried = {}                                            # colonne : la largeur de fenêtre pour laquelle elle a déjà été refaite


def widen():
    """Une colonne passée par une petite fenêtre garde un volet mince, que rien ne permet d'élargir : on la refait d'après la réserve du viewer."""
    w, s = main(), bpy.context.preferences.system.ui_scale
    if _todo or not units.at_space(w.workspace) or w.screen.show_fullscreen:
        return
    for key in "LR":
        a = docked(key)
        ui = next((r for r in a.regions if r.type == "UI"), None) if a else None
        v = panes.beside(w.screen, a) if a else None
        if ui and ui.width >= 200 * s:
            _tried.pop(key, None)                      # la prochaine fois, on pourra recommencer
        if not ui or not v or not 1 < ui.width < 200 * s or a.width < max(220 * s, ui.width + 60) or _tried.get(key) == w.width:
            continue
        if not any(q.type == "NLA_EDITOR" for q in v.spaces):
            continue
        _tried[key] = w.width
        tab = ui.active_panel_category
        _do(lambda key=key: _remove(key), lambda: None, lambda key=key: _split(key), lambda key=key: _fill(key), lambda: None,
            lambda key=key, tab=tab: panes.show(bpy.context, tab, key))


def _close(key):
    w = floating(key)
    if w:
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.window_close()


def detach(key):
    if not floating(key):
        dock = [] if docked(key) or not PANES[key][2] else [lambda: _split(key), lambda: _fill(key), lambda: None]
        _do(*dock, lambda: _detach(key), lambda: _remove(key))


def attach(key):
    _do(lambda: _close(key), lambda: PANES[key][2] and _split(key), lambda: PANES[key][2] and _fill(key))


_scenes = {}                                           # onglet : la compo qu'il affichait
_last = [None, None]


def keep_scene():
    """Chaque onglet a sa compo. Avec une fenêtre détachée, Blender la perd en changeant d'onglet : il retient celle de l'onglet quitté."""
    w = main()
    ws, s = w.workspace.name, w.scene
    old = bpy.data.scenes.get(_scenes.get(ws, ""))
    if len(bpy.context.window_manager.windows) > 1 and _last[0] not in (None, ws) and _last[1] == s.name and old and old != s and w.workspace.use_pin_scene:
        w.scene = s = old
    _scenes[ws] = s.name
    _last[:] = [ws, s.name]


def forget():
    _scenes.clear()
    _last[:] = [None, None]


# ---------------------------------------------------------------- macOS : une fenêtre détachée reste au-dessus de la principale
def _send(o, name, res=None, *args):
    import ctypes
    lib = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
    lib.sel_registerName.restype, lib.sel_registerName.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
    f = ctypes.CFUNCTYPE(res or ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, *[type(a) for a in args])(("objc_msgSend", lib))
    return f(o, lib.sel_registerName(name.encode()), *args)


def _class(name):
    import ctypes
    lib = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
    lib.objc_getClass.restype, lib.objc_getClass.argtypes = ctypes.c_void_p, [ctypes.c_char_p]
    return lib.objc_getClass(name.encode())


def _cocoa_windows():
    import ctypes
    all_ = _send(_send(_class("NSApplication"), "sharedApplication"), "windows")
    return [_send(all_, "objectAtIndex:", None, ctypes.c_ulong(i)) for i in range(_send(all_, "count", ctypes.c_ulong))]


def _title(w):
    import ctypes
    return (_send(_send(w, "title"), "UTF8String", ctypes.c_char_p) or b"").decode()


def _size(w):
    import ctypes

    class Rect(ctypes.Structure):
        _fields_ = [(k, ctypes.c_double) for k in "xywh"]
    r = _send(_send(w, "contentView"), "frame", Rect)
    return r.w, r.h


def hold():
    """Donne son nom à chaque fenêtre détachée et l'accroche à la principale ; rappelée quand Blender rouvre un projet ou remet ses titres"""
    ours = [w for w in bpy.context.window_manager.windows[1:] if w.parent and pane(w)]
    if not ours or not (machine.MAC or machine.WIN):  # sous Linux, Wayland ne laisse pas un programme décider : l'option « Toujours au-dessus » de la fenêtre sert à ça
        return
    if machine.WIN:
        return _hold_windows(ours)
    import ctypes
    q = _cocoa_windows()
    top = next((n for n in q if "Blender" in _title(n)), None)
    free = [n for n in q if n != top and _send(n, "isVisible", ctypes.c_bool)]
    for w in ours:                                     # Blender ne dit pas quelle fenêtre du Mac est la sienne : on la reconnaît à ses proportions
        name = title(pane(w))
        n = min(free, key=lambda n: (_title(n) != name, abs(_size(n)[0] / max(1, _size(n)[1]) - w.width / max(1, w.height))), default=None)
        if n is None:
            break
        free.remove(n)
        if _title(n) != name:
            s = _send(_class("NSString"), "stringWithUTF8String:", None, ctypes.c_char_p(name.encode()))
            _send(n, "setTitle:", None, ctypes.c_void_p(s))
        if top and not _send(n, "parentWindow"):
            _send(top, "addChildWindow:ordered:", None, ctypes.c_void_p(n), ctypes.c_long(1))


# ---------------------------------------------------------------- Windows : la même chose, par la fenêtre « propriétaire »
def _hold_windows(ours):
    import ctypes as C
    import os
    U, H = C.windll.user32, C.c_void_p
    for n, r, a in (("GetWindowThreadProcessId", C.c_uint, [H, C.POINTER(C.c_uint)]), ("GetWindowTextW", C.c_int, [H, C.c_wchar_p, C.c_int]), ("SetWindowTextW", C.c_int, [H, C.c_wchar_p]), ("IsWindowVisible", C.c_int, [H]),
                    ("GetClientRect", C.c_int, [H, C.POINTER(C.c_long * 4)]), ("GetWindow", H, [H, C.c_uint]), ("SetWindowLongPtrW", H, [H, C.c_int, H]), ("GetClassNameW", C.c_int, [H, C.c_wchar_p, C.c_int])):
        f = getattr(U, n)
        f.restype, f.argtypes = r, a
    L, EACH = [], C.WINFUNCTYPE(C.c_int, H, C.c_ssize_t)

    def text(h, f=U.GetWindowTextW):
        b = C.create_unicode_buffer(512)
        f(h, b, 512)
        return b.value

    def size(h):
        r = (C.c_long * 4)()
        U.GetClientRect(h, C.byref(r))
        return r[2], r[3]

    def each(h, _p):
        pid = C.c_uint()
        U.GetWindowThreadProcessId(h, C.byref(pid))
        if pid.value == os.getpid() and U.IsWindowVisible(h) and text(h, U.GetClassNameW).startswith("GHOST"):
            L.append(h)
        return 1
    U.EnumWindows.argtypes = [EACH, C.c_ssize_t]
    U.EnumWindows(EACH(each), 0)
    m = main()
    near = lambda h, w: abs(size(h)[0] - w.width) + abs(size(h)[1] - w.height)       # ici, Blender compte en vrais pixels
    names = {title(pane(w)) for w in ours}
    top = min((h for h in L if text(h) not in names), key=lambda h: near(h, m), default=None)
    free = [h for h in L if h != top]
    for w in ours:
        name = title(pane(w))
        h = min(free, key=lambda h: (text(h) != name, near(h, w)), default=None)
        if h is None:
            break
        free.remove(h)
        if text(h) != name:
            U.SetWindowTextW(h, name)
        if top and U.GetWindow(h, 4) != top:            # 4 : sa propriétaire
            U.SetWindowLongPtrW(h, -8, top)


# ---------------------------------------------------------------- commandes
class AK_OT_pane(bpy.types.Operator):
    bl_idname = "nemo_kit.pane"
    bl_label = "Volet"
    pane: EnumProperty(items=[(k, v[1], "") for k, v in PANES.items()])
    do: EnumProperty(items=[("SHOW", "Afficher ou fermer", ""), ("FLOAT", "Détacher dans une fenêtre", ""), ("DOCK", "Rattacher", "")])

    @classmethod
    def description(cls, context, p):
        return {"SHOW": "Afficher ou fermer ce volet", "FLOAT": "Détacher ce volet dans sa propre fenêtre", "DOCK": "Remettre ce volet à sa place dans la fenêtre principale"}[p.do]

    def execute(self, context):
        if _todo:
            return {"CANCELLED"}
        if not units.at_space(main().workspace):
            self.report({"INFO"}, "Ouvrir d'abord l'onglet Motion")
            return {"CANCELLED"}
        if self.pane == "KEASE" and not kease.there():
            self.report({"WARNING"}, "Kease n'est pas installé ou pas activé")
            return {"CANCELLED"}
        now = state(self.pane)
        if self.do == "FLOAT":
            detach(self.pane)
        elif self.do == "DOCK" or not now:
            attach(self.pane)
        else:
            key = self.pane                             # l'opérateur n'existera plus quand l'étape sera jouée
            _do(lambda: _close(key) if now == "FLOAT" else _remove(key))
        return {"FINISHED"}


class AK_MT_detach(bpy.types.Menu):
    bl_label = "Détacher dans une fenêtre"

    def draw(self, context):
        for k, v in PANES.items():
            if k != "KEASE" or kease.there():
                on = state(k) == "FLOAT"
                o = self.layout.operator("nemo_kit.pane", text=("Rattacher : " if on else "") + v[1], icon="WINDOW")
                o.pane, o.do = k, "DOCK" if on else "FLOAT"


def menu(l):
    """Lignes du menu Fenêtre"""
    for k in ("L", "R", "KEASE"):
        if k != "KEASE" or kease.there():
            o = l.operator("nemo_kit.pane", text=PANES[k][1], icon="CHECKMARK" if state(k) else "BLANK1")
            o.pane, o.do = k, "SHOW"
    l.menu("AK_MT_detach")
    l.menu("AK_MT_layout")


def button(l, context, key):
    """Petit bouton dans l'en-tête d'un volet : le détacher, ou le rattacher"""
    from . import docking
    if docking.button(l, context):
        return
    key = panes.side(context) or key
    on = bool(context.window and context.window.parent)
    o = l.operator("nemo_kit.pane", text="", icon="FULLSCREEN_EXIT" if on else "WINDOW", emboss=False)
    o.pane, o.do = key, "DOCK" if on else "FLOAT"


def _kease_button(self, context):
    s = context.space_data
    if s.type == "NODE_EDITOR" and s.tree_type == kease.TREE and units.at_space(main().workspace):
        button(self.layout, context, "KEASE")


classes = (AK_OT_pane, AK_MT_detach)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.NODE_HT_header.append(_kease_button)


def unregister():
    for f in (_run, _refresh):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
    bpy.types.NODE_HT_header.remove(_kease_button)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
