"""La vue d'une compo montrée par sa caméra (filmed.py) : la carte graphique dessine la scène qui la filme dans l'image de sa feuille, vite pendant un geste, finement au repos."""
import math
import traceback
import bpy
import gpu
from . import apercu_cles, comp_lu, dossier, film_pile, filmed, fusion_ordre, fusion_tranches, fusion_vue, mips, units
from .filmed import films, made, picture, roll, throw
from .film_marques import SHEET
from .fusion_ordre import TEMP
from .reperes import SHOT
from .units import backstage, in_comp
from .comp import frame

SIGN = filmed.SIGN
_look = {"stale": True, "fine": False, "size": {}, "tex": {}}
_busy, _bin = [False], []


def refresh():
    """L'image est à refaire au prochain dessin de la vue"""
    _look.update(stale=True, fine=False)
    if not bpy.app.background:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == "VIEW_3D":
                    a.tag_redraw()


def shots():
    """{contrôle: scène qui le filme dans la vue}"""
    return {t[SHOT]: t for t in bpy.data.scenes if SHOT in t and t[SHOT] is not None and not t.name.startswith(TEMP)}


def _size(k, scene, view):
    """Taille de l'image filmée : celle de la compo, moins si la vue est plus petite"""
    r = comp_lu.comp_of(k).render
    f = frame(type("C", (), {"region": view[0], "space_data": view[1], "scene": scene}), view[0], view[1].region_3d) if view[1].region_3d.view_perspective == "CAMERA" else None
    q = min(1.0, max(.25, (f[2] - f[0]) / scene.render.resolution_x)) if f else 1.0
    q = math.ceil(q * 4) / 4                            # par quarts : zoomer ne refait pas l'image à chaque cran
    return max(8, round(r.resolution_x * q)), max(8, round(r.resolution_y * q))


def ready(scene, K, sizes):
    S = shots()
    for k in K:
        t, s, c = S.get(k), comp_lu.comp_of(k), dossier.folder_any(k)
        if t is None or t[SIGN] != made(k, s, c) or t.camera is None and s.camera is not None or t.frame_current != scene.frame_current or tuple(picture(k[SHEET]).size) != sizes[k] or not film_pile.prete(t, sizes[k]):
            return False
    return True


def _prepare():
    """Minuteur : crée ou met à jour les scènes qui filment. On ne crée ni ne change rien pendant un dessin"""
    scene = bpy.context.scene
    if bpy.app.is_job_running("RENDER") or not in_comp(scene) or units.gesture():
        return .2 if units.gesture() else None
    K = [k for k in films(scene) if k.get(SHEET) is not None]
    prepare(scene, K, {k: _look["size"].get(k.name) for k in K})
    refresh()


def prepare(scene, K, tailles):
    """Les scènes qui filment ces compos, et l'image de chaque feuille à sa taille"""
    S = shots()
    for t in [t for t in bpy.data.scenes if SHOT in t and not t.name.startswith(TEMP) and t[SHOT] not in K]:
        _jette(t)
    for k in K:
        t, s, c = S.get(k), comp_lu.comp_of(k), dossier.folder_any(k)
        if t is not None and t[SIGN] != made(k, s, c):
            _jette(t)
            t = None
        if t is None:
            t = roll(k)
        img, size = picture(k[SHEET]), tailles[k]
        if size and tuple(img.size) != size:
            img.scale(*size)
    _wind(scene)
    for k, t in shots().items():
        film_pile.prepare(t, tuple(picture(k[SHEET]).size))


def _jette(t):
    film_pile.range_(t)
    throw(t)


def _wind(scene):
    """Les scènes qui filment se mettent à l'image de la compo"""
    for t in shots().values():
        if t.frame_current != scene.frame_current:
            t.frame_current = scene.frame_current
        t.view_layers[0].update()
        film_pile.suit(t)


def expose(t, img, sp, region, samples):
    """Dessine une prise de vue dans l'image de sa feuille → la texture"""
    size, sh, r = tuple(img.size), sp.shading, t.render
    dg = t.view_layers[0].depsgraph
    cam = t.camera.evaluated_get(dg)
    view, proj = cam.matrix_world.normalized().inverted(), cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y, scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
    full = sh.type == "RENDERED"
    want = {(sh, "use_scene_lights_render" if full else "use_scene_lights"): True, (sh, "use_scene_world_render" if full else "use_scene_world"): True, (sh, "use_compositor"): "ALWAYS" if t.compositing_node_group else "DISABLED", (sp.overlay, "show_overlays"): False}
    keep = [(x, n, getattr(x, n)) for x, n in want]
    off = _look["tex"].get(size) or gpu.types.GPUOffScreen(*size, format="RGBA16F")
    _look["tex"][size] = off

    def dessine(s, toile, proj):
        vl = s.view_layers[0]
        if not fusion_ordre.LIVE:                             # en 5.2, toucher à la copie de travail d'une scène fait tomber Blender, même pour remettre sa valeur
            return toile.draw_view3d(s, vl, sp, region, view, proj, do_color_management=False, draw_background=False)
        e = s.evaluated_get(vl.depsgraph).eevee
        was, e.taa_samples = e.taa_samples, samples
        try:
            toile.draw_view3d(s, vl, sp, region, view, proj, do_color_management=False, draw_background=False)
        finally:
            e.taa_samples = was
    p = film_pile.plan(t)
    try:
        for (x, n), v in want.items():
            if getattr(x, n) != v:
                setattr(x, n, v)
        if p:
            def tranche(s, toile, proj):
                dessine(s, off, proj)                         # une seule toile pour toutes : Blender garde, pour chacune, de quoi calculer les ombres
                with toile.bind():
                    fusion_tranches._pass("TEL", off.texture_color, off.texture_color, (0.0, 0.0, 1.0))
            entier = film_pile.compose(t, p, sp, region, size, proj, tranche)
            with off.bind():
                fusion_tranches._pass("TEL", entier.texture_color, entier.texture_color, (0.0, 0.0, 1.0))
        else:
            dessine(t, off, proj)
    finally:
        for x, n, v in keep:
            if getattr(x, n) != v:
                setattr(x, n, v)
    tex = gpu.texture.from_image(img)
    with gpu.types.GPUFrameBuffer(color_slots=[tex]).bind():
        fusion_tranches._pass("TEL", off.texture_color, off.texture_color, (0.0, 0.0, 1.0))
    mips.fill(tex, off.texture_color, _look["tex"])
    return off


