"""Caches (« track mattes ») : un calque ne se montre qu'à l'intérieur d'un autre, ou de plusieurs.
Une image sert de cache dans la matière, à travers sa transparence ou sa luminance. Une forme, un texte ou un dossier découpent
vraiment la surface du calque, le long de leur contour : le bord reste net à toutes les tailles."""
import json
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, PointerProperty, StringProperty
from . import precomp, tl_data
from .blending import image_node
from .comp import PX
from .net import Net
from .units import T

MOD, TREE = "AK Cache", "AK Cache · "
MODE = [("ALPHA", "Alpha", "Le calque se voit là où le cache est opaque"), ("LUMA", "Luminance", "Le calque se voit là où le cache est clair")]
OP = [("INTER", "Croisé", "Garder ce que les deux caches montrent"), ("ADD", "Ajouté", "Garder ce que l'un ou l'autre montre")]
MOST = 24                                               # calques lus dans un dossier qui sert de cache


# ---------------------------------------------------------------- lecture
def target(q):
    return q.coll or q.obj


def groups(o):
    """Ses caches, puis ceux de chaque dossier où il est rangé"""
    out = [o]
    try:
        out += [bpy.data.objects.get(n) for n in json.loads(o.get("ak_fxs", "") or "[0, []]")[1]]
    except (TypeError, ValueError, IndexError):
        pass
    return [g for g in ([q for q in x.ak_mattes if target(q)] for x in out if x) if g]


def live(o):
    return [q for g in groups(o) for q in g]


def users(scene, x):
    """Calques qui se servent de x (calque ou dossier) comme cache"""
    return [o for o in scene.objects if o and any(target(q) == x for q in o.ak_mattes)]


def can(o):
    return precomp.is_ctl(o) or o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"} and bool(o.get("ak_calque"))


def sources(q):
    """Les calques qui dessinent ce cache"""
    if q.obj:
        return [q.obj]
    return [x for x in q.coll.all_objects if not precomp.inner(x) and x.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}][:MOST]


def gradient(x):
    from .layers import color_source
    n = color_source(x)
    return n if n and n.type == "VALTORGB" else None


def in_shader(q):
    """Le contenu du cache se lit-il dans la matière ? Oui pour une image, et pour un dégradé en luminance"""
    x = q.obj
    return bool(x and x.type == "MESH" and (image_node(x) or q.mode == "LUMA" and gradient(x)))


def is_soft(x):
    from .fx import full
    return any(on and k in ("blur", "mask") for _i, k, on, _h in full(x))


def loops(o, x):
    """Se servir de x couperait-il en rond ? (x découpé, plus loin, par o)"""
    seen, todo, goal = set(), [x], {o}
    if precomp.is_ctl(o):                               # un dossier découpé : tout ce qu'il contient l'est
        c = precomp.folder(o)
        goal |= {c, *c.all_objects} if c else set()
    while todo:
        y = todo.pop()
        if y in goal:
            return True
        if y in seen:
            continue
        seen.add(y)
        if isinstance(y, bpy.types.Collection):
            todo += list(y.all_objects)
        else:
            todo += [target(q) for q in live(y)]
    return False


# ---------------------------------------------------------------- ce que vaut le cache
def follow(socket, x, eye=False, home=None):
    """Valeur 0 à 1 : l'opacité du cache, nulle hors de ses points d'entrée et de sortie"""
    d = socket.driver_add("default_value").driver
    d.type = "SCRIPTED"
    for q in (x, home) if home else (x,):
        tl_data.ensure_span(q)
    P = [("p", '["ak_opacite"]'), ("u", '["ak_duree"]'), ("a", '["ak_entree"]'), ("b", '["ak_sortie"]')]
    P += [("t", '["ak_trans"]')] if "ak_trans" in x else []
    P += [("e", '["ak_visible"]')] if eye else []
    P = [(k, x, path) for k, path in P]
    P += [("g", home, '["ak_duree"]'), ("h", home, '["ak_entree"]'), ("i", home, '["ak_sortie"]')] if home else []
    for k, who, path in P:
        v = d.variables.new()
        v.name = k
        v.targets[0].id, v.targets[0].data_path = who, path
    names = {k for k, *_ in P}
    d.expression = f"(p/100{'*(1-t)' if 't' in names else ''}{'*e' if eye else ''}) if (u<.5 or a-.5<=frame<=b+.5){' and (g<.5 or h-.5<=frame<=i+.5)' if home else ''} else 0.0"


