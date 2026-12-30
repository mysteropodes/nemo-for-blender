"""Caches (« track mattes ») : lire les réglages d'un calque caché, ce que vaut son cache en chaque point, et la découpe. Les réglages et les menus sont dans mattes.py"""
import bpy
from . import dossier, legeres, mattes_boite, mattes_halos, mattes_lettres, mattes_texte, plume_masque, tl_durees
from .caches import DRAWN, every, groups, live, target
from .comp import PX
from .fx_dosage_lu import dessinees
from .fx_noeuds import image_node
from .media_noeuds import lue
from .net import Net
from .reperes import T, scenes

MOD, TREE = "AK Cache", "AK Cache · "
MODE = [("ALPHA", "Alpha", "Le calque se voit là où le cache est opaque"), ("LUMA", "Luminance", "Le calque se voit là où le cache est clair")]
# les deux premiers numéros sont ceux des projets d'avant : l'ordre affiché, lui, est celui de la liste
OP = [("ADD", "Ajouter", "Montrer aussi ce que celui-ci montre", "NONE", 1), ("SUB", "Soustraire", "Enlever ce que celui-ci montre", "NONE", 2),
      ("INTER", "Intersection", "Garder ce que les deux montrent", "NONE", 0), ("DIFF", "Différence", "Garder ce que l'un montre et pas l'autre", "NONE", 3),
      ("NONE", "Aucun", "Garder le tracé sans rien découper", "NONE", 4)]
OPS = {k: n for k, _nom, _mot, _icone, n in OP}
MOST = 24                                               # calques lus dans un dossier qui sert de cache


def users(scene, x):
    """Calques qui se servent de x (calque ou dossier) comme cache"""
    return [o for o in scene.objects if o and any(target(q) == x for q in o.ak_mattes)]


def can(o):
    return dossier.is_ctl(o) or o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"} and bool(o.get("ak_calque")) and "ak_modele3d" not in o


def sources(q):
    """Les calques qui dessinent ce cache"""
    if q.obj:
        return [q.obj]
    return [x for x in q.coll.all_objects if not dossier.inner(x) and x.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}][:MOST]


def gradient(x):
    from .aplats import color_source
    n = color_source(x)
    return n if n and n.type == "VALTORGB" else None


def in_shader(q):
    """Le contenu du cache se lit-il dans la matière ? Oui pour une image, et pour un dégradé en luminance"""
    x = q.obj
    return bool(x and x.type == "MESH" and (image_node(x) or q.mode == "LUMA" and gradient(x)))


def is_soft(x):
    from .fx_pile import full
    if DRAWN in x:                                      # un masque dessiné sans contour progressif garde un bord net
        return plume_masque.used(x) or any(on and k == "blur" for _i, k, on, _h in full(x))
    return any(on and k in ("blur", "mask") for _i, k, on, _h in full(x))


def loops(o, x):
    """Se servir de x couperait-il en rond ? (x découpé, plus loin, par o)"""
    seen, todo, goal = set(), [x], {o}
    if dossier.is_ctl(o):                               # un dossier découpé : tout ce qu'il contient l'est
        c = dossier.folder(o)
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
            todo += [target(q) for q in every(y)]
    return False


# ---------------------------------------------------------------- ce que vaut le cache
def follow(socket, x, eye=False, home=None):
    """Valeur 0 à 1 : l'opacité du cache, nulle hors de ses points d'entrée et de sortie"""
    d = socket.driver_add("default_value").driver
    d.type = "SCRIPTED"
    for q in (x, home) if home else (x,):
        tl_durees.ensure_span(q)
    P = [("p", '["ak_opacite"]'), ("u", '["ak_duree"]'), ("a", '["ak_entree"]'), ("b", '["ak_sortie"]')]
    P += [("t", '["ak_trans"]')] if "ak_trans" in x else []
    P += [("r", '["ak_rendu"]')] if "ak_rendu" in x else []                    # l'opacité d'un bloc s'applique une fois, à son image entière
    P += [("e", '["ak_visible"]')] if eye else []
    P = [(k, x, path) for k, path in P]
    P += [("g", home, '["ak_duree"]'), ("h", home, '["ak_entree"]'), ("i", home, '["ak_sortie"]')] if home else []
    for k, who, path in P:
        v = d.variables.new()
        v.name = k
        v.targets[0].id, v.targets[0].data_path = who, path
    names = {k for k, *_ in P}
    d.expression = f"(p/100{'*(1-t+r)' if 'r' in names else '*(1-t)' if 't' in names else ''}{'*e' if eye else ''}) if (u<.5 or a-.5<=frame<=b+.5){' and (g<.5 or h-.5<=frame<=i+.5)' if home else ''} else 0.0"


