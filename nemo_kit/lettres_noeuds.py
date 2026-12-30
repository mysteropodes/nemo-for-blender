"""Plusieurs styles dans un texte : les nœuds. Chaque lettre prend la couleur, la taille et la police de son style, et pousse les suivantes de sa ligne."""
from . import text_noeuds
from .text_noeuds import COL, PIV, _named, _source, _store

LINE = "ak_l2"


def _pick(net, i, vals, kind):
    n = net("GeometryNodeIndexSwitch", data_type=kind)
    while len(n.index_switch_items) < len(vals):
        n.index_switch_items.new()
    for s, v in zip([n.inputs[0], *[q for q in n.inputs if q.name.isdigit()]], [i, *vals]):
        net.put(s, v)
    return n.outputs[0]


def _xyz(net, v):
    return net("ShaderNodeSeparateXYZ", {0: v}).outputs


def _where(net):
    return net("GeometryNodeInputPosition").outputs[0]


def _advance(net):
    """La place que prend chaque lettre : jusqu'à la suivante de sa ligne, sinon sa propre largeur"""
    m, i, lig = net.math, net("GeometryNodeInputIndex").outputs[0], _named(net, LINE, "INT")
    nxt = m("ADD", i, 1.0)
    at = lambda v, kind: net("GeometryNodeFieldAtIndex", {"Index": nxt, "Value": v}, data_type=kind, domain="INSTANCE").outputs[0]
    x = _xyz(net, _where(net))[0]
    last = net("GeometryNodeFieldMinAndMax", {0: i}, data_type="INT", domain="INSTANCE").outputs["Max"]
    goes = m("MULTIPLY", m("LESS_THAN", i, last), m("COMPARE", at(lig, "INT"), lig, .1))
    own = m("MULTIPLY", m("SUBTRACT", _xyz(net, _named(net, PIV, "FLOAT_VECTOR"))[0], x), 2.0)
    return net("GeometryNodeSwitch", {0: goes, 1: own, 2: m("SUBTRACT", at(x, "FLOAT"), x)}, input_type="FLOAT").outputs[0]


def sockets(k, f, base, fin=False):
    """Les prises : le texte lui-même, le style de chaque lettre (deux chiffres par lettre), puis les styles et leurs polices"""
    out = [*(base if f else ()), ("Lettres", "String"), ("Ancrage", "Float")]
    for n in range(1, k + 1):
        out += [(f"Couleur {n}", "Color"), (f"Grandeur {n}", "Float"), (f"Fonte {n}", "Int"), *([(f"Montée {n}", "Float"), (f"Écart {n}", "Float")] if fin else ())]
    return out + [(f"Autre police {n}", "Font") for n in range(1, f + 1)]


