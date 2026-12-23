"""Le dossier est une précomp : l'opacité et les effets que son contenu en reçoit, et l'ombre posée dessous. Le reste est dans precomp.py"""
import json
import bpy
from . import fx
from .net import Net
from .units import T

KEY, BACK, LOW = "ak_ctl", "ak_fond", "ak_dessous"      # sur le contrôle : lui-même, son objet du dessous ; sur l'objet du dessous : sa marque
# effets que chaque calque du dossier reçoit, calculés dans l'espace du dossier
SPREAD = ("fill", "ramp", "hue", "bright", "tint", "invert", "levels", "curves", "fractal", "wipe", "radial", "blur", "turb", "wave", "twirl", "bulge",
          "expo", "seuil", "postcol", "tri", "quatre", "grille", "damier", "stores", "grain", "pin", "rough",
          "warp", "bend", "transfo", "gwipe", "iris", "blocks", "luma", "hatch", "bw", "vib", "swap", "rramp", "sweep", "flare", "bolt", "bezier")
# effets posés une fois, sous le dossier, d'après la silhouette de tout son contenu
UNDER = ("shadow", "glow", "stroke", "repeat")
BLOC, BACK_BLOC = "ak_bloc", "ak_rendu"                 # sur le contrôle : composé d'un bloc (fusion.py) ; sur un calque : la part d'opacité retirée que l'image entière reprend à son compte


# ---------------------------------------------------------------- opacité et effets reçus du dossier
def _drive(o, name, expr, *var):
    """Une propriété qui suit celle d'un autre objet"""
    d = o.driver_add(f'["{name}"]')
    for c in d if isinstance(d, list) else [d]:
        for k in list(c.modifiers):
            c.modifiers.remove(k)
        c.driver.type = "SCRIPTED" if expr else "SUM"
        for n, (src, p) in enumerate(var):
            v = c.driver.variables.new()
            v.name = "abcdefgh"[n]
            v.targets[0].id, v.targets[0].data_path = src, f'["{p}"]' + (f"[{c.array_index}]" if isinstance(d, list) else "")
        if expr:
            c.driver.expression = expr


def undrive(o, test):
    if o.animation_data:
        for c in [c for c in o.animation_data.drivers if c.data_path.startswith('["') and test(c.data_path[2:-2])]:
            o.animation_data.drivers.remove(c)


