"""La ficelle se recalcule quand un réglage, son tracé ou son mouvement change"""
import bpy
from .fx_rope import KEY, SLOW, _busy, _cost, _sig, _wait, fill, holder, lasting, sign, spec
from .reperes import T, in_comp


def settle(s=None, now=False):
    """Recalcule les ficelles dont un réglage, le tracé ou le mouvement a changé"""
    s = s or bpy.context.scene
    if _busy[0] or not T() or not in_comp(s):
        return
    _busy[0] = True
    try:
        for o in s.objects:
            if '"rope"' not in o.get("ak_fx", ""):
                continue
            i = spec(o)
            if i is None:
                continue
            old = o.get(KEY)
            h = holder(o)
            if h != old:                                # calque tout juste dupliqué : il lit encore la ficelle de l'autre
                from . import fx_build
                fx_build.build(o)
            k = sign(o, s, i)
            if _sig.get(o.name) == k and len(h.data.vertices):
                continue
            if o.name not in _sig and h.get("ak_sig") == lasting(o, k) and len(h.data.vertices):
                _sig[o.name] = k                        # le fichier vient de s'ouvrir : sa ficelle est à jour
                continue
            if not now and not bpy.app.background and _cost.get(o.name, 0) > SLOW:
                later()
                continue
            fill(o, s, i, k)
    finally:
        _busy[0] = False


def _late():
    _wait[0] = False
    try:
        if bpy.app.is_job_running("RENDER"):
            return None
        settle(now=True)
    except (ReferenceError, AttributeError):
        pass
    return None


def later():
    """Pendant qu'un réglage glisse, un seul calcul, juste après"""
    if not _wait[0]:
        _wait[0] = True
        bpy.app.timers.register(_late, first_interval=.12)


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    try:
        if hasattr(scene, "objects") and scene == bpy.context.scene:
            settle(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _full(scene=None, *_a):
    """Avant un rendu ou un enregistrement : rien en attente"""
    try:
        settle(scene if hasattr(scene, "objects") else None, True)
    except (ReferenceError, AttributeError):
        pass


@bpy.app.handlers.persistent
def _loaded(*_a):
    _sig.clear()
    _wait[0] = False


HOOKS = (("depsgraph_update_post", _watch), ("render_init", _full), ("save_pre", _full), ("load_post", _loaded), ("undo_post", _loaded), ("redo_post", _loaded))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