def value(net, x, eye=False, home=None):
    T().ensure_opacity(x)
    n = net("ShaderNodeValue")
    follow(n.outputs[0], x, eye, home)
    return n.outputs[0]


def grey(net, x):
    """Luminance d'un calque de couleur unie, telle qu'on la voit"""
    from .layers import color_source
    n = color_source(x)
    if n is None or n.type != "RGB":
        return 1.0
    c, tree = [], n.id_data
    owner = next((s.material for s in x.material_slots if s.material and s.material.node_tree == tree), None)
    for j in range(3):
        v = net("ShaderNodeValue")
        d = v.outputs[0].driver_add("default_value").driver
        d.type = "SUM"
        k = d.variables.new()
        k.targets[0].id_type, k.targets[0].id = "MATERIAL", owner
        k.targets[0].data_path = f'node_tree.nodes["{n.name}"].outputs[0].default_value[{j}]'
        c.append(v.outputs[0])
    return luma(net, c)


def luma(net, c):
    """After juge la luminance sur l'image affichée, donc après gamma"""
    y = net.math("ADD", net.math("MULTIPLY", c[0], .2126), net.math("ADD", net.math("MULTIPLY", c[1], .7152), net.math("MULTIPLY", c[2], .0722)))
    return net.math("POWER", net.math("MAXIMUM", y, 0.0), 1 / 2.2)


def mix(net, acc, m, q, first):
    if q.invert:
        m = net.math("SUBTRACT", 1.0, m)
    return m if first else net.math("MAXIMUM" if q.op == "ADD" else "MULTIPLY", acc, m)


def image_at(net, x):
    """L'image d'un autre calque, lue à la place où elle est dans la compo, au bon moment si c'est une vidéo"""
    t0 = image_node(x)
    p = net("ShaderNodeTexCoord", object=x).outputs["Object"]
    w, h = t0.image.size
    t = net("ShaderNodeTexImage", {0: net.vec("ADD", net.vec("MULTIPLY", p, (PX / (w or 1), PX / (h or 1), 0)), (.5, .5, 0))})
    t.name = "AK_fx_cache"                              # jamais pris pour l'image du calque lui-même
    t.image, t.extension = t0.image, "CLIP"
    for k in ("frame_duration", "frame_start", "frame_offset", "use_auto_refresh", "use_cyclic"):
        setattr(t.image_user, k, getattr(t0.image_user, k))
    if t0.image.source in {"MOVIE", "SEQUENCE"}:
        from . import remap
        s = bpy.context.scene if x.name in bpy.context.scene.objects else x.users_scene[0]
        remap.adopt(x, s)
        remap.wire(s, x, t)
    return t


def read_image(net, q):
    """Transparence ou luminance d'une image (ou d'un dégradé), à la place où elle est dans la compo"""
    x = q.obj
    p = net("ShaderNodeTexCoord", object=x).outputs["Object"]
    t0 = image_node(x)
    if t0:
        t = image_at(net, x)
        a = t.outputs["Alpha"]
        if q.mode == "LUMA":
            a = net.math("MULTIPLY", a, luma(net, net("ShaderNodeSeparateColor", {0: t.outputs["Color"]}).outputs))
        return net.math("MULTIPLY", a, value(net, x))
    g, ys, xs = gradient(x), [v.co.y for v in x.data.vertices], [v.co.x for v in x.data.vertices]
    s = net("ShaderNodeSeparateXYZ", {0: p}).outputs
    span = lambda v, a, b: net.math("DIVIDE", net.math("SUBTRACT", v, a), max(b - a, 1e-6))
    u, v = span(s[0], min(xs), max(xs)), span(s[1], min(ys), max(ys))
    r = net("ShaderNodeValToRGB", {0: v})
    old, new = g.color_ramp, r.color_ramp
    new.interpolation = old.interpolation
    while len(new.elements) < len(old.elements):
        new.elements.new(.5)
    for a, b in zip(old.elements, new.elements):
        b.position, b.color = a.position, a.color
    inside = net.math("MULTIPLY", net.math("COMPARE", u, .5, .5), net.math("COMPARE", v, .5, .5))
    return net.math("MULTIPLY", net.math("MULTIPLY", inside, luma(net, net("ShaderNodeSeparateColor", {0: r.outputs[0]}).outputs)), value(net, x))


