"""Les modes de fusion d'After, dans la vue et au rendu.
Une matière de Blender ne sait pas lire l'image qu'elle recouvre. La pile est donc coupée en tranches, du bas vers le haut : chaque calque fondu
est dessiné seul, puis fondu sur tout ce qui est dessous avec la formule de fusion_modes.py. Dans la vue, la carte graphique le fait et montre
le résultat sur un « écran » posé devant la caméra ; au rendu, le compositeur le fait, une scène de passage par tranche.
Un calque d'effets coupe la pile de la même façon : ses effets passent sur ce qui est dessous, et un dossier les garde pour son contenu.
Sans calque fondu ni calque d'effets sous un autre, rien de tout cela n'existe : ni écran, ni calcul."""
import contextlib
import threading
import traceback
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix
from . import folders, fusion_modes as modes, fx_comp, index
from .comp import get_background
from .fx import stack as effects
from .net import Net
from .precomp import LOW
from .units import in_comp

KEY, SCREEN, NAME, TEMP, VIEW, ASIDE, TURN, PACKED = "ak_fusion", "ak_ecran", "Nemo Kit – fusion", "Nemo Kit – tranche ", "ak_vue", "ak_effets", "ak_tour", "ak_montage"
E, UNDER, FAR = .0045, .0065, 1e4                       # demi-épaisseur d'un calque dans la pile (pas de .01) ; l'ombre d'un dossier est à .005 sous lui
MUTE = {"CAMERA", "LIGHT", "ARMATURE", "LATTICE", "SPEAKER", "LIGHT_PROBE"}


# ---------------------------------------------------------------- qui est fondu, et dans quel ordre
def wanted(scene):
    return any(KEY in m for m in bpy.data.materials) or any(KEY in c for c in bpy.data.collections) or bool(cuts(scene))


def cuts(scene):
    """Les calques d'effets qui coupent la pile : ceux qui ont un calque au-dessus d'eux ou qui sont dans un dossier. Les autres restent dans le compositeur de la compo (fx_comp.py)"""
    if not any("ak_adjust" in o for o in scene.objects if o is not None):
        return []
    out, above = [], index.moving(scene)               # l'ordre change en route : tout peut passer dessus un jour

    def walk(nodes, inside):
        nonlocal above
        for n in nodes:
            if n[0] == "COLL":
                walk(n[2], True)
            elif "ak_adjust" in n[1]:
                if (inside or above) and any(s[2] for s in effects(n[1])):
                    out.append(n[1])
            elif n[1].type not in MUTE and (n[1].type != "EMPTY" or n[1].instance_type == "COLLECTION"):
                above = True
    walk(folders.tree(scene), False)
    return out


def special(x):
    """Le mode de fusion d'un calque ou d'un dossier, None s'il est normal"""
    for m in (x,) if isinstance(x, bpy.types.Collection) else (s.material for s in x.material_slots):
        if m and KEY in m and m.ak_mode != "NORMAL":
            return m.ak_mode
    return None


def drawn(scene, on):
    """Objets qui se dessinent"""
    return [o for o in scene.objects if o is not None and o.type not in MUTE and SCREEN not in o and "ak_adjust" not in o and on(o)]


