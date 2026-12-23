"""Spectre du son et Onde du son : un calque de son, dessiné entre deux points ou le long d'un tracé.
Le spectre est mesuré par Blender au moment du rendu. L'onde est rangée dans une image du projet, dont chaque pixel garde trois échantillons."""
import hashlib
import math
import os
import bpy
from .fx_geo import join, split
from .fx_pieces import AGE, named, ribbon, store
from .fx_plus import N, u, xy

MORE = {"spectrum": ("Temps", "Cadence", "Niveau"), "scope": ("Temps", "Niveau")}      # entrées qui ne sont pas des réglages : l'heure et le niveau du son
LOOKS = "Barres", "Points", "Ligne"                         # les choix du menu, dans son ordre : ici jamais traduits
KINDS = set(MORE)
MOST, RATE, WIDE = 6_000_000, 24000, 2048               # échantillons gardés, au plus ; par seconde ; pixels par ligne


def given(o, i):
    """Le calque de son choisi"""
    from .fx import prop
    x = o.get(prop(i, "carte"))
    return x if isinstance(x, bpy.types.Object) and x.get("ak_son") and os.path.exists(bpy.path.abspath(x["ak_son"])) else None


def picture(path):
    """→ image de l'onde : « ak_debit » échantillons par seconde, trois par pixel"""
    import aud
    import numpy as np
    p = bpy.path.abspath(path)
    mark = hashlib.md5(f"{p}|{os.path.getsize(p)}|{os.path.getmtime(p)}".encode()).hexdigest()
    old = next((i for i in bpy.data.images if i.get("ak_onde") == mark), None)
    if old:
        return old
    s = aud.Sound(p)
    d, rate = np.asarray(s.data(), np.float32), s.specs[0]
    d = d.reshape(len(d), -1).mean(1)
    step = max(1, math.ceil(rate / RATE), math.ceil(len(d) / MOST))
    d = d[:len(d) // step * step].reshape(-1, step).mean(1)
    h = max(1, -(-len(d) // (3 * WIDE)))
    a = np.zeros((h * WIDE, 3), np.float32)
    a.ravel()[:len(d)] = d
    i = bpy.data.images.new("Onde · " + os.path.splitext(os.path.basename(p))[0], WIDE, h, alpha=False, float_buffer=True, is_data=True)
    i.pixels.foreach_set(np.hstack((a, np.ones((len(a), 1), np.float32))).ravel())
    i.update()
    i.pack()
    i["ak_onde"], i["ak_debit"], i["ak_long"] = mark, rate / step, len(d)
    return i


def rail(net, geo, I, road, count):
    """→ (points de départ répartis le long de la ligne, direction de côté x, y, place de 0 à 1)"""
    if road:                                            # le premier tracé du calque
        _main, _solid, curves, _h = split(net, geo, I["Matière"])
        first = net("FunctionNodeCompare", {0: net("GeometryNodeInputIndex").outputs[0], 1: 0}, data_type="INT", operation="EQUAL").outputs[0]
        one = net("GeometryNodeSeparateGeometry", {0: curves, 1: first}, domain="CURVE").outputs[0]
        n = net("GeometryNodeCurveToPoints", {0: one, "Count": count.v}, mode="COUNT").outputs
        tx, ty = xy(net, net.vec("NORMALIZE", n["Tangent"]))
        g = store(net, n["Points"], "ak_cote", net.xyz((ty * -1).v, tx.v), "FLOAT_VECTOR", "POINT")
    else:
        t = N(net, net("GeometryNodeInputIndex").outputs[0]) / (count - 1).least(1)
        ax, ay, bx, by = u(net, I, "Début X"), -u(net, I, "Début Y"), u(net, I, "Fin X"), -u(net, I, "Fin Y")
        dx, dy = bx - ax, by - ay
        d = (dx * dx + dy * dy).root().least(1e-5)
        g = net("GeometryNodePoints", {0: count.v, 1: net.xyz((ax + dx * t).v, (ay + dy * t).v)}).outputs[0]
        g = store(net, g, "ak_cote", net.xyz((dy / d * -1).v, (dx / d).v), "FLOAT_VECTOR", "POINT")
    t = N(net, net("GeometryNodeInputIndex").outputs[0]) / (count - 1).least(1)
    return store(net, g, AGE, t.v, domain="POINT")


def heard(net, I, snd, t):
    """Force de chaque bande, de 0 à 1 : grave à gauche, aigu à droite, réparties comme on les entend"""
    lo, hi, count = N(net, I["Fréquence basse"]).least(1), N(net, I["Fréquence haute"]).least(2), N(net, I["Bandes"]).round().least(2)
    k = N(net, net("GeometryNodeInputIndex").outputs[0])
    ratio = (hi / lo).least(1.001)
    a, b = lo * ratio ** (k / count), lo * ratio ** ((k + 1) / count)
    fall, out = N(net, I["Retombée"]).least(0) / 3 / N(net, I["Cadence"]).least(1), None
    for j in range(4):                                  # monte d'un coup, redescend doucement
        n = net("GeometryNodeSampleSoundFrequencies", {"Time": (t - fall * j).v, "Low": a.v, "High": b.v})
        n.inputs["Sound"].default_value = snd
        v = N(net, n.outputs[0]) * (1 - j * .3)
        out = v if out is None else out.least(v)
    return out.least(0)


def wave(net, I, pic, t):
    """Hauteur de l'onde, de -1 à 1, autour de l'instant montré"""
    at = ((t + (N(net, named(net, AGE)) - .5) * N(net, I["Durée montrée"]) * .001) * float(pic["ak_debit"])).round()
    inside = at.over(-.5) * at.under(float(pic["ak_long"]) - .5)
    cell, w, h = (at / 3 + 1e-4).floor(), float(pic.size[0]), float(pic.size[1])
    row = (cell / w + 1e-6).floor()
    n = net("GeometryNodeImageTexture", {"Vector": net.xyz(((cell - row * w + .5) / w).v, ((row + .5) / h).v)}, interpolation="Closest", extension="EXTEND")
    n.inputs["Image"].default_value = pic
    c, which = [N(net, v) for v in net("FunctionNodeSeparateColor", {0: n.outputs["Color"]}).outputs[:3]], (at - cell * 3).round()
    return (c[0] * which.under(.5) + c[1] * which.over(.5) * which.under(1.5) + c[2] * which.over(1.5)) * inside


def drawing(kind, src, road, look, side):
    def body(net, geo, I):
        main, _solid, _curves, halos = split(net, geo, I["Matière"])
        count = N(net, I["Bandes" if kind == "spectrum" else "Points"]).round().least(2).most(4000)
        g, t = rail(net, geo, I, road, count), N(net, I["Temps"])
        v = N(net, 0.0) if src is None else heard(net, I, src, t) if kind == "spectrum" else wave(net, I, src, t)
        v = v * N(net, I["Niveau"]) * (t.over(-1e-4) if kind == "spectrum" else 1)      # avant le début, Blender mesurerait la première image
        if kind == "spectrum":
            v = v ** .5                                 # l'oreille entend un écart, pas un rapport : sinon les aigus ne se verraient pas
        tall, thick = u(net, I, "Hauteur"), u(net, I, "Épaisseur").least(1e-4)
        g = store(net, g, "ak_haut", (v * tall).v, domain="POINT")
        hgt = N(net, named(net, "ak_haut"))
        nx, ny = xy(net, named(net, "ak_cote", "FLOAT_VECTOR"))
        both = kind == "spectrum" and side == 0
        sign = -1 if side == 2 else 1
        turn = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, (nx * -1).op("ARCTAN2", ny).v)}).outputs[0]
        lift = lambda geo, k: net("GeometryNodeSetPosition", {0: geo, "Offset": net.xyz((nx * hgt * k).v, (ny * hgt * k).v)}).outputs[0]
        if look == "Barres":
            unit = net("GeometryNodeMeshGrid", {0: 1.0, 1: 1.0, 2: 2, 3: 2}).outputs[0]
            high = (hgt * (2 if both else 1)).least(0) if kind == "spectrum" else abs(hgt)
            out = net("GeometryNodeInstanceOnPoints", {"Points": g if both else lift(g, .5 * sign), "Instance": unit, "Rotation": turn, "Scale": net.xyz(thick.v, (high + thick * .25).v, 1.0)}).outputs[0]
        elif look == "Points":
            unit = net("GeometryNodeMeshCircle", {"Vertices": 16, "Radius": .5}, fill_type="NGON").outputs[0]
            pts = join(net, lift(g, 1.0), lift(g, -1.0)) if both else lift(g, float(sign))
            out = net("GeometryNodeInstanceOnPoints", {"Points": pts, "Instance": unit, "Scale": net.xyz(thick.v, thick.v, 1.0)}).outputs[0]
        else:
            lines = []
            for k in (1.0, -1.0) if both else (float(sign),):
                c = net("GeometryNodePointsToCurves", {0: lift(g, k)}).outputs[0]
                lines.append(ribbon(net, c, thick))
            out = join(net, *lines)
        out = net("GeometryNodeRealizeInstances", {0: out}).outputs[0]
        out = net("GeometryNodeSetMaterial", {"Geometry": out, "Material": I["Matière 2"]}).outputs[0]
        keep = net("FunctionNodeCompare", {0: I["Garder le calque"], 1: 50.0}, data_type="FLOAT", operation="GREATER_EQUAL").outputs[0]
        kept = net("GeometryNodeSwitch", {0: keep, 2: main}, input_type="GEOMETRY").outputs[0]
        return join(net, kept, out, halos)
    return body