def shade(net, o):
    """La part visible du calque, dans sa matière : tous ses caches, l'un après l'autre"""
    return total(net, o, lambda n, q: read_image(net, q) if in_shader(q) else net("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=f"ak_m{n}").outputs["Fac"])


def total(net, o, read):
    out, n = 1.0, 0
    for k, g in enumerate(groups(o)):                   # un cache ajouté ne s'ajoute qu'à ceux du même calque ou dossier
        acc, first = 1.0, True
        for q in g:
            acc, first, n = mix(net, acc, read(n, q), q, first), False, n + 1
        out = net.math("MULTIPLY", out, acc) if k else acc
    return out


# ---------------------------------------------------------------- la découpe
def parts(net, geo):
    """→ (toute la surface réelle, ses bords en tracés)"""
    from .fx_geo import border, join
    sep = net("GeometryNodeSeparateComponents", {0: net("GeometryNodeRealizeInstances", {0: geo}).outputs[0]}).outputs
    fill = net("GeometryNodeFillCurve", {0: sep["Curve"]}).outputs[0]
    mesh = join(net, sep["Mesh"], fill)
    return mesh, join(net, sep["Curve"], net("GeometryNodeMeshToCurve", {0: sep["Mesh"], 1: border(net)}).outputs[0])


def inside(net, mesh, at):
    n = net("GeometryNodeProximity", {0: mesh, "Sample Position": at}, target_element="FACES").outputs
    near = net("FunctionNodeCompare", {0: n["Distance"], 1: 2e-4}, data_type="FLOAT", operation="LESS_THAN").outputs[0]
    return net("FunctionNodeBooleanMath", {0: near, 1: n["Is Valid"]}, operation="AND").outputs[0]      # sans surface (un contour seul), la distance vaut zéro partout


def flat(net, geo):
    from .fx_geo import position
    return net("GeometryNodeSetPosition", {0: geo, "Position": net.vec("MULTIPLY", position(net), (1.0, 1.0, 0.0))}).outputs[0]


def build(o, strokes=()):
    """Le découpage en nœuds de géométrie, un groupe par calque"""
    from .fx_geo import join, position, split
    old = bpy.data.node_groups.get(TREE + o.name)
    if old:
        bpy.data.node_groups.remove(old)
    Q = [(n, q) for n, q in enumerate(live(o)) if not in_shader(q)]
    if not Q:
        return
    g = bpy.data.node_groups.new(TREE + o.name, "GeometryNodeTree")
    g.is_modifier = True
    for way in ("INPUT", "OUTPUT"):
        g.interface.new_socket("Géométrie", in_out=way, socket_type="NodeSocketGeometry")
    net = Net(g)
    geo = net("NodeGroupInput").outputs[0]
    mat = o.active_material
    main, _solid, _c, halos = split(net, geo, mat)
    whole = net("GeometryNodeRealizeInstances", {0: main}).outputs[0]
    src = {}                                            # calque du cache → (surface, valeur, doux ?)
    for _n, q in Q:
        for x in sources(q):
            if x not in src:
                mesh, lines = parts(net, net("GeometryNodeObjectInfo", {0: x}, transform_space="RELATIVE").outputs["Geometry"])
                v = value(net, x, q.obj is None, precomp.ctl(q.coll))
                src[x] = flat(net, mesh), lines, v, is_soft(x)
    any_soft = any(s[3] for s in src.values())

    def marks(target_geo, domain):
        """Range sur chaque facette (ou chaque point) ce que vaut chaque cache à cet endroit"""
        for n, q in Q:
            left = 1.0
            for x in sources(q):
                mesh, _l, v, soft = src[x]
                at = position(net) if domain == "POINT" else net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain="FACE").outputs[0]
                at = net.vec("MULTIPLY", at, (1.0, 1.0, 0.0))
                hit = net("GeometryNodeSwitch", {0: inside(net, mesh, at), 1: 0.0, 2: 1.0}, input_type="FLOAT").outputs[0]
                if soft:
                    a = net("GeometryNodeInputNamedAttribute", {"Name": "ak_a"}, data_type="FLOAT").outputs
                    a = net("GeometryNodeSwitch", {0: a["Exists"], 1: 1.0, 2: a["Attribute"]}, input_type="FLOAT").outputs[0]
                    hit = net.math("MULTIPLY", hit, net("GeometryNodeSampleNearestSurface", {"Mesh": mesh, "Value": a, "Sample Position": at}, data_type="FLOAT").outputs[0])
                k = net.math("MULTIPLY", hit, v)
                if q.mode == "LUMA":
                    k = net.math("MULTIPLY", k, grey(net, x))
                left = net.math("MULTIPLY", left, net.math("SUBTRACT", 1.0, k))
            target_geo = net("GeometryNodeStoreNamedAttribute", {0: target_geo, "Name": f"ak_m{n}", "Value": net.math("SUBTRACT", 1.0, left)}, data_type="FLOAT", domain=domain).outputs[0]
        return target_geo

    def cut(part, z):
        """Redécoupe une surface le long de ses bords et de ceux des caches, puis lui rend ses attributs"""
        surf = flat(net, part)
        from .fx_geo import border
        edge = net("GeometryNodeMeshToCurve", {0: surf, 1: border(net)}).outputs[0]
        lines = [edge] + [s[1] for s in src.values() if not s[3]]
        big = net("GeometryNodeCurvePrimitiveQuadrilateral", {"Width": 90.0, "Height": 90.0}).outputs[0]
        # le remplissage ne garde qu'une région sur deux : une deuxième passe avec un grand cadre donne les autres
        fill = join(net, net("GeometryNodeFillCurve", {0: join(net, *lines)}).outputs[0], net("GeometryNodeFillCurve", {0: join(net, *lines, big)}).outputs[0])
        mid = net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain="FACE").outputs[0]
        new = net("GeometryNodeSeparateGeometry", {0: fill, 1: inside(net, surf, mid)}, domain="FACE").outputs[0]
        if any_soft:                                    # un cache flou se lit à chaque point : il en faut assez
            f = net("GeometryNodeAttributeDomainSize", {0: new}, component="MESH").outputs["Face Count"]
            few = lambda n: net("FunctionNodeCompare", {0: f, 1: n}, data_type="INT", operation="LESS_THAN").outputs[0]
            lv = net("GeometryNodeSwitch", {0: few(400), 1: 2, 2: net("GeometryNodeSwitch", {0: few(24), 1: 4, 2: 6}, input_type="INT").outputs[0]}, input_type="INT").outputs[0]
            new = net("GeometryNodeSubdivideMesh", {0: net("GeometryNodeTriangulate", {0: new}).outputs[0], 1: lv}).outputs[0]
        for name, kind, socket, dom in (("UVMap", "FLOAT_VECTOR", "FLOAT2", "CORNER"), ("ak_a", "FLOAT", "FLOAT", "POINT")):
            if name == "UVMap" and o.type != "MESH":
                continue
            a = net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=kind).outputs
            v = a["Attribute"]
            if name == "ak_a":
                v = net("GeometryNodeSwitch", {0: a["Exists"], 1: 1.0, 2: v}, input_type="FLOAT").outputs[0]
            v = net("GeometryNodeSampleNearestSurface", {"Mesh": surf, "Value": v, "Sample Position": position(net)}, data_type=kind).outputs[0]
            new = net("GeometryNodeStoreNamedAttribute", {0: new, "Name": name, "Value": v}, data_type=socket, domain=dom).outputs[0]
        new = marks(new, "POINT" if any_soft else "FACE")
        if len(Q) == len(live(o)) and not any_soft:     # rien ne sert de garder ce qu'aucun cache ne montre
            acc = total(net, o, lambda n, _q: net("GeometryNodeInputNamedAttribute", {"Name": f"ak_m{n}"}, data_type="FLOAT").outputs["Attribute"])
            new = net("GeometryNodeSeparateGeometry", {0: new, 1: net.math("GREATER_THAN", acc, 0.0)}, domain="FACE").outputs[0]
        return net("GeometryNodeSetPosition", {0: new, "Offset": (0, 0, z)}).outputs[0]
    out, rest = [], whole
    for m in strokes:
        line, rest = net("GeometryNodeSeparateGeometry", {0: rest, 1: net("GeometryNodeMaterialSelection", {0: m}).outputs[0]}, domain="FACE").outputs
        out.append(net("GeometryNodeSetMaterial", {"Geometry": cut(line, .003), "Material": m}).outputs[0])
    out.insert(0, net("GeometryNodeSetMaterial", {"Geometry": cut(rest, 0.0), "Material": mat}).outputs[0])
    # ombre, lueur, flou : des grilles fines, déjà douces ; chaque point lit les caches
    real = marks(net("GeometryNodeRealizeInstances", {0: halos}).outputs[0], "POINT")
    real = net("GeometryNodeStoreNamedAttribute", {0: net("GeometryNodeGeometryToInstance", {0: real}).outputs[0], "Name": "ak_halo", "Value": True}, data_type="BOOLEAN", domain="INSTANCE").outputs[0]
    box = net("GeometryNodeBoundBox", {0: whole}).outputs       # le cadre du calque reste celui d'avant la découpe
    dot = net("GeometryNodeMeshCircle", {0: 3, 1: 1e-5}, fill_type="NGON").outputs[0]
    frame = [net("GeometryNodeSetPosition", {0: dot, "Offset": box[k]}).outputs[0] for k in ("Min", "Max")]
    net("NodeGroupOutput", {0: join(net, real, *frame, *out)})
    o.modifiers.new(MOD, "NODES").node_group = g


