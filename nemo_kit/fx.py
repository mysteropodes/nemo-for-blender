"""Effets à la manière d'After : une pile par calque, réglages animables rangés dans le calque lui-même.
Chaque réglage est une propriété « fx<numéro>_<réglage> » de l'objet ; matières, géométrie et composite la lisent."""
import json
import math
import bpy
from . import curves, multiparent
from .fx_table import C, CATS, CHOICE, CONTROL, F, FREE, FX, GEO, GRID, GROUP, GROUPED, I, ITEMS, J, L, OLD, PATHS, S, SLOTS, STEP, STILL, TITLES, WORDS, bad, editing
from .langue import other
from .units import T

FOLDER = ()                                             # effets possibles sur un dossier entier, donnés par precomp.py


def stack(o):
    """[[numéro, sorte, actif], …] dans l'ordre d'application"""
    try:
        return json.loads(o.get("ak_fx", "[]"))
    except (TypeError, ValueError):
        return []


def full(o):
    """[(numéro, sorte, actif, dossier d'où vient l'effet ou None), …] : les effets du calque, puis ceux de ses dossiers"""
    out = [(*s, None) for s in stack(o)]
    try:
        out += [(i, k, on, bpy.data.objects.get(name)) for i, k, on, name in json.loads(o.get("ak_fxs", "") or "[[]]")[0]]
    except (TypeError, ValueError):
        pass
    return out


def params(kind, o=None, i=0):
    """Le seuil de lueur ne sert que sur toute la compo, sa couleur que sur un calque."""
    if kind == "texte" and o is not None:
        from .text_range import shown
        return shown(o, i)
    hide = {"seuil"} if o is None or not o.get("ak_adjust") else {"couleur"}
    if kind == "mosaic" and hide == {"couleur"}:        # sur toute la compo, les blocs restent carrés
        return FX[kind][3][:1]
    return [p for p in FX[kind][3] if kind != "glow" or p[0] not in hide]


AIM = ("Fond et contour", "Fond seul", "Contour seul")
AIMED = PATHS - {"boole"} | {"lut", "turb", "wave", "twirl", "bulge", "disp", "pin", "wipe", "radial", "stores", "grain", "fill", "invert", "tint", "hue", "bright", "ramp", "curves", "levels", "fractal", "expo", "postcol", "seuil", "tri", "quatre", "grille", "damier", "rough",
                             "warp", "bezier", "bend", "polar", "transfo", "gwipe", "iris", "blocks", "luma", "hatch", "bw", "vib", "swap", "rramp", "sweep", "flare", "bolt"}


def aimed(o, i, kind):
    """Cet effet peut-il viser le fond ou le contour ? Il faut un contour sur le calque"""
    return kind in AIMED and o.type in {"CURVE", "FONT"} and any(k == "stroke" and on for _n, k, on in stack(o))


def aim(o, i, kind):
    """0 : fond et contour, 1 : fond seul, 2 : contour seul"""
    return int(o.get(f"fx{i}_vise", 0)) if aimed(o, i, kind) else 0


def title(o, i, kind):
    """Nom affiché de l'effet : celui qu'on lui a donné, sinon le sien"""
    return o.get("ak_fxn", {}).get(str(i)) or FX[kind][0]


def spoken(kind):
    """Les autres noms d'un effet : l'autre langue, son ancien nom, ceux des scripts d'After"""
    w = OLD.get(kind)
    return [other(FX[kind][0]), *((w, other(w)) if w else ()), *TITLES.get(kind, ())]


def names(o, i, kind):
    n = title(o, i, kind)
    return [n] if n != FX[kind][0] else [n, *spoken(kind), kind]


def rename(o, i, name):
    kind = next(k for n, k, _on in stack(o) if n == i)
    d = dict(o.get("ak_fxn", {}))
    d.pop(str(i), None)
    if name.strip() and name.strip() != FX[kind][0]:
        d[str(i)] = name.strip()
    o["ak_fxn"] = d
    o.update_tag()


def unique(o, i, kind):
    """« Curseur 2 » quand il y en a déjà un, pour que les expressions les distinguent"""
    have, n = {title(o, k, q) for k, q, _on in stack(o) if k != i}, 1
    while (w := FX[kind][0] + (f" {n}" if n > 1 else "")) in have:
        n += 1
    if n > 1:
        rename(o, i, w)


