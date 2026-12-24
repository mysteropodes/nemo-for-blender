"""Le pliage d'un calque par ses pins : les nœuds"""
import bpy
import numpy as np
from mathutils import Vector
from . import fx_geo, rig_math as rm
from .comp import PX
from .net import Net
from .rig_shape import chains, rest


# ---------------------------------------------------------------- les nœuds
def _socket(m, name):
    return next((i.identifier for i in m.node_group.interface.items_tree if i.in_out == "INPUT" and i.name == name), None)


class Field:
    """Déformation d'un point, écrite en nœuds. a, b : partie qui tourne ; c : décalage. En pixels."""

    def __init__(self, net, L, I, by_hand):
        self.net, self.I, self.hand = net, I, by_hand
        self.L, self.ch, self.rest = L, chains(L), [tuple(v) + (0.0,) for v in rest(L).tolist()]
        now, spin = [], []
        for k, c in enumerate(L):
            i = net("GeometryNodeObjectInfo", {"Object": c}, transform_space="RELATIVE").outputs
            v = net.vec("MULTIPLY", i["Location"], (PX, PX, 0.0))
            if f"x{k}" in I:                            # ce que la physique ajoute
                v = net.vec("ADD", v, net.xyz(I[f"x{k}"], I[f"y{k}"]))
            now.append(v)
            spin.append(self.parts(net("FunctionNodeRotationToEuler", {0: i["Rotation"]}).outputs[0])[2])
        self.cos, self.sin, self.off = [], [], []
        for k, (a, b) in enumerate(rm.spans(self.ch)):
            t = spin[k]
            if a != b:
                r = [self.rest[b][j] - self.rest[a][j] for j in (0, 1)]
                x, y, _z = self.parts(net.vec("SUBTRACT", now[b], now[a]))
                cross = net.math("SUBTRACT", net.math("MULTIPLY", y, r[0]), net.math("MULTIPLY", x, r[1]))
                dot = net.math("ADD", net.math("MULTIPLY", x, r[0]), net.math("MULTIPLY", y, r[1]))
                t = net.math("ADD", t, net.math("ARCTAN2", cross, dot))
            c, s = net.math("COSINE", t), net.math("SINE", t)
            self.cos.append(c)
            self.sin.append(s)
            self.off.append(net.vec("SUBTRACT", now[k], self.turn(c, s, *self.rest[k][:2])))

    def parts(self, v):
        return self.net("ShaderNodeSeparateXYZ", {0: v}).outputs

    def turn(self, a, b, x, y):
        m = self.net.math
        return self.net.xyz(m("SUBTRACT", m("MULTIPLY", a, x), m("MULTIPLY", b, y)), m("ADD", m("MULTIPLY", b, x), m("MULTIPLY", a, y)))

    def total(self, L, op=None):
        s = L[0]
        for v in L[1:]:
            s = self.net.vec("ADD", s, v) if op else self.net.math("ADD", s, v)
        return s

    def scaled(self, v, k):
        n = self.net("ShaderNodeVectorMath", {0: v}, operation="SCALE")
        self.net.put(n.inputs["Scale"], k)
        return n.outputs[0]

    def shares(self, p):
        """Influence de chaque pin au point p"""
        net, m, stiff = self.net, self.net.math, self.I["stiff"]
        fall = lambda d2, e: m("POWER", m("ADD", d2, 1.0), e)
        soft, ids, W, far = m("MULTIPLY", stiff, -1.0), sorted(set(self.ch)), [None] * len(self.L), []
        hard = m("SUBTRACT", m("MULTIPLY", stiff, -2.0), 1.0)
        d2 = []
        for r in self.rest:
            v = net.vec("SUBTRACT", p, r)
            d2.append(net.vec("DOT_PRODUCT", v, v))
        for c in ids:
            at = [k for k, x in enumerate(self.ch) if x == c]
            g = [fall(d2[k], soft) for k in at]
            s = self.total(g)
            for k, v in zip(at, g):
                W[k] = m("DIVIDE", v, s)
            if len(ids) > 1:                            # à quelle chaîne ce point appartient-il ?
                near = d2[at[0]] if len(at) == 1 else None
                for a, b in zip(at, at[1:]):
                    d = Vector(self.rest[b]) - Vector(self.rest[a])
                    v = net.vec("SUBTRACT", p, self.rest[a])
                    t = net("ShaderNodeMath", {0: net.vec("DOT_PRODUCT", v, tuple(d)), 1: max(d.dot(d), 1e-9)}, operation="DIVIDE", use_clamp=True).outputs[0]
                    v = net.vec("SUBTRACT", v, self.scaled(tuple(d), t))
                    q = net.vec("DOT_PRODUCT", v, v)
                    near = q if near is None else m("MINIMUM", near, q)
                far.append(fall(near, hard))
        if far:
            s = self.total(far)
            for c, v in zip(ids, far):
                part = m("DIVIDE", v, s)
                for k in [k for k, x in enumerate(self.ch) if x == c]:
                    W[k] = m("MULTIPLY", W[k], part)
        if self.hand:
            read = lambda n: net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type="FLOAT").outputs["Attribute"]
            on = read("ak_m")
            W = [m("ADD", w, m("MULTIPLY", m("SUBTRACT", read(f"ak_p{k}"), w), on)) for k, w in enumerate(W)]
        return W

    def at(self, pos):
        """Au point pos (unités du calque) → a, b, nouvelle position"""
        net = self.net
        p = net.vec("MULTIPLY", pos, (PX, PX, 0.0))
        W = self.shares(p)
        a, b = (self.total([net.math("MULTIPLY", w, v) for w, v in zip(W, V)]) for V in (self.cos, self.sin))
        c = self.total([self.scaled(o, w) for o, w in zip(self.off, W)], "VEC")
        x, y, _z = self.parts(p)
        new = net.vec("MULTIPLY", net.vec("ADD", self.turn(a, b, x, y), c), (1 / PX, 1 / PX, 0.0))
        return a, b, net.vec("ADD", new, net.vec("MULTIPLY", pos, (0.0, 0.0, 1.0)))


