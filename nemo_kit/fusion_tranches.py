"""Les modes de fusion d'After, dans la vue : dessiner une tranche de la pile, et fondre deux images par la carte graphique"""
import math
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix
from . import fusion_modes as modes
from .fusion_ordre import EXACT, level
from .ombres import sans


# ---------------------------------------------------------------- la vue
_shaders, _pool, _view = {}, [], {}
VERT = "void main() { gl_Position = vec4(pos, 0.0, 1.0); }"
READ = "ivec2 t = ivec2(gl_FragCoord.xy); vec4 qa = texelFetch(da, t, 0); vec4 qs = texelFetch(ds, t, 0); vec3 A = qa.rgb; float a = qa.a; vec3 S = qs.rgb; float c = qs.a; vec3 p = vec3(floor((gl_FragCoord.xy - org.xy) / org.z), 0.0);\n"
OVER = "vec3 R = S + A * (1.0 - c); float O = c + a * (1.0 - c);"
SHOW = "vec3 R = S + bg.rgb * (bg.a * (1.0 - c)); float O = c + bg.a * (1.0 - c); R /= max(O, 0.00001);"      # l'image de l'écran n'est pas multipliée par sa transparence


BACK = "vec3 R = S + bg.rgb * (bg.a * (1.0 - c)); float O = c + bg.a * (1.0 - c);"
TEL = "vec3 R = S; float O = c;"                        # l'image d'une feuille : la matière divise elle-même la couleur par la transparence
DIM = "vec3 R = S * bg.a; float O = c * bg.a;"
ONE = {"SHOW": SHOW, "BACK": BACK, "DIM": DIM, "TEL": TEL}          # ceux qui ne lisent qu'une image


def _shader(mode):
    if mode not in _shaders:
        fn, body = ("", ONE.get(mode, OVER)) if mode is None or mode in ONE else modes.glsl(mode)
        i = gpu.types.GPUShaderCreateInfo()
        i.sampler(0, "FLOAT_2D", "da")
        i.sampler(1, "FLOAT_2D", "ds")
        i.push_constant("VEC3", "org")
        if mode in ONE:
            i.push_constant("VEC4", "bg")
        i.vertex_in(0, "VEC2", "pos")
        i.fragment_out(0, "VEC4", "ak_out")
        i.vertex_source(VERT)
        i.fragment_source(fn + "\nvoid main() { " + READ + body + "\nak_out = vec4(R, O); }")
        _shaders[mode] = gpu.shader.create_from_info(i)
    return _shaders[mode]


def _pass(mode, below, top, org, bg=None):
    sh = _shader(mode)
    gpu.state.blend_set("NONE")
    # un réglage qui ne sert pas à ce mode : les pilotes OpenGL et Vulkan l'enlèvent, et Blender refuse alors de le remplir. Metal le garde.
    sh.uniform_sampler("ds", top)
    if mode not in ONE:                                 # « da » en dernier : sous OpenGL, Blender 5.3 règle la première image du programme quelle que soit celle qu'on nomme
        sh.uniform_sampler("da", below)
    try:
        sh.uniform_float("org", org)
    except ValueError:
        pass
    if bg:
        sh.uniform_float("bg", bg)
    batch_for_shader(sh, "TRI_STRIP", {"pos": [(-1, -1), (1, -1), (-1, 1), (1, 1)]}).draw(sh)


def _take(size):
    for i, f in enumerate(_pool):
        if (f.width, f.height) == size:
            return _pool.pop(i)
    _pool.clear()
    return gpu.types.GPUOffScreen(*size, format="RGBA16F")


def _slab(m, eye, lo, hi):
    """La projection de la vue, coupée entre deux hauteurs de la pile"""
    n, f = max(eye - hi, 1.0), max(eye - lo, 1.01)      # l'écran, plus près que 1, n'est jamais dans une tranche
    q = m.copy()
    q[2] = (0, 0, -2 / (f - n), -(f + n) / (f - n)) if m[3][3] else (0, 0, -(f + n) / (f - n), -2 * f * n / (f - n))
    return q


def _slice(scene, at, lo, hi, samples, clear, off, cut):
    """Une tranche seule. Les réglages ne changent que dans la copie de travail de Blender : rien ne passe dans le projet"""
    w, _a, reg, sp = at
    dg = w.view_layer.depsgraph
    s, view = scene.evaluated_get(dg), _view["eye"]
    s[EXACT] = 1.0                                      # les calques d'un bloc laissent son opacité à l'image entière
    keep = s.render.film_transparent, s.eevee.taa_samples, sp.overlay.show_overlays, sp.shading.use_compositor
    away, proj = [], _view["proj"]
    if cut:
        proj = _slab(proj, view.inverted().translation.z * cut, lo, hi)
    else:                                               # vue de biais : les autres calques sont écartés, le temps de cette tranche
        _view["turn"] = _view.get("turn", 0) % 99 + 1   # le fond change à chaque fois : à projection égale, Blender garderait l'image d'une autre tranche
        proj = _slab(proj, 0, -1000 - _view["turn"], -1)                # et l'écran, plus près que 1, reste dehors
        for o in _view["objs"]:
            if not lo <= level(o) < hi:
                e = o.evaluated_get(dg)
                away.append((e, e.matrix_world.copy()))
    try:
        s.render.film_transparent, s.eevee.taa_samples = clear, samples
        if keep[2]:
            sp.overlay.show_overlays = False
        if keep[3] != "DISABLED":
            sp.shading.use_compositor = "DISABLED"
        for e, m in away:
            e.matrix_world = Matrix.Translation((0, 0, -1e6)) @ m
        with sans(scene, s):
            off.draw_view3d(scene, w.view_layer, sp, reg, view, proj, do_color_management=False, draw_background=False)
    finally:
        for e, m in away:
            e.matrix_world = m
        s[EXACT] = 0.0
        s.render.film_transparent, s.eevee.taa_samples = keep[:2]
        if keep[2]:
            sp.overlay.show_overlays = True
        if keep[3] != "DISABLED":
            sp.shading.use_compositor = keep[3]


def pile(prog, size, org, coupe, effet, opacite, fond=(0, 0, 0, 0)):
    """Déroule la pile (fusion_ordre.program), une étape à la fois → la toile de l'image entière, à lire tout de suite.
    coupe(étape, son rang, toile) dessine une tranche ; effet(calque, toile lue, toile écrite) ; opacite(contrôle) : de 0 à 100 ; fond : ce qu'un calque d'effets à la racine voit derrière tout"""
    stack, cur, mine = [], None, []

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
        for i, op in enumerate(prog):
            if op == "(":
                stack.append(cur)
                cur = None
                continue
            if op[0] == "fx":
                low, new = cur or empty(), take()
                with new.bind():
                    _pass("BACK", low.texture_color, low.texture_color, org, fond if op[2] else (*fond[:3], 0.0))
                give(low)
                cur = take()
                effet(op[1], new, cur)
                give(new)
                yield False
                continue
            if op[0] == "dim":
                low, new = cur or empty(), take()
                with new.bind():
                    _pass("DIM", low.texture_color, low.texture_color, org, (0, 0, 0, math.prod(max(0.0, min(1.0, opacite(k) / 100)) for k in op[1])))
                give(low)
                cur = new
                continue
            if op[0] == ")":
                top, cur, mode = cur, stack.pop(), op[1]
            else:
                top, mode = take(), None if isinstance(op[2], tuple) else op[2]
                coupe(op, i, top)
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
        return cur
    finally:
        _pool.extend(mine)
