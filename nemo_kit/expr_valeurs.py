"""Les valeurs que lisent et écrivent les expressions : clés, unités, courbes calculées"""
import math
import re
import bpy
from . import ancre, cadres, expr_3d, marques_calque, reperes, valeurs
from .comp import PX
from .decor_marques import ailleurs, rafraichit
from .expr_notes import TEXT, _res, rec
from .reperes import OPA, ROT, T

WRONG = {"tableau": "Il faut un tableau entre crochets, par exemple [1, 2, 3]", "objet": "Il faut un objet entre accolades, par exemple {x: 0, y: 0}", "matrice": "Il faut des lignes de nombres, par exemple [[1, 0], [0, 1]]",
         "lignes": "Toutes les lignes de la matrice doivent avoir le même nombre de valeurs", "valeur": "Seulement des nombres, des textes, true, false, null, des tableaux et des objets, sans calcul", "vide": "Il manque une valeur entre deux virgules"}


def flat(v):
    return list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v


# ---------------------------------------------------------------- lire les valeurs, en unités Blender
def base(o, p):
    """Valeur sans clé ni expression"""
    if p == TEXT:
        r = rec(o, p)
        return r["base"] if r and r.get("base") is not None else o.data.body
    r = rec(o, p)
    if r and r.get("base") is not None:                 # la position d'un calque reste la sienne, l'expression s'y ajoute ; celle d'un objet 3D est remplacée
        return flat(r["base"])
    if p == OPA:
        return o.get("ak_opacite", 100.0)
    try:
        return flat(o.path_resolve(p))
    except ValueError:
        return 0.0


def raw(o, p, f):
    """Valeur donnée par les clés, avant l'expression"""
    v = base(o, p)
    if p == TEXT:
        from . import source_text
        k = source_text.at(o, f)
        return v if k is None else k
    for fc in T().curves_for(o, p):
        if isinstance(v, list):
            v[fc.array_index] = fc.evaluate(f)
        else:
            v = fc.evaluate(f)
    if p == "location":
        w = curved(o, f)
        v = [a + b for a, b in zip(v, w)]
    return v


def curved(o, f):
    from . import traj, traj_cles
    return traj.offset(o, f) if traj_cles.on(o) else (0.0, 0.0, 0.0)


def _own(path):
    """« ["ak_anc"][1] » → la propriété, puis « 1] »"""
    a, b, n = path.partition('"][')
    return (a + '"]', n) if b else (path, "")


def shape(o, p):
    """Composantes vues par l'expression : liste d'indices, ou None pour un nombre"""
    if p == ROT and not ailleurs(o):
        return None
    if p in {ROT, "location", "scale", ancre.PATH}:
        return reperes.comps(o, p)
    if p in {OPA, TEXT}:
        return None
    v = o.path_resolve(p)
    return list(range(len(v))) if hasattr(v, "__len__") else None


def out(o, p, v):
    """Unités Blender → ce que lit l'expression (pixels, %, degrés)"""
    if p == ROT and not ailleurs(o):
        return valeurs.to_ae(o, p, 2, v[2])
    if p in {"location", ROT, "scale"}:
        return [valeurs.to_ae(o, p, i, v[i]) for i in reperes.comps(o, p)]
    if p == ancre.PATH:
        return [v[i] - ancre.zero(o)[i] for i in reperes.comps(o, p)]
    return list(v) if isinstance(v, (list, tuple)) else v


def rect(o):
    """Cadre du calque autour de son point d'ancrage : gauche, haut, largeur, hauteur, en pixels"""
    if o.type in {"EMPTY", "CAMERA", "LIGHT"} and "ak_ctl" not in o:
        return 0.0, 0.0, 100.0, 100.0
    B = cadres.box(o)
    x, y = [b.x for b in B], [b.y for b in B]
    return min(x) * PX, -max(y) * PX, (max(x) - min(x)) * PX, (max(y) - min(y)) * PX


def marks(name):
    """Les marqueurs de la compo, ou ceux d'un calque"""
    s, o = bpy.context.scene, marques_calque.layer(name)
    if o is not None:
        return marques_calque.told(o, s)
    fps = s.render.fps / s.render.fps_base
    return [((m.frame - s.frame_start) / fps, m.name, 0) for m in sorted(s.timeline_markers, key=lambda m: m.frame)]


# ---------------------------------------------------------------- calcul
def span(s=None):
    s = s or bpy.context.scene
    return s.frame_start, s.frame_end - s.frame_start + 2