def program(scene, objs, way=1, open_top=False):
    """La pile, du bas vers le haut ; open_top : une dernière tranche, même vide, pour un calque ajouté plus tard au-dessus de tout : (bas, haut, mode ou None). "(" ouvre un dossier composé d'un bloc, (")", mode) le referme. ("fx", calque, sur le fond aussi) : ses effets, sur ce qui est dessous"""
    z = {o: o.matrix_world.translation.z * way for o in objs}
    every, fx = sorted(z.values()), cuts(scene)

    def walk(nodes):
        out, seen, at = [], [], []                      # at : pour chaque nœud, les hauteurs de ce qui s'y dessine
        for n in nodes:
            own = []
            if n[0] == "OBJ" and n[1] in z:
                h, m = z[n[1]], special(n[1])
                own = [h]
                if m:
                    out.append((h - E, h + E, m, None))
            elif n[0] == "COLL":
                kids, own = walk(n[2])
                m = special(n[1])
                box = m or any(k[2] in fx for k in kids if not k[3])         # un calque d'effets n'agit que dans son dossier
                out += [(min(own) - UNDER, max(own) + E, m, kids)] if box and own else [] if box else kids
            at.append(own)
            seen += own
        for i, n in enumerate(nodes):                   # un calque d'effets n'a pas de hauteur à lui : juste au-dessus de son voisin du dessous, sinon juste sous celui du dessus
            if n[1] in fx:
                low, up = next((q for q in at[i + 1:] if q), None), next((q for q in at[:i][::-1] if q), None)
                h = max(v * way for v in low) + .005 if low else min(v * way for v in up) - .0049 if up else 0
                h = (h + (len(nodes) - i) * 1e-6) * way
                out.append((h, h, n[1], None))
        return sorted(out, key=lambda q: q[:2]), seen

    def lay(items, lo, hi, root=False):
        out, at = [], lo

        def fill(b, force=False):
            if force or any(at <= h < b for h in every):
                out.append((at, b, None))
        for a, b, m, kids in items:
            a = max(a, at)
            fill(a, root and m in fx)                   # même sans rien dessous, le fond de la compo prend les effets
            out.extend(["(", *lay(kids, a, b), (")", m)] if kids else [("fx", m, root)] if m in fx else [(a, b, m)])
            at = b
        fill(hi, root and open_top)
        return out
    items = walk(index.arranged(scene))[0]
    return lay(items, -FAR, FAR, True) if items else []


def straight(m):
    """La caméra regarde-t-elle la compo bien en face ? 1 devant, -1 derrière, 0 de biais"""
    return round(m[2][2]) if abs(m[2][2]) > 1 - 1e-9 else 0


def flat(objs):
    return all(abs(o.matrix_world[2][0]) + abs(o.matrix_world[2][1]) < 1e-5 for o in objs)


def plain(scene):
    """Le fond de la compo est une couleur : comme dans After, les calques ne se fondent pas avec elle"""
    return scene.world is None or bool(scene.world.get("ak_fond"))


# ---------------------------------------------------------------- la vue
_shaders, _pool, _view, _trash, _busy = {}, [], {}, [], False
LIVE = bpy.app.version >= (5, 3)                        # en 5.2, changer un réglage dans la copie de travail de la scène (_slice) fait tomber Blender au calcul suivant : la vue reste en Normal, le rendu est juste
VERT = "void main() { gl_Position = vec4(pos, 0.0, 1.0); }"
READ = "ivec2 t = ivec2(gl_FragCoord.xy); vec4 qa = texelFetch(da, t, 0); vec4 qs = texelFetch(ds, t, 0); vec3 A = qa.rgb; float a = qa.a; vec3 S = qs.rgb; float c = qs.a; vec3 p = vec3(floor((gl_FragCoord.xy - org.xy) / org.z), 0.0);\n"
OVER = "vec3 R = S + A * (1.0 - c); float O = c + a * (1.0 - c);"
SHOW = "vec3 R = S + bg.rgb * (bg.a * (1.0 - c)); float O = c + bg.a * (1.0 - c); R /= max(O, 0.00001);"      # l'image de l'écran n'est pas multipliée par sa transparence


BACK = "vec3 R = S + bg.rgb * (bg.a * (1.0 - c)); float O = c + bg.a * (1.0 - c);"


def _shader(mode):
    if mode not in _shaders:
        fn, body = ("", {None: OVER, "SHOW": SHOW, "BACK": BACK}[mode]) if mode in (None, "SHOW", "BACK") else modes.glsl(mode)
        i = gpu.types.GPUShaderCreateInfo()
        i.sampler(0, "FLOAT_2D", "da")
        i.sampler(1, "FLOAT_2D", "ds")
        i.push_constant("VEC3", "org")
        if mode in ("SHOW", "BACK"):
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
    if mode not in ("SHOW", "BACK"):                    # « da » en dernier : sous OpenGL, Blender 5.3 règle la première image du programme quelle que soit celle qu'on nomme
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