def value(net, x, eye=False, home=None):
    T().ensure_opacity(x)
    n = net("ShaderNodeValue")
    follow(n.outputs[0], x, eye, home)
    return n.outputs[0]


def grey(net, x, teinte=None):
    """Luminance d'un calque de couleur unie, telle qu'on la voit. teinte : la couleur que porte la lettre par-dessus, déjà multipliée par sa part"""
    from .aplats import color_source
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
    if teinte:
        c = [net.math("ADD", net.math("MULTIPLY", v, net.math("SUBTRACT", 1.0, teinte[3])), t) for v, t in zip(c, teinte)]
    return luma(net, c)


def luma(net, c):
    """After juge la luminance sur l'image affichée, donc après gamma"""
    y = net.math("ADD", net.math("MULTIPLY", c[0], .2126), net.math("ADD", net.math("MULTIPLY", c[1], .7152), net.math("MULTIPLY", c[2], .0722)))
    return net.math("POWER", net.math("MAXIMUM", y, 0.0), 1 / 2.2)


def mix(net, acc, m, q, first):
    """Ce que valent les caches jusqu'ici, avec celui-ci en plus. Le premier part d'un calque entier : seul Soustraire y enlève quelque chose"""
    if q.invert:
        m = net.math("SUBTRACT", 1.0, m)
    if q.op == "SUB":
        m = net.math("SUBTRACT", 1.0, m)
        return m if first else net.math("MULTIPLY", acc, m)
    if first:
        return m
    if q.op == "DIFF":                                  # a + b - 2ab
        return net.math("SUBTRACT", net.math("ADD", acc, m), net.math("MULTIPLY", net.math("MULTIPLY", acc, m), 2.0))
    if q.op == "ADD" and q.dessin:                      # a + b - ab : deux masques à moitié transparents se renforcent
        return net.math("SUBTRACT", net.math("ADD", acc, m), net.math("MULTIPLY", acc, m))
    return net.math("MAXIMUM" if q.op == "ADD" else "MULTIPLY", acc, m)


def image_at(net, x):
    """L'image d'un autre calque, lue à la place où elle est dans la compo, au bon moment si c'est une vidéo"""
    t0 = image_node(x)
    p = net("ShaderNodeTexCoord", object=x).outputs["Object"]
    w, h = legeres.taille(t0.image)
    t = net("ShaderNodeTexImage", {0: net.vec("ADD", net.vec("MULTIPLY", p, (PX / (w or 1), PX / (h or 1), 0)), (.5, .5, 0))})
    t.name = "AK_fx_cache"                              # jamais pris pour l'image du calque lui-même
    t.image, t.extension = t0.image, "CLIP"
    for k in ("frame_duration", "frame_start", "frame_offset", "use_auto_refresh", "use_cyclic"):
        setattr(t.image_user, k, getattr(t0.image_user, k))
    if t0.image.source in {"MOVIE", "SEQUENCE"}:
        from . import temps_video
        s = bpy.context.scene if x.name in bpy.context.scene.objects else next(iter(scenes(x)), bpy.context.scene)
        temps_video.adopt(x, s)
        temps_video.wire(s, x, t)
    return lue(net, t)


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


def entier(o):
    """Un groupe de passage : la matière d'un calque lit ce que vaut chaque cache ; sans sa découpe, elle le croirait caché partout. Ici, tous le montrent en entier"""
    g = bpy.data.node_groups.new("AK Cache", "GeometryNodeTree")
    for way in ("INPUT", "OUTPUT"):
        g.interface.new_socket("Géométrie", in_out=way, socket_type="NodeSocketGeometry")
    net, n = Net(g), 0
    geo = net("NodeGroupInput").outputs[0]
    for L in groups(o):
        for k, q in enumerate(L):
            montre = not (k and q.op == "DIFF")         # « Différence » garde ce qu'un seul des deux montre
            geo = net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": f"ak_m{n}", "Value": float(montre != (q.invert != (q.op == "SUB")))}, data_type="FLOAT", domain="POINT").outputs[0]
            n += 1
    net("NodeGroupOutput", {0: geo})
    return g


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
    close = net("FunctionNodeBooleanMath", {0: near, 1: n["Is Valid"]}, operation="AND").outputs[0]      # sans surface (un contour seul), la distance vaut zéro partout
    # entre de longues facettes très fines, Blender mesure parfois un écart qui n'existe pas : un rayon tiré d'en haut tranche
    hit = net("GeometryNodeRaycast", {"Target Geometry": mesh, "Source Position": net.vec("ADD", at, (0.0, 0.0, 10.0)), "Ray Direction": (0.0, 0.0, -1.0), "Ray Length": 20.0}).outputs["Is Hit"]
    return net("FunctionNodeBooleanMath", {0: close, 1: hit}, operation="OR").outputs[0]


