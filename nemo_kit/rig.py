"""Shapper pour Blender : des pins en chaînes, posés sur un calque, le plient comme un bras. Portage de Shapper Pins, une extension After du même auteur.
Chaque pin est un nul attaché au calque, avec ses clés. La déformation est faite de nœuds : elle se rend sans l'extension.
Ressorts, gravité et vent sont calculés d'avance, image par image, et refaits tout seuls quand l'animation change."""
import json
import zlib
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty
from mathutils import Vector
from . import exprs, fx_geo, rig_math as rm, rig_shape
from .comp import PX
from .net import Net
from .units import T, in_comp

MOD, AT, WHO = "Shapper", "ak_os", "ak_rig_de"
KINDS = {"MESH", "CURVE", "FONT", "GREASEPENCIL"}


def _set(p, n):
    """Les réglages de la déformation changent sans refaire les nœuds"""
    def f(self, context):
        o = self.id_data
        for x in (o, o.get("ak_suiveur")):
            m = x.modifiers.get(MOD) if isinstance(x, bpy.types.Object) else None
            q = _socket(m, n) if m else None
            if q:
                getattr(m.properties.inputs, q).value = getattr(self, p)
                x.update_tag()
        if p == "stiff":                                # influences rangées sur la forme : on les refait
            rig_shape.weigh(o, pins(o))
    return f


def _phys(self, context):
    dirty.add(self.id_data.name)


def _zone(self, context):
    if pins(self.id_data):
        build(self.id_data)


def _on(self, context):
    o = self.id_data
    if pins(o) and bool(live(o)) != bool(o.get("ak_rig_sim")):
        build(o)
    dirty.add(o.name)


class Rig(bpy.types.PropertyGroup):
    stiff: FloatProperty(name="Raideur", description="Haute : chaque point suit surtout le pin le plus proche. Basse : tout le calque accompagne", default=1, min=.2, max=6, soft_min=.5, soft_max=4, update=_set("stiff", "stiff"))
    cuts: IntProperty(name="Souplesse", description="Points ajoutés entre deux points du tracé pour qu'il plie bien. La forme de départ ne change pas", default=2, min=0, max=24, update=_set("cuts", "cuts"))
    zone: EnumProperty(name="Influences", items=[("FORM", "Suivre la forme", "La distance entre un point et un pin se mesure dans la forme, sans traverser le vide : deux membres proches ne se tirent plus l'un l'autre"),
                                                 ("LINE", "Distance", "Tout droit, à travers le vide : le calcul des premières versions")], default="LINE", update=_zone)
    vol: FloatProperty(name="Garder le volume", description="Un membre plié garde sa largeur. À 0, il s'amincit de part et d'autre du pli", default=0, min=0, max=1, subtype="FACTOR", update=_set("vol", "volume"))
    amount: FloatProperty(name="Quantité", description="0 : pas de physique. 100 : le ressort au complet", default=0, min=0, max=200, soft_max=100, subtype="PERCENTAGE", precision=0, update=_on)
    freq: FloatProperty(name="Fréquence", description="Battements par seconde du ressort : haute, c'est raide ; basse, c'est mou", default=2, min=.05, max=20, soft_max=8, update=_phys)
    damp: FloatProperty(name="Amortissement", description="À quelle vitesse le balancement s'arrête", default=30, min=0, max=100, subtype="PERCENTAGE", precision=0, update=_phys)
    inertia: FloatProperty(name="Inertie", description="Combien les pins traînent quand la chaîne bouge", default=1, min=0, max=2, soft_max=1, update=_phys)
    gravity: FloatProperty(name="Gravité", description="Positive, elle tire vers le bas", default=0, min=-500, max=500, soft_min=-100, soft_max=100, update=_phys)
    follow: BoolProperty(name="Réagir au mouvement du calque", description="La chaîne se balance aussi quand le calque, ou son parent, se déplace ou tourne", default=True, update=_phys)
    mode: EnumProperty(name="Vent", items=[("1", "Constant", ""), ("2", "Vague", "Un aller-retour régulier"), ("3", "Rafales", "Des coups irréguliers"), ("4", "Vague et rafales", "")], default="2", update=_phys)
    wind: FloatProperty(name="Force", default=0, min=-1000, max=1000, soft_min=0, soft_max=200, update=_phys)
    wfreq: FloatProperty(name="Rythme", description="Vagues par seconde", default=1, min=0, max=20, soft_max=5, update=_phys)
    woff: FloatProperty(name="Décalage", description="Retard d'un pin sur le précédent : la vague court le long de la chaîne", default=25, min=-200, max=200, soft_min=0, soft_max=100, subtype="PERCENTAGE", precision=0, update=_phys)
    wdir: FloatProperty(name="Direction", description="0 : vers la droite. 90 : vers le bas", default=0, min=-360, max=360, update=_phys)
    listed: BoolProperty(name="Pins dans la timeline", description="Montrer les pins sous leur calque", default=True)