def place(scene):
    """(fenêtre, aire, région, vue) où la compo se voit par sa caméra"""
    best = None
    if scene.camera.data.dof.use_dof:                   # l'écran, tout contre la caméra, serait flou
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
    keep = s.render.film_transparent, s.eevee.taa_samples, sp.overlay.show_overlays, sp.shading.use_compositor
    away, proj = [], _view["proj"]
    if cut:
        proj = _slab(proj, view.inverted().translation.z * cut, lo, hi)
    else:                                               # vue de biais : les autres calques sont écartés, le temps de cette tranche
        _view["turn"] = _view.get("turn", 0) % 99 + 1   # le fond change à chaque fois : à projection égale, Blender garderait l'image d'une autre tranche
        proj = _slab(proj, 0, -1000 - _view["turn"], -1)                # et l'écran, plus près que 1, reste dehors
        for o in _view["objs"]:
            if not lo <= o.matrix_world.translation.z < hi:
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
        off.draw_view3d(scene, w.view_layer, sp, reg, view, proj, do_color_management=False, draw_background=False)
    finally:
        for e, m in away:
            e.matrix_world = m
        s.render.film_transparent, s.eevee.taa_samples = keep[:2]
        if keep[2]:
            sp.overlay.show_overlays = True
        if keep[3] != "DISABLED":
            sp.shading.use_compositor = keep[3]


def _size(scene, at):
    """Taille de l'image fondue : celle du cadre à l'écran, au plus celle de la compo"""
    from .viewer import frame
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
            if op[0] == ")":
                top, cur, mode = cur, stack.pop(), op[1]
            else:
                top, mode = take(), op[2]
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


def _find(scene):
    return next((o for o in scene.objects if o is not None and SCREEN in o), None)


def _picture(o):
    return next(n.image for n in o.active_material.node_tree.nodes if n.type == "TEX_IMAGE")


def _fit(scene):
    """Distance de l'écran, son centre et sa demi-taille quand la focale (ou l'échelle) de la caméra vaut 1"""
    d = scene.camera.data
    z, L = d.clip_start * 1.2, [v * d.clip_start * 1.2 / -v.z if d.type != "ORTHO" else v for v in d.view_frame(scene=scene)]
    x, y, k = [v.x for v in L], [v.y for v in L], 1 / d.ortho_scale if d.type == "ORTHO" else d.lens
    return [z, (min(x) + max(x)) / 2, (min(y) + max(y)) / 2, (max(x) - min(x)) * .501 * k, (max(y) - min(y)) * .501 * k, float(d.type == "ORTHO")]


def _ready(scene, o, size):
    """L'écran est-il déjà en place ? Sinon c'est un minuteur qui s'en charge : on ne crée ni ne change rien pendant que Blender calcule la scène"""
    return o is not None and not o.hide_viewport and o.parent == scene.camera and VIEW in scene and tuple(_picture(o).size) == size and all(abs(a - b) < 1e-5 * max(1, abs(b)) for a, b in zip(o[SCREEN], _fit(scene)))


# Les effets d'un calque, dans la vue : une petite scène à part (un plan qui montre l'image, l'arbre du calque), dessinée par le compositeur de la vue. Rien n'est écrit dans la copie de travail de la compo.
def _aside(o):
    return next((s for s in bpy.data.scenes if s.get(ASIDE) == o), None)


