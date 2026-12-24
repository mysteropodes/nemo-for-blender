"""Ce que la souris tient dans Shapper : un pin, plusieurs, un bras"""
import numpy as np
from mathutils import Vector
from . import pen, rig
from .cage import PARTS
from .comp import PX
from .reperes import T, in_comp
from .rig_choix import at, picked, unit

state = {"mouse": None, "cmd": False, "vert": None, "anchor": None, "box": None, "new": False}


# ---------------------------------------------------------------- ce qu'on tient
def layer(context):
    o = context.object
    return rig.of(o) if o and o.select_get() and not o.hide_select else None


def key(context, L):
    for c in L if T() else ():
        T().key_if_animated(context, c, "location", None)
    if L and L[0].parent:
        rig.dirty.add(L[0].parent.name)


def active(context):
    if context.mode != "OBJECT" or not in_comp(context.scene):
        return False
    t = context.workspace.tools.from_space_view3d_mode("OBJECT")
    return t is not None and t.idname == "ak.shapper"


def under(context, o, x, y):
    v = pen.local(context, o, x, y)
    return np.array([v.x * PX, v.y * PX])


# ---------------------------------------------------------------- le cadre de plusieurs pins
def frame(context, o, L):
    """(x0, y0, x1, y1, ancre) du cadre, en pixels de calque"""
    P = np.array([[c.location.x, c.location.y] for c in L]) * PX
    a, b = P.min(0), P.max(0)
    one = (at(context, o, (1, 0)) - at(context, o, (0, 0))).length or 1
    m = unit(16) / one
    a, b, k = a - m, b + m, tuple(c.name for c in L)
    if not state["anchor"] or state["anchor"][0] != k:
        state["anchor"] = k, tuple((a + b) / 2)
    return *a, *b, state["anchor"][1]


def handle(q, i):
    u, v = PARTS[i]
    return (q[0] + q[2]) / 2 + u * (q[2] - q[0]) / 2, (q[1] + q[3]) / 2 + v * (q[3] - q[1]) / 2


def grip(context, o, L, x, y):
    """Poignée du cadre sous la souris : 0-7, « TURN », « ANCHOR » ou None"""
    if len(L) < 2 or context.window_manager.ak_rig_mode != "MOVE":
        return None
    q, m = frame(context, o, L), Vector((x, y))
    if (at(context, o, q[4]) - m).length < unit(9):
        return "ANCHOR"
    d = [(at(context, o, handle(q, i)) - m).length for i in range(8)]
    k = min(range(8), key=d.__getitem__)
    if d[k] < unit(8):
        return k
    if min(d[:4]) < unit(26):
        v = under(context, o, x, y)
        if not (q[0] <= v[0] <= q[2] and q[1] <= v[1] <= q[3]):
            return "TURN"
    return None


# ---------------------------------------------------------------- bras
def limb(o, c):
    """Les trois pins du bras : ceux qui sont choisis dans la même chaîne, ou ce pin et les deux d'avant"""
    ch = c.get("ak_chaine", 1)
    L = [x for x in picked(o) if x.get("ak_chaine", 1) == ch]
    if len(L) == 3 and c in L:
        return L if c == L[2] else L[::-1] if c == L[0] else None
    L = [x for x in rig.pins(o) if x.get("ak_chaine", 1) == ch]
    i = L.index(c)
    return L[i - 2:i + 1] if i > 1 else None


def flip(context, L):
    r, m, e = (np.array(c.location[:2]) for c in L)
    d = e - r
    q = r + d * ((m - r) @ d) / max(d @ d, 1e-9)
    L[1].location.xy = 2 * q - m
    key(context, L)


# ---------------------------------------------------------------- pose de repos retrouvée sous un point déjà plié
def straighten(o, p):
    q = np.array(p, float)
    for _ in range(40):
        B, a, b = rig.bent(o, [q])
        d = p - B[0]
        if abs(d).max() < 1e-3:
            break
        n = max(a[0] ** 2 + b[0] ** 2, .05)
        q = q + np.array([a[0] * d[0] + b[0] * d[1], a[0] * d[1] - b[0] * d[0]]) / n * .8
    return q
