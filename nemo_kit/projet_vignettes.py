"""Les vignettes du panneau Projet : l'image d'un fichier, d'une compo, la forme d'onde d'un son.
Celles des fichiers se lisent une à la fois, pendant un temps mort. Celles des compos se prennent pendant un dessin de la vue, une à la fois, quand rien ne bouge."""
import os
import time
from contextlib import nullcontext
import bpy
import bpy.utils.previews
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
from gpu_extras.presets import draw_texture_2d
from mathutils import Matrix
from . import a_leur_place, apercu_cles, reperes, sound
from .comp import comp_camera

WIDE, KEEP, REST = 320, 400, 1.2                        # largeur d'une vignette de compo ; combien on en garde ; secondes de calme avant d'en reprendre une
_tex = {}                                               # clé de l'élément → (texture, largeur, hauteur)
_asked, _todo, _ready = set(), [], {}                   # fichiers demandés ; à lire ; lus : clé → (points, largeur, hauteur), ou None
_previews = None
_comp = {"stale": set(), "ready": "", "moved": 0.0, "want": set(), "off": {}}
_shader = None


# ---------------------------------------------------------------- dessiner
def _get():
    global _shader
    if _shader is None:
        i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("ak_vignette")
        s.smooth("VEC2", "v_uv")
        s.smooth("VEC2", "v_loc")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        i.push_constant("VEC2", "demi")
        i.push_constant("FLOAT", "rayon")
        i.push_constant("FLOAT", "force")
        i.push_constant("FLOAT", "lineaire")            # 1 : dans un éditeur qui réencode les couleurs, comme la vue
        i.sampler(0, "FLOAT_2D", "image")
        i.vertex_in(0, "VEC2", "pos")
        i.vertex_in(1, "VEC2", "uv")
        i.vertex_in(2, "VEC2", "loc")
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "fragColor")
        i.vertex_source("void main(){ v_uv=uv; v_loc=loc; gl_Position=ModelViewProjectionMatrix*vec4(pos,0.0,1.0); }")
        # une petite vignette tirée d'une grande image : 16 prises par point, sinon elle scintille
        i.fragment_source("void main(){ vec2 dx=dFdx(v_uv), dy=dFdy(v_uv); vec4 c=vec4(0.0);"
                          " for(int a=0;a<4;a++) for(int b=0;b<4;b++){ vec4 t=texture(image, v_uv+dx*((float(a)+0.5)/4.0-0.5)+dy*((float(b)+0.5)/4.0-0.5)); c+=vec4(t.rgb*t.a,t.a); }"
                          " c/=16.0; if(c.a>0.0) c.rgb/=c.a; vec2 q=abs(v_loc)-demi+rayon; float d=min(max(q.x,q.y),0.0)+length(max(q,vec2(0.0)))-rayon;"
                          " vec3 l=mix(c.rgb/12.92,pow((c.rgb+0.055)/1.055,vec3(2.4)),step(vec3(0.04045),c.rgb));"
                          " fragColor=vec4(mix(c.rgb,l,lineaire),c.a*force*clamp(0.5-d,0.0,1.0)); }")
        _shader = gpu.shader.create_from_info(i)
    return _shader


def draw(t, x0, y0, x1, y1, r=0, fill=False, force=1.0):
    """Une vignette dans son cadre : tout entière, ou (fill) recadrée pour le remplir → le cadre vraiment couvert"""
    tex, w, h = t
    a, b, w0, h0 = 0.0, 0.0, x1 - x0, y1 - y0
    k, z = w / h, w0 / h0
    if fill:
        a, b = (.5 - z / k / 2, 0.0) if k > z else (0.0, .5 - k / z / 2)
    elif k > z:
        y0, y1 = (y0 + y1 - w0 / k) / 2, (y0 + y1 + w0 / k) / 2
    else:
        x0, x1 = (x0 + x1 - h0 * k) / 2, (x0 + x1 + h0 * k) / 2
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    sh = _get()
    gpu.state.blend_set("ALPHA")
    sh.bind()
    sh.uniform_sampler("image", tex)
    sh.uniform_float("demi", (hx, hy))
    sh.uniform_float("rayon", min(r, hx, hy))
    sh.uniform_float("force", force)
    sh.uniform_float("lineaire", 0.0)
    batch_for_shader(sh, "TRI_FAN", {"pos": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "uv": [(a, b), (1 - a, b), (1 - a, 1 - b), (a, 1 - b)],
                                     "loc": [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]}).draw(sh)
    return x0, y0, x1, y1