# ---------------------------------------------------------------- les données
def pins(o):
    return sorted((c for c in o.children if c.get(AT)), key=lambda c: c[AT])


def chains(L):
    return [int(c.get("ak_chaine", 1)) for c in L]


def rest(L):
    return np.array([[c["ak_rest"][0], c["ak_rest"][1]] for c in L], float).reshape(-1, 2) * PX


def able(o):
    return o is not None and o.type in KINDS and bool(o.get("ak_calque")) and not o.get("ak_volume")


def of(o):
    """Le calque dont on règle le rig : lui-même, ou celui du pin choisi"""
    if o is None:
        return None
    if o.get(AT) and o.parent:
        return o.parent
    return o if able(o) else None


def live(o):
    """Pins qui ont un os derrière eux et de la physique → leurs rangs"""
    if o.ak_rig.amount <= 0:
        return []
    return [k for k, (a, _b) in enumerate(rm.spans(chains(pins(o)))) if a != k]


def count(o):
    return sum(len(s.bezier_points) for s in o.data.splines) if o.type == "CURVE" else 0


def hand(o):
    """Influences réglées à la main : {rang du point: {numéro du pin: part}}"""
    try:
        q = json.loads(o.get("ak_poids", "{}"))
    except (TypeError, ValueError):
        return {}
    return {int(k): v for k, v in q.get("p", {}).items()} if q.get("n") == count(o) else {}


def keep_hand(o, H):
    if H:
        o["ak_poids"] = json.dumps({"n": count(o), "p": H})
    elif "ak_poids" in o:
        del o["ak_poids"]


def matrix(o, P, L=None):
    """Influences des points P (pixels), réglages à la main compris"""
    L = L if L is not None else pins(o)
    x = rig_shape.cage(o)
    W, H = rig_shape.read(x, P, len(L)) if x else rm.weights(P, rest(L), chains(L), o.ak_rig.stiff), hand(o)
    if H and len(P) == count(o):
        for i, q in H.items():
            W[i] = [q.get(str(c[AT]), 0.0) for c in L]
    return W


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


def _scrap(g):
    """Jette un groupe de nœuds devenu inutile, et ceux qu'il contient"""
    if g and not g.users:
        inner = {n.node_tree for n in g.nodes if n.bl_idname == "GeometryNodeGroup" and n.node_tree}
        bpy.data.node_groups.remove(g)
        for q in inner:
            _scrap(q)


def _drop(o, name=MOD):
    m, ad = o.modifiers.get(name), o.animation_data
    for d in [d for d in ad.drivers if d.data_path.startswith(f'modifiers["{name}"]')] if ad else ():
        ad.drivers.remove(d)
    if m:
        g = m.node_group
        o.modifiers.remove(m)
        _scrap(g)


def _mount(o, name, floats, body, at_top=True):
    full = fx_geo.NAME.format(name)
    g = bpy.data.node_groups.get(full)
    if g:                                               # celui d'un jumeau, ou un reste
        g.name = full + " (ancien)"
        _scrap(g)
    m = o.modifiers.new(MOD, "NODES")
    m.node_group = fx_geo.group(name, floats, body)
    for n, v in (("stiff", o.ak_rig.stiff), ("volume", o.ak_rig.vol), ("Matière", o.active_material)):
        q = _socket(m, n)
        if q:
            getattr(m.properties.inputs, q).value = v
    if at_top:
        o.modifiers.move(len(o.modifiers) - 1, 0)       # avant les effets
    return m