def french(e):
    """Messages du moteur, dits simplement"""
    m = re.search(r"Can't find variable: (\S+)", e)
    if m:
        return f"« {m[1]} » n'existe pas"
    if "is not a function" in e:
        return f"ce n'est pas une fonction : {e.split(' is not a function')[0].split('. (')[0].split(' ')[-1]}"
    if "is not an object" in e:
        return "ce calque ou cette propriété n'a pas ça : " + (re.search(r"evaluating '([^']*)'", e) or ["", e])[1]
    for a, b in (("Unexpected token", "écriture inattendue ici"), ("Unterminated string constant", "guillemet jamais refermé"), ("Error: ", "")):
        if e.startswith(a):
            return b + e[len(a):] if not b or "Error" in a else b
    return e


def write(o, p, r):
    """Pose le résultat dans les pilotes"""
    k = (o.name, p)
    good = r["on"] and not r.get("err") and k in _res
    if p == TEXT:
        from . import source_text
        source_text.apply(o)
        return
    if not good:
        undrive(o, p)
        return
    f0, rows = _res[k]
    S = shape(o, p)
    if p == "location" and expr_3d.CHEZ not in r:
        fcs = {c.array_index: c for c in T().curves_for(o, p)}
        for i in (0, 1, 2):
            if i not in S:
                continue
            still = o.location[i]
            _curve(o, "delta_location", i, f0, [v[i] - (fcs[i].evaluate(f0 + n) if i in fcs else still) for n, v in enumerate(rows)])
        return
    for i in S or [2 if p == ROT else None]:
        _curve(o, p, i, f0, [v if i is None else v[i] for v in rows])


def _curve(o, p, i, f0, Y):
    """Pilote natif « frame » qui porte une valeur par image"""
    import numpy as np
    calque, (o, p) = o, expr_3d.bloc(o, p)
    ad = o.animation_data
    d = next((d for d in ad.drivers if d.data_path == p and (i is None or d.array_index == i)), None) if ad else None
    if d is not None and (d.driver.expression != "frame" or any(v.name != "frame" for v in d.driver.variables)):
        o.driver_remove(p) if i is None else o.driver_remove(p, i)
        d = None
    Y = np.asarray(Y, np.float32)
    X = np.arange(f0, f0 + len(Y), dtype=np.float32)
    if not len(Y) or np.ptp(Y) < 1e-7:
        X, Y = X[:1], Y[:1]
    co = np.stack((X, Y), 1).ravel()
    if d is None:
        d = o.driver_add(p) if i is None else o.driver_add(p, i)
        d.driver.type, d.driver.expression, d.extrapolation = "SCRIPTED", "frame", "CONSTANT"
        for m in list(d.modifiers):
            d.modifiers.remove(m)
    P = d.keyframe_points
    if len(P) == len(X):
        was = np.empty(len(co), np.float32)
        P.foreach_get("co", was)
        if np.array_equal(was, co):
            return
    else:
        P.clear()
        P.add(len(X))
    P.foreach_set("co", co)
    P.foreach_set("interpolation", [1] * len(X))
    d.update()
    rafraichit(calque)


def undrive(o, p):
    r = rec(o, p)
    if r and expr_3d.CHEZ in r:                         # un objet 3D : le pilote est sur la propriété elle-même, et l'objet reprend sa valeur
        b, q = expr_3d.bloc(o, p)
        if any(d.driver.expression == "frame" for d in expr_3d.pilotes(o, p)):
            b.driver_remove(q)
            _put(b, q, base(o, p))
            rafraichit(o)
        return
    q = "delta_location" if p == "location" else p
    ad = o.animation_data
    if ad and any(d.data_path == q and d.driver.expression == "frame" for d in ad.drivers):
        if p != "location":
            o.driver_remove(q)
        else:
            from . import traj, traj_cles
            for i in [d.array_index for d in ad.drivers if d.data_path == q and d.driver.expression == "frame"]:      # le rang du calque a son propre pilote (index.py)
                o.driver_remove(q, i)
            o.delta_location[0] = o.delta_location[1] = 0
            if reperes.is_3d(o):
                o.delta_location[2] = 0
            if traj_cles.on(o):
                traj.settle(o, True)
        if p != "location":
            _put(o, p, base(o, p))
        o.update_tag()


def _put(o, p, v):
    if p == OPA:
        o["ak_opacite"] = float(v)
    elif p.startswith('["'):
        o[p[2:-2]] = math.floor(v + .5) if type(o.get(p[2:-2])) is int else v
    else:
        setattr(o, p, v)