def held(net, t):
    """t : l'opacité que retirent les dossiers. Pendant qu'une tranche se dessine, celle d'un bloc attend l'image entière"""
    on = net("ShaderNodeAttribute", attribute_type="VIEW_LAYER", attribute_name="ak_exact").outputs["Fac"]
    back = net("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name=BACK_BLOC).outputs["Fac"]
    q = net.math("SUBTRACT", t, net.math("MULTIPLY", on, back))
    for l in (on.node, back.node, q.node.inputs[1].links[0].from_node):
        l.name = "AK_bloc_lu"
    return q


def veil(o, chain):
    """« ak_trans » : la part d'opacité que retirent les dossiers"""
    if not chain:
        return
    for k in chain:
        T().ensure_opacity(k)
    o["ak_trans"] = 0.0
    _drive(o, "ak_trans", "1-" + "*".join(f"max(0,min(1,{'abcdefgh'[n]}/100))" for n in range(len(chain[:8]))), *((k, "ak_opacite") for k in chain[:8]))
    whole = next((chain[n:8] for n, k in enumerate(chain[:8]) if k.get(BLOC)), [])               # à partir du premier bloc, l'image entière s'en charge
    if whole:
        o[BACK_BLOC] = 0.0
        part = lambda L: "*".join(f"max(0,min(1,{'abcdefgh'[chain.index(k)]}/100))" for k in L) or "1"
        _drive(o, BACK_BLOC, f"{part([k for k in chain[:8] if k not in whole])}*(1-{part(whole)})", *((k, "ak_opacite") for k in chain[:8]))
    if o.type in {"MESH", "CURVE", "FONT"} and LOW not in o:
        T().prepare_opacity(o)
    for s in o.material_slots:
        nt = s.material and s.material.node_tree
        mul = nt.nodes.get(T().OPACITY_NODE + "_mul") if nt else None
        if mul and "AK_dossier" not in nt.nodes and mul.inputs[1].is_linked:
            a, m = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMath")
            a.name, m.name, a.attribute_type, a.attribute_name, m.operation = "AK_dossier_lu", "AK_dossier", "OBJECT", "ak_trans", "MULTIPLY"
            inv = nt.nodes.new("ShaderNodeMath")
            inv.name, inv.operation, inv.inputs[0].default_value = "AK_dossier_inv", "SUBTRACT", 1.0
            for i, n in enumerate((a, inv, m)):
                n.location = mul.location.x - 520 + i * 170, mul.location.y - 260
            nt.links.new(a.outputs["Fac"], inv.inputs[1])
            nt.links.new(mul.inputs[1].links[0].from_socket, m.inputs[0])
            nt.links.new(inv.outputs[0], m.inputs[1])
            nt.links.new(m.outputs[0], mul.inputs[1])
        inv = nt.nodes.get("AK_dossier_inv") if nt and whole else None
        if inv and "AK_bloc" not in nt.nodes:
            q = held(Net(nt, at=(inv.location.x - 900, inv.location.y - 200)), inv.inputs[1].links[0].from_socket)
            q.node.name = "AK_bloc"
            nt.links.new(q, inv.inputs[1])


def whole(k, kind):
    """Cet effet passe-t-il sur l'image entière du bloc, et non sur chacun de ses calques ?"""
    return kind in fx.GROUPED and bool(k.get(BLOC)) and bpy.app.version >= (5, 3)


def inherit(o, chain, size):
    """Recopie sur le calque les effets de ses dossiers : numéros 101… pour le plus proche, 201… pour le suivant"""
    kind = fx.where(o)
    want = [[100 * (n + 1) + i, k, on, h.name] for n, h in enumerate(chain) for i, k, on in fx.stack(h) if k in SPREAD and kind in {"F", "I"} and not whole(h, k)
            and not (k == "blur" and o.type == "GREASEPENCIL")]
    kinds = [h.get(fx.prop(i % 100, "genre"), 0) for i, k, _on, name in want if k == "rough" for h in chain if h.name == name]      # le type de bord change la matière
    solid = [h.name for h in chain if h.get(BLOC)]
    sig = json.dumps([want, [h.name for h in chain], size if want else 0] + [kinds] * bool(kinds) + [{"bloc": solid}] * bool(solid)) if chain else ""
    if o.get("ak_fxs", "") == sig:
        return False
    mine = lambda n: n in ("ak_trans", BACK_BLOC) or n.startswith("fx") and n[2:].partition("_")[0].isdigit() and 100 <= int(n[2:].partition("_")[0]) < 1000
    undrive(o, mine)
    for n in [n for n in o.keys() if mine(n)]:
        del o[n]
    if sig:
        o["ak_fxs"] = sig
    elif "ak_fxs" in o:
        del o["ak_fxs"]
    if kind in {"F", "I"}:
        veil(o, chain)
        for i, k, _on, name in want:
            for q in fx.FX[k][3]:
                p = fx.prop(i, q[0])
                o[p] = float(q[3]) if q[2] == fx.F else tuple(float(v) for v in q[3])
                if q[2] == fx.C:
                    o.id_properties_ui(p).update(subtype="COLOR")
                _drive(o, p, "", (bpy.data.objects[name], fx.prop(i % 100, q[0])))
        fx.rebuild(o)
    return True


def under(c, k, chain):
    """L'objet posé sous le dossier : ombre, lueur, contour et copies, d'après tout ce qu'il contient"""
    want = [[i, kind, on] for i, kind, on in fx.stack(k) if kind in UNDER]
    solid = bool(k.get(BLOC))
    b, sig = k.get(BACK), json.dumps([want, [h.name for h in chain], c.name] + [{"bloc": [h.name for h in (k, *chain) if h.get(BLOC)]}] * any(h.get(BLOC) for h in (k, *chain)))
    if not any(on for *_q, on in want):
        if b:
            bpy.data.objects.remove(b, do_unlink=True)
            return True
        return False
    if b and b.get("ak_fxs") == sig:
        return False
    if b:
        bpy.data.objects.remove(b, do_unlink=True)
    b = bpy.data.objects.new(c.name + " – dessous", bpy.data.meshes.new("dessous"))
    b[LOW], k[BACK], b["ak_fxs"] = 1, b, sig
    b.hide_select, b.parent = True, k
    k.users_collection[0].objects.link(b)
    T().ensure_opacity(b)
    if not solid:
        _drive(b, "ak_opacite", "", (k, "ak_opacite"))
    veil(b, [k, *chain] if solid else chain)            # dans l'image du bloc, l'ombre laisse elle aussi son opacité à l'ensemble
    for i, kind, _on in want:
        for q in fx.FX[kind][3]:
            p = fx.prop(i, q[0])
            b[p] = float(q[3]) if q[2] == fx.F else tuple(float(v) for v in q[3])
            _drive(b, p, "", (k, p))
    from .fx_under import build
    build(b, c, [q for q in want if q[2]])
    return True
