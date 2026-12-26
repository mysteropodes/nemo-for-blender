"""La pelure en contour seul : les dessins voisins en lignes fines, sans épaisseur ni aplat, pour voir où passe le trait.
Blender ne sait montrer ses fantômes que pleins : ceux-ci sont dessinés par-dessus la vue. Rien n'entre dans le projet."""
import bpy
import gpu
import numpy as np
from bpy.props import BoolProperty
from gpu_extras.batch import batch_for_shader
from . import anim2d, brosse_texture, cells, pelure, pelure_calage, pelure_pleine, planche
from .reperes import T, in_comp

_handle, _kept, _shader = None, {}, None               # _kept : {(dessins du calque, image clé): lignes prêtes à dessiner}


def lines(o, f):
    """Les lignes du dessin affiché à l'image f, deux points par bout. Un dessin fait d'aplats seulement montre leur bord"""
    L = planche.shapes(o, planche.drawn_at(o, f))
    P = [(q[1], q[3]) for q in L if q[0] == "LINE"] or [(p, True) for q in L if q[0] == "FILL" for p in q[1]]
    out = []
    for p, closed in P:
        p = np.asarray(p, np.float32)
        if closed and len(p) > 2:
            p = np.r_[p, p[:1]]
        if len(p) > 1:
            out.append(np.stack([p[:-1], p[1:]], 1).reshape(-1, 3))
    return np.concatenate(out) if out else np.zeros((0, 3), np.float32)


def batch(o, f):
    k = o.data.name_full, f
    if k not in _kept:
        if len(_kept) > 300:
            _kept.clear()
        P = lines(o, f)
        _kept[k] = batch_for_shader(_shader, "LINES", {"pos": P}) if len(P) else None
    return _kept[k]


def shown(context):
    """Les calques dont on voit la pelure"""
    s, v = context.scene, context.space_data.overlay
    if not (in_comp(s) and s.ak_2d and s.ak_onion and v.show_overlays) or context.screen.is_animation_playing or anim2d.reading():
        return []
    act = context.view_layer.objects.active
    return [o for o in ([act] if v.use_gpencil_onion_skin_active_object else s.objects) if anim2d.drawn(o) and (s.ak_onion_line or brosse_texture.montre(o)) and "ak_couleur" not in o and o.visible_get()]


def strengths(s, o):
    """[(image clé, côté, opacité)] : la hauteur de chaque barre, ou le dégradé régulier. Un trait fin se voit moins qu'un dessin plein : son opacité est relevée"""
    n = s.ak_onion_in, s.ak_onion_out
    if s.ak_onion_hand:
        return [(f, side, a ** .5) for f, side, a in pelure_pleine.around(s, o)]
    return [(f, side, s.ak_onion_opacity ** .5 * (1 - .65 * rank / max(n[side == "OUT"], 1))) for f, side, rank in pelure.around(anim2d.keys(o), s.frame_current, *n, s.ak_onion_by, s.ak_onion_keys, s.ak_onion_loop)]


def _draw():
    global _shader
    c = bpy.context
    if c.region_data is None or not hasattr(c.scene, "ak_onion_line"):
        return
    L = shown(c)
    if not L:
        return
    if _shader is None:
        _shader = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    s, r, view = c.scene, c.region, c.region_data
    gpu.state.blend_set("ALPHA")
    with gpu.matrix.push_pop_projection(), gpu.matrix.push_pop():
        gpu.matrix.load_projection_matrix(view.window_matrix)
        for o in L:
            for f, side, alpha in reversed(strengths(s, o)):      # le plus proche par-dessus
                b = batch(o, f)
                if b is None:
                    continue
                gpu.matrix.load_matrix(view.view_matrix @ pelure_calage.matrix(s, o, side))
                _shader.bind()
                _shader.uniform_float("viewportSize", (r.width, r.height))
                _shader.uniform_float("lineWidth", T().px(1.6))
                _shader.uniform_float("color", (*cells.ink(s, side), alpha))
                b.draw(_shader)
    gpu.state.blend_set("NONE")


@bpy.app.handlers.persistent
def _moved(scene, deps=None, *_a):
    if _kept and (deps is None or any(isinstance(u.id, bpy.types.GreasePencil) for u in deps.updates)):
        _kept.clear()


@bpy.app.handlers.persistent
def _gone(*_a):
    _kept.clear()


GONE = ("undo_post", "redo_post", "load_post")


def register():
    global _handle
    bpy.types.Scene.ak_onion_line = BoolProperty(name="Contour seul", description="Montrer les dessins voisins en lignes fines, sans leur épaisseur ni leur couleur. Un calque à texture les montre toujours ainsi", default=False, update=anim2d._changed)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")
        bpy.app.handlers.depsgraph_update_post.append(_moved)
        for h in GONE:
            getattr(bpy.app.handlers, h).append(_gone)


def unregister():
    global _handle
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
        bpy.app.handlers.depsgraph_update_post.remove(_moved)
        for h in GONE:
            getattr(bpy.app.handlers, h).remove(_gone)
    _kept.clear()
    del bpy.types.Scene.ak_onion_line