def _free(o, key):
    x = o.get(key)
    if key in o:
        del o[key]
    if isinstance(x, bpy.types.Object) and x.get("ak_pour") == o.name and x.users <= 1:
        me = x.data
        bpy.data.objects.remove(x)
        if me and not me.users:
            bpy.data.meshes.remove(me)


def _cloud(name, P, attrs):
    """Objet de travail, jamais posé dans la scène : des points et leurs influences"""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(*p, 0) for p in P], [], [])
    for n, v in attrs.items():
        me.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", v)
    return bpy.data.objects.new(name, me)


def bare(o):
    """Le tracé part-il nu vers un effet qui saura le remplir ?"""
    return any(m.name.startswith(fx_geo.MOD) and m.name != MOD for m in o.modifiers)


def build(o):
    """Refait la déformation d'après les pins présents"""
    L = pins(o)
    _drop(o)
    _free(o, "ak_livre")
    form = rig_shape.ensure(o, L)
    if not L:
        from . import fx
        for k in (WHO, "ak_rig_sim", "ak_rig_pour", "ak_poids", "ak_rig_nu"):
            if k in o:
                del o[k]
        _free(o, "ak_suiveur")
        if o.type == "CURVE" and not bare(o) and "ak_roto" not in o:
            o.data.fill_mode = "BOTH"
        o.update_tag()
        return
    H, sim = hand(o) if o.type == "CURVE" else {}, live(o)
    floats = ["stiff", "cuts", *["volume"] * bool(form), *(n for k in sim for n in (f"x{k}", f"y{k}"))]
    book = None
    if H:
        n = count(o)
        A = {"ak_m": [float(i in H) for i in range(n)]}
        for k, c in enumerate(L):
            A[f"ak_p{k}"] = [float(H.get(i, {}).get(str(c[AT]), 0)) for i in range(n)]
        book = _cloud(f"Influences – {o.name}", [(0, 0)] * n, A)
        o["ak_livre"], book["ak_pour"] = book, o.name
    nude = bare(o)
    m = _mount(o, f"{MOD} {o.name}", floats, _body(o, L, book, not nude, form))
    getattr(m.properties.inputs, _socket(m, "cuts")).value = o.ak_rig.cuts
    if o.type == "CURVE" and "ak_roto" not in o:
        o.data.fill_mode = "NONE"
    o[WHO], o["ak_rig_sim"], o["ak_rig_pour"], o["ak_rig_nu"] = [c.name for c in L], bool(sim), o.name, nude
    _follow_build(o, L, floats, form)
    _sig.pop(o.name, None)
    dirty.add(o.name)
    o.update_tag()


# ---------------------------------------------------------------- nuls suiveurs
def spots(o):
    try:
        return json.loads(o.get("ak_suivis", "[]"))
    except (TypeError, ValueError):
        return []


def _follow_build(o, L, floats, form):
    P = spots(o)
    old = o.get("ak_suiveur")
    if not P:
        return
    H = hand(o)
    A = {}
    if any(q[2] in H for q in P):
        A["ak_m"] = [float(q[2] in H) for q in P]
        for k, c in enumerate(L):
            A[f"ak_p{k}"] = [float(H.get(q[2], {}).get(str(c[AT]), 0)) for q in P]
    x = _cloud(f"Suiveur – {o.name}", [q[:2] for q in P], A)
    x["ak_pour"], x.parent = o.name, o
    x.ak_rig.stiff, x.ak_rig.vol = o.ak_rig.stiff, o.ak_rig.vol
    _mount(x, f"{MOD} suiveur {o.name}", floats, lambda net, geo, I: _follower(net, geo, I, L, bool(A), form))
    mine = isinstance(old, bpy.types.Object) and old.get("ak_pour") == o.name
    for n in bpy.data.objects:                          # les nuls passent de l'ancien au nouveau
        c = n.constraints.get(MOD)
        if c and mine and c.target == old:
            c.target = x
    _free(o, "ak_suiveur")
    o["ak_suiveur"] = x


