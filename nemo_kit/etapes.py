"""Des étapes jouées l'une après l'autre : Blender ne place les zones et n'ouvre les fenêtres qu'au dessin suivant.
Une étape est une fonction. Si elle rend un générateur, chaque « yield » laisse passer un dessin ; « yield .1 » attend ce temps."""
import traceback
import types
import bpy

_todo, _joue = [], []                                   # à venir ; le générateur en cours
_frames = [0]
apres = []                                              # à faire une fois tout en place


def occupe():
    return bool(_todo or _joue)


def fais(*steps):
    _todo.extend(steps)
    if not bpy.app.timers.is_registered(_run):
        bpy.app.timers.register(_run, first_interval=.001)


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


def _un():
    """Joue une étape ; rend l'attente avant la suivante, ou None si celle-ci n'en demande pas"""
    if not _joue:
        q = _todo.pop(0)()
        if not isinstance(q, types.GeneratorType):
            return .12 if _todo else None
        _joue.append(q)
    try:
        return next(_joue[-1]) or .001
    except StopIteration:
        _joue.pop()
    return .001 if _todo else None


def _run():
    try:
        while occupe():
            t = _un()
            if t:
                return t
    except Exception:                                   # une étape ratée ne doit pas bloquer les demandes suivantes
        traceback.print_exc()
        _todo.clear()
        _joue.clear()
    _frames[0] = 3
    if not bpy.app.timers.is_registered(_refresh):
        bpy.app.timers.register(_refresh, first_interval=.05)
    for f in apres:
        f()
    return None


def register():
    pass


def unregister():
    _todo.clear()
    _joue.clear()
    for f in (_run, _refresh):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