def _asides(scene, size, fx):
    """Minuteur : une scène d'effets par calque qui coupe la pile, à jour"""
    zoom = size[0] / scene.render.resolution_x
    for s in [s for s in bpy.data.scenes if ASIDE in s and s[ASIDE] not in fx and (s[ASIDE] is None or s[ASIDE].name in scene.objects)]:
        _drop(s)
    for o in fx:
        s = _aside(o)
        if s is None:
            s = bpy.data.scenes.new(NAME + " " + o.name)
            s[ASIDE], s.world, s.view_settings.view_transform = o, None, "Standard"
            s.render.film_transparent, s.render.use_compositing, s.render.filter_size, s.eevee.taa_samples = True, True, 0.0, 1
            me = bpy.data.meshes.new(NAME)
            me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
            q = bpy.data.objects.new(NAME, me)
            me.materials.append(_shown(lambda net: net.vec("MULTIPLY_ADD", net("ShaderNodeTexCoord").outputs["Object"], (.5, .5, 0), (.5, .5, 0))))
            s.collection.objects.link(q)
            s.compositing_node_group = bpy.data.node_groups.new(NAME, "CompositorNodeTree")
            s.compositing_node_group.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        g, img = s.compositing_node_group, _picture(s.collection.objects[0])
        if tuple(img.size) != size:
            img.scale(*size)
            s.render.resolution_x, s.render.resolution_y = size
        if s.get(TURN) != _turn(o):
            if g.animation_data:
                g.animation_data_clear()
            g.nodes.clear()
            net = Net(g)
            rl = net("CompositorNodeRLayers")
            rl.scene = s
            px = net("ShaderNodeValue")
            px.name = "ak_zoom"
            net("NodeGroupOutput", {0: fx_comp.layer(net, o, [k for k in effects(o) if k[2]], rl.outputs["Image"], scene, True, px.outputs[0])})
            s[TURN] = _turn(o)
        if abs(g.nodes["ak_zoom"].outputs[0].default_value - zoom) > 1e-6:
            g.nodes["ak_zoom"].outputs[0].default_value = zoom
    _follow(scene)


def _turn(o):
    return f"{fx_comp.turn} {o.get('ak_fx')}"


def _drop(s):
    for q in list(s.collection.objects):
        me, m = q.data, q.active_material
        img = _picture(q)
        bpy.data.objects.remove(q)
        bpy.data.meshes.remove(me)
        bpy.data.materials.remove(m)
        bpy.data.images.remove(img)
    g = s.compositing_node_group
    bpy.data.scenes.remove(s)
    if g and not g.users:
        bpy.data.node_groups.remove(g)


def _follow(scene):
    """Les scènes d'effets lisent les réglages du calque à la même image que la compo"""
    for s in bpy.data.scenes:
        if ASIDE in s:
            if s.frame_current != scene.frame_current:
                s.frame_current = scene.frame_current
            s.view_layers[0].update()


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


def _shown(uv):
    """La matière qui montre une image telle quelle, trous compris"""
    m = bpy.data.materials.new(NAME)
    m.surface_render_method = "BLENDED"
    m.node_tree.nodes.clear()
    net = Net(m.node_tree)
    t = net("ShaderNodeTexImage", {0: uv(net)}, interpolation="Closest", extension="EXTEND")
    t.image = bpy.data.images.new(NAME, 8, 8, alpha=True, float_buffer=True)
    t.image.colorspace_settings.name, t.image.alpha_mode = "Linear Rec.709", "PREMUL"
    x = net("ShaderNodeMixShader", {0: t.outputs[1], 1: net("ShaderNodeHoldout").outputs[0], 2: net("ShaderNodeEmission", {0: t.outputs[0]}).outputs[0]})
    net("ShaderNodeOutputMaterial", {0: x.outputs[0]})
    return m


def _window(net):
    w = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeTexCoord").outputs["Window"]}).outputs      # par la caméra, Blender compte ces coordonnées depuis le cadre
    k = net("ShaderNodeAttribute", attribute_type="VIEW_LAYER", attribute_name=VIEW).outputs
    q = net("ShaderNodeSeparateColor", {0: k["Color"]}).outputs
    return net("ShaderNodeCombineXYZ", {0: net.math("MULTIPLY_ADD", w[0], q[0], q[2]), 1: net.math("MULTIPLY_ADD", w[1], q[1], k["Alpha"])}).outputs[0]


def _set(o, size):
    s = _aside(o)
    return s is not None and s.get(TURN) == _turn(o) and tuple(_picture(s.collection.objects[0]).size) == size