def quoi(x, q):
    """Un calque qui sert à deux caches ne se lit qu'une fois, sauf s'ils ne le lisent pas de la même façon"""
    return x, q.exact, mattes_halos.porte(q, x)


def attr_total(net, x):
    """Ce que les caches de x laissent voir de lui, lu sur sa surface"""
    return total(net, x, lambda n, q: 1.0 if in_shader(q) else net("GeometryNodeInputNamedAttribute", {"Name": f"ak_m{n}"}, data_type="FLOAT").outputs["Attribute"]) if live(x) else 1.0


def read(net, Q):
    """Ce que montrent les calques de ces caches → {quoi(calque, cache) : (surface, tracés, valeur, doux ?, ses halos)}"""
    from .fx_geo import join
    src = {}
    for _n, q in Q:
        for x in sources(q):
            if quoi(x, q) not in src:
                there = net("GeometryNodeObjectInfo", {0: x}, transform_space="RELATIVE").outputs["Geometry"]
                mesh, lines = parts(net, there)
                if plume_masque.used(x) and is_soft(x):
                    lines = plume_masque.lines(net, there)
                v, H = value(net, x, q.obj is None, dossier.ctl(q.coll)), []
                if mattes_halos.porte(q, x):
                    mesh, H = mattes_halos.separe(net, x, mesh)
                    lines = join(net, lines, mattes_halos.cases(net, H))
                src[quoi(x, q)] = flat(net, mattes_texte.vues(net, mesh) if q.exact and mattes_lettres.on(x) else mesh), lines, v, is_soft(x), H
    return src


def flat(net, geo):
    from .fx_geo import position
    return net("GeometryNodeSetPosition", {0: geo, "Position": net.vec("MULTIPLY", position(net), (1.0, 1.0, 0.0))}).outputs[0]


INKS = {"ak_ink": "FLOAT_COLOR", "ak_ink2": "FLOAT_COLOR", "ak_ink_a": "FLOAT", "ak_uf": "FLOAT", "ak_deg": "FLOAT_VECTOR", "ak_uv": "FLOAT_VECTOR"}      # ce que la matière d'un dessin lit sur ses traits


def inked(net, mat, was, new):
    """Un dessin redécoupé a perdu ses couleurs, sans lesquelles sa matière est invisible. Chaque morceau reprend celles du trait qui passe devant, vu d'en haut, lues un peu en dedans de ses coins"""
    from .fx_geo import position
    read = {n.attribute_name for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeAttribute"} if mat and mat.node_tree else set()
    on = lambda domain: net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain=domain).outputs[0]
    at = net.vec("ADD", net.vec("ADD", net.vec("MULTIPLY", on("CORNER"), (.98,) * 3), net.vec("MULTIPLY", on("FACE"), (.02,) * 3)), (0.0, 0.0, 10.0))
    for name in sorted(read & set(INKS)):
        a = net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=INKS[name]).outputs["Attribute"]
        hit = net("GeometryNodeRaycast", {"Target Geometry": was, "Attribute": a, "Source Position": at, "Ray Direction": (0.0, 0.0, -1.0), "Ray Length": 20.0}, data_type=INKS[name]).outputs["Attribute"]
        new = net("GeometryNodeStoreNamedAttribute", {0: new, "Name": name, "Value": hit}, data_type=INKS[name], domain="CORNER").outputs[0]
    return new


def pose(net, geo, low):
    """En instance, comme les ombres. Leur profondeur est celle de l'instance : sinon l'ombre passerait devant son calque"""
    geo = net("GeometryNodeTranslateInstances", {0: net("GeometryNodeGeometryToInstance", {0: geo}).outputs[0], "Translation": net.xyz(0.0, 0.0, low), "Local Space": False}).outputs[0]
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": "ak_halo", "Value": True}, data_type="BOOLEAN", domain="INSTANCE").outputs[0]