def recipe(o, i, kind, name, _letters):
    from .fx import prop
    pick = lambda k: int(o.get(prop(i, k), 0))
    x, src = given(o, i), None
    if x is not None:
        src = bpy.data.sounds.load(bpy.path.abspath(x["ak_son"]), check_existing=True) if kind == "spectrum" else picture(x["ak_son"])
    look, side, road = LOOKS[pick("dessin")], pick("cote") if kind == "spectrum" else 1, pick("ligne") == 1 and o.type in {"CURVE", "FONT"}
    return drawing(kind, src, road, look, side), f"{name} ({look}, {side}{', tracé' if road else ''}) · {src.name if src else 'aucun son'}"


def clock(o, m, sid, name, i, scene):
    """Temps lu dans le son, et son niveau tel qu'on l'entend"""
    x = given(o, i)
    c = o.driver_add(f'modifiers["{m.name}"].properties.inputs.{sid}.value')
    for k in list(c.modifiers):
        c.modifiers.remove(k)
    d = c.driver
    d.type = "SCRIPTED"

    def var(n, ident, path, kind="OBJECT"):
        v = d.variables.new()
        v.name = n
        v.targets[0].id_type = kind
        v.targets[0].id, v.targets[0].data_path = ident, path
    var("f", scene, "render.fps", "SCENE")
    var("b", scene, "render.fps_base", "SCENE")
    if name == "Cadence":
        d.expression = "f/b"
    elif x is None:
        d.expression = "0"
    elif name == "Niveau":
        var("d", x, '["ak_db"]')
        d.expression, sid = "pow(10,d/20)", x.get("ak_sid")
        from . import sound
        there = lambda: scene.sequence_editor and scene.sequence_editor.strips_all.get(sid or "")
        if not there():
            sound.settle(scene)
            sid = x.get("ak_sid")
        if there():                                     # hors de sa barre, le calque se tait ; lu sur la bande elle-même, donc aussi sans l'extension
            for n, p in (("a", "left_handle"), ("z", "right_handle")):
                var(n, scene, f'sequence_editor.strips_all["{sid}"].{p}', "SCENE")
            d.expression += "*(a<=frame<z)"
    elif "ak_remap" in x:
        var("r", x, '["ak_remap"]')
        d.expression = "r"
    else:
        var("z", x, '["ak_start"]')
        d.expression = "(frame-z)*b/f"


def pick(o, i):
    """À la pose : le seul son de la compo est pris tout de suite"""
    from .fx import prop
    s = next(iter(o.users_scene), None)
    L = [x for x in s.objects if x.get("ak_son") and x != o] if s else []
    if len(L) == 1:
        o[prop(i, "carte")] = L[0]


def refresh(x):
    """Le son de ce calque a changé de fichier, ou de temps"""
    from . import fx
    for o in bpy.data.objects:
        if any(k in KINDS and o.get(fx.prop(i, "carte")) == x for i, k, _on in fx.stack(o)):
            fx.rebuild(o)