def _shown():
    """Minuteur : l'image est faite, la vue doit la montrer, et les modes de fusion la reprendre"""
    if bpy.app.is_job_running("RENDER"):
        return .2
    scene = bpy.context.scene
    _look["mine"] = True
    for k in films(scene):
        if k.get(SHEET) is not None:
            k[SHEET].update_tag()
    if fusion_tranches._view:
        fusion_vue.refresh(scene)


def _finer():
    _look["go"] = True
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                a.tag_redraw()


def _seen():
    """À la fin d'un dessin de la vue : refait les images filmées si besoin, vite, puis finement dès que rien ne bouge"""
    c = bpy.context
    scene, sp = c.scene, c.space_data
    if _busy[0] or not in_comp(scene) or sp is None or sp.type != "VIEW_3D" or sp.shading.type not in {"MATERIAL", "RENDERED"} or sp.local_view or bpy.app.is_job_running("RENDER"):
        return
    _bin.clear()
    K = [k for k in films(scene) if k.get(SHEET) is not None]
    if not K:
        if any(SHOT in t and not t.name.startswith(TEMP) for t in bpy.data.scenes):
            fusion_vue._later(_prepare)
        return
    if _look.get("scene") != scene.name:
        _look.update(scene=scene.name, stale=True, fine=False)
    region = next(r for r in c.area.regions if r.type == "WINDOW")
    sizes = {k: _size(k, scene, (region, sp)) for k in K}
    if _look.get("area") != c.area.as_pointer():        # deux vues ouvertes : la plus grande des deux tailles sert aux deux
        old = _look["size"]
        sizes = {k: max(v, old.get(k.name, v)) if _look.get("area") else v for k, v in sizes.items()}
    play = any(w.screen.is_animation_playing for w in c.window_manager.windows)
    if not _look["stale"] and any(tuple(picture(k[SHEET]).size) != sizes[k] for k in K):
        _look.update(stale=True)
    if not _look["stale"] and (_look["fine"] or play):
        return
    if _look["stale"] and not ready(scene, K, sizes):
        _look["size"] = {k.name: v for k, v in sizes.items()}
        return fusion_vue._later(_prepare)
    first = _look["stale"]
    if not first and not _look.pop("go", False):
        return fusion_vue._later(_finer, .15)
    _busy[0], blend = True, gpu.state.blend_get()
    try:
        S = shots()
        _look.update(stale=False, fine=not first, area=c.area.as_pointer())
        for k in K:
            t = S[k]
            if t.camera is not None:
                expose(t, picture(k[SHEET]), sp, region, 1 if first else t.eevee.taa_samples or 16)
        fusion_vue._later(_shown)
    except Exception:                                   # jamais d'erreur en boucle dans la vue
        traceback.print_exc()
        _look.update(stale=False, fine=True)
    finally:
        _busy[0] = False
        gpu.state.blend_set(blend)


# ---------------------------------------------------------------- veille
@bpy.app.handlers.persistent
def _watch(scene, dg=None):
    """L'origine est retouchée dans une autre fenêtre"""
    if not bpy.app.background and dg is not None and _look.get("scene") and not apercu_cles.en_sourdine() and hasattr(scene, "objects") and not backstage(scene) and scene.name != _look["scene"] and any(u.is_updated_geometry or u.is_updated_transform or u.is_updated_shading for u in dg.updates):
        refresh()


@bpy.app.handlers.persistent
def _frame(scene, *_a):
    if not bpy.app.background and not backstage(scene) and in_comp(scene) and any(SHOT in t for t in bpy.data.scenes) and not bpy.app.is_job_running("RENDER"):
        _wind(scene)
        if not apercu_cles.en_sourdine():               # l'aperçu change d'image pour lui-même, et remet tout en place (film_apercu.py)
            refresh()


@bpy.app.handlers.persistent
def _undone(*_a):
    _bin.append(_look["tex"])                           # la carte graphique ne se libère que pendant un dessin
    _look.clear()
    _look.update(stale=True, fine=False, size={}, tex={})


@bpy.app.handlers.persistent
def _saving(*_a):
    for t in [t for t in bpy.data.scenes if SHOT in t and not t.name.startswith(TEMP)]:
        _jette(t)                                      # la vue la refait quand elle en a besoin
    _look.update(stale=True, fine=False)


HOOKS = (("depsgraph_update_post", _watch), ("frame_change_post", _frame), ("undo_post", _undone), ("redo_post", _undone), ("load_post", _undone))
_handle = None


def register():
    global _handle
    filmed.stale.append(refresh)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    bpy.app.handlers.save_pre.insert(0, _saving)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_seen, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    filmed.stale.clear()
    for h, f in (*HOOKS, ("save_pre", _saving)):
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    _look.update(tex={})
