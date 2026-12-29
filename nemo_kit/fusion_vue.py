"""Les modes de fusion d'After, dans la vue : quand refaire l'image, et la suite des tranches. Une tranche : fusion_tranches.py ; l'écran : fusion_ecran.py"""
import math
import traceback
import bpy
import gpu
from mathutils import Matrix
from . import fx_comp
from .comp import get_background
from .fusion_ecran import _aside, _asides, _find, _follow, _picture, _ready, _screen, _set
from .fusion_ordre import LIVE, NAME, OPA, drawn, plain, program, straight, tranchable, wanted
from .fusion_tranches import _pass, _pool, _slice, _take, _view
from .profondeur import etranger
from .reperes import in_comp

_trash = []
ESSAI = {}                                              # {matière ou dossier, par son numéro : mode} : ce que la grande vue montre pendant le choix d'un mode (modes_survol.py). Le projet, lui, ne change pas
_busy = False
COUVERTE = []                                           # rempli pendant que l'aperçu tient une compo ouverte (apercu_moteur.py) : son image cache la vue, la recomposer serait perdu


def place(scene):
    """(fenêtre, aire, région, vue) où la compo se voit par sa caméra"""
    best = None
    if etranger(scene):                   # l'écran, tout contre la caméra, serait flou
        return None
    for w in bpy.context.window_manager.windows:
        if w.scene != scene:
            continue
        for a in w.screen.areas:
            sp = a.spaces.active
            if a.type == "VIEW_3D" and sp.region_3d and sp.region_3d.view_perspective == "CAMERA" and sp.shading.type in {"MATERIAL", "RENDERED"}:
                r = next(r for r in a.regions if r.type == "WINDOW")
                if r.width > 8 and r.height > 8 and (best is None or r.width * r.height > best[2].width * best[2].height):
                    best = w, a, r, sp
    return best


def _size(scene, at):
    """Taille de l'image fondue : celle du cadre à l'écran, au plus celle de la compo"""
    from .comp import frame
    f, r = frame(type("C", (), {"region": at[2], "space_data": at[3], "scene": scene}), at[2], at[3].region_3d), scene.render
    k = min(1.0, (f[2] - f[0]) / r.resolution_x) if f else 1.0
    return max(8, round(r.resolution_x * k)), max(8, round(r.resolution_y * k))


def _compose(scene, at, samples):
    """Dessine et fond, une tranche à chaque étape ; l'écran ne change qu'à la fin"""
    img, cut = _view["img"], _view["cut"]
    size = tuple(img.size)
    org = 0.0, 0.0, size[0] / scene.render.resolution_x
    stack, cur, clear = [], None, plain(scene) or scene.render.film_transparent
    mine = []

    def take():
        mine.append(_take(size))
        return mine[-1]

    def give(f):
        mine.remove(f)
        _pool.append(f)

    def empty():
        f = take()
        with f.bind():
            gpu.state.active_framebuffer_get().clear(color=(0, 0, 0, 0))
        return f
    try:
        for i, op in enumerate(_view["prog"]):
            if op == "(":
                stack.append(cur)
                cur = None
                continue
            if op[0] == "fx":
                low, new, bg = cur or empty(), take(), op[2] and not scene.render.film_transparent
                with new.bind():
                    _pass("BACK", low.texture_color, low.texture_color, org, (*get_background(scene), 1.0 if bg else 0.0))
                give(low)
                cur = take()
                _effect(at, op[1], new, cur, org)
                give(new)
                yield False
                continue
            if op[0] == "dim":
                low, new = cur or empty(), take()
                with new.bind():
                    _pass("DIM", low.texture_color, low.texture_color, org, (0, 0, 0, math.prod(max(0.0, min(1.0, k.evaluated_get(at[0].view_layer.depsgraph)[OPA] / 100)) for k in op[1])))
                give(low)
                cur = new
                continue
            if op[0] == ")":
                top, cur, mode = cur, stack.pop(), op[1]
            else:
                top, mode = take(), None if isinstance(op[2], tuple) else op[2]
                _slice(scene, at, op[0], op[1], samples, clear or i > 0, top, cut)
            if cur is None and mode is None:
                cur = top
            else:
                cur = cur or empty()
                new = take()
                with new.bind():
                    _pass(mode, cur.texture_color, top.texture_color, org)
                give(cur)
                give(top)
                cur = new
            yield False
        tex = gpu.texture.from_image(img)
        fb = gpu.types.GPUFrameBuffer(color_slots=[tex])
        with fb.bind():
            _pass("SHOW", cur.texture_color, cur.texture_color, org, (*get_background(scene), 0.0 if scene.render.film_transparent else 1.0))
        _view["tex"] = tex
    finally:
        _pool.extend(mine)


