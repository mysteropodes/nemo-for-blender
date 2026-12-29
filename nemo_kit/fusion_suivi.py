"""Quand les modes de fusion agissent : la vue suit le projet, l'enregistrement emporte le montage de chaque compo, le rendu se prépare puis se range"""
import traceback
import bpy
from . import autre_projet, fx_calques, fx_comp
from .fusion import _armed, arm, clean, disarm
from .fusion_ecran import _drop
from .fusion_ordre import ASIDE, LIVE, PACKED, SCREEN, TEMP, TURN
from .fusion_tranches import _pool, _shaders, _view
from .fusion_vue import _frame, _later, _prepare, _seen, _undone, _watch
from .reperes import in_comp
from .tl_vue import refresh_visibility


@bpy.app.handlers.persistent
def _loaded(*_a):
    unpack()
    clean()                                             # projet enregistré pendant un rendu
    for s in bpy.data.scenes:
        if ASIDE in s:
            s[TURN] = ""
    _undone()


@bpy.app.handlers.persistent
def _saving(*_a):
    """Sans Nemo Kit, l'écran serait noir : il est toujours caché dans le fichier"""
    for o in bpy.data.objects:
        if SCREEN in o:
            o.hide_viewport = True
    for s in [s for s in bpy.data.scenes if ASIDE in s]:
        _drop(s)                                        # la vue la refait quand elle en a besoin
    if not _armed and not bpy.app.is_job_running("RENDER"):
        try:
            _pack()
        except Exception:
            traceback.print_exc()


@bpy.app.handlers.persistent
def _saved(*_a):
    unpack()
    if _view:
        _view["stale"] = True
        _later(_prepare)


def _pack():
    """Dans le fichier enregistré, chaque compo garde le montage de ses tranches : son rendu est juste même sans Nemo Kit"""
    from . import sans_kit
    done = []
    for s in [s for s in bpy.data.scenes if in_comp(s) and s.camera and not s.name.startswith(TEMP) and ASIDE not in s]:
        arm(s, True)
        if _armed:
            s[PACKED] = {"arbre": _armed["old"], "actif": _armed["use"]} if _armed["old"] else {"actif": _armed["use"]}
            s[PACKED]["vues"] = "\n".join(l.name for l in s.view_layers if l.use)
            for l in s.view_layers:
                l.use = False
            done.append(s)
            _armed.clear()
    sans_kit.lay(done)


def unpack():
    """Remet les compos comme avant l'enregistrement : après lui, à l'ouverture, et quand une compo est reprise d'un autre projet"""
    from . import sans_kit
    sans_kit.lift()
    packed = [s for s in bpy.data.scenes if PACKED in s]
    for s in packed:
        q = s[PACKED]
        s.compositing_node_group, s.render.use_compositing = q.get("arbre"), bool(q["actif"])
        for l in s.view_layers:
            l.use = l.use or l.name in q.get("vues", "").split("\n")
        if not any(l.use for l in s.view_layers):       # reprise puis enregistrée avec une version qui ne la remettait pas : elle ne rendait plus rien
            s.view_layers[0].use = True
        del s[PACKED]
        if not LIVE and s.get(fx_calques.CUT):
            fx_comp.build(s)
    if packed:
        clean()
        for s in [s for s in bpy.data.scenes if ASIDE in s]:
            _drop(s)                                    # la vue la refait quand elle en a besoin


@bpy.app.handlers.persistent
def _before(scene, *_a):
    if in_comp(scene):
        try:
            arm(scene)
        except Exception:
            traceback.print_exc()


@bpy.app.handlers.persistent
def _after(scene, *_a):
    if _armed.get("scene") == scene.name:
        disarm() if bpy.app.background else bpy.app.timers.register(lambda: disarm() or _saved(), first_interval=.1)       # hors du fil du rendu


@bpy.app.handlers.persistent
def _image(scene, *_a):
    """Avant chaque image d'un film rendu par tranches : Blender n'avance que les scènes de passage, un calque caché au départ resterait absent du film"""
    if _armed.get("scene") == scene.name:
        refresh_visibility(scene)


@bpy.app.handlers.persistent
def _adieu(*_a):
    """Rend toutes les toiles tant que Blender tient debout : gardées jusqu'à la fin de Python, elles le font tomber quand il se ferme. Un lissage interrompu rend les siennes à la réserve en s'arrêtant : elle se vide donc en dernier"""
    _view.clear()
    _shaders.clear()
    _pool.clear()


HOOKS = (("depsgraph_update_post", _watch), ("render_pre", _image), ("frame_change_post", _frame), ("undo_post", _undone), ("redo_post", _undone), ("load_post", _loaded),
         ("save_pre", _saving), ("save_post", _saved), ("save_post_fail", _saved), ("render_init", _before), ("render_complete", _after), ("render_cancel", _after),
         ("exit_pre", _adieu))
_handle = None


def register():
    global _handle
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    autre_projet.apres.append(unpack)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_seen, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    autre_projet.apres.clear()
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    _adieu()