def add_null(context, o, x, y, vert=-1, turn=True, name=None):
    """Un nul accroché à un point de la forme, qui la suit une fois pliée. Il se parente comme un autre calque."""
    from .layers import add_layer
    P = spots(o)
    i = next((i for i, q in enumerate(P) if vert >= 0 and q[2] == vert or vert < 0 and q[2] < 0 and abs(q[0] - x) + abs(q[1] - y) < 1e-5), None)
    if i is None:
        i = len(P)
        P.append([x, y, vert])
        o["ak_suivis"] = json.dumps(P)
    build(o)
    n = add_layer(context, bpy.data.objects.new(name or f"Suit {o.name}", None))
    n.empty_display_size, n.location = .3, (0, 0, 0)
    c = n.constraints.new("GEOMETRY_ATTRIBUTE")
    c.name, c.target, c.attribute_name, c.data_type, c.domain, c.sample_index = MOD, o["ak_suiveur"], "ak_suit", "FLOAT4X4", "POINT", i
    c.apply_target_transform, c.mix_loc, c.mix_rot, c.mix_scl, c.mix_mode = True, True, turn, False, "BEFORE_FULL"
    f = n.constraints.new("LIMIT_LOCATION")             # sa place dans la pile ne dépend pas de la forme suivie
    f.name, f.use_min_z, f.use_max_z = MOD + " pile", True, True
    f.min_z = f.max_z = n.delta_location.z
    return n


# ---------------------------------------------------------------- physique calculée d'avance
dirty, _sig = set(), {}


def _positions(o, L, a, b):
    """Pins image par image, dans le calque (pixels, y vers le haut)"""
    P = np.empty((b - a + 1, len(L), 2))
    for k, c in enumerate(L):
        t = T()
        still = not (t and t.curves_for(c, "location")) and not exprs.on(c, "location") and not (c.animation_data and any(d.data_path == "location" for d in c.animation_data.drivers))
        if still:
            P[:, k] = c.location[0] * PX, c.location[1] * PX
            continue
        for f in range(a, b + 1):
            P[f - a, k] = [v * PX for v in exprs.post(c, "location", f)[:2]]
    return P


def bake(o, scene):
    """→ vrai si la simulation a été refaite"""
    L, q = pins(o), o.ak_rig
    sim = live(o)
    m = o.modifiers.get(MOD)
    if not sim or m is None or _socket(m, f"x{sim[0]}") is None:
        return False
    a, b, fps = scene.frame_start, scene.frame_end, scene.render.fps / scene.render.fps_base
    P = _positions(o, L, a, b)
    M = np.tile(np.eye(2), (len(P), 1, 1))
    E = np.zeros((len(P), 2))
    if q.follow:
        for f in range(a, b + 1):
            w = exprs.matrix(o, f)
            M[f - a], E[f - a] = [[w[0][0], w[0][1]], [w[1][0], w[1][1]]], (w[0][3] * PX, w[1][3] * PX)
    S = {"amount": q.amount / 100, "freq": q.freq, "damp": q.damp / 100, "inertia": q.inertia, "gravity": q.gravity,
         "wind": q.wind, "mode": int(q.mode), "wfreq": q.wfreq, "woff": q.woff / 100, "wdir": q.wdir}
    mass = [c.ak_masse for c in L]
    sig = zlib.crc32(P.tobytes() + M.tobytes() + E.tobytes() + repr((sorted(S.items()), mass, chains(L), a, fps)).encode())
    if _sig.get(o.name) == sig:
        return False
    down = np.array([1.0, -1.0])                        # l'y d'After descend
    W = np.einsum("fij,fkj->fki", M, P) + E[:, None]
    out = rm.simulate(W * down, chains(L), 1 / fps, S, mass) * down
    det = np.linalg.det(M)
    M[np.abs(det) < 1e-6] = np.eye(2)
    D = np.einsum("fij,fkj->fki", np.linalg.inv(M), out - W)
    for x in (o, o.get("ak_suiveur")):
        m = x.modifiers.get(MOD) if isinstance(x, bpy.types.Object) else None
        for k in sim if m else ():
            for i, n in enumerate("xy"):
                s = _socket(m, f"{n}{k}")
                if s:
                    exprs._curve(x, f'modifiers["{MOD}"].properties.inputs.{s}.value', None, a, D[:, k, i])
        x and x.update_tag()
    _sig[o.name] = sig
    return True


