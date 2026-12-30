"""Les nœuds d'une matière que tous les effets partagent : lire un réglage, retrouver l'image et la couleur d'origine, défaire"""
from .media_noeuds import sorties


def image_node(o):
    for s in o.material_slots:
        if s.material and s.material.node_tree:
            n = next((n for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not n.name.startswith(("AK_cache", "AK_fx_cache"))), None)
            if n:
                return n
    return None


TAG = "AK_fx"
BOX = "ak_cp_boite"                                     # sur le contrôle d'une compo faite d'un seul calque : centre et taille de son dessin, avec puis sans ses effets (precomp_choix.py)


def attr(net, name, color=False):
    n = net("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name=name)
    return n.outputs["Color" if color else "Fac"]


def base(socket):
    """La prise d'origine, avant nos effets"""
    while socket and socket.node.name.startswith(TAG):
        i = socket.node.get("ak_src")
        if i is None and socket.node.type == "VECT_MATH" and socket.node.operation == "MAXIMUM":        # « Couleurs décalées » ne le notait pas avant la 0.9 : l'image était perdue au changement suivant
            i = 0
        s = socket.node.inputs[i] if i is not None else None
        socket = s.links[0].from_socket if s and s.is_linked else None
    return socket


def clean(nt, b):
    for name in ("Emission Color", "Alpha"):
        s = b.inputs[name]
        if s.is_linked and s.links[0].from_node.name.startswith(TAG):
            src = base(s.links[0].from_socket)
            nt.links.new(src, s) if src else nt.links.remove(s.links[0])
    for n in [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.inputs[0].is_linked and n.inputs[0].links[0].from_node.name.startswith(TAG)]:
        src = base(n.inputs[0].links[0].from_socket)
        nt.links.new(src, n.inputs[0]) if src else nt.links.remove(n.inputs[0].links[0])
    for l in [l for l in nt.links if "ak_rend" in l.from_node and not l.to_node.name.startswith(TAG)]:
        nt.links.new(base(l.from_socket), l.to_socket)
    for n in [n for n in nt.nodes if n.type == "TEX_IMAGE" and "ak_bords" in n]:
        n.extension = n["ak_bords"]
        del n["ak_bords"]
    for n in [n for n in nt.nodes if n.name.startswith(TAG)]:
        nt.nodes.remove(n)


def chained(node, i):
    """Retient par quelle entrée passe la couleur d'origine, pour pouvoir défaire"""
    node["ak_src"] = i
    return node


def place(net, home, size, flat=False):
    """Où l'on est dans le calque, de -0,5 à 0,5 ; sur un dossier : dans toute la compo ; sur une compo faite d'un seul calque : dans le dessin de ce calque"""
    if home is None:
        return net.vec("SUBTRACT", net("ShaderNodeTexCoord").outputs["Generated"], (.5, .5, 0))
    if home.get(BOX):
        x, y, w, h = home[BOX][:4]
        return net.vec("DIVIDE", net.vec("SUBTRACT", net("ShaderNodeTexCoord", object=home).outputs["Object"], (x, y, 0)), (w, h, 1.0))
    return net.vec("DIVIDE", net("ShaderNodeTexCoord", object=home).outputs["Object"], (*size, 1.0))


def visible(net, c, back=False):
    """Couleurs telles qu'on les voit (celles que règle After), ou l'inverse"""
    return net("ShaderNodeGamma", {0: c, 1: 2.2 if back else 1 / 2.2}).outputs[0]


def lookup(net, node):
    return node.inputs[0].links[0].from_socket if node.inputs[0].is_linked else net("ShaderNodeTexCoord").outputs["UV"]


def instead(net, node, color, alpha):
    """Tout ce qui lisait l'image du calque lit désormais cette couleur et cette transparence ; clean() sait revenir en arrière"""
    for i, (s, v) in enumerate(zip(sorties(node), (color, alpha))):
        to = [l.to_socket for l in s.links]
        if i == 0:
            m = chained(net("ShaderNodeMix", {0: 1.0, 6: s, 7: v}, data_type="RGBA"), 6)
            out = m.outputs[2]
        else:
            m = chained(net("ShaderNodeMix", {0: 1.0, 2: s, 3: v}, data_type="FLOAT"), 2)
            out = m.outputs[0]
        m["ak_rend"] = 1
        for q in to:
            net.tree.links.new(out, q)


def drive(o, m, sid, name, part=None):
    c = o.driver_add(f'modifiers["{m.name}"].properties.inputs.{sid}.value', *(() if part is None else (part,)))
    for k in list(c.modifiers):
        c.modifiers.remove(k)
    d = c.driver
    d.type = "SUM"
    v = d.variables.new()
    v.targets[0].id, v.targets[0].data_path = o, f'["{name}"]' + ("" if part is None else f"[{part}]")


def able(o):
    from .fx_noeuds import image_node
    n = image_node(o)
    return bool(n and n.image and n.image.source in {"MOVIE", "SEQUENCE"})