def subdivise(net, new, plumes):
    """Assez de points pour un cache flou, sans en ajouter à une surface qui en a déjà"""
    f = net("GeometryNodeAttributeDomainSize", {0: new}, component="MESH").outputs["Face Count"]
    few = lambda n: net("FunctionNodeCompare", {0: f, 1: n}, data_type="INT", operation="LESS_THAN").outputs[0]
    lv = net("GeometryNodeSwitch", {0: few(400), 1: 0 if plumes else 2, 2: net("GeometryNodeSwitch", {0: few(24), 1: 4, 2: 6}, input_type="INT").outputs[0]}, input_type="INT").outputs[0]
    return net("GeometryNodeSubdivideMesh", {0: net("GeometryNodeTriangulate", {0: new}).outputs[0], 1: lv}).outputs[0]


def build(o, strokes=()):
    """Le découpage en nœuds de géométrie, un groupe par calque"""
    from .fx_geo import join, position, split
    old = bpy.data.node_groups.get(TREE + o.name)
    if old:
        bpy.data.node_groups.remove(old)
    Q = [(n, q) for n, q in enumerate(live(o)) if not in_shader(q)]
    cuts = len(Q)
    Q += [(f"z{i}", q) for i, q in dessinees(o)]      # les zones d'effets dosés : lues par leur effet, elles ne découpent rien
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
    src = read(net, Q)
    plumes = {x for x in src if src[x][3] and plume_masque.used(x[0])}
    any_soft = any(s[3] for s in src.values())
    masked = any(q.dessin for _n, q in Q)               # un projet d'avant, sans masque dessiné, garde sa découpe telle quelle

    def marks(target_geo, usual, trimmed=False):
        """Range sur chaque facette (ou chaque point) ce que vaut chaque cache à cet endroit. trimmed : la surface vient d'être coupée le long des caches"""
        for n, q in Q:
            left, domain = 1.0, "FACE" if trimmed and masked and not any(src[quoi(x, q)][3] or src[quoi(x, q)][4] and usual == "CORNER" for x in sources(q)) else usual      # lu à ses points, un bord net baverait sur la facette d'à côté
            for x in sources(q):
                mesh, _l, v, soft, H = src[quoi(x, q)]
                at = position(net) if domain == "POINT" else mattes_texte.dedans(net) if domain == "CORNER" else net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain="FACE").outputs[0]
                at = net.vec("MULTIPLY", at, (1.0, 1.0, 0.0))
                hit = net("GeometryNodeSwitch", {0: inside(net, mesh, mattes_halos.milieu(net, H, at, domain == "CORNER" and not soft and not (q.exact and mattes_texte.change(x)))), 1: 0.0, 2: 1.0}, input_type="FLOAT").outputs[0]
                if soft:
                    a = net("GeometryNodeInputNamedAttribute", {"Name": "ak_a"}, data_type="FLOAT").outputs
                    a = net("GeometryNodeSwitch", {0: a["Exists"], 1: 1.0, 2: a["Attribute"]}, input_type="FLOAT").outputs[0]
                    hit = net.math("MULTIPLY", hit, net("GeometryNodeSampleNearestSurface", {"Mesh": mesh, "Value": a, "Sample Position": at}, data_type="FLOAT").outputs[0])
                    if quoi(x, q) in plumes:
                        hit = net("ShaderNodeClamp", {0: hit}).outputs[0]
                teinte = None
                if q.exact and mattes_lettres.on(x):
                    part, teinte = mattes_texte.lues(net, x, mesh, at, q.mode == "LUMA")
                    hit = net.math("MULTIPLY", hit, part)
                k = plein = net.math("MULTIPLY", hit, v)
                if q.mode == "LUMA":
                    k = net.math("MULTIPLY", k, grey(net, x, teinte))
                if H:
                    k = mattes_halos.dessous(net, k, plein, v, mattes_halos.valeur(net, x, H, at, luma if q.mode == "LUMA" else None, attr_total(net, x)))
                left = net.math("MULTIPLY", left, net.math("SUBTRACT", 1.0, k))
            target_geo = net("GeometryNodeStoreNamedAttribute", {0: target_geo, "Name": f"ak_m{n}", "Value": net.math("SUBTRACT", 1.0, left)}, data_type="FLOAT", domain=domain).outputs[0]
        return target_geo

    def cut(part, z, habit=None):
        """Redécoupe une surface le long de ses bords et de ceux des caches, puis lui rend ses attributs. habit : ce qui rend les siens à une boîte"""
        surf = flat(net, part)
        from .fx_geo import border
        edge = net("GeometryNodeMeshToCurve", {0: surf, 1: border(net)}).outputs[0]
        lines = [edge] + [s[1] for x, s in src.items() if not s[3] or x in plumes]
        big = net("GeometryNodeCurvePrimitiveQuadrilateral", {"Width": 90.0, "Height": 90.0}).outputs[0]
        # le remplissage ne garde qu'une région sur deux : une deuxième passe avec un grand cadre donne les autres
        fill = join(net, net("GeometryNodeFillCurve", {0: join(net, *lines)}).outputs[0], net("GeometryNodeFillCurve", {0: join(net, *lines, big)}).outputs[0])
        mid = net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain="FACE").outputs[0]
        new = net("GeometryNodeSeparateGeometry", {0: fill, 1: inside(net, surf, mid)}, domain="FACE").outputs[0]
        if any_soft:                                    # un cache flou se lit à chaque point : il en faut assez
            new = subdivise(net, new, bool(plumes))
        for name, kind, socket, dom in (("UVMap", "FLOAT_VECTOR", "FLOAT2", "CORNER"), ("ak_a", "FLOAT", "FLOAT", "POINT")):
            if name == "UVMap" and o.type != "MESH":
                continue
            a = net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=kind).outputs
            v = a["Attribute"]
            if name == "ak_a":
                v = net("GeometryNodeSwitch", {0: a["Exists"], 1: 1.0, 2: v}, input_type="FLOAT").outputs[0]
            v = net("GeometryNodeSampleNearestSurface", {"Mesh": surf, "Value": v, "Sample Position": position(net)}, data_type=kind).outputs[0]
            new = net("GeometryNodeStoreNamedAttribute", {0: new, "Name": name, "Value": v}, data_type=socket, domain=dom).outputs[0]
        new = habit(net, part, new) if habit else inked(net, mat, part, new) if o.type == "GREASEPENCIL" else mattes_lettres.teinte(net, mat, part, new) if mattes_lettres.on(o) else new
        fine = [m for (x, exact, _h), s in src.items() for m in [s[0]] * (exact and mattes_texte.change(x)) + [flat(net, h) for _e, h in s[4]]]
        fin, new = mattes_texte.fines(net, new, fine, inside) if fine else (None, new)
        new = marks(new, "POINT" if any_soft else "FACE", True)
        new = join(net, new, marks(fin, "CORNER")) if fine else new
        if cuts and cuts == len(live(o)) and not any_soft:     # rien ne sert de garder ce qu'aucun cache ne montre
            acc = total(net, o, lambda n, _q: net("GeometryNodeInputNamedAttribute", {"Name": f"ak_m{n}"}, data_type="FLOAT").outputs["Attribute"])
            new = net("GeometryNodeSeparateGeometry", {0: new, 1: net.math("GREATER_THAN", acc, 0.0)}, domain="FACE").outputs[0]
        return net("GeometryNodeSetPosition", {0: new, "Offset": (0, 0, z)}).outputs[0]
    veiled, rest = mattes_lettres.floues(net, o, whole)
    out = [marks(veiled, "POINT")] if veiled else []
    for m in strokes:
        line, rest = net("GeometryNodeSeparateGeometry", {0: rest, 1: net("GeometryNodeMaterialSelection", {0: m}).outputs[0]}, domain="FACE").outputs
        out.append(net("GeometryNodeSetMaterial", {"Geometry": cut(line, .003), "Material": m}).outputs[0])
    out.insert(0, net("GeometryNodeSetMaterial", {"Geometry": cut(rest, 0.0), "Material": mat}).outputs[0])
    # ombre, lueur, flou : des grilles fines, déjà douces ; chaque point lit les caches
    real = net("GeometryNodeRealizeInstances", {0: halos}).outputs[0]
    real, boites = mattes_boite.coupe(net, o, real, cut, marks, pose) if any(q.exact for _n, q in Q) else (real, [])
    real = marks(real, "POINT")
    low = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeBoundBox", {0: real}).outputs["Min"]}).outputs[2]
    real = pose(net, net("GeometryNodeSetPosition", {0: real, "Offset": net.xyz(0.0, 0.0, net.math("MULTIPLY", low, -1.0))}).outputs[0], low)
    box = net("GeometryNodeBoundBox", {0: whole}).outputs       # le cadre du calque reste celui d'avant la découpe
    dot = net("GeometryNodeMeshCircle", {0: 3, 1: 1e-5}, fill_type="NGON").outputs[0]
    frame = [net("GeometryNodeSetPosition", {0: dot, "Offset": box[k]}).outputs[0] for k in ("Min", "Max")]
    net("NodeGroupOutput", {0: join(net, real, *boites, *frame, *out)})
    o.modifiers.new(MOD, "NODES").node_group = g