def shift(o, L, f):
    """Ce que la physique ajoute à chaque pin à l'image f, en pixels"""
    out, m, ad = np.zeros((len(L), 2)), o.modifiers.get(MOD), o.animation_data
    if m and ad and o.get("ak_rig_sim"):
        D = {d.data_path: d for d in ad.drivers if MOD in d.data_path}
        for k in range(len(L)):
            for i, n in enumerate("xy"):
                d = D.get(f'modifiers["{MOD}"].properties.inputs.{_socket(m, f"{n}{k}")}.value')
                if d:
                    out[k, i] = d.evaluate(f)
    return out


def now(o, L, f=None, sway=True):
    """Où sont les pins, dans le calque : (positions en pixels, rotations)"""
    P = np.array([[c.location.x + c.delta_location.x, c.location.y + c.delta_location.y] for c in L], float).reshape(-1, 2) * PX
    if sway:
        P = P + shift(o, L, bpy.context.scene.frame_current if f is None else f)
    return P, [c.rotation_euler.z + c.delta_rotation_euler.z for c in L]


def bent(o, P, L=None, sway=True):
    """Points P du calque (pixels) une fois pliés → (points, a, b)"""
    L = pins(o) if L is None else L
    if not L:
        P = np.asarray(P, float).reshape(-1, 2)
        return P, np.ones(len(P)), np.zeros(len(P))
    Q, r = now(o, L, sway=sway)
    R, x = rest(L), rig_shape.cage(o)
    N, a, b = rm.skin(P, matrix(o, P, L), R, Q, rm.turns(R, Q, chains(L), r))
    if x and o.ak_rig.vol and len(N):
        c = rig_shape.centre(x, P)
        N = N + rm.swell(np.asarray(P, float).reshape(-1, 2) - c[:, :2], a, b, o.ak_rig.vol * c[:, 2])
    return N, a, b


# ---------------------------------------------------------------- poser, enlever
def add_pin(context, o, x, y, chain=None, key=True):
    """Pin au point (x, y) du calque non plié"""
    L = pins(o)
    if not L and not o.ak_rig.is_property_set("zone"):  # un nouveau rig suit la forme ; ceux d'avant restent comme ils sont
        o.ak_rig.zone, o.ak_rig.vol = "FORM", 1
    n = 1 + max((c[AT] for c in L), default=0)
    p = bpy.data.objects.new(f"Pin {n} – {o.name}", None)
    p.empty_display_type, p.empty_display_size, p.show_in_front = "SPHERE", .07, True
    (o.users_collection[0] if o.users_collection else context.collection).objects.link(p)
    p.parent, p.location = o, (x, y, 0)
    p[AT], p["ak_rest"], p["ak_chaine"] = n, (x, y, 0.0), chain or max(chains(L), default=1)
    if hasattr(p, "ak_ordre"):
        p.ak_ordre = o.ak_ordre
    if key:
        p.keyframe_insert("location", frame=context.scene.frame_current)
    build(o)
    return p


def remove(o, L):
    for c in L:
        bpy.data.objects.remove(c)
    build(o)