def _where(objs):
    return [tuple(v for row in o.matrix_world for v in row) for o in objs]


def _effect(at, o, src, dst, org):
    """L'image src, passée par les effets de o, dans dst"""
    s, sp = _aside(o), at[3]
    key = s.name
    off = _view.setdefault("off", {}).get(key)
    if off is None or (off.width, off.height) != (src.width, src.height):
        off = _view["off"][key] = gpu.types.GPUOffScreen(src.width, src.height, format="RGBA16F")
    fb = gpu.types.GPUFrameBuffer(color_slots=[gpu.texture.from_image(_picture(s.collection.objects[0]))])
    with fb.bind():
        _pass("SHOW", src.texture_color, src.texture_color, org, (0, 0, 0, 0))
    keep = sp.overlay.show_overlays, sp.shading.use_compositor
    try:
        if keep[0]:
            sp.overlay.show_overlays = False
        sp.shading.use_compositor = "ALWAYS"
        off.draw_view3d(s, s.view_layers[0], sp, at[2], Matrix.Identity(4), Matrix(((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, -.1, 0), (0, 0, 0, 1))), do_color_management=False, draw_background=False)
    finally:
        if keep[0]:
            sp.overlay.show_overlays = True
        sp.shading.use_compositor = keep[1]
    with dst.bind():
        _pass("BACK", off.texture_color, off.texture_color, org, (0, 0, 0, 0))


def _later(f, wait=0.0):
    if not bpy.app.timers.is_registered(f):
        bpy.app.timers.register(f, first_interval=wait)


# Trois temps, jamais mêlés. Un handler ou un minuteur ne dessine jamais : Blender peut y être sans carte graphique (fenêtre qu'on ferme), et il tombe.
# Les handlers notent que l'image est à refaire ; le dessin de la vue la refait, sans rien changer au projet ; un minuteur tient l'écran à jour.
def refresh(scene):
    """L'image est à refaire au prochain dessin de la vue"""
    if not bpy.app.background:
        _view["stale"] = True
        _redraw(scene)


def essaie(scene, modes):
    """Montre ces modes dans la grande vue, sans les donner aux calques ; {} : la compo telle qu'elle est"""
    if modes != ESSAI:
        ESSAI.clear()
        ESSAI.update(modes)
        refresh(scene)


def _redraw(scene):
    at = place(scene) if scene and scene.camera else None
    if at:
        at[2].tag_redraw()
    return at


def _scene():
    return bpy.data.scenes.get(_view.get("scene", ""))


def _plan(scene, at, essai=None):
    """Ce qu'il y a à dessiner, None sans mode de fusion"""
    if not (essai or wanted(scene)):
        return None
    dg, r = at[0].view_layer.depsgraph, scene.render
    cam = scene.camera.evaluated_get(dg)
    eye = cam.matrix_world.normalized().inverted()
    objs = drawn(scene, lambda o: o.visible_get(view_layer=at[0].view_layer) and o.display_type not in {"WIRE", "BOUNDS"})
    way = straight(eye)
    prog = program(scene, objs, way or 1, essai=essai)
    cut = way if tranchable(prog or (), objs, way or 1) else 0
    return prog and dict(prog=prog, objs=objs, cut=cut, eye=eye, proj=cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y), fx=[op[1] for op in prog if op[0] == "fx"], where=None if cut else _where([scene.camera, *objs]))


def _prepare():
    """Minuteur : crée l'écran, le met à la taille, ou le cache"""
    if bpy.app.is_job_running("RENDER"):                # un rendu lit le projet dans un autre fil : l'écran posé à ce moment-là faisait tomber Blender
        return .2
    scene = _scene()
    at, o = _redraw(scene), scene and _find(scene)
    plan = at and _plan(scene, at, ESSAI)
    if at and fx_comp.late(scene):
        fx_comp.build(scene)                            # un calque d'effets est passé dessous, ou remonté tout en haut
    if plan:
        _screen(scene, _size(scene, at))
        _view.update(stale=True, sync=False)
    elif o is not None and not o.hide_viewport:
        o.hide_viewport = True
    if at:
        _asides(scene, _size(scene, at), plan["fx"] if plan else [])


def _show():
    """Minuteur : l'image est faite, la vue doit la montrer"""
    if bpy.app.is_job_running("RENDER"):
        return .2
    o = _scene() and _find(_scene())
    if o is not None:
        o.update_tag()


