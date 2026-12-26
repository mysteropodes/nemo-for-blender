"""La pelure réglée dessin par dessin : chaque dessin voisin en une couleur, à la hauteur de sa barre. Blender n'a qu'une opacité pour tous ses fantômes : ceux-ci sont dessinés par le kit, derrière le dessin du moment.
Un dessin est d'abord peint seul, sans transparence, dans une image à part : deux traits qui se croisent n'y foncent pas. Rien n'entre dans le projet."""
import math
import bpy
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon
from . import anim2d, brosse_texture, cells, pelure, pelure_calage, planche, viewer
from .index import STEP
from .reperes import in_comp

ROUND, KEEP, FILL = 10, 120, .45                        # côtés d'un bout rond ; dessins gardés prêts ; force d'un aplat : le trait posé dessus reste lisible
_handle, _kept, _off, _paint, _veil = None, {}, [None], None, None      # _kept : {(dessins du calque, image clé): (triangles, coins, plat ?)}


# ---------------------------------------------------------------- un dessin en triangles
def stroke(P, R, closed):
    """Un trait et son épaisseur : une bande par bout, un rond à chaque extrémité et à chaque coude"""
    P, R = np.asarray(P, float), np.asarray(R, float)
    if closed and len(P) > 2:
        P, R = np.r_[P, P[:1]], np.r_[R, R[:1]]
    far = np.r_[True, np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1) > 1e-7]
    P, R, out = P[far], R[far], []
    bend = np.ones(len(P), bool)
    if len(P) > 1:
        d = np.diff(P[:, :2], axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        side = np.c_[-d[:, 1], d[:, 0], np.zeros(len(d))]
        a, b, c, e = P[:-1] + side * R[:-1, None], P[:-1] - side * R[:-1, None], P[1:] - side * R[1:, None], P[1:] + side * R[1:, None]
        out.append(np.stack([a, b, c, a, c, e], 1).reshape(-1, 3))
        bend[1:-1] = (d[1:] * d[:-1]).sum(1) < .995
    t = np.arange(ROUND + 1) * 2 * math.pi / ROUND
    rim = np.c_[np.cos(t), np.sin(t), t * 0]
    C, r = P[bend][:, None], R[bend][:, None, None]
    ring = C + rim[None] * r
    out.append(np.stack([np.broadcast_to(C, ring[:, 1:].shape), ring[:, :-1], ring[:, 1:]], 2).reshape(-1, 3))
    return np.concatenate(out)


def fill(loops):
    """Un aplat, trous compris"""
    L = [np.asarray(q, float) for q in loops if len(q) > 2]
    if not L:
        return np.zeros((0, 3))
    T = tessellate_polygon([[Vector(p) for p in q] for q in L])
    return np.concatenate(L)[np.asarray(T, int).reshape(-1)]


def shape(o, f):
    """(triangles, force de chacun) du dessin affiché à l'image f, de dessous à dessus"""
    P, V = [np.zeros((0, 3))], [np.zeros(0)]
    for q in planche.shapes(o, planche.drawn_at(o, f)):
        t = fill(q[1]) if q[0] == "FILL" else stroke(*q[1:4])
        P.append(t)
        V.append(np.full(len(t), q[-1][3] * (FILL if q[0] == "FILL" else 1)))
    return np.concatenate(P).astype(np.float32), np.concatenate(V).astype(np.float32)


def ready(o, f):
    k = o.data.name_full, f
    if k not in _kept:
        if len(_kept) >= KEEP:
            _kept.clear()
        P, V = shape(o, f)
        if not len(P):
            _kept[k] = None
        else:
            lo, hi = P.min(0), P.max(0)
            m = .02 * float((hi - lo).max()) + 1e-3
            flat = float(hi[2] - lo[2]) < 1e-3
            _kept[k] = batch_for_shader(_paint, "TRIS", {"pos": P, "force": V}), (lo[0] - m, lo[1] - m, hi[0] + m, hi[1] + m, (lo[2] + hi[2]) / 2), flat
    return _kept[k]


# ---------------------------------------------------------------- la carte graphique
def _shaders():
    """(peindre un dessin, le poser dans la vue à sa couleur)"""
    i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("ak_pelure_force")
    s.smooth("FLOAT", "v_force")
    i.push_constant("MAT4", "ModelViewProjectionMatrix")
    i.vertex_in(0, "VEC3", "pos")
    i.vertex_in(1, "FLOAT", "force")
    i.vertex_out(s)
    i.fragment_out(0, "VEC4", "fragColor")
    i.vertex_source("void main(){ v_force=force; gl_Position=ModelViewProjectionMatrix*vec4(pos,1.0); }")
    i.fragment_source("void main(){ fragColor=vec4(v_force); }")
    j, t = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("ak_pelure_place")
    t.smooth("VEC4", "v_at")
    j.push_constant("MAT4", "ModelViewProjectionMatrix")
    j.push_constant("VEC4", "color")
    j.sampler(0, "FLOAT_2D", "image")
    j.vertex_in(0, "VEC3", "pos")
    j.vertex_out(t)
    j.fragment_out(0, "VEC4", "fragColor")
    j.vertex_source("void main(){ v_at=ModelViewProjectionMatrix*vec4(pos,1.0); gl_Position=v_at; }")
    j.fragment_source("void main(){ float a=texture(image,v_at.xy/v_at.w*0.5+0.5).r*color.a; if(a<0.002) discard; fragColor=vec4(color.rgb,a); }")
    return gpu.shader.create_from_info(i), gpu.shader.create_from_info(j)


def canvas(w, h):
    """L'image à part : deux fois plus fine que l'écran, ce qui lisse les bords"""
    k = 2 if max(w, h) * 2 <= min(8192, gpu.capabilities.max_texture_size_get()) else 1
    if _off[0] is None or (_off[0].width, _off[0].height) != (w * k, h * k):
        if _off[0]:
            _off[0].free()
        _off[0] = gpu.types.GPUOffScreen(w * k, h * k)
    return _off[0]


def shown(context):
    """Les calques dont on voit cette pelure"""
    s, v = context.scene, context.space_data.overlay
    if not (in_comp(s) and s.ak_2d and s.ak_onion and s.ak_onion_hand and v.show_overlays) or s.ak_onion_line or context.screen.is_animation_playing or anim2d.reading() or viewer._busy:
        return []
    act = context.view_layer.objects.active
    return [o for o in ([act] if v.use_gpencil_onion_skin_active_object else s.objects) if anim2d.drawn(o) and not brosse_texture.montre(o) and "ak_couleur" not in o and o.visible_get()]


def around(s, o):
    return pelure.weights(anim2d.keys(o), s.frame_current, s.ak_onion_in, s.ak_onion_out, s.ak_onion_bars_in, s.ak_onion_bars_out, s.ak_onion_by, s.ak_onion_keys, s.ak_onion_loop)


def _draw():
    global _paint, _veil
    c = bpy.context
    if c.region_data is None or not hasattr(c.scene, "ak_onion_hand"):
        return
    L = shown(c)
    if not L:
        return
    if _paint is None:
        _paint, _veil = _shaders()
    r, view = c.region, c.region_data
    back = view.view_matrix.inverted().col[2].xyz.normalized() * -.4 * STEP       # un rien derrière le dessin du moment, devant le calque du dessous
    for o in L:
        for f, side, a in reversed(around(c.scene, o)):  # le plus proche par-dessus
            q = ready(o, f)
            if q:
                at = pelure_calage.matrix(c.scene, o, side)
                one(q, view, view.view_matrix @ at, view.view_matrix @ Matrix.Translation(back) @ at, (r.width, r.height), (*(((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92 for v in cells.ink(c.scene, side)), a))


def one(q, view, at, behind, size, color):
    batch, (x0, y0, x1, y1, z), flat = q
    off = canvas(*size)
    with off.bind():
        gpu.state.active_framebuffer_get().clear(color=(0, 0, 0, 0))
        gpu.state.blend_set("NONE")
        gpu.state.depth_test_set("NONE")
        with gpu.matrix.push_pop_projection(), gpu.matrix.push_pop():
            gpu.matrix.load_projection_matrix(view.window_matrix)
            gpu.matrix.load_matrix(at)
            batch.draw(_paint)
    gpu.state.blend_set("ALPHA")
    gpu.state.depth_test_set("LESS_EQUAL" if flat else "NONE")
    with gpu.matrix.push_pop_projection(), gpu.matrix.push_pop():
        gpu.matrix.load_projection_matrix(view.window_matrix if flat else Matrix.Identity(4))
        gpu.matrix.load_matrix(behind if flat else Matrix.Identity(4))
        P = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)] if flat else [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]
        _veil.bind()
        _veil.uniform_sampler("image", off.texture_color)
        _veil.uniform_float("color", color)
        batch_for_shader(_veil, "TRIS", {"pos": P}, indices=[(0, 1, 2), (0, 2, 3)]).draw(_veil)
    gpu.state.depth_test_set("NONE")
    gpu.state.blend_set("NONE")


# ---------------------------------------------------------------- suivre le dessin
@bpy.app.handlers.persistent
def _moved(_scene, deps=None, *_a):
    if _kept and (deps is None or any(isinstance(u.id, bpy.types.GreasePencil) for u in deps.updates)):
        _kept.clear()


@bpy.app.handlers.persistent
def _gone(*_a):
    _kept.clear()


HOOKS = (("depsgraph_update_post", _moved), ("undo_post", _gone), ("redo_post", _gone), ("load_post", _gone))


def register():
    global _handle
    if bpy.app.background:
        return
    _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_VIEW")
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    global _handle
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
        for h, f in HOOKS:
            getattr(bpy.app.handlers, h).remove(f)
    _kept.clear()
    if _off[0]:
        _off[0].free()
        _off[0] = None