# ---------------------------------------------------------------- tenir à jour
def sign(o):
    """Ce dont dépend la découpe : si cela change, elle est à refaire"""
    out = [o.name, [len(g) for g in groups(o)]]
    for q in live(o):
        S = sources(q)
        ramp = [[round(e.position, 4), *(round(c, 4) for c in e.color)] for e in gradient(q.obj).color_ramp.elements] if q.obj and q.mode == "LUMA" and gradient(q.obj) else 0
        img = image_node(q.obj) if q.obj else None
        out.append([q.mode, q.invert, q.op, [[x.name, is_soft(x), "ak_trans" in x] for x in S], ramp, [img.image.name, *img.image.size] if img and img.image else 0])
    return json.dumps(out)


def settle(scene):
    """Refait la découpe des calques dont un cache a changé de nature, et oublie les caches supprimés"""
    from .fx import rebuild
    done = False
    for o in scene.objects:
        if o is None or precomp.LOW in o or not (len(o.ak_mattes) or "ak_mats" in o or o.get("ak_fxs")):
            continue
        for i in reversed(range(len(o.ak_mattes))):
            q = o.ak_mattes[i]
            x = target(q)
            if x is None or isinstance(x, bpy.types.Object) and not x.users_scene:
                o.ak_mattes.remove(i)
        if precomp.is_ctl(o):                           # c'est chacun de ses calques qui est découpé
            continue
        s = sign(o) if live(o) else ""
        if o.get("ak_mats", "") != s:
            if s:
                o["ak_mats"] = s
            else:
                del o["ak_mats"]
            rebuild(o)
            done = True
    return done