class Zone(Field):
    """Pareil, mais les influences et leurs pentes sont rangées sur la découpe de la forme : on les lit au plus près du point"""

    def __init__(self, net, L, I, by_hand, x):
        super().__init__(net, L, I, by_hand)
        read = lambda n, t="FLOAT_VECTOR": net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type=t).outputs["Attribute"]
        n = range(len(L))
        W, X, Y = [read(f"ak_w{k}") for k in n], *zip(*(self.parts(v)[:2] for v in self.off))
        mixed = lambda S, K: self.total([self.scaled(S[k], K[k]) for k in n], "VEC")
        self.form = net("GeometryNodeObjectInfo", {"Object": x}).outputs["Geometry"]
        self.sums = [mixed(W, K) for K in (self.cos, self.sin, X, Y)]              # sur la découpe : la valeur, puis sa pente en x et en y
        self.fixed = None
        if by_hand:
            P = [net.xyz(read(f"ak_p{k}", "FLOAT")) for k in n]
            self.fixed = read("ak_m", "FLOAT"), [mixed(P, K) for K in (self.cos, self.sin, X, Y)]
        self.mid = read("ak_c"), read("ak_t")

    def place(self, e):
        """Où va un point, ou un point juste à côté dans la direction h (pixels) : un petit groupe, qui sert trois fois"""
        g = bpy.data.node_groups.new(self.net.tree.name[:55] + " place", "GeometryNodeTree")
        for n in ("p", "h", *"abxyct"):
            g.interface.new_socket(n, in_out="INPUT", socket_type="NodeSocketVector")
        g.interface.new_socket("volume", in_out="INPUT", socket_type="NodeSocketFloat")
        g.interface.new_socket("p", in_out="OUTPUT", socket_type="NodeSocketVector")
        net, back = Net(g), self.net
        self.net, m = net, net.math
        q = net("NodeGroupInput").outputs
        h = self.scaled(q["h"], e)
        p, u = net.vec("ADD", q["p"], h), net.vec("ADD", (1.0, 0.0, 0.0), net.xyz(0.0, *self.parts(h)[:2]))
        a, b, x, y = (net.vec("DOT_PRODUCT", q[n], u) for n in "abxy")             # la valeur, et sa pente sur le petit écart
        hx, hy, _z = self.parts(h)
        xx, xy, yy = self.parts(q["t"])
        cx, cy, pure = self.parts(q["c"])
        mid = net.vec("ADD", net.xyz(cx, cy), net.xyz(m("ADD", m("MULTIPLY", xx, hx), m("MULTIPLY", xy, hy)), m("ADD", m("MULTIPLY", xy, hx), m("MULTIPLY", yy, hy))))
        size = m("MAXIMUM", net.vec("LENGTH", net.xyz(a, b)), .001)
        grow = m("MULTIPLY", m("SUBTRACT", m("DIVIDE", 1.0, size), 1.0), m("MULTIPLY", q["volume"], pure))      # plier rétrécit autour de l'os : on rend sa largeur
        px, py, _z = self.parts(net.vec("ADD", p, self.scaled(net.vec("SUBTRACT", p, mid), grow)))
        net("NodeGroupOutput", {0: net.vec("ADD", self.turn(a, b, px, py), net.xyz(x, y))})
        self.net = back
        return g

    def three(self, pos, *ends):
        """Un point et ses poignées, qui suivent la pente des influences → (point, poignée…, a, b)"""
        net, e, flat = self.net, .05, (PX, PX, 0.0)
        near = lambda v: net("GeometryNodeSampleNearestSurface", {"Mesh": self.form, "Value": v, "Sample Position": pos}, data_type="FLOAT_VECTOR").outputs[0]
        S = [near(v) for v in self.sums]
        if self.fixed:
            on, H = self.fixed
            S = [net.vec("ADD", v, self.scaled(net.vec("SUBTRACT", h, v), on)) for v, h in zip(S, H)]
        g, keys = self.place(e), {**dict(zip("abxy", S)), "c": near(self.mid[0]), "t": near(self.mid[1]), "p": net.vec("MULTIPLY", pos, flat), "volume": self.I["volume"]}
        put = lambda h: net("GeometryNodeGroup", {**keys, "h": h}, node_tree=g).outputs[0]
        old = put((0.0, 0.0, 0.0))
        new = net.vec("ADD", net.vec("MULTIPLY", old, (1 / PX, 1 / PX, 0.0)), net.vec("MULTIPLY", pos, (0.0, 0.0, 1.0)))
        way = lambda h: self.scaled(net.vec("SUBTRACT", put(net.vec("MULTIPLY", h, flat)), old), 1 / e / PX)
        return new, *(net.vec("ADD", new, way(h)) for h in ends), self.parts(S[0])[0], self.parts(S[1])[0]

    def at(self, pos):
        new, a, b = self.three(pos)
        return a, b, new


