"""Les modes de fusion d'After, dans la vue et au rendu.
Une matière de Blender ne sait pas lire l'image qu'elle recouvre. La pile est donc coupée en tranches, du bas vers le haut : chaque calque fondu
est dessiné seul, puis fondu sur tout ce qui est dessous avec la formule de fusion_modes.py. Dans la vue, la carte graphique le fait et montre
le résultat sur un « écran » posé devant la caméra ; au rendu, le compositeur le fait, une scène de passage par tranche.
Un calque d'effets coupe la pile de la même façon : ses effets passent sur ce qui est dessous, et un dossier les garde pour son contenu.
Sans calque fondu ni calque d'effets sous un autre, rien de tout cela n'existe : ni écran, ni calcul."""
import threading
import bpy
from . import decor_marques as decor, finesse, fusion_modes as modes, fx_calques, fx_comp, index, temps_lecture
from .comp import drop_scene, get_background
from .fusion_ordre import EXACT, FAR, LIVE, MUTE, OPA, TEMP, _eye, drawn, flat, kinds, level, plain, program, straight, tranchable, wanted, world
from .film_marques import BARE, films
from .fusion_menage import clean, empty
from .net import Net
from .reperes import SHOT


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
    z = {o: level(o) * way for o in objs}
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


def _pass_scene(scene, n, lo, hi, objs, clear, kept=False, coupe=None):
    """La scène de passage d'une tranche. kept : pour le fichier ; elle montre la vraie compo en décor, donc aussi les calques qu'un Blender sans le kit y ajoutera"""
    s = scene.copy()
    s.name = f"{TEMP}{n}"
    s[EXACT] = s[BARE] = 1.0
    s[temps_lecture.REEL] = scene
    if "ak_compo" in s:
        del s["ak_compo"]                               # ce n'est pas une compo : les réglages image par image se font une fois, dans la vraie
    s.render.film_transparent, s.compositing_node_group = clear, None
    if (kept or coupe or index.used(scene)) and any(not decor.est(o) for o in objs) and straight(world(scene.camera)) and (flat(objs) if coupe is None else coupe):       # l'ordre des calques change en route, ou une scène 3D passe entre eux : la caméra coupe, à la hauteur du calque fondu
        if kept:
            empty(s)
            s.background_set = scene
        cam = scene.camera.copy()
        cam.data = cam.data.copy()
        s.collection.objects.link(cam)                  # sans cela, elle ne serait pas enregistrée avec le projet
        s.camera, way, z = cam, straight(world(scene.camera)), {o: world(o).translation.z for o in objs if not decor.est(o)}
        for k, h in (("clip_start", hi), ("clip_end", lo)):
            if coupe and abs(h) >= FAR:
                continue                                # une scène 3D : la caméra garde ses propres bornes
            who = min(z, key=lambda o: abs(z[o] * way - h))
            cam.data.driver_remove(k)
            d = cam.data.driver_add(k).driver
            for v, o in (("e", scene.camera), ("b", who)):
                v_ = d.variables.new()
                v_.name, v_.type = v, "TRANSFORMS"
                v_.targets[0].id, v_.targets[0].transform_type, v_.targets[0].transform_space = o, "LOC_Z", "WORLD_SPACE"
            d.expression = f"max((e-b)*{way}-{h - z[who] * way:.6f},.01)" if abs(h) < FAR else ".5" if k == "clip_start" else "1000"
        for l in s.view_layers if coupe else ():
            l.update()                                  # comme plus bas : le rendu lirait la liste d'avant
        return s
    top, way = s.collection, straight(world(scene.camera)) or 1
    keep = [o for o in scene.objects if o is not None and (o.type in MUTE or o in objs and lo <= level(o) * way < hi)]
    empty(s)
    for o in keep:
        top.objects.link(o)
    for l in s.view_layers:
        l.update()                                      # sans cela, Blender 5.3 tombe : le rendu lirait la liste d'avant
    return s