def hide(x, on=True):
    """L'œil du cache se coupe tout seul, comme dans After"""
    if isinstance(x, bpy.types.Collection):
        x.ak_hide = on
    else:
        x.ak_visible = not on


def give(context, o, x, mode="ALPHA", invert=False, op="INTER"):
    """Ajoute x aux caches de o → un message si ce n'est pas possible"""
    if isinstance(x, bpy.types.Object) and precomp.is_ctl(x):
        x = precomp.folder(x)
    if not can(o):
        return "Ce type de calque ne peut pas recevoir de cache"
    if x == o or isinstance(x, bpy.types.Collection) and o in set(x.all_objects):
        return "Un calque ne peut pas se servir de cache à lui-même"
    if isinstance(x, bpy.types.Object) and not can(x):
        return "Choisir une forme, un texte, une image, un solide ou un dossier"
    if loops(o, x):
        return f"« {x.name} » est déjà découpé par ce calque"
    q = next((q for q in o.ak_mattes if target(q) == x), None) or o.ak_mattes.add()
    if isinstance(x, bpy.types.Collection):
        q.coll, q.obj = x, None
    else:
        q.obj, q.coll = x, None
    q["mode"], q["op"] = [m[0] for m in MODE].index(mode), [m[0] for m in OP].index(op)
    q["invert"] = invert
    hide(x)
    settle(context.scene)
    T().refresh_visibility(context.scene)
    return ""


def _changed(self, context):
    if context.scene:
        settle(context.scene)
        T().redraw()


class AK_Matte(bpy.types.PropertyGroup):
    obj: PointerProperty(type=bpy.types.Object)
    coll: PointerProperty(type=bpy.types.Collection)
    mode: EnumProperty(name="Type", items=MODE, update=_changed)
    invert: BoolProperty(name="Inverser le cache", update=_changed)
    op: EnumProperty(name="Avec les précédents", items=OP, update=_changed)