def prop(i, key):
    return f"fx{i}_{key}"


def path(i, key):
    return f'["fx{i}_{key}"]'


def spec(o, p):
    """'["fx3_rayon"]' → (numéro, sorte, réglage) ou None"""
    if not p.startswith('["fx'):
        return None
    n, _, key = p[4:-2].partition("_")
    for i, kind, _on in stack(o):
        if str(i) == n:
            return next(((i, kind, q) for q in FX[kind][3] if q[0] == key), None)
    return None


def label(o, p, ci=None):
    """Nom d'une propriété sur ce calque : deux effets peuvent nommer différemment le même réglage"""
    q = spec(o, p) if o else None
    return q[2][1] if q else T().name_of(p, ci)


def paths(o):
    return [path(i, q[0]) for i, kind, _on in stack(o) for q in params(kind, o, i) if q[2] not in FREE and (kind, q[0]) not in STILL and (kind, q[0]) not in CHOICE]


def where(o):
    if o.get("ak_adjust"):
        return "A"
    if "ak_ctl" in o:
        return "D"
    if not o.get("ak_calque"):
        return ""
    return "F" if o.type in {"CURVE", "FONT", "GREASEPENCIL"} else "I"


def fits(o, kind):
    """Cet effet va-t-il sur ce calque ou ce dossier ?"""
    w = where(o)
    if kind in {"texte", "chemin"} and o.type != "FONT":
        return False
    if kind == "rope":
        return o.type == "CURVE" and w == "F"
    if kind in PATHS | {"tube", "extrude"} and o.type not in {"CURVE", "FONT"}:
        return False
    if kind in {"choke", "shatter", "particles"} and o.type == "GREASEPENCIL":
        return False
    if kind == "shift":                                 # il faut plusieurs moments à montrer
        from .fx_shift import able as moving
        return w == "I" and moving(o)
    if kind == "turn":
        return o.type == "GREASEPENCIL"
    if kind == "follow":
        return o.type in {"EMPTY", "CAMERA", "LIGHT", "MESH", "CURVE", "FONT", "GREASEPENCIL", "ARMATURE"} and w != "A"
    if kind in CONTROL:
        return bool(w) or o.type in {"EMPTY", "CAMERA", "LIGHT", "MESH", "ARMATURE"}
    if w == "D":                                        # une image entière, celle d'un bloc, en reçoit davantage
        return kind in FOLDER or kind in GROUPED and bool(o.get("ak_bloc")) and bpy.app.version >= (5, 3)
    return bool(w) and w in FX[kind][2]


def clamp(q, v):
    lo, hi = q[4], q[5]
    return max(lo if lo is not None else v, min(hi if hi is not None else v, v))


def cast(q, v, o=None, i=0):
    """La valeur dans le genre du réglage"""
    if q[2] == F:
        return clamp(q, float(v))
    if q[2] == I:
        v = math.floor(clamp(q, float(v)) + .5)
        return min(v, max(1, len(items(o, i)))) if o and q[0] == "choix" else v
    return str(v) if q[2] in {S, J} else tuple(v)


def items(o, i):
    """Les éléments d'une liste déroulante"""
    return [t for t in str(o.get(prop(i, "elements"), "")).split("\n") if t]


def put_text(o, i, q, v):
    """Un texte, ou une donnée écrite en JavaScript. Rend pourquoi elle ne va pas, ou rien : l'ancienne reste alors en place"""
    from . import exprs, fx_lut
    if q[0] == "fichier":
        err = fx_lut.give(o, i, str(v))
        if err is None:
            rebuild(o)
        return err
    v, k = str(v), (o.name, i)
    err = exprs.wrong(next(s[1] for s in stack(o) if s[0] == i), v) if q[2] == J else None
    if err:
        bad[k] = v, err
        return err
    bad.pop(k, None)
    if q[0] == "elements":
        v = "\n".join([t.strip() for t in v.split("\n") if t.strip()][:ITEMS]) or "1"
    o[prop(i, q[0])] = v
    if q[0] == "elements" and not exprs.on(o, path(i, "choix")):
        o[prop(i, "choix")] = min(o.get(prop(i, "choix"), 1), len(items(o, i)))
    o.update_tag()
    return None