def _screen(scene, size):
    """L'écran devant la caméra : un plan qui montre l'image fondue"""
    o = _find(scene)
    if o is None:
        me = bpy.data.meshes.new(NAME)
        me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new(NAME, me)
        o[SCREEN], o[LOW] = [0.0] * 6, 1
        o.hide_render = o.hide_select = o.show_in_front = True
        me.materials.append(_shown(_window))
        scene.collection.objects.link(o)
    if VIEW not in scene:
        scene[VIEW] = [1.0, 1.0, 0.0, 0.0]
    if o.parent != scene.camera:
        o.parent = scene.camera
    if list(o[SCREEN]) != _fit(scene):
        o[SCREEN] = f = _fit(scene)
        o.location = f[1], f[2], -f[0]
        for i in (0, 1):                                # la focale peut être animée : l'écran la suit seul
            o.driver_remove("scale", i)
            d = o.driver_add("scale", i).driver
            v = d.variables.new()
            v.name, v.type = "v", "SINGLE_PROP"
            v.targets[0].id_type, v.targets[0].id, v.targets[0].data_path = "CAMERA", scene.camera.data, "ortho_scale" if f[5] else "lens"
            d.expression = f"{f[3 + i]:.9g}{'*' if f[5] else '/'}v"
    if tuple(_picture(o).size) != size:
        _picture(o).scale(*size)
    if o.hide_viewport:
        o.hide_viewport = False
    return o


@contextlib.contextmanager
def offscreen(scene, layer, reg, sp):
    """Pendant un dessin de la vue à part, les coordonnées se comptent depuis la zone et non depuis le cadre : l'écran doit le savoir"""
    from .viewer import frame
    f = frame(type("C", (), {"region": reg, "space_data": sp, "scene": scene}), reg, sp.region_3d) if "prog" in _view and VIEW in scene else None
    s = f and scene.evaluated_get(layer.depsgraph)
    if f:
        w, h = f[2] - f[0], f[3] - f[1]
        s[VIEW] = [reg.width / w, reg.height / h, -f[0] / w, -f[1] / h]
    try:
        yield
    finally:
        if f:
            s[VIEW] = [1.0, 1.0, 0.0, 0.0]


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


def _redraw(scene):
    at = place(scene) if scene and scene.camera else None
    if at:
        at[2].tag_redraw()
    return at


def _scene():
    return bpy.data.scenes.get(_view.get("scene", ""))


def _plan(scene, at):
    """Ce qu'il y a à dessiner, None sans mode de fusion"""
    if not wanted(scene):
        return None
    dg, r = at[0].view_layer.depsgraph, scene.render
    cam = scene.camera.evaluated_get(dg)
    eye = cam.matrix_world.normalized().inverted()
    objs = drawn(scene, lambda o: o.visible_get(view_layer=at[0].view_layer) and o.display_type not in {"WIRE", "BOUNDS"})
    way = straight(eye)
    prog = program(scene, objs, way or 1)
    cut = way if flat(objs) else 0
    return prog and dict(prog=prog, objs=objs, cut=cut, eye=eye, proj=cam.calc_matrix_camera(dg, x=r.resolution_x, y=r.resolution_y), fx=[op[1] for op in prog if op[0] == "fx"], where=None if cut else _where([scene.camera, *objs]))


def _prepare():
    """Minuteur : crée l'écran, le met à la taille, ou le cache"""
    scene = _scene()
    at, o = _redraw(scene), scene and _find(scene)
    plan = at and _plan(scene, at)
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
    if not LIVE or _busy or not in_comp(scene) or not scene.camera or not (_view or wanted(scene)) or bpy.app.is_job_running("RENDER"):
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
            plan = _plan(scene, at)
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
def _loaded(*_a):
    _unpack()
    clean()                                             # projet enregistré pendant un rendu
    for s in bpy.data.scenes:
        if ASIDE in s:
            s[TURN] = ""
    _undone()


@bpy.app.handlers.persistent
def _undone(*_a):
    _trash.append(_view.pop("off", None))               # la carte graphique ne se libère que pendant un dessin
    _view.clear()                                       # les calques notés n'existent plus ; la vue repart de zéro à son prochain dessin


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
    _unpack()
    if _view:
        _view["stale"] = True
        _later(_prepare)


# ---------------------------------------------------------------- le rendu
_armed = {}