def body(k, f, road, fin=False):
    """Les nœuds de k styles et f polices en plus de celle du calque ; road : ce qui écrit les lettres d'un texte posé sur un tracé, ou None"""
    def make(net, geo, I):
        m = net.math
        idx = net("GeometryNodeInputIndex").outputs[0]
        here = lambda g, v, kind: net("GeometryNodeSampleIndex", {0: g, 1: v, 2: idx}, data_type=kind, domain="INSTANCE").outputs[0]
        code = net("FunctionNodeSliceString", {"String": I["Lettres"], "Position": m("MULTIPLY", idx, 2.0), "Length": 2}).outputs[0]
        code = net("FunctionNodeStringToValue", {"String": code}, data_type="INT").outputs[0]
        size = _pick(net, code, [1.0, *[I[f"Grandeur {n}"] for n in range(1, k + 1)]], "FLOAT")
        tint = _pick(net, code, [(0, 0, 0, 0), *[I[f"Couleur {n}"] for n in range(1, k + 1)]], "RGBA")
        face = _pick(net, code, [0, *[I[f"Fonte {n}"] for n in range(1, k + 1)]], "INT")
        others = []
        for n in range(1, f + 1):                       # le même texte dans l'autre police, sans cadre : ses lignes n'y sont pas coupées
            J = {**I, "Police": I[f"Autre police {n}"], "Cadre L": 0.0, "Cadre H": 0.0}
            others.append((road or _source)(net, None, J))
        lig, at = _named(net, LINE, "INT"), _where(net)
        x, y, _z = _xyz(net, at)
        old = _advance(net)
        new = _pick(net, face, [old, *[here(g, _advance(net), "FLOAT") for g in others]], "FLOAT") if others else old
        new = m("MULTIPLY", new, size)
        if fin:                                         # l'écart réglé à la main pousse la suite de la ligne ; après la dernière lettre, il n'y a rien à pousser
            suite = net("GeometryNodeFieldAtIndex", {"Index": m("ADD", idx, 1.0), "Value": lig}, data_type="INT", domain="INSTANCE").outputs[0]
            bout = net("GeometryNodeFieldMinAndMax", {0: idx}, data_type="INT", domain="INSTANCE").outputs["Max"]
            pousse = m("MULTIPLY", m("LESS_THAN", idx, bout), m("COMPARE", suite, lig, .1))
            new = m("ADD", new, m("MULTIPLY", pousse, _pick(net, code, [0.0, *[I[f"Écart {n}"] for n in range(1, k + 1)]], "FLOAT")))
        run = lambda v, g: net("GeometryNodeAccumulateField", {"Value": v, **({"Group ID": g} if g is not None else {})}, data_type="FLOAT", domain="INSTANCE").outputs
        ends = lambda v: net("GeometryNodeFieldMinAndMax", {0: v, 1: lig}, data_type="FLOAT", domain="INSTANCE").outputs
        before, was = run(new, lig), run(old, lig)
        to = m("SUBTRACT", m("ADD", ends(x)["Min"], before["Trailing"]), m("MULTIPLY", m("SUBTRACT", before["Total"], was["Total"]), I["Ancrage"]))
        # une ligne aux lettres plus grandes demande plus de place au-dessus d'elle
        prev = lambda v, kind: net("GeometryNodeFieldAtIndex", {"Index": m("MAXIMUM", m("SUBTRACT", idx, 1.0), 0.0), "Value": v}, data_type=kind, domain="INSTANCE").outputs[0]
        fresh = m("SUBTRACT", 1.0, m("COMPARE", prev(lig, "INT"), lig, .1))
        room = m("MULTIPLY", m("MULTIPLY", fresh, m("SUBTRACT", ends(size)["Max"], 1.0)), m("SUBTRACT", prev(y, "FLOAT"), y))
        to = net.xyz(to, m("SUBTRACT", y, run(room, None)["Leading"]), 0.0)
        if fin:
            to = net.vec("ADD", to, net.xyz(0.0, _pick(net, code, [0.0, *[I[f"Montée {n}"] for n in range(1, k + 1)]], "FLOAT"), 0.0))
        # tout est mesuré avant de bouger
        keep = [("ak_sz", size, "FLOAT"), ("ak_sf", face, "INT"), ("ak_sv", to, "FLOAT_VECTOR"), (COL, tint, "FLOAT_COLOR")]
        for name, v, kind in keep:
            geo = _store(net, geo, name, v, kind)
        if others:
            mine = lambda g, n: net("GeometryNodeDeleteGeometry", {0: g, 1: net("FunctionNodeCompare", {"A": _named(net, "ak_sf", "INT"), "B": n}, data_type="INT", operation="NOT_EQUAL").outputs[0]}, domain="INSTANCE").outputs[0]
            all_ = [mine(geo, 0)]
            for n, g in enumerate(others, 1):
                for name, kind in [(q[0], q[2]) for q in keep] + [("ak_l1", "INT"), (LINE, "INT")]:
                    g = _store(net, g, name, here(geo, _named(net, name, kind), kind), kind)
                all_.append(mine(g, n))
            j = net("GeometryNodeJoinGeometry")
            for g in reversed(all_):
                net.tree.links.new(g, j.inputs[0])
            geo = net("GeometryNodeSortElements", {0: j.outputs[0], "Sort Weight": _named(net, "ak_l0", "INT")}, domain="INSTANCE").outputs[0]
        size, to = _named(net, "ak_sz", "FLOAT"), _named(net, "ak_sv", "FLOAT_VECTOR")
        arm = net("ShaderNodeVectorMath", {0: net.vec("SUBTRACT", _named(net, PIV, "FLOAT_VECTOR"), at)}, operation="SCALE")
        net.put(arm.inputs["Scale"], size)
        geo = _store(net, geo, PIV, net.vec("ADD", to, arm.outputs[0]), "FLOAT_VECTOR")
        for name in ("ak_av", "ak_g", "ak_dr") if road else ():
            geo = _store(net, geo, name, m("ADD", _xyz(net, to)[0], m("MULTIPLY", m("SUBTRACT", _named(net, name, "FLOAT"), x), size)), "FLOAT")
        geo = net("GeometryNodeScaleInstances", {0: geo, "Scale": net.xyz(size, size, 1.0), "Local Space": True}).outputs[0]
        return net("GeometryNodeTranslateInstances", {0: geo, "Translation": net.vec("SUBTRACT", to, at), "Local Space": False}).outputs[0]
    return make


def tree(k, f, road, base, fin=False):
    return text_noeuds._tree(f"Styles de lettres {k}-{f}{' fins' if fin else ''}{' sur tracé' if road else ''}", sockets(k, f, base, fin), body(k, f, road, fin))