def hold(o, p, f):
    """Une case ou une liste garde sa valeur jusqu'à la clé suivante, comme dans After"""
    s = spec(o, p) if isinstance(o, bpy.types.Object) else None
    if s and (s[1], s[2][0]) in STEP:
        for fc in T().curves_for(o, p):
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < .02:
                    k.interpolation = "CONSTANT"


def set_param(o, i, q, v):
    from . import exprs
    if q[2] in {S, J}:
        return put_text(o, i, q, v)
    if q[2] == L:
        if v is None:
            o.pop(prop(i, q[0]), None)
        else:
            o[prop(i, q[0])] = v
        o.update_tag()
        if q[0] != "calque":                            # une carte se branche dans la matière ou la géométrie
            rebuild(o)
        return
    v = cast(q, v, o, i)
    p = path(i, q[0])
    if exprs.on(o, p):
        v = [exprs.nudge(o, p, k, w) for k, w in enumerate(v)] if q[2] == C else cast(q, exprs.nudge(o, p, None, v), o, i)
    if q[0] == "genre" and (3 in (v, o.get(prop(i, q[0])))) and any(n == i and k == "tube" for n, k, _on in stack(o)):      # un ressort est plus serré qu'une corde : sa longueur de tour suit, si elle n'a pas été touchée
        a, b = (110.0, 45.0) if v == 3 else (45.0, 110.0)
        if o.get(prop(i, "tour")) == a:
            o[prop(i, "tour")] = b
    o[prop(i, q[0])] = v
    o.update_tag()
    if any((k, q[0]) in CHOICE for n, k, _on in stack(o) if n == i):
        rebuild(o)


def needs(o):
    """Les calques dont celui-ci a besoin pour se dessiner ou se placer"""
    return [x for i, k, _on in stack(o) if k not in CONTROL for q in FX[k][3] if q[2] == L for x in [o.get(prop(i, q[0]))] if isinstance(x, bpy.types.Object)] + multiparent.ups(o)


def able(o, kind, x):
    """Ce calque peut-il être choisi dans cet effet ? Jamais en rond : A qui dépend de B qui dépend de A"""
    if kind in {"spectrum", "scope"} and "ak_son" not in x or kind == "particles" and x.type not in {"MESH", "CURVE", "FONT"}:
        return False
    if x == o or kind in {"follow", "chemin"} and x.type != "CURVE" or kind == "boole" and x.type not in {"CURVE", "FONT"}:
        return False
    if kind in CONTROL:
        return True
    seen, todo = set(), [x]
    while todo:
        y = todo.pop()
        if y == o:
            return False
        if y not in seen:
            seen.add(y)
            todo += needs(y)
    return True


def complete(o):
    """Un effet posé par une version d'avant reçoit les réglages arrivés depuis"""
    for i, kind, _on in stack(o):
        if kind == "glow" and prop(i, "strength") in o:      # posée par la 0.7.0 dans un Blender anglais, sous un nom que la matière ne lisait pas
            old = o.pop(prop(i, "strength"))
            declare(o, i, next(q for q in FX[kind][3] if q[0] == "force"))
            o[prop(i, "force")] = old
        for q in FX[kind][3]:
            if q[2] != L and prop(i, q[0]) not in o:
                declare(o, i, q)


def save(o, st):
    o["ak_fx"] = json.dumps(st)
    rebuild(o)


def rebuild(o):
    """Reconstruit tout ce que la pile du calque demande : matière, géométrie, ou composite de la compo."""
    from . import follow, fx_build, fx_color, fx_comp, fx_shift, fx_turn, precomp
    complete(o)
    follow.build(o)
    fx_turn.build(o)
    if precomp.is_ctl(o):
        precomp.rebuild(o)
        return
    if o.get("ak_adjust"):
        o.update_tag()                                  # sinon les réglages tout neufs se lisent à zéro
        for s in o.users_scene:
            fx_comp.build(s)
        return
    fx_build.build(o)
    fx_color.build(o)
    fx_shift.sweep()
    o.update_tag()


def declare(o, i, q):
    name = prop(i, q[0])
    o[name] = tuple(float(c) for c in q[3]) if q[2] == C else cast(q, q[3])
    ui = o.id_properties_ui(name)
    if q[2] == C:
        ui.update(subtype="COLOR", min=0.0, max=1.0, description=q[1])
    elif q[2] in {S, J}:
        ui.update(description=q[1])
    else:
        ui.update(description=q[1], **{k: type(o[name])(v) for k, v in (("min", q[4]), ("max", q[5])) if v is not None})


