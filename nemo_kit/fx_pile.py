"""La pile d'effets d'un calque : lire ses effets, leurs réglages, et ce qui leur va"""
import json
import math
import bpy
from . import decor_marques, fract_table, fx_dosage_lu, fx_table_085, fx_table_090, fx_table_plus, parents_lus
from .fx_groupes import TABLES
from .fx_table_3d import GLISSE
from .fx_noeuds import image_node
from .fx_table import C, CHOICE, CONTROL, F, FINE, FREE, FX, GROUPED, HOLES, I, J, L, OLD, PATHS, S, STEP, STILL, TINT, TITLES
from .langue import ailleurs
from .reperes import T

START = {k: {q[0]: q[3] for q in t.PARAMS} for k, t in TABLES.items()}
FOLDER = ()                                             # effets possibles sur un dossier entier, donnés par precomp.py
REFAIRE = []                                            # refaire la pile d'un dossier entier, donné par precomp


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
    """Les réglages que montre un effet, puis ceux de son dosage"""
    return own(kind, o, i) + (fx_dosage_lu.siens(o, i) if o is not None else [])


def own(kind, o=None, i=0):
    """Le seuil de lueur ne sert que sur toute la compo, sa couleur que sur un calque."""
    if kind == "texte" and o is not None:
        from .text_lu import shown
        return shown(o, i)
    if kind in TABLES and o is not None:                # un réglage sans effet se cache, sauf s'il a des clés
        live = {c.data_path for c in T().curves_of(o)}
        get = lambda k: o.get(prop(i, k), START[kind][k]) or (1 if path(i, k) in live else 0)
        return [q for q in FX[kind][3] if path(i, q[0]) in live or not TABLES[kind].idle(q[0], get)]
    if kind == "matiere" and o is not None and not o.get(prop(i, "degrade"), 0) and not any(c.data_path == path(i, "degrade") for c in T().curves_of(o)):
        return [q for q in FX[kind][3] if q[0] not in GLISSE]
    hide = {"seuil"} if o is None or not o.get("ak_adjust") else {"couleur"}
    if kind == "mosaic" and hide == {"couleur"}:        # sur toute la compo, les blocs restent carrés
        return FX[kind][3][:1]
    out = [p for p in FX[kind][3] if kind != "glow" or p[0] not in hide]
    entier = o is not None and (o.get("ak_adjust") or "ak_filme" in o or kind in GROUPED and o.get("ak_bloc"))      # sur une image entière, le compositeur floute déjà finement
    return [p for p in out if p[0] != "qualite"] if entier and kind in FINE else out


AIM = ("Fond et contour", "Fond seul", "Contour seul")
AIMED = PATHS - {"boole", "forme", "camembert"} | {"lut", "turb", "wave", "twirl", "bulge", "disp", "pin", "wipe", "radial", "stores", "grain", "fill", "invert", "tint", "hue", "bright", "ramp", "curves", "levels", "fractal", "expo", "postcol", "seuil", "tri", "quatre", "grille", "damier", "rough",
                             "warp", "bezier", "bend", "polar", "transfo", "gwipe", "iris", "blocks", "luma", "hatch", "bw", "vib", "swap", "rramp", "sweep", "flare", "bolt"} | fx_table_plus.AIMED | fx_table_085.AIMED | fx_table_090.AIMED | fract_table.KINDS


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
    """Les autres noms d'un effet : les autres langues, son ancien nom, ceux des scripts d'After"""
    w = OLD.get(kind)
    return [*ailleurs(FX[kind][0]), *((w, *ailleurs(w)) if w else ()), *TITLES.get(kind, ())]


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
    decor_marques.rafraichit(o)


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
            return next(((i, kind, q) for q in FX[kind][3] if q[0] == key), None) or ((i, kind, fx_dosage_lu.SPEC[key]) if key in fx_dosage_lu.SPEC and fx_dosage_lu.on(o, i) else None)
    return None


EXPO = '["ak_rg'                                        # un réglage exposé, sur l'exemplaire d'une compo (expose.py)