def _poke():
    """Minuteur : une tranche lissée de plus au prochain dessin"""
    _view["go"] = True
    _redraw(_scene())


def _seen():
    """À la fin de chaque dessin de la vue : refait l'image si besoin, grossièrement ; les bords se lissent dès que rien ne bouge, une tranche à la fois"""
    global _busy
    c = bpy.context
    scene = c.scene
    if COUVERTE or not LIVE or _busy or not in_comp(scene) or not scene.camera or not (_view or wanted(scene)) or bpy.app.is_job_running("RENDER"):
        return
    _trash.clear()
    at, o = place(scene), _find(scene)
    if at is None:                                      # vue 3D libre : l'écran se cache
        if o is not None and not o.hide_viewport:
            _view["scene"] = scene.name
            _later(_prepare)
        return
    if at[1] != c.area:
        return
    who = scene.name, at[0].as_pointer()
    if (_view.get("scene"), _view.get("window")) != who:        # une image faite pour une fenêtre ne sert pas dans une autre
        _view.clear()
        _pool.clear()
        _view.update(scene=who[0], window=who[1], stale=True)
    play, size, blend = any(w.screen.is_animation_playing for w in c.window_manager.windows), _size(scene, at), gpu.state.blend_get()
    if "tex" in _view and (o is None or size != tuple(_picture(o).size) or gpu.texture.from_image(_picture(o)) is not _view["tex"]):       # zoom changé, ou image oubliée par la carte graphique
        _view["stale"] = True
    _busy = True
    try:
        if _view.get("stale"):
            plan = _plan(scene, at, ESSAI)
            if fx_comp.late(scene) or plan and not (_ready(scene, o, size) and not _view.get("sync") and all(_set(q, size) for q in plan["fx"])):
                return _later(_prepare)
            _view.update(stale=False, fine=not plan, job=None, go=False)
            if not plan:
                for k in ("prog", "objs", "where", "tex", "off", "fx"):
                    _view.pop(k, None)
                _pool.clear()
                return _later(_prepare) if o is not None and not o.hide_viewport else None
            _view.update(plan, img=_picture(o))
            for k in [k for k in _view.get("off", ()) if k not in bpy.data.scenes]:
                del _view["off"][k]
            for _q in _compose(scene, at, 1):
                pass
            if not play:                                # en lecture, l'image suivante redessine déjà tout
                _later(_show)
        elif not _view.get("fine", True) and not play:
            if not _view.pop("go", False):
                return _later(_poke, .12)
            n = scene.eevee.taa_samples
            _view["job"] = _view["job"] or (_compose(scene, at, n or 16) if n != 1 else iter(()))       # 1 : qualité brouillon, rien à lisser
            if next(_view["job"], True):
                _view.update(fine=True, job=None)
                _later(_show)
            else:
                _later(_poke)
    except Exception:                                   # jamais d'erreur en boucle dans la vue
        traceback.print_exc()
        _view.update(stale=False, fine=True, job=None)
    finally:
        _busy = False
        gpu.state.blend_set(blend)


def _still(scene):
    try:
        return _view["where"] == _where([scene.camera, *_view["objs"]])
    except ReferenceError:                              # un calque vient d'être supprimé
        return False


@bpy.app.handlers.persistent
def _watch(scene, dg=None):
    if not (_view or wanted(scene)) or not in_comp(scene) or dg is None:
        return
    news = [u for u in dg.updates if (u.is_updated_geometry or u.is_updated_transform or u.is_updated_shading) and not u.id.name.startswith(NAME)]       # l'écran, son maillage et sa matière : c'est nous
    if _view.get("where") and all(isinstance(u.id, bpy.types.Object) and not u.is_updated_geometry and not u.is_updated_shading for u in news) and _still(scene):
        return                                          # c'est encore nous : écarter un calque de sa tranche le signale à Blender
    if news:
        _view["stale"] = True
    if _view.get("fx") and any(u.id.original in _view["fx"] for u in dg.updates if isinstance(u.id, bpy.types.Object)):
        _view.update(stale=True, sync=True)             # un réglage du calque d'effets : sa scène à part est à recalculer d'abord


@bpy.app.handlers.persistent
def _frame(scene, *_a):
    if (_view or wanted(scene)) and in_comp(scene):
        _view["stale"] = True
        if _view.get("fx"):
            _follow(scene)


@bpy.app.handlers.persistent
def _undone(*_a):
    _trash.append(_view.pop("off", None))               # la carte graphique ne se libère que pendant un dessin
    _view.clear()                                       # les calques notés n'existent plus ; la vue repart de zéro à son prochain dessin