def twin(old, new, context):
    """Un calque dupliqué emporte ses propres pins"""
    for c in [c for c in old.children if c.get(AT) or c.get("ak_pin")]:
        q = c.copy()
        if c.animation_data and c.animation_data.action:
            q.animation_data.action = c.animation_data.action.copy()
        (new.users_collection[0] if new.users_collection else context.collection).objects.link(q)
        q.parent, q.matrix_parent_inverse = new, c.matrix_parent_inverse
        q.name = c.name.split(" – ")[0] + f" – {new.name}"
        if hasattr(q, "ak_ordre"):
            q.ak_ordre = new.ak_ordre
    if "ak_suivis" in new:                              # les nuls suiveurs restent à l'original
        del new["ak_suivis"]
    for k in ("ak_suiveur", "ak_livre"):
        if k in new:
            del new[k]


def moved_in(pairs):
    """Dossier copié : les nuls copiés suivent les calques copiés"""
    for o, n in pairs:
        old = o.get("ak_suiveur") if isinstance(o, bpy.types.Object) else None
        if not isinstance(old, bpy.types.Object):
            continue
        build(n)
        for _o, q in pairs:
            c = q.constraints.get(MOD) if isinstance(q, bpy.types.Object) else None
            if c and c.target == old:
                c.target = n["ak_suiveur"]


# ---------------------------------------------------------------- veille
def tidy():
    """Pin supprimé, calque copié, effet ajouté, animation retouchée : tout se remet d'accord tout seul"""
    try:
        s = bpy.context.scene
        for c in [c for c in bpy.data.objects if (c.get(AT) or c.get("ak_pin")) and c.parent is None]:
            bpy.data.objects.remove(c)                  # son calque n'est plus là
        for o in [o for o in bpy.data.objects if WHO in o or any(c.get(AT) for c in o.children)] if in_comp(s) or dirty else ():
            if not o.users_collection:
                continue
            names = [c.name for c in pins(o)]
            if names and rig_shape.stale(o):
                build(o)
            if list(o.get(WHO, [])) != names or names and (o.get("ak_rig_pour") != o.name or o.modifiers.get(MOD) is None or bool(o.get("ak_rig_nu")) != bare(o)):
                build(o)
        from .index import mine
        for n in bpy.data.objects:
            c = n.constraints.get(MOD + " pile") if n.type == "EMPTY" else None
            if c and not mine(n) and abs(c.min_z - n.delta_location.z) > 1e-6:
                c.min_z = c.max_z = n.delta_location.z
        if dirty and not any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows):
            dirty.clear()
            for o in s.objects:
                if o.get("ak_rig_sim"):
                    bake(o, s)
    except ReferenceError:
        pass
    except Exception:
        import traceback
        traceback.print_exc()
    return .4


@bpy.app.handlers.persistent
def _seen(scene, deps):
    rig_shape.seen(deps)
    if any(o.get("ak_rig_sim") for o in scene.objects):
        if any(isinstance(u.id, bpy.types.Action) or isinstance(u.id, bpy.types.Object) and (u.is_updated_transform or u.id.get(AT)) or isinstance(u.id, bpy.types.Scene) for u in deps.updates):
            dirty.add("*")


@bpy.app.handlers.persistent
def _before(*_a):
    """Le rendu part avec une simulation à jour"""
    tidy()


def register():
    bpy.utils.register_class(Rig)
    bpy.types.Object.ak_rig = PointerProperty(type=Rig)
    bpy.types.Object.ak_masse = FloatProperty(name="Masse", description="Un pin lourd réagit plus lentement au vent et au ressort", default=1, min=.05, max=50, soft_max=5, update=lambda s, c: dirty.add("*"))
    bpy.app.handlers.depsgraph_update_post.append(_seen)
    bpy.app.handlers.render_init.append(_before)
    bpy.app.timers.register(tidy, first_interval=1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(tidy):
        bpy.app.timers.unregister(tidy)
    for h, f in ((bpy.app.handlers.depsgraph_update_post, _seen), (bpy.app.handlers.render_init, _before)):
        if f in h:
            h.remove(f)
    dirty.clear()
    _sig.clear()
    rig_shape._known.clear()
    del bpy.types.Object.ak_rig, bpy.types.Object.ak_masse
    bpy.utils.unregister_class(Rig)