def group(mode):
    """Un mode, en groupe de nœuds du compositeur"""
    g = bpy.data.node_groups.new(TEMP + str(mode), "CompositorNodeTree")
    for n, k in (("A", "Color"), ("a", "Float"), ("S", "Color"), ("c", "Float"), ("p", "Vector")):
        g.interface.new_socket(n, in_out="INPUT", socket_type="NodeSocket" + k)
    for n, k in (("R", "Color"), ("O", "Float")):
        g.interface.new_socket(n, in_out="OUTPUT", socket_type="NodeSocket" + k)
    net = Net(g)
    i = net("NodeGroupInput").outputs
    rgb = lambda s: list(net("CompositorNodeSeparateColor", {0: s}).outputs)[:3]
    A, S, a, c = rgb(i[0]), rgb(i[2]), i[1], i[3]
    if mode is None:
        left = net.math("SUBTRACT", 1.0, c)
        R, O = [net.math("MULTIPLY_ADD", x, left, y) for x, y in zip(A, S)], net.math("MULTIPLY_ADD", a, left, c)
    else:
        q = net("ShaderNodeSeparateXYZ", {0: i[4]}).outputs
        R, O = modes.run(mode, A, a, S, c, [net.math("FLOOR", q[0]), net.math("FLOOR", q[1]), 0.0], net)
    net("NodeGroupOutput", {0: net("CompositorNodeCombineColor", dict(enumerate([*R, 1.0]))).outputs[0], 1: O})
    return g


def _shape(prog, objs, way):
    """Qui se fond, et entre quelles tranches : tant que cela ne change pas, le même montage sert"""
    z = {o: o.matrix_world.translation.z * way for o in objs}
    who = lambda a, b: min(objs, key=lambda o: abs(z[o] - (a + b) / 2)).name
    return [op if op == "(" else (op[0], getattr(op[1], "name", op[1])) if len(op) < 3 or op[0] == "fx" else (op[2], op[2] and who(*op[:2])) for op in prog]


def _variants(scene, objs, way, open_top=False):
    """[(images où il sert, montage)]. Un seul, sauf si l'ordre animé des calques fait passer un calque fondu par-dessus un autre. La compo est à la bonne image quand chacun est rendu"""
    F = index.changes(scene)
    if len(F) < 2:
        yield None, program(scene, objs, way, open_top)
        return
    now, seen = (scene.frame_current, scene.frame_subframe), {}
    try:
        for i, f in enumerate(F):
            scene.frame_set(f)
            prog = program(scene, objs, way, open_top)
            k = repr(_shape(prog, objs, way))
            if k not in seen:
                seen[k] = []
                yield seen[k], prog
            seen[k].append((-1e6 if i == 0 else f, F[i + 1] if i + 1 < len(F) else 1e6))
    finally:
        scene.frame_set(now[0], subframe=now[1])


def _empty(s):
    top = s.collection
    for c in list(top.children):
        top.children.unlink(c)
    for o in list(top.objects):
        top.objects.unlink(o)


def _pass_scene(scene, n, lo, hi, objs, clear, kept=False):
    """La scène de passage d'une tranche. kept : pour le fichier ; elle montre la vraie compo en décor, donc aussi les calques qu'un Blender sans le kit y ajoutera"""
    s = scene.copy()
    s.name = f"{TEMP}{n}"
    if "ak_compo" in s:
        del s["ak_compo"]                               # ce n'est pas une compo : les réglages image par image se font une fois, dans la vraie
    s.render.film_transparent, s.compositing_node_group = clear, None
    if (kept or index.used(scene)) and straight(scene.camera.matrix_world) and flat(objs):       # l'ordre des calques change en route : la caméra coupe, à la hauteur du calque fondu
        if kept:
            _empty(s)
            s.background_set = scene
        cam = scene.camera.copy()
        cam.data = cam.data.copy()
        s.collection.objects.link(cam)                  # sans cela, elle ne serait pas enregistrée avec le projet
        s.camera, way, z = cam, straight(scene.camera.matrix_world), {o: o.matrix_world.translation.z for o in objs}
        for k, h in (("clip_start", hi), ("clip_end", lo)):
            who = min(objs, key=lambda o: abs(z[o] * way - h))
            d = cam.data.driver_add(k).driver
            for v, o in (("e", scene.camera), ("b", who)):
                v_ = d.variables.new()
                v_.name, v_.type = v, "TRANSFORMS"
                v_.targets[0].id, v_.targets[0].transform_type, v_.targets[0].transform_space = o, "LOC_Z", "WORLD_SPACE"
            d.expression = f"max((e-b)*{way}-{h - z[who] * way:.6f},.01)" if abs(h) < FAR else ".5" if k == "clip_start" else "1000"
        return s
    top, way = s.collection, straight(scene.camera.matrix_world) or 1
    keep = [o for o in scene.objects if o is not None and (o.type in MUTE or o in objs and lo <= o.matrix_world.translation.z * way < hi)]
    _empty(s)
    for o in keep:
        top.objects.link(o)
    for l in s.view_layers:
        l.update()                                      # sans cela, Blender 5.3 tombe : le rendu lirait la liste d'avant
    return s