def field(net, L, I, by_hand, x):
    return Zone(net, L, I, by_hand, x) if x else Field(net, L, I, by_hand)


def _store(net, geo, name, v, kind="FLOAT"):
    return net("GeometryNodeStoreNamedAttribute", {0: geo, "Name": name, "Value": v}, data_type=kind, domain="POINT").outputs[0]


def _supple(net, c, cuts, L):
    """Ajoute des points avant de plier : au moins « Souplesse », et assez pour qu'un long côté passe par chacun de ses pins"""
    from .fx_geo import position
    m = net.math
    step = net("GeometryNodeOffsetPointInCurve", {"Offset": 1}).outputs
    to = next(q for q in step if q.type == "INT")
    after = lambda v: net("GeometryNodeFieldAtIndex", {"Value": v, "Index": to}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
    long = lambda v: net("ShaderNodeVectorMath", {0: v}, operation="LENGTH").outputs["Value"]
    before = net("GeometryNodeOffsetPointInCurve", {"Offset": -1}).outputs
    back = next(q for q in before if q.type == "INT")
    prior = lambda v: net("GeometryNodeFieldAtIndex", {"Value": v, "Index": back}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
    # un côté droit dont les poignées sont rentrées dans les points : des poignées au tiers, sinon les bords festonnent en pliant
    grip = net("GeometryNodeInputCurveHandlePositions", {"Relative": True}).outputs
    none = lambda v: m("LESS_THAN", long(v), 1e-5)
    right, left = m("MULTIPLY", none(grip["Right"]), none(after(grip["Left"]))), m("MULTIPLY", none(grip["Left"]), none(prior(grip["Right"])))
    c = _store(net, _store(net, c, "ak_dr", right), "ak_dl", left)
    for n, side in (("ak_dr", "RIGHT"), ("ak_dl", "LEFT")):
        on = m("GREATER_THAN", net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type="FLOAT").outputs["Attribute"], .5)
        c = net("GeometryNodeCurveSetHandles", {0: c, "Selection": on}, handle_type="VECTOR", mode={side}).outputs[0]
    P, ch = rest(L), chains(L)
    gap = [float(np.hypot(*(P[k + 1] - P[k]))) for k in range(len(L) - 1) if ch[k] == ch[k + 1]]
    gap = max(min((g for g in gap if g > 1), default=0), 10) / PX
    if len(L) > 2:
        need = m("MINIMUM", m("SUBTRACT", m("CEIL", m("DIVIDE", long(net.vec("SUBTRACT", after(position(net)), position(net))), gap / 3)), 1.0), 40.0)
        cuts = m("MULTIPLY", m("MAXIMUM", cuts, need), m("GREATER_THAN", cuts, .5))
    return net("GeometryNodeSubdivideCurve", {0: c, "Cuts": cuts}).outputs[0]


def _whole(name, I, L, by_hand, x):
    """Un point et ses poignées, d'après la découpe de la forme → (point, poignée gauche, poignée droite)"""
    g = bpy.data.node_groups.new(name[:55] + " pli", "GeometryNodeTree")
    keys = [k for k in I if k == "volume" or k[0] in "xy" and k[1:].isdigit()]
    three = ("Position", "Gauche", "Droite")
    for n, t, way in [*((n, "Vector", "INPUT") for n in three), *((k, "Float", "INPUT") for k in keys), *((n, "Vector", "OUTPUT") for n in three)]:
        g.interface.new_socket(n, in_out=way, socket_type="NodeSocket" + t)
    net = Net(g)
    q = {s.name: s for s in net("NodeGroupInput").outputs if s.name}
    net("NodeGroupOutput", dict(enumerate(Zone(net, L, q, by_hand, x).three(*(q[n] for n in three))[:3])))
    return lambda out, *P: out("GeometryNodeGroup", {**dict(zip(three, P)), **{k: I[k] for k in keys}}, node_tree=g).outputs


def _bender(name, I, L, by_hand):
    """La déformation d'un point, rangée dans son propre groupe : elle sert trois fois par tracé, on ne l'écrit qu'une"""
    g = bpy.data.node_groups.new(name[:55] + " pli", "GeometryNodeTree")
    keys = [k for k in I if k == "stiff" or k[0] in "xy" and k[1:].isdigit()]
    for n, t, way in [("Position", "Vector", "INPUT"), *((k, "Float", "INPUT") for k in keys), ("Position", "Vector", "OUTPUT")]:
        g.interface.new_socket(n, in_out=way, socket_type="NodeSocket" + t)
    net = Net(g)
    q = {s.name: s for s in net("NodeGroupInput").outputs if s.name}
    net("NodeGroupOutput", {0: Field(net, L, q, by_hand).at(q["Position"])[2]})
    return lambda out, p: out("GeometryNodeGroup", {"Position": p, **{k: I[k] for k in keys}}, node_tree=g).outputs[0]


def _path(net, geo, I, L, book, fill, form=None):
    """Un tracé : ses points et le bout de ses poignées suivent les pins ; la courbe reste lisse où qu'elle plie"""
    from .fx_geo import join, position, refill
    sep = net("GeometryNodeSeparateComponents", {0: geo}).outputs
    c = sep["Curve"]
    if book:
        src, i = net("GeometryNodeObjectInfo", {"Object": book}).outputs["Geometry"], net("GeometryNodeInputIndex").outputs[0]
        for n in ["ak_m", *(f"ak_p{k}" for k in range(len(L)))]:
            v = net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type="FLOAT").outputs["Attribute"]
            c = _store(net, c, n, net("GeometryNodeSampleIndex", {0: src, 1: v, 2: i}, data_type="FLOAT", domain="POINT").outputs[0])
    c = _supple(net, c, I["cuts"], L)
    c = net("GeometryNodeCurveSetHandles", {0: c}, handle_type="FREE").outputs[0]
    grip = net("GeometryNodeInputCurveHandlePositions", {"Relative": True}).outputs
    if form:
        new, *ends = _whole(net.tree.name, I, L, bool(book), form)(net, position(net), grip["Left"], grip["Right"])
        for n, v in zip(("ak_hl", "ak_hr"), ends):
            c = _store(net, c, n, v, "FLOAT_VECTOR")
    else:
        bend = _bender(net.tree.name, I, L, bool(book))
        scaled = lambda v, k: net("ShaderNodeVectorMath", {0: v, "Scale": k}, operation="SCALE").outputs[0]
        new = bend(net, position(net))
    for n, h in (("ak_hl", grip["Left"]), ("ak_hr", grip["Right"])) if not form else ():
        close = bend(net, net.vec("ADD", position(net), scaled(h, .05)))                  # la tangente : un vingtième de la poignée, remis à sa longueur
        c = _store(net, c, n, net.vec("ADD", new, scaled(net.vec("SUBTRACT", close, new), 20.0)), "FLOAT_VECTOR")
    c = net("GeometryNodeSetPosition", {0: c, "Position": new}).outputs[0]
    for n, side in (("ak_hl", "LEFT"), ("ak_hr", "RIGHT")):
        v = net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type="FLOAT_VECTOR").outputs["Attribute"]
        c = net("GeometryNodeSetCurveHandlePositions", {0: c, "Position": v}, mode=side).outputs[0]
    if fill:
        c = refill(net, c, I["Matière"], False)
    return join(net, c, sep["Mesh"], sep["Instances"])


def _follower(net, geo, I, L, by_hand, form):
    """Des points qui suivent la forme pliée, avec leur orientation : les nuls suiveurs s'y accrochent"""
    from .fx_geo import position
    a, b, new = field(net, L, I, by_hand, form).at(position(net))
    turn = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, net.math("ARCTAN2", b, a))}).outputs[0]
    return _store(net, geo, "ak_suit", net("FunctionNodeCombineTransform", {"Translation": new, "Rotation": turn}).outputs[0], "FLOAT4X4")


def _body(o, L, book, fill, form):
    def body(net, geo, I):
        if o.type == "CURVE":
            return _path(net, geo, I, L, book, fill, form)
        f = field(net, L, I, False, form)
        off = lambda p: net.vec("SUBTRACT", f.at(p)[2], p)
        if o.type == "GREASEPENCIL":
            return net("GeometryNodeSetPosition", {0: geo, "Offset": off(fx_geo.position(net))}).outputs[0]
        return (fx_geo.deform if o.type == "MESH" else fx_geo.outline)(net, geo, I["Matière"], off)
    return body
