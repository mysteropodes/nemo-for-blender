"""Marionnette : des coins posés sur un calque le déforment sans l'écraser, comme les coins de marionnette d'After.
Chaque coin est un nul attaché au calque, avec ses propres clés ; la déformation est rigide au plus près (moindres carrés mobiles)."""
import bpy
from . import fx_geo
from .units import T

MOD = "Marionnette"


def pins(o):
    return sorted((c for c in o.children if c.get("ak_pin")), key=lambda c: c["ak_pin"])


def build(o):
    """Refait la déformation d'après les coins présents"""
    L, old = pins(o), o.modifiers.get(MOD)
    name = fx_geo.NAME.format(f"{MOD} {o.name}")
    if old:
        g = old.node_group
        o.modifiers.remove(old)
        if g and not g.users:
            bpy.data.node_groups.remove(g)
    o["ak_pins"] = len(L)
    if not L:
        del o["ak_pins"]
        return

    def off(net, p):
        w, rest, now = [], [tuple(c["ak_rest"]) for c in L], []
        for c, r in zip(L, rest):
            info = net("GeometryNodeObjectInfo", {"Object": c}, transform_space="RELATIVE").outputs["Location"]
            now.append(net.vec("MULTIPLY", info, (1.0, 1.0, 0.0)))
            d = net.vec("DISTANCE", p, r)
            w.append(net.math("DIVIDE", 1.0, net.math("ADD", net.math("MULTIPLY", d, d), 1e-4)))

        def total(items, op="ADD"):
            s = items[0]
            for i in items[1:]:
                s = net.math("ADD", s, i) if op == "ADD" else net.vec("ADD", s, i)
            return s

        def scale(v, k):
            n = net("ShaderNodeVectorMath", {0: v}, operation="SCALE")
            net.put(n.inputs["Scale"], k)
            return n.outputs[0]
        inv = net.math("DIVIDE", 1.0, total(w))
        ps, qs = (scale(total([scale(v, k) for v, k in zip(vs, w)], "VEC"), inv) for vs in (rest, now))
        a, b = [], []
        for r, q, k in zip(rest, now, w):
            u, v = net.vec("SUBTRACT", r, ps), net.vec("SUBTRACT", q, qs)
            a.append(net.math("MULTIPLY", k, net.vec("DOT_PRODUCT", u, v)))
            b.append(net.math("MULTIPLY", k, net("ShaderNodeSeparateXYZ", {0: net.vec("CROSS_PRODUCT", u, v)}).outputs[2]))
        turn = net.math("ARCTAN2", total(b), total(a))
        at = net("ShaderNodeVectorRotate", {"Vector": net.vec("SUBTRACT", p, ps), "Angle": turn}, rotation_type="Z_AXIS").outputs[0]
        return net.vec("SUBTRACT", net.vec("ADD", at, qs), p)
    how = fx_geo.deform if o.type == "MESH" else fx_geo.outline
    m = o.modifiers.new(MOD, "NODES")
    m.node_group = fx_geo.group(f"{MOD} {o.name}", [], lambda net, geo, I: how(net, geo, I["Matière"], lambda p: off(net, p)))
    for it in m.node_group.interface.items_tree:
        if it.in_out == "INPUT" and it.name == "Matière":
            getattr(m.properties.inputs, it.identifier).value = o.active_material
    o.modifiers.move(len(o.modifiers) - 1, 0)           # avant les effets
    o.update_tag()


def add_pin(context, o, x, y):
    """Coin au point (x, y) du calque, avec sa première clé"""
    here = pins(o)
    n = 1 + max((c["ak_pin"] for c in here), default=0)
    p = bpy.data.objects.new(f"Coin {n} – {o.name}", None)
    p.empty_display_type, p.empty_display_size, p.show_in_front = "SPHERE", .1, True
    (o.users_collection[0] if o.users_collection else context.collection).objects.link(p)
    p.parent, p.location = o, (x, y, 0)
    p["ak_pin"], p["ak_rest"] = n, (x, y, 0.0)
    if hasattr(p, "ak_ordre"):
        p.ak_ordre = o.ak_ordre
    p.keyframe_insert("location", frame=context.scene.frame_current)
    build(o)
    return p


def tidy():
    """Un coin supprimé ne doit pas continuer à tirer sur le calque"""
    try:
        for o in [o for o in bpy.data.objects if "ak_pins" in o]:
            if o["ak_pins"] != len(pins(o)):
                build(o)
    except Exception:
        pass
    return 1.0


def register():
    bpy.app.timers.register(tidy, first_interval=1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(tidy):
        bpy.app.timers.unregister(tidy)