def arm(scene, kept=False):
    """Avant un rendu, ou pour le fichier enregistré (kept) : une scène par tranche, fondues par le compositeur. Jamais depuis le fil d'un rendu déjà lancé : c'est au lancement de l'appeler"""
    if _armed and not bpy.app.is_job_running("RENDER") and _armed.get("scene") != scene.name:
        disarm()                                        # un rendu qui n'est jamais parti
    if _armed or not scene.camera or not wanted(scene) or threading.current_thread() is not threading.main_thread():
        return
    if scene != bpy.context.scene:                      # une compo pas encore montrée n'a pas de positions
        for l in scene.view_layers:
            l.update()
    objs, way = drawn(scene, lambda o: True), straight(scene.camera.matrix_world) or 1
    if not objs or not program(scene, objs, way):
        return
    if fx_comp.late(scene):
        fx_comp.build(scene, True)
    r, old = scene.render, scene.compositing_node_group if scene.render.use_compositing else None
    see = r.film_transparent
    tree = old.copy() if old else bpy.data.node_groups.new(TEMP, "CompositorNodeTree")
    tree.name = TEMP
    _armed.update(scene=scene.name, old=scene.compositing_node_group, use=r.use_compositing, tree=tree)
    if not old:
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    net, made, spot, count, clear = Net(tree, at=(0, -900)), {}, None, 0, plain(scene) or see

    def put(mode, below, top):
        g = made[mode] = made.get(mode) or group(mode)
        n = net("CompositorNodeGroup")
        n.node_tree = g
        for i, v in enumerate((*(below or ((0, 0, 0, 1), 0.0)), *top, spot)):
            net.put(n.inputs[i], v)
        return n.outputs[0], n.outputs[1]

    def mount(prog):
        nonlocal spot, count
        stack, cur = [], None
        for i, op in enumerate(prog):
            if op == "(":
                stack.append(cur)
                cur = None
                continue
            if op[0] == "fx":
                if cur is None:
                    continue                            # rien dessous
                img = put(None, ((*get_background(scene), 1.0), 1.0), cur) if op[2] and not see else cur
                img = net("CompositorNodeSetAlpha", {"Image": img[0], "Alpha": img[1], "Type": "Replace Alpha"}).outputs[0]
                img = fx_comp.layer(net, op[1], [k for k in effects(op[1]) if k[2]], img, scene, True)
                cur = img, net("CompositorNodeSeparateColor", {0: img}).outputs["Alpha"]
                continue
            if op[0] == ")":
                top, cur, mode = cur, stack.pop(), op[1]
                if top is None:                         # un dossier où rien ne se dessine
                    continue
            else:
                rl = net("CompositorNodeRLayers")
                rl.scene = _pass_scene(scene, count, op[0], op[1], objs, clear or i > 0, kept)
                count += 1
                top, mode = (rl.outputs["Image"], rl.outputs["Alpha"]), op[2]
                spot = spot or net("CompositorNodeImageCoordinates", {0: rl.outputs["Image"]}).outputs["Pixel"]
            cur = top if cur is None and mode is None else put(mode, cur, top)
        return cur
    every = [(when, mount(prog)) for when, prog in _variants(scene, objs, way, kept)]
    cur = every[0][1]
    for when, more in every[1:]:                        # l'ordre a changé : le montage qui convient à l'image
        on, spans = None, []
        for a, b in when:
            if spans and spans[-1][1] == a:
                spans[-1][1] = b
            else:
                spans.append([a, b])
        for i in range(0, len(spans), 6):               # Blender coupe une expression de pilote à 255 lettres
            v = net("ShaderNodeValue").outputs[0]
            v.driver_add("default_value").driver.expression = "1.0 if " + " or ".join(f"{a:g}<=frame<{b:g}" for a, b in spans[i:i + 6]) + " else 0.0"
            on = v if on is None else net.math("ADD", on, v)
        cur = net.mix(on, cur[0], more[0]), net.math("ADD", net.math("MULTIPLY", cur[1], net.math("SUBTRACT", 1.0, on)), net.math("MULTIPLY", more[1], on))
    img, alpha = cur
    if not see:                                         # la couleur de fond de la compo, dessous
        img, alpha = put(None, ((*get_background(scene), 1.0), 1.0), cur)
    img = net("CompositorNodeSetAlpha", {"Image": img, "Alpha": alpha}).outputs[0]
    if kept:                                            # la vue ne sait pas montrer d'autres scènes : elle montre la compo, dont le calque de vue ne se rend pas
        rl = net("CompositorNodeRLayers")
        rl.scene = scene
        img, alpha = net.mix(rl.outputs["Alpha"], img, rl.outputs["Image"]), net.math("MAXIMUM", alpha, rl.outputs["Alpha"])
    mains = [n for n in tree.nodes if n.type == "R_LAYERS" and n.scene in (scene, None) and not (kept and n == rl)] if old else []
    for n in mains:
        for l in list(n.outputs["Image"].links):
            tree.links.new(img, l.to_socket)
        for l in list(n.outputs["Alpha"].links):
            tree.links.new(alpha, l.to_socket)
        tree.nodes.remove(n)
    if not old:
        net("NodeGroupOutput", {0: img})
    scene.compositing_node_group, r.use_compositing = tree, True
    if len(every) > 1 or "fx" in [op[0] for op in program(scene, objs, way)]:
        for l in scene.view_layers:                     # sinon les réglages, tout neufs dans cet arbre, se liraient à zéro
            l.update()