class AK_OT_track_matte(bpy.types.Operator):
    "Cache par un autre calque"
    bl_idname = "nemo_kit.track_matte"
    bl_label = "Cache"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("SET", "Choisir ce cache", ""), ("SWAP", "Remplacer ce cache", ""), ("ADD", "Ajouter ce cache", ""), ("REMOVE", "Retirer ce cache", ""), ("CLEAR", "Pas de cache", ""), ("MODE", "Alpha ou luminance", ""), ("INVERT", "Inverser le cache", ""),
                            ("OP", "Croisé ou ajouté", ""), ("ABOVE", "Le calque du dessus sert de cache", "")])
    layer: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    name: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    folder: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})
    i: IntProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        i = p.bl_rna.properties["do"].enum_items[p.do]
        return i.description or i.name

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT"

    def layers(self, context):
        o = bpy.data.objects.get(self.layer)
        sel = [x for x in context.selected_objects if can(x)]
        return sel if o is None or o in sel else [o]

    def execute(self, context):
        L, scene = self.layers(context), context.scene
        if not L:
            self.report({"WARNING"}, "Sélectionner d'abord un calque")
            return {"CANCELLED"}
        if self.do in ("SET", "ADD", "ABOVE"):
            x = (bpy.data.collections if self.folder else bpy.data.objects).get(self.name)
            if self.do == "ABOVE":
                from . import folders                   # le voisin du dessus, au même niveau : calque ou dossier
                Q = [precomp.folder(o, scene) or o for o in L]

                def above(ns):
                    seq = [n[1] for n in ns if n[0] == "COLL" or can(n[1])]
                    hit = [seq.index(q) for q in Q if q in seq]
                    if hit:
                        return seq[min(hit) - 1] if min(hit) else None
                    return next((y for n in ns if n[0] == "COLL" for y in [above(n[2])] if y), None)
                x = above(folders.tree(scene))
            if x is None:
                self.report({"WARNING"}, "Pas de calque au-dessus" if self.do == "ABOVE" else "Calque introuvable")
                return {"CANCELLED"}
            for o in L:
                if o == x:
                    continue
                old = [(target(q), q.mode, q.invert, q.op) for q in o.ak_mattes]
                bad = ""
                if self.do == "SWAP" and self.i < len(old):
                    new = [((x,) + q[1:]) if n == self.i else q for n, q in enumerate(old)]
                    free(o)
                    for q in new:
                        bad = give(context, o, *q) or bad
                    if bad:                             # impossible : on remet ce qu'il y avait
                        free(o)
                        for q in old:
                            give(context, o, *q)
                elif self.do == "ADD":
                    bad = give(context, o, x)
                else:
                    keep = old[0][1:3] if len(old) == 1 else ("ALPHA", False)
                    free(o)
                    bad = give(context, o, x, *keep)
                    if bad:
                        for q in old:
                            give(context, o, *q)
                if bad:
                    self.report({"WARNING"}, bad)
                    return {"CANCELLED"}
        else:
            lead = bpy.data.objects.get(self.layer) or L[0]
            ref = lead.ak_mattes[self.i] if self.i < len(lead.ak_mattes) else None
            flip = ref and {"MODE": ("mode", "ALPHA" if ref.mode == "LUMA" else "LUMA"), "INVERT": ("invert", not ref.invert), "OP": ("op", "INTER" if ref.op == "ADD" else "ADD")}.get(self.do)
            for o in L:
                if self.do == "CLEAR":
                    free(o)
                elif self.i < len(o.ak_mattes):
                    if self.do == "REMOVE":
                        free(o, self.i)
                    elif flip:
                        setattr(o.ak_mattes[self.i], *flip)
            settle(scene)
        T().refresh_visibility(scene)
        T().redraw()
        return {"FINISHED"}


def free(o, i=None):
    """Retire un cache (ou tous) ; son œil se rallume s'il ne sert plus à personne"""
    gone = [target(q) for n, q in enumerate(o.ak_mattes) if i in (None, n)]
    if i is None:
        o.ak_mattes.clear()
    else:
        o.ak_mattes.remove(i)
    for s in o.users_scene:
        for x in gone:
            if x and not users(s, x):
                hide(x, False)


