"""Garde une compo d'accord avec la scène 3D qu'elle montre (decor.py) : un objet ou une lumière ajoutés, une autre caméra, un autre format.
Bouger, animer ou repeindre un objet ne demande rien : le calque montre l'objet lui-même."""
import bpy
from . import decor, decor_duree, matiere3d
from .decor_marques import MARQUE, du, est
from .reperes import T, at_space, backstage, gesture

_cachees = {}                                           # par compo : sa scène 3D était-elle cachée quand le viewer a lu son ciel ?
_late, _dette, _vus = [], [False], {}                                    # _vus : l'état que l'historique vient de rendre ; on n'y retouche pas tant que rien ne bouge. _dette : un accord fait hors de l'historique attend son étape


CONTOURS = "ak_decor_contours"                          # sur un écran : les contours y ont été éteints pour une scène 3D, il faudra les rallumer


def _rallume(s):
    for a in s.areas if s[CONTOURS] else ():
        if a.type == "VIEW_3D":
            a.spaces.active.overlay.show_extras = True
    del s[CONTOURS]


def _contours(w):
    """Blender dessine les lumières d'une scène posée comme si on pouvait les prendre : leurs traits barrent l'image. Il ne sait les cacher qu'avec tous les contours : on les garde donc dès qu'un objet nul en a besoin"""
    c, s = w.scene, w.screen
    non = at_space(w.workspace) and MARQUE in c and not any(o is not None and o.type == "EMPTY" and not est(o) and "ak_ctl" not in o for o in c.objects)
    if non == (CONTOURS in s):
        return
    if non:
        L = [a.spaces.active.overlay for a in s.areas if a.type == "VIEW_3D"]
        s[CONTOURS] = int(any(q.show_extras for q in L))        # quelqu'un les avait peut-être déjà éteints
        for q in L:
            q.show_extras = False
    else:
        _rallume(s)


def compos():
    return [s for s in bpy.data.scenes if MARQUE in s and not backstage(s)]


def _etat(c):
    k, s = du(c), c.get(MARQUE)
    return (k.get(decor.SIGNE), decor.signe(c, k, s)) if k is not None and isinstance(s, bpy.types.Scene) else k is None


def _du(c):
    """Cette compo est-elle à accorder ?"""
    e = _etat(c)
    if _vus.get(c.name) == e:
        return False
    _vus.pop(c.name, None)
    return e is True or isinstance(e, tuple) and e[0] != e[1]


def _montrees(W):
    """Les scènes 3D que montrent les fenêtres"""
    return {s for s in (w.scene.get(MARQUE) for w in W) if isinstance(s, bpy.types.Scene)}


def _later():
    x = bpy.context
    if gesture() or x.mode != "OBJECT" or bpy.app.is_job_running("RENDER") or x.screen and x.screen.is_animation_playing:
        return .3
    _late.clear()
    w = x.window or x.window_manager.windows[0]
    with x.temp_override(window=w):
        for q in x.window_manager.windows:
            _contours(q)
        L = [c for c in {q.scene for q in x.window_manager.windows} if MARQUE in c and _du(c)]
        L = [decor.accorder(c) for c in L] + [f(s) for s in _montrees(x.window_manager.windows) for f in (matiere3d.accorde, decor_duree.accorde)]
        if any(L) or _dette[0]:
            _dette[0] = False
            decor.menage()
            bpy.ops.ed.undo_push(message="Scène 3D")    # un changement sans étape à lui ferait tomber Blender à l'annulation
            if T():
                T().redraw()
    return None


@bpy.app.handlers.persistent
def _ciel(c, deps=None):
    """Le calque apparaît ou disparaît : le viewer ne relit pas le ciel tout seul"""
    k = du(c) if MARQUE in c and c.world is not None else None
    if k is None or bpy.app.background or bpy.app.is_job_running("RENDER"):
        return
    non = (k.evaluated_get(deps) if deps is not None else k).hide_render
    if _cachees.get(c.name) != non:
        _cachees[c.name] = non
        c.world.update_tag()


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    if not bpy.app.background and not _late and (compos() or any(CONTOURS in s for s in bpy.data.screens)):
        _late.append(1)
        bpy.app.timers.register(_later, first_interval=.2)


@bpy.app.handlers.persistent
def _loaded(*_a):
    _cachees.clear()
    _dette[0] = False
    _late.clear()
    _vus.clear()
    _watch(None)


@bpy.app.handlers.persistent
def _undone(*_a):
    _dette[0] = False
    _late.clear()
    _vus.clear()
    _vus.update({c.name: _etat(c) for c in compos()})


@bpy.app.handlers.persistent
def _before(*_a):
    """Avant un rendu ou un enregistrement : tout est d'accord"""
    if bpy.context.mode == "OBJECT":
        if any([decor.accorder(c) for c in compos()] + [f(c[MARQUE]) for f in (matiere3d.accorde, decor_duree.accorde) for c in compos() if isinstance(c[MARQUE], bpy.types.Scene)]) and not bpy.app.background:
            _dette[0] = True
            _watch(None)


HOOKS = (("depsgraph_update_post", _watch), ("depsgraph_update_post", _ciel), ("frame_change_post", _ciel), ("undo_post", _undone), ("redo_post", _undone), ("load_post", _loaded))
FIRST = ("render_init", "save_pre")


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    for h in FIRST:
        getattr(bpy.app.handlers, h).insert(0, _before)


def unregister():
    for s in bpy.data.screens:
        if CONTOURS in s:
            _rallume(s)
    for h, f in (*HOOKS, *((h, _before) for h in FIRST)):
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)