def label(o, p, ci=None):
    """Nom d'une propriété sur ce calque : deux effets peuvent nommer différemment le même réglage"""
    if o and p.startswith(EXPO) and p[2:-2] in o:
        return o.id_properties_ui(p[2:-2]).as_dict().get("description") or T().name_of(p, ci)
    q = spec(o, p) if o else None
    return q[2][1] if q else T().name_of(p, ci)


def swatch(o, p):
    """Le champ de la couleur que montre cette ligne de la timeline, ou une phrase vide"""
    if p.startswith(EXPO):
        v = o.get(p[2:-2])
        return p if hasattr(v, "__len__") and not isinstance(v, str) and len(v) == 4 else ""
    q = spec(o, p)
    return f"ak_c{q[0]}_{[x[0] for x in FX[q[1]][3]].index(q[2][0])}" if q and q[2][2] == C else ""


def paths(o):
    return [path(i, q[0]) for i, kind, _on in stack(o) for q in params(kind, o, i) if q[2] not in FREE and (kind, q[0]) not in STILL and (kind, q[0]) not in CHOICE]


def where(o):
    if o.get("ak_adjust"):
        return "A"
    if "ak_feuille" in o and "ak_dessous" in o:         # l'image d'une compo filmée
        return "I"
    if "ak_ctl" in o:
        return "D"
    if decor_marques.ailleurs(o) or decor_marques.modele(o):       # un objet de la scène 3D, ou un modèle importé : il a ses effets à lui
        return "3"
    if not o.get("ak_calque"):
        return ""
    return "F" if o.type in {"CURVE", "FONT", "GREASEPENCIL"} else "I"


def fits(o, kind):
    """Cet effet va-t-il sur ce calque ou ce dossier ?"""
    w = where(o)
    if w == "3":
        return w in FX[kind][2]
    if kind in {"texte", "chemin", "vertical", "boite", "souligne", "ecrire", "frappe"} and o.type != "FONT":
        return False
    if kind in {"rope", "forme", "camembert"}:
        return o.type == "CURVE" and w == "F"
    if kind in PATHS | {"tube", "extrude"} and o.type not in {"CURVE", "FONT"}:
        return False
    if kind in {"choke", "shatter", "particles", "grains", "feu"} and o.type == "GREASEPENCIL":
        return False
    if kind == "shift":                                 # il faut plusieurs moments à montrer
        from .fx_noeuds import able as moving
        return w == "I" and moving(o)
    if kind == "turn":
        return o.type == "GREASEPENCIL"
    if kind == "follow":
        return o.type in {"EMPTY", "CAMERA", "LIGHT", "MESH", "CURVE", "FONT", "GREASEPENCIL", "ARMATURE"} and w != "A"
    if kind in CONTROL:
        return bool(w) or o.type in {"EMPTY", "CAMERA", "LIGHT", "MESH", "ARMATURE"}
    if w == "D" and "ak_filme" in o:
        return kind in TINT | HOLES | GROUPED | {"shadow", "glow"}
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


def hold(o, p, f):
    """Une case ou une liste garde sa valeur jusqu'à la clé suivante, comme dans After"""
    s = spec(o, p) if isinstance(o, bpy.types.Object) else None
    if s and (s[1], s[2][0]) in STEP:
        for fc in T().curves_for(o, p):
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < .02:
                    k.interpolation = "CONSTANT"


def needs(o):
    """Les calques dont celui-ci a besoin pour se dessiner ou se placer"""
    return [x for i, k, _on in stack(o) if k not in CONTROL for q in FX[k][3] if q[2] == L for x in [o.get(prop(i, q[0]))] if isinstance(x, bpy.types.Object)] + parents_lus.ups(o)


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


def carte(o, i):
    """Le calque qui sert de carte de déplacement, s'il porte une image"""
    x = o.get(prop(i, "carte"))
    return x if isinstance(x, bpy.types.Object) and x != o and image_node(x) else None