# ---------------------------------------------------------------- menus
def choices(scene, o):
    """Calques et dossiers qui peuvent servir de cache à o, dans l'ordre de la liste : [(retrait, calque ou dossier)]"""
    from . import folders
    out = []

    def walk(ns, d):
        for n in ns:
            x = n[1]
            if n[0] == "COLL":
                if any(can(y) for y in x.all_objects) and not loops(o, x):
                    out.append((d, x))
                walk(n[2], d + 1)
            elif can(x) and x != o and not loops(o, x):
                out.append((d, x))
    walk(folders.tree(scene), 0)
    return out[:80]


def listing(l, context, o, do, i=0, now=None):
    Q = choices(context.scene, o)
    if not Q:
        l.label(text="Aucun autre calque")
    for d, x in Q:
        coll = isinstance(x, bpy.types.Collection)
        b = l.operator("nemo_kit.track_matte", text="    " * d + x.name, translate=False, icon="CHECKMARK" if x == now else "FILE_FOLDER" if coll else "BLANK1")
        b.do, b.layer, b.name, b.folder, b.i = do, o.name, x.name, coll, i


def pull(l, context, o, i):
    """Le menu de la colonne Cache. i : quel cache, -1 pour le calque entier"""
    if o is None or not can(o):
        l.label(text="Pas de cache possible sur ce calque")
        return
    n = len(o.ak_mattes)

    def act(text, do, icon="BLANK1", k=0):
        b = l.operator("nemo_kit.track_matte", text=text, icon=icon)
        b.do, b.layer, b.i = do, o.name, k
    if i < 0 or n < 2:
        act("Pas de cache", "CLEAR", "BLANK1" if n else "CHECKMARK")
    if i >= 0 and n > 1:
        act("Retirer ce cache", "REMOVE", "X", i)
    k = max(i, 0)
    if n < 2 or i >= 0:
        l.separator()
        listing(l, context, o, "SWAP" if n else "SET", k, target(o.ak_mattes[k]) if k < n else None)
    if n:
        l.separator()
        l.menu("AK_MT_matte_add", icon="ADD")
    if k < n and (n < 2 or i >= 0):
        q = o.ak_mattes[k]
        l.separator()
        for text, m in (("Cache alpha", "ALPHA"), ("Cache de luminance", "LUMA")):
            b = l.column()
            b.enabled = q.mode != m
            b = b.operator("nemo_kit.track_matte", text=text, icon="CHECKMARK" if q.mode == m else "BLANK1")
            b.do, b.layer, b.i = "MODE", o.name, k
        act("Inverser le cache", "INVERT", "CHECKMARK" if q.invert else "BLANK1", k)
        if k:
            act("Ajouter au précédent, au lieu de croiser", "OP", "CHECKMARK" if q.op == "ADD" else "BLANK1", k)


class AK_MT_matte(bpy.types.Menu):
    bl_idname = "AK_MT_matte"
    bl_label = "Cache"

    def draw(self, context):
        wm = context.window_manager
        pull(self.layout, context, bpy.data.objects.get(wm.ak_matte_on) if wm.ak_matte_on else context.object, wm.ak_matte_i)


class AK_MT_matte_add(bpy.types.Menu):
    bl_idname = "AK_MT_matte_add"
    bl_label = "Ajouter un autre cache"

    def draw(self, context):
        wm = context.window_manager
        o = bpy.data.objects.get(wm.ak_matte_on) if wm.ak_matte_on else context.object
        if o:
            listing(self.layout, context, o, "ADD")


class AK_MT_matte_layer(bpy.types.Menu):
    bl_idname = "AK_MT_matte_layer"
    bl_label = "Cache"

    def draw(self, context):
        o, l = context.object, self.layout
        l.operator("nemo_kit.track_matte", text="Utiliser le calque du dessus").do = "ABOVE"
        l.separator()
        pull(l, context, o, -1)


classes = (AK_Matte, AK_OT_track_matte, AK_MT_matte, AK_MT_matte_add, AK_MT_matte_layer)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.ak_mattes = CollectionProperty(type=AK_Matte)
    bpy.types.WindowManager.ak_matte_on = StringProperty()
    bpy.types.WindowManager.ak_matte_i = IntProperty(default=-1)


def unregister():
    del bpy.types.Object.ak_mattes, bpy.types.WindowManager.ak_matte_on, bpy.types.WindowManager.ak_matte_i
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