def add(context, o, kind):
    st = stack(o)
    i = next((n for n in range(1, SLOTS + 1) if n not in {s[0] for s in st}), None)
    if i is None:
        return None
    for q in FX[kind][3]:
        if q[2] != L:
            declare(o, i, q)
    if kind in GROUP:                                   # effect("Point")(1) est le point entier ; dans un projet d'avant la 0.8, c'était X seul
        o[prop(i, "groupe")] = 1
    if kind == "curves":
        curves.tree(o, i)
    if kind == "texte":
        from .text_range import start
        start(o, i)
    if kind == "turn":
        from .fx_turn import start
        start(o, i)
    if kind == "rough":
        from .fx_rough import start
        start(o, i)
    if kind in {"tube", "extrude"}:
        tones(o, i, kind)
    from .fx_plus import start
    start(o, i, kind)
    save(o, st + [[i, kind, True]])
    if kind in CONTROL:
        unique(o, i, kind)
    return i


def tones(o, i, kind):
    """Tube et extrusion partent des couleurs du calque : celle du trait, sinon celle de la forme"""
    from .layers import flat_color
    s = next((n for n, k, on in stack(o) if k == "stroke" and on), None)
    c = flat_color(o)
    if kind == "tube" and s:
        c = tuple(o.get(prop(s, "couleur"), c))[:3]
        o[prop(i, "largeur")] = max(36.0, o.get(prop(s, "largeur"), 8.0) * 1.5)
        o[prop(i, "fond")] = float(o.get(prop(s, "fond"), 0.0))
    dark = tuple(v * k + a for v, k, a in zip(c, (.24, .16, .3), (.006, 0, .02)))      # une ombre un peu violette, jamais grise
    o[prop(i, "couleur")] = (*(c if kind == "tube" else (v * .7 + .3 for v in c)), 1.0)
    o[prop(i, "ombre")] = (*dark, 1.0)


def zone(context, L, i_of):
    """La zone de l'effecteur : le nul choisi avec les calques, sinon un nouveau, posé sur eux. Un seul nul pour tous"""
    from . import bench
    from .layers import add_layer
    z = next((o for o in context.selected_objects if o.type == "EMPTY" and "ak_ctl" not in o and not o.get("ak_adjust")), None)
    if z is None:
        z = bpy.data.objects.new("Zone", None)
        z.empty_display_type, z.empty_display_size = "PLAIN_AXES", .25
        at = sum((bench.center(o) for o in L[1:]), bench.center(L[0])) / len(L)
        add_layer(context, z)
        z.location = (at.x, at.y, 0)
    for o in L:
        if o in i_of and able(o, "effector", z):
            set_param(o, i_of[o], FX["effector"][3][0], z)


def drop(o, i):
    from . import exprs
    from .courbes import _drop
    for p in [p for p in exprs.recs(o) if p.startswith(f'["fx{i}_')]:
        exprs.remove(o, p)
    if str(i) in o.get("ak_fxn", {}):
        rename(o, i, "") if any(n == i for n, _k, _on in stack(o)) else o["ak_fxn"].pop(str(i))
    bad.pop((o.name, i), None)
    for k in [k for k in o.keys() if k.startswith(f"fx{i}_")]:
        if o.animation_data and o.animation_data.action:
            _drop(o, f'["{k}"]')
        del o[k]
    curves.drop(o, i)


def adjust_layer(context):
    """Calque d'effets : un nul invisible dont les effets touchent ce qui est dessous."""
    from .layers import add_layer
    o = bpy.data.objects.new("Calque d'effets", None)
    o.empty_display_type, o.empty_display_size = "PLAIN_AXES", .0001
    o["ak_adjust"], o["ak_vis"] = True, 1.0
    add_layer(context, o)
    if T():
        T().ensure_opacity(o)
    else:
        o["ak_opacite"] = 100.0
    return o


def show_controls(context):
    """Met « Effets » devant dans la colonne de gauche, comme le fait After à la pose d'un effet."""
    from .panes import show
    show(context, "Effets")