class Montage:
    """Les tranches d'une compo, posées l'une sur l'autre dans le compositeur"""

    def __init__(self, net, see, kept):
        self.net, self.see, self.kept, self.made, self.spot, self.count = net, see, kept, {}, None, 0

    def put(self, mode, below, top):
        net, made = self.net, self.made
        g = made[mode] = made.get(mode) or group(mode)
        n = net("CompositorNodeGroup")
        n.node_tree = g
        for i, v in enumerate((*(below or ((0, 0, 0, 1), 0.0)), *top, self.spot)):
            net.put(n.inputs[i], v)
        return n.outputs[0], n.outputs[1]

    def film(self, k, base, shape):
        """Une compo filmée : son image à elle, mise à la place de sa feuille, dont shape est la découpe"""
        from . import film_rendu
        net = self.net
        self.count += 1
        n, was = self.count, _eye[0]
        t, part = film_rendu.take(k, base, n)
        if t.camera is None:
            return None
        _eye[0] = t.view_layers[0].depsgraph
        try:
            L = drawn(t, lambda o: True)
            steps = program(t, L, straight(world(t.camera)) or 1) if L else None
            if steps:
                cur = self.mount(steps, t, L, t.render.film_transparent)
                if cur is None:
                    return None
                img = net("CompositorNodeSetAlpha", {"Image": cur[0], "Alpha": cur[1], "Type": "Replace Alpha"}).outputs[0]
            else:
                rl = net("CompositorNodeRLayers")
                rl.scene = t
                img = rl.outputs["Image"]
        finally:
            _eye[0] = was
        img = film_rendu.lay(net, img, film_rendu.grid(k, base, n), part)
        for h, fx in film_rendu.tints(k):
            img = fx_comp.layer(net, h, fx, img, base, True)
        img = net.mix(shape, (0, 0, 0, 0), img)
        return img, net("CompositorNodeSeparateColor", {0: img}).outputs["Alpha"]

    def mount(self, prog, scene, objs, clear):
        net = self.net
        stack, cur, coupe = [], None, tranchable(prog, objs, straight(world(scene.camera)) or 1) if decor.du(scene) else None
        for i, op in enumerate(prog):
            if op == "(":
                stack.append(cur)
                cur = None
                continue
            if op[0] == "fx":
                if cur is None:
                    continue                            # rien dessous
                img = self.put(None, ((*get_background(scene), 1.0), 1.0), cur) if op[2] and not self.see and SHOT not in scene else cur
                img = net("CompositorNodeSetAlpha", {"Image": img[0], "Alpha": img[1], "Type": "Replace Alpha"}).outputs[0]
                img = fx_comp.layer(net, op[1], kinds(op[1]), img, scene, True)
                cur = img, net("CompositorNodeSeparateColor", {0: img}).outputs["Alpha"]
                continue
            if op[0] == "dim":
                if cur is not None:
                    q = 1.0
                    for k in op[1]:
                        q = net.math("MULTIPLY", q, net.math("MAXIMUM", net.math("MINIMUM", fx_comp.value(net, k, OPA, .01), 1.0), 0.0))
                    cur = net.mix(q, (0, 0, 0, 0), cur[0]), net.math("MULTIPLY", cur[1], q)
                continue
            if op[0] == ")":
                top, cur, mode = cur, stack.pop(), op[1]
                if top is None:                         # un dossier où rien ne se dessine
                    continue
            else:
                rl = net("CompositorNodeRLayers")
                rl.scene = _pass_scene(scene, self.count, op[0], op[1], objs, clear or i > 0, self.kept, coupe)
                self.count += 1
                top, mode = (rl.outputs["Image"], rl.outputs["Alpha"]), op[2]
                self.spot = self.spot or net("CompositorNodeImageCoordinates", {0: rl.outputs["Image"]}).outputs["Pixel"]
                if isinstance(mode, tuple):
                    top, mode = self.film(mode[1], scene, top[1]), None
                    if top is None:                     # une compo sans caméra ne montre rien
                        continue
            cur = top if cur is None and mode is None else self.put(mode, cur, top)
        return cur


def arm(scene, kept=False):
    """Avant un rendu, ou pour le fichier enregistré (kept) : une scène par tranche, fondues par le compositeur. Jamais depuis le fil d'un rendu déjà lancé : c'est au lancement de l'appeler"""
    if _armed and not bpy.app.is_job_running("RENDER") and _armed.get("scene") != scene.name:
        disarm()                                        # un rendu qui n'est jamais parti
    if _armed or not scene.camera or not (wanted(scene) or films(scene)) or threading.current_thread() is not threading.main_thread():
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
    net, clear = Net(tree, at=(0, -900)), plain(scene) or see
    M = Montage(net, see, kept)

    every = [(when, M.mount(prog, scene, objs, clear)) for when, prog in _variants(scene, objs, way, kept)]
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
        img, alpha = M.put(None, ((*get_background(scene), 1.0), 1.0), cur)
    img = net("CompositorNodeSetAlpha", {"Image": img, "Alpha": alpha, "Type": "Replace Alpha" if finesse.juste(scene) else "Apply Mask"}).outputs[0]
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
    if len(every) > 1 or films(scene) or {"fx", "dim"} & {op[0] for op in program(scene, objs, way)}:
        for l in scene.view_layers:                     # sinon les réglages, tout neufs dans cet arbre, se liraient à zéro
            l.update()


def disarm():
    s = bpy.data.scenes.get(_armed.get("scene", ""))
    if s is not None:
        s.compositing_node_group, s.render.use_compositing = _armed["old"], _armed["use"]
        if not LIVE and s.get(fx_calques.CUT):
            fx_comp.build(s)
    _armed.clear()
    clean()