def wave(p, path, x0, y0, x1, y1, color, step):
    """Un son : des barres, de la plus faible à la plus forte. Faux tant qu'il n'est pas lu"""
    q = sound.peaks(path)
    if not q or not len(q[1]):
        return False
    d, n = q[1], max(3, int((x1 - x0) / step))
    top, cy, h = float(d.max()) or 1.0, (y0 + y1) / 2, (y1 - y0) / 2
    for k in range(n):
        i, j = int(k * len(d) / n), int((k + 1) * len(d) / n)
        v = max(.08, float(d[i:max(j, i + 1)].max()) / top) * h
        p.rect(x0 + k * step, cy - v, x0 + (k + .62) * step, cy + v, color, step * .3)
    return True


# ---------------------------------------------------------------- les fichiers
def _embarquee(i):
    """Une image rangée dans le projet, sans fichier : ses points, un sur quelques-uns"""
    w, h = i.size
    if not w or not h or w * h > 4096 * 4096:
        return None
    k = max(1, max(w, h) // 256)
    A = np.empty(w * h * 4, np.float32)
    i.pixels.foreach_get(A)
    A = A.reshape(h, w, 4)[::k, ::k].copy()
    return A, A.shape[1], A.shape[0]


def _lit(x):
    """Les points de l'aperçu d'un fichier → (tableau, largeur, hauteur), None s'il n'y en a pas"""
    i = next((i for i in x.ids if isinstance(i, bpy.types.Image)), None)
    if not os.path.exists(x.path):
        return _embarquee(i) if i is not None else None
    _previews.pop(x.path, None)
    v = _previews.load(x.path, x.path, "MOVIE" if x.kind == "MOVIE" else "IMAGE")
    w, h = v.image_size
    if not w or not h:
        return None
    A = np.empty(w * h * 4, np.float32)
    v.image_pixels_float.foreach_get(A)
    _previews.pop(x.path, None)
    return A, w, h


def _load():
    """Lit un aperçu à la fois : une vidéo ou une photo lourde prend un instant"""
    if _busy():
        return .4
    while _todo:
        x = _todo.pop(0)
        try:
            _ready[x.key] = _lit(x)
        except (ReferenceError, RuntimeError, OSError, KeyError, ValueError):
            _ready[x.key] = None
        _told()
        return .01 if _todo else None


def _file(x):
    """L'aperçu d'un fichier : demandé la première fois, là un peu plus tard"""
    if x.key not in _ready:
        if x.key not in _asked and not bpy.app.background:
            _asked.add(x.key)
            _todo.append(x)
            if not bpy.app.timers.is_registered(_load):
                bpy.app.timers.register(_load, first_interval=.02)
        return None
    q = _ready[x.key]
    if q is None:
        return None
    A, w, h = q
    _ready[x.key] = None                                # la carte graphique en a sa copie
    return gpu.types.GPUTexture((w, h), format="RGBA8", data=gpu.types.Buffer("FLOAT", w * h * 4, A.ravel())), w, h


def of(x):
    """La vignette d'un élément, None s'il n'en a pas encore. Seulement pendant un dessin"""
    t = _tex.get(x.key)
    if x.kind == "COMP":
        _comp["want"].add(x.key)
        if t is None or x.key in _comp["stale"]:
            later()
    elif t is None and x.kind in {"IMAGE", "MOVIE", "SEQUENCE"}:
        t = _file(x)
        if t:
            keep(x.key, t)
    return t


def keep(key, t):
    if len(_tex) > KEEP:
        for k in list(_tex)[:KEEP // 4]:
            forget(k)
    _tex[key] = t


def forget(key=None):
    """Oublie une vignette, ou toutes"""
    for d in (_tex, _ready, _comp["off"]):
        d.clear() if key is None else d.pop(key, None)
    _asked.clear() if key is None else _asked.discard(key)
    if key is None:
        _comp["stale"].clear()
        _todo.clear()


# ---------------------------------------------------------------- les compos
def moved(scene):
    """La compo ouverte vient de changer"""
    if scene.get("ak_compo"):
        _comp["stale"].add("C:" + scene.name)
    _comp["moved"] = time.monotonic()


def _busy():
    from .units import gesture
    return gesture() or bpy.app.is_job_running("RENDER") or any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows)


def _tick():
    """Au calme : prépare une compo dont la vignette manque ou a vieilli, puis laisse le prochain dessin de la vue la prendre"""
    todo = [k for k in _comp["want"] if k not in _tex or k in _comp["stale"]]
    _comp["want"].clear()
    if not todo:
        return None
    if _busy() or time.monotonic() - _comp["moved"] < REST:
        _comp["want"].update(todo)
        return .4
    s = bpy.data.scenes.get(todo[0][2:])
    if s is not None and comp_camera(s) is not None and s.view_layers:
        L = a_leur_place.avant(s)
        ouverte = any(w.scene == s for w in bpy.context.window_manager.windows)
        with nullcontext() if ouverte else apercu_cles.muet():      # Blender signale ce qu'il refait pour elle. La compo ouverte n'a pas bougé, et ce qu'elles partagent lui est signalé à part. Mais si c'est elle, ce qu'on vient d'y changer doit se savoir
            s.view_layers[0].update()
            a_leur_place.apres(L)
        _comp["ready"] = todo[0]
        for a in reperes.partout(bpy.context):
            if a.type == "VIEW_3D":
                a.tag_redraw()
    _comp["want"].update(todo[1:])
    return .3 if todo[1:] else None


def later():
    if not bpy.app.background and not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=.4)