def disarm():
    s = bpy.data.scenes.get(_armed.get("scene", ""))
    if s is not None:
        s.compositing_node_group, s.render.use_compositing = _armed["old"], _armed["use"]
        if not LIVE and s.get(fx_comp.CUT):
            fx_comp.build(s)
    _armed.clear()
    clean()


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


def _unpack():
    """Remet les compos comme avant l'enregistrement"""
    from . import sans_kit
    sans_kit.lift()
    packed = [s for s in bpy.data.scenes if PACKED in s]
    for s in packed:
        q = s[PACKED]
        s.compositing_node_group, s.render.use_compositing = q.get("arbre"), bool(q["actif"])
        for l in s.view_layers:
            l.use = l.use or l.name in q.get("vues", "").split("\n")
        del s[PACKED]
        if not LIVE and s.get(fx_comp.CUT):
            fx_comp.build(s)
    if packed:
        clean()
        for s in [s for s in bpy.data.scenes if ASIDE in s]:
            _drop(s)                                    # la vue la refait quand elle en a besoin


def clean():
    """Enlève tout ce qui n'a servi qu'à un rendu"""
    for s in [s for s in bpy.data.scenes if s.name.startswith(TEMP)]:
        cam = s.camera
        bpy.data.scenes.remove(s)
        if cam and not cam.users_scene:
            d = cam.data
            bpy.data.objects.remove(cam)
            bpy.data.cameras.remove(d)
    for g in [g for g in bpy.data.node_groups if g.name.startswith(TEMP)]:
        bpy.data.node_groups.remove(g)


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


HOOKS = (("depsgraph_update_post", _watch), ("frame_change_post", _frame), ("undo_post", _undone), ("redo_post", _undone), ("load_post", _loaded),
         ("save_pre", _saving), ("save_post", _saved), ("save_post_fail", _saved), ("render_init", _before), ("render_complete", _after), ("render_cancel", _after))
_handle = None


def register():
    global _handle
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_seen, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    _shaders.clear()
    _pool.clear()
    _view.clear()