def pris(s, sp, region, wide=WIDE, off=None):
    """Dessine une compo telle que sa caméra la voit, à l'image où elle est → l'image, sur la carte graphique ; None sans caméra"""
    cam = comp_camera(s)
    if cam is None:
        return None
    r, vl, show = s.render, s.view_layers[0], sp.overlay.show_overlays
    w, h = r.resolution_x * r.pixel_aspect_x, r.resolution_y * r.pixel_aspect_y
    z = wide / max(w, h)
    size = max(8, round(w * z)), max(8, round(h * z))
    dg = vl.depsgraph
    cam = cam.evaluated_get(dg)
    view, proj = cam.matrix_world.normalized().inverted(), cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y, scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
    if off is None or (off.width, off.height) != size:
        off = gpu.types.GPUOffScreen(*size, format="RGBA8")
    try:
        sp.overlay.show_overlays = False
        off.draw_view3d(s, vl, sp, region, view, proj, do_color_management=True, draw_background=False)
    finally:
        sp.overlay.show_overlays = show
    return off


def _copie(off):
    """La même image, sans ce que Blender garde pour redessiner une vue"""
    q = gpu.types.GPUOffScreen(off.width, off.height, format="RGBA8")
    with q.bind(), gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
        gpu.matrix.load_matrix(Matrix.Identity(4))
        gpu.matrix.load_projection_matrix(Matrix.Identity(4))
        gpu.state.blend_set("NONE")
        draw_texture_2d(off.texture_color, (-1, -1), 2, 2)
    return q.texture_color


def _take():
    """À la fin d'un dessin de la vue : la vignette de la compo préparée"""
    key, sp = _comp["ready"], bpy.context.space_data
    if not key or sp is None or sp.type != "VIEW_3D" or sp.shading.type not in {"MATERIAL", "RENDERED"} or _busy():
        return
    _comp["ready"] = ""
    s = bpy.data.scenes.get(key[2:])
    off = pris(s, sp, bpy.context.region, off=_comp["off"].get(key)) if s else None
    if off is None:
        return
    _comp["off"] = {key: off}                           # une seule à la fois : Blender garde pour chacune de quoi dessiner toute une vue, un demi-gigaoctet
    keep(key, (_copie(off), off.width, off.height))
    _comp["stale"].discard(key)
    bpy.app.timers.register(_told, first_interval=.01)


def _told():
    for a in reperes.partout(bpy.context):
        if a.type == "NLA_EDITOR":
            a.tag_redraw()


_handle = None


def register():
    global _handle, _previews
    _previews = bpy.utils.previews.new()
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_take, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle, _shader, _previews
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
    _handle = _shader = None
    for f in (_tick, _told, _load):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
    forget()
    if _previews is not None:
        bpy.utils.previews.remove(_previews)
        _previews = None
    _comp.update(ready="", want=set())
