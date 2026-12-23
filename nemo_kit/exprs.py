"""Expressions d'After, en JavaScript, sur n'importe quelle propriété.
Le moteur JavaScript calcule toute la durée de la compo d'un coup ; le résultat est rangé dans un pilote natif, image par image.
La lecture reste donc fluide, le rendu juste, et le fichier marche même sur un Blender sans Nemo Kit (sauf pour les textes).
On recalcule seulement quand ce que l'expression a lu change : clés, valeurs, autres calques, réglages d'effet, marqueurs."""
import json
import math
import re
import random
import bpy
from mathutils import Euler, Matrix, Vector
from . import anchor, js, multiparent, units
from .comp import PX, pixels
from .langue import other
from .units import OPA, ROT, T, in_comp

KEY, TEXT = "ak_exprs", '["ak_texte"]'
KEYS = {"TEXT": (TEXT, None), "ROT": (ROT, 2), "ROTX": (ROT, 0), "ROTY": (ROT, 1), "OPA": (OPA, None), "POSX": ("location", 0), "POSY": ("location", 1), "POSZ": ("location", 2), "ANCHOR": (anchor.PATH, None)}
_engine = None
_deps, _sig, _res, _off = {}, {}, {}, {}                # (calque, propriété) → ce qu'elle lit, son empreinte, son résultat ; courbure des trajectoires
_now, _open, _memo, _busy = [], [], {}, [False]
_held = set()                                           # (calque, propriété) qu'on est en train d'écrire : une faute de frappe garde le dernier résultat bon à l'écran


# ---------------------------------------------------------------- rangement
def recs(o):
    try:
        return json.loads(o.get(KEY, "{}"))
    except (TypeError, ValueError):
        return {}


def _save(o, R):
    if R:
        o[KEY] = json.dumps(R)
    elif KEY in o:
        del o[KEY]


def rec(o, p):
    return recs(o).get(p) if KEY in o else None


def on(o, p):
    """Cette propriété est-elle commandée par une expression qui marche ?"""
    r = rec(o, p)
    return bool(r and r["on"] and (not r.get("err") or (o.name, p) in _held and (o.name, p) in _res))


def flat(v):
    return list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v


# ---------------------------------------------------------------- lire les valeurs, en unités Blender
def base(o, p):
    """Valeur sans clé ni expression"""
    if p == TEXT:
        r = rec(o, p)
        return r["base"] if r and r.get("base") is not None else o.data.body
    if p != "location":
        r = rec(o, p)
        if r and r.get("base") is not None:
            return r["base"]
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
    from . import traj
    return traj.offset(o, f) if traj.on(o) else (0.0, 0.0, 0.0)


def _own(path):
    """« ["ak_anc"][1] » → la propriété, puis « 1] »"""
    a, b, n = path.partition('"][')
    return (a + '"]', n) if b else (path, "")


def _safe(o, p, i, d, f, depth):
    """Valeur d'un lien fait au pickwhip, à une autre image que celle affichée"""
    names = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
    names |= {"frame": f, "min": min, "max": max, "abs": abs, "round": round, "pow": pow, "lerp": lambda a, b, t: a + (b - a) * t, "clamp": lambda x, a=0, b=1: min(b, max(a, x)), "__builtins__": {}}
    for v in d.driver.variables:
        if v.name == "frame":                           # temps d'un dossier remappé : f en vient déjà
            continue
        q = v.targets[0]
        if v.type == "TRANSFORMS" and q.id and "ak_manette_genre" in q.id:      # le manche d'une manette, borné à son cadre
            names[v.name] = max(-1.0, min(1.0, post(q.id, "location", f, depth + 1)["XYZ".index(q.transform_type[-1])]))
            continue
        path, _s, n = q.data_path.partition("[")
        if q.data_path.startswith('["'):
            path, n = _own(q.data_path)
        if path == "delta_location":
            names[v.name] = 0.0
            continue
        w = post(q.id, path, f, depth + 1)
        names[v.name] = w[int(n[:-1])] if n else w
    if d.driver.type == "SUM":                          # un curseur : ses crans sont les clés du pilote
        return d.evaluate(sum(names[v.name] for v in d.driver.variables))
    try:
        return float(eval(d.driver.expression, names))  # texte écrit par links.py, qui n'y laisse que des nombres et ses fonctions
    except Exception:
        return None


def post(o, p, f, depth=0):
    """Valeur affichée à l'image f : expression comprise"""
    if on(o, p):
        ensure(o, p)
        r = _res.get((o.name, p))
        if r and (o.name, p) not in _open:
            n = (f - r[0])
            a = max(0, min(len(r[1]) - 1, int(math.floor(n + 1e-6))))
            b, t = min(a + 1, len(r[1]) - 1), n - a
            v, w = r[1][a], r[1][b]
            if p == TEXT or t < 1e-4 or a == b:
                return list(v) if isinstance(v, list) else v
            return [x + (y - x) * t for x, y in zip(v, w)] if isinstance(v, list) else v + (w - v) * t
    v = raw(o, p, f)
    if depth < 8 and o.animation_data and p != TEXT and not rec(o, p):
        for d in o.animation_data.drivers:
            if d.data_path == p and d.driver.expression != "frame":
                x = _safe(o, p, d.array_index, d, f, depth)
                if x is not None:
                    if isinstance(v, list):
                        v[d.array_index] = x
                    else:
                        v = x
    return v


def shape(o, p):
    """Composantes vues par l'expression : liste d'indices, ou None pour un nombre"""
    if p == ROT:
        return None
    if p in {"location", "scale", anchor.PATH}:
        return units.comps(o, p)
    if p in {OPA, TEXT}:
        return None
    v = o.path_resolve(p)
    return list(range(len(v))) if hasattr(v, "__len__") else None


def out(o, p, v):
    """Unités Blender → ce que lit l'expression (pixels, %, degrés)"""
    if p == ROT:
        return units.to_ae(o, p, 2, v[2])
    if p in {"location", "scale"}:
        return [units.to_ae(o, p, i, v[i]) for i in units.comps(o, p)]
    if p == anchor.PATH:
        return [v[i] - anchor.zero(o)[i] for i in units.comps(o, p)]
    return list(v) if isinstance(v, (list, tuple)) else v


# ---------------------------------------------------------------- empreinte de ce qui a été lu
def _curves_sig(o, p):
    import numpy as np
    s = []
    for fc in T().curves_for(o, p):
        K = fc.keyframe_points
        a = np.empty(len(K) * 2, np.float32)
        s.append(fc.array_index)
        for n in ("co", "handle_left", "handle_right"):
            K.foreach_get(n, a)
            s.append(a.tobytes())
        s.append(tuple((k.interpolation, k.easing) if k.interpolation != "BEZIER" else 0 for k in K) if len(K) < 200 else len(K))
        s += [(m.type, m.mute, *(round(getattr(m, n), 5) for n in ("scale", "strength", "phase", "offset", "cycles_after", "cycles_before") if hasattr(m, n)), getattr(m, "mode_after", ""), getattr(m, "mode_before", "")) for m in fc.modifiers if not m.name.startswith("AK net")]
    return s


def _prop_sig(o, p, own=False, depth=0):
    if not own and on(o, p):
        return ("E", id(_res.get((o.name, p))))
    s = _curves_sig(o, p) if p != TEXT else [o.get("ak_textes", "")]
    have = {i for i in s if isinstance(i, int)}
    b = base(o, p)
    if p == TEXT or not have:
        s.append(tuple(b) if isinstance(b, list) else b)
    elif isinstance(b, list):
        s += [v for i, v in enumerate(b) if i not in have]
    if p == "location":
        from . import traj
        s.append(bytes(memoryview(o[traj.KEY])) if traj.on(o) and hasattr(o[traj.KEY], "typecode") else 0)
    if o.animation_data and not rec(o, p) and depth < 8:
        for d in o.animation_data.drivers:
            if d.data_path == p and d.driver.expression != "frame":
                s.append(d.driver.expression if d.driver.type == "SCRIPTED" else [k.co.y for k in d.keyframe_points])
                for v in d.driver.variables:
                    q = v.targets[0]
                    path = "location" if v.type == "TRANSFORMS" else _own(q.data_path)[0] if q.data_path.startswith('["') else q.data_path.partition("[")[0]
                    if q.id and path != "delta_location":
                        s.append(repr(_prop_sig(q.id, path, False, depth + 1)))
    return s


def _order():
    if "order" not in _memo:
        _memo["order"] = [o for o in T().layers(bpy.context) if o.type != "CAMERA"]
    return _memo["order"]


def _dep_sig(d):
    if d not in _memo:
        k = d[0]
        if k == "P":
            o = bpy.data.objects.get(d[1])
            v = repr(_prop_sig(o, d[2], d[3])) if o else None
        elif k == "A":
            o = bpy.data.objects.get(d[1])
            v = attr(o, d[2]) if o else None
        elif k == "C":
            v = _comp(d[1], d[2])
        elif k == "O":
            v = tuple(o.name for o in _order())
        elif k == "M":
            v = repr(marks(d[1]))
        elif k == "F":
            o = bpy.data.objects.get(d[1])
            v = (o.get("ak_fx"), o.get("ak_fxn"), tuple(o[n].name for n in o.keys() if n.startswith("fx") and isinstance(o[n], bpy.types.Object))) if o else None
        elif k == "D":
            o = bpy.data.objects.get(d[1])
            v = o.get(d[2][2:-2]) if o else None
        elif k == "R":
            o = bpy.data.objects.get(d[1])
            v = tuple(rect(o)) if o else None
        _memo[d] = v
    return _memo[d]


def attr(o, n):
    s, t = bpy.context.scene, T()
    fps = s.render.fps / s.render.fps_base
    if n in {"inPoint", "outPoint", "startTime"}:
        r = t.span_of(o, s)
        return ((r[1] + 1 if n == "outPoint" else r[0]) - s.frame_start) / fps
    if n == "index":
        L = _order()
        return L.index(o) + 1 if o in L else 0
    if n in {"width", "height"}:
        a, b, c, d = rect(o)
        return round(c if n == "width" else d, 3)
    seen = not (o.hide_viewport if o.ak_guide else o.hide_render)
    return {"name": o.name, "hasParent": o.parent is not None, "parent": repr([p.name for p in multiparent.ups(o)]) if multiparent.on(o) else o.parent.name if o.parent else None, "active": seen, "enabled": seen,
            "hasVideo": o.type != "SPEAKER", "hasAudio": o.type == "SPEAKER", "sampleImageOk": False}.get(n)


def rect(o):
    """Cadre du calque autour de son point d'ancrage : gauche, haut, largeur, hauteur, en pixels"""
    if o.type in {"EMPTY", "CAMERA", "LIGHT"} and "ak_ctl" not in o:
        return 0.0, 0.0, 100.0, 100.0
    B = units.box(o)
    x, y = [b.x for b in B], [b.y for b in B]
    return min(x) * PX, -max(y) * PX, (max(x) - min(x)) * PX, (max(y) - min(y)) * PX


def _scene(name):
    return bpy.data.scenes.get(name) if name else bpy.context.scene


def _comp(name, n):
    s = _scene(name)
    if s is None:
        raise ValueError(f"composition introuvable : {name}")
    fps = s.render.fps / s.render.fps_base
    if n == "bgColor":
        return [0, 0, 0, 1]
    w, h = pixels(s)
    return {"name": s.name, "width": w, "height": h, "duration": (s.frame_end - s.frame_start + 1) / fps, "frameDuration": 1 / fps,
            "numLayers": len(_order()), "pixelAspect": 1, "displayStartTime": s.ak_tc_start / fps, "camera": s.camera.name if s.camera else None}.get(n)


def marks(_o):
    s = bpy.context.scene
    fps = s.render.fps / s.render.fps_base
    return [((m.frame - s.frame_start) / fps, m.name, 0) for m in sorted(s.timeline_markers, key=lambda m: m.frame)]


def matrix(o, f, depth=0):
    """Matrice du calque dans la compo à l'image f, expressions et parents compris"""
    if multiparent.MARK in o:                           # le support d'un calque à plusieurs parents
        return multiparent.at(o, f, depth)
    lo, ro, sc = (post(o, p, f) for p in ("location", ROT, "scale"))
    m = Matrix.LocRotScale(Vector(lo), Euler(ro, o.rotation_mode if len(o.rotation_mode) == 3 else "XYZ"), Vector(sc))
    if o.parent and depth < 30:
        m = matrix(o.parent, f, depth + 1) @ o.matrix_parent_inverse @ m
        m = multiparent.turn(o, m, f, depth)
    if "AK Suivre" in o.constraints and depth < 30:     # calque attaché à un tracé
        from . import follow
        k = follow.at(o, f)
        if k:
            z = m.translation.z
            size = m.to_scale()
            m = k @ m
            for c, v in enumerate(size):                # la forme suivie ne transmet pas son échelle
                w = m.col[c].xyz
                m.col[c].xyz = w * (abs(v) / max(w.length, 1e-9))
            m.translation.z = z
    return m @ anchor.offset(o, post(o, anchor.PATH, f)) if anchor.on(o) else m


# ---------------------------------------------------------------- réponses au moteur
def _note(*d):
    if _now:
        _now[-1].add(d)


def _spot(key):
    """« ROTX » → (propriété, composante)"""
    return KEYS.get(key, (key, None))


def _read(o, key, f, own):
    p, i = _spot(key)
    if p == anchor.PATH and not anchor.on(o):           # sans chronomètre, l'ancrage est l'origine des autres mesures (toComp, sourceRectAtTime)
        return [0.0, 0.0]
    v = (raw if own else post)(o, p, f)
    if i is not None and p in {"location", ROT}:
        return units.to_ae(o, p, i, v[i])
    return out(o, p, v)


def _host(op, *a):
    s = bpy.context.scene
    fps = s.render.fps / s.render.fps_base
    frame = lambda t: t * fps + s.frame_start
    if op == "layer":
        name, n = a
        _note("O")
        L = _order()
        if isinstance(n, (int, float)):
            return L[int(n) - 1].name if 1 <= n <= len(L) else None
        o = s.objects.get(str(n))
        return o.name if o else None
    if op == "comp":
        _note("C", *a)
        return _comp(*a)
    if op == "marks":
        _note("M", a[0])
        return marks(a[0])
    o = bpy.data.objects.get(a[0])
    if o is None:
        raise ValueError(f"calque introuvable : {a[0]}")
    if op in {"series", "val", "keys"}:
        key = a[1]
        p, _i = _spot(key)
        own = bool(a[-1]) or bool(_open) and _open[-1][:2] == (o.name, p) if op != "keys" else True      # « transform.opacity » écrit sur l'opacité : sa valeur d'avant l'expression
        _note("P", o.name, p, own)
        if op == "keys":
            if p == TEXT:
                from . import source_text
                return [[(f - s.frame_start) / fps, v, n + 1] for n, (f, v) in enumerate(source_text.keys(o))]
            F = sorted({round(k.co.x, 3) for fc in T().curves_for(o, p) for k in fc.keyframe_points})
            return [[(f - s.frame_start) / fps, _read(o, key, f, True), n + 1] for n, f in enumerate(F)]
        if op == "val":
            return _read(o, key, frame(a[2]), own)
        f0, n = _open[-1][2:4]
        if own and p != TEXT and not T().curves_for(o, p) and not (p == "location" and any(curved(o, f0))) and not (o.animation_data and any(d.data_path == p for d in o.animation_data.drivers)):
            return [_read(o, key, f0, own)]
        return [_read(o, key, f0 + i, own) for i in range(n)]
    if op == "attr":
        _note("A", o.name, a[1])
        if a[1] in {"parent", "hasParent"} and multiparent.on(o):      # plusieurs parents : celui qui compte le plus à cette image
            for p in multiparent.paths(o):
                _note("P", o.name, p, False)
            q = multiparent.main(o, frame(a[2]))
            return q is not None if a[1] == "hasParent" else q and q.name
        return attr(o, a[1])
    if op == "rect":
        _note("R", o.name)
        x, y, w, h = rect(o)
        if anchor.on(o):
            _note("P", o.name, anchor.PATH, False)
            x, y = (v + a - b for v, a, b in zip((x, y), o[anchor.HOME], anchor.zero(o)))
        return {"left": x, "top": y, "width": w, "height": h}
    if op == "mat":
        for q in multiparent.line(o):
            for p in ("location", ROT, "scale", anchor.PATH, *multiparent.paths(q)):
                _note("P", q.name, p, False)
        x, y = (v / 2 for v in pixels(s))
        k = Matrix(((PX, 0, 0, x), (0, -PX, 0, y), (0, 0, -PX, 0), (0, 0, 0, 1))) @ matrix(o, frame(a[1])) @ Matrix.Diagonal((1 / PX, -1 / PX, -1 / PX, 1))
        if anchor.on(o):
            k = k @ Matrix.Translation([a - b for a, b in zip(anchor.zero(o), o[anchor.HOME])])
        if a[2]:
            k = k.inverted_safe()
        return [list(r) for r in k[:3]]
    if op == "fx":
        _note("F", o.name)
        return _effect(o, a[1])
    if op == "data":
        _note("D", o.name, a[1])
        return str(o.get(a[1][2:-2], ""))
    if op == "target":
        _note("F", o.name)
        t = o.get(a[1][2:-2])
        return t.name if isinstance(t, bpy.types.Object) else None
    raise ValueError(op)


def _effect(o, n):
    from . import fx
    st = [q for q in fx.stack(o) if q[1] in fx.FX]
    for k, (i, kind, active) in enumerate(st, 1):
        names = fx.names(o, i, kind)
        if k == n or isinstance(n, str) and n.lower() in {x.lower() for x in names}:
            return {"name": names[0], "on": active, "params": settings(o, i, kind)}
    return None


def settings(o, i, kind):
    """[[propriété, ses noms, 0 : valeur, 1 : calque, 2 : texte, 3 : donnée, 4 : plusieurs réglages en un tableau]] : ce qu'une expression voit d'un effet"""
    from . import fx
    out = [[fx.path(i, q[0]), [q[1], other(q[1]), q[0], *fx.WORDS.get((kind, q[0]), ())], {fx.L: 1, fx.S: 2, fx.J: 3}.get(q[2], 0)] for q in fx.FX[kind][3] if q[0] != "elements"]
    if kind in fx.GROUP:
        name, keys, *more = fx.GROUP[kind]
        out.insert(0 if fx.prop(i, "groupe") in o else len(out), [[fx.path(i, k) for k in keys], [name, other(name), *more], 4])
    return out


WRONG = {"tableau": "Il faut un tableau entre crochets, par exemple [1, 2, 3]", "objet": "Il faut un objet entre accolades, par exemple {x: 0, y: 0}", "matrice": "Il faut des lignes de nombres, par exemple [[1, 0], [0, 1]]",
         "lignes": "Toutes les lignes de la matrice doivent avoir le même nombre de valeurs", "valeur": "Seulement des nombres, des textes, true, false, null, des tableaux et des objets, sans calcul", "vide": "Il manque une valeur entre deux virgules"}


def wrong(kind, text):
    """Pourquoi ce tableau, cet objet ou cette matrice ne va pas, ou rien. Le texte est lu, jamais exécuté"""
    if not js.available():
        try:
            json.loads(text)
            return None
        except ValueError:
            return "Sans moteur JavaScript, écrire la valeur en JSON"
    try:
        r = json.loads(engine().call("__check", kind, text))
    except js.Error as e:
        return french(str(e))
    e = r.get("err")
    t = e and (WRONG.get(e) or french(e))
    return t and t[:1].upper() + t[1:] + (f" (caractère {r['at']})" if r.get("at") else "")


_data = {}


def data(text):
    """La valeur d'un tableau, d'un objet ou d'une matrice"""
    if text not in _data:
        if len(_data) > 200:
            _data.clear()
        try:
            _data[text] = json.loads(engine().call("__check", "", text)).get("v") if js.available() else json.loads(text)
        except (js.Error, ValueError):
            _data[text] = None
    return _data[text]


def engine():
    global _engine
    if _engine is None:
        _engine = js.Engine(_host, "acorn.js", "operators.js", "expressions.js", limit=1.5)
    return _engine


# ---------------------------------------------------------------- calcul
def span(s=None):
    s = s or bpy.context.scene
    return s.frame_start, s.frame_end - s.frame_start + 2


def ensure(o, p):
    """Calcule l'expression si ce n'est pas fait, ou si ce qu'elle lit a changé"""
    k = (o.name, p)
    if any(q[:2] == k for q in _open):
        return
    if k in _deps and _sig.get(k) == [_dep_sig(d) for d in _deps[k]]:
        return
    bake(o, p)


def bake(o, p):
    r = rec(o, p)
    if not r or not r["on"] or not js.available():
        return
    s, k = bpy.context.scene, (o.name, p)
    fps, (f0, n) = s.render.fps / s.render.fps_base, span(s)
    seed = r.get("seed", 0) + sum(ord(c) * (i + 3) for i, c in enumerate(o.name)) % 9973
    _now.append({("C", None, "duration"), ("C", None, "frameDuration"), ("C", None, "width"), ("C", None, "height")})
    _open.append((*k, f0, n))
    S = shape(o, p)
    try:
        q = json.loads(engine().call("__bake", r["t"], o.name, "ROT" if p == ROT else "OPA" if p == OPA else "TEXT" if p == TEXT else p, "text" if p == TEXT else len(S) if S else 0, 0, 1 / fps, n, seed, 1 / fps))
    except js.Error as e:
        q = {"err": str(e), "line": e.line}
    finally:
        _open.pop()
        deps = _now.pop()
    _deps[k] = sorted(deps, key=repr)
    old, keep = (r.get("err"), r.get("line")), "err" in q and k in _held and k in _res
    if "err" in q:
        r["err"], r["line"] = french(q["err"]), q.get("line", 0)
        if not keep:
            _res.pop(k, None)
    else:
        r.pop("err", None)
        r.pop("line", None)
        rows = q["v"]
        if p == TEXT:
            r["vals"] = [[f0 + i, v] for i, v in enumerate(rows) if not i or v != rows[i - 1]]
            _res[k] = f0, rows
        elif p in {"location", "scale", ROT}:
            full = [raw(o, p, f0 + i) for i in range(n)] if T().curves_for(o, p) or p == "location" and any(curved(o, f0 + i)[0] for i in range(n)) else [raw(o, p, f0)] * n
            C, done = S if S else [2], []
            for a, v in zip(full, rows):
                b = list(a)
                for j, i in enumerate(C):
                    b[i] = units.from_ae(o, p, i, v[j] if S else v)
                done.append(b)
            _res[k] = f0, done
        elif p == anchor.PATH:
            z, full = anchor.zero(o), [raw(o, p, f0 + i) for i in range(n)]
            _res[k] = f0, [[v[S.index(i)] + z[i] if i in S else a[i] for i in range(3)] for a, v in zip(full, rows)]
        else:
            from . import fx
            q = fx.spec(o, p)
            _res[k] = f0, [fx.cast(q[2], v, o, q[0]) for v in rows] if q and q[2][2] == fx.I else rows
    if p == TEXT or old != (r.get("err"), r.get("line")):
        R = recs(o)
        R[p] = r
        _save(o, R)
    if not keep:
        write(o, p, r)
    _memo.clear()
    _sig[k] = [_dep_sig(d) for d in _deps[k]]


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
    if p == "location":
        fcs = {c.array_index: c for c in T().curves_for(o, p)}
        for i in (0, 1, 2):
            if i not in S:
                continue
            still = o.location[i]
            _curve(o, "delta_location", i, f0, [v[i] - (fcs[i].evaluate(f0 + n) if i in fcs else still) for n, v in enumerate(rows)])
        return
    for i in ([2] if p == ROT else S or [None]):
        _curve(o, p, i, f0, [v if i is None else v[i] for v in rows])


def _curve(o, p, i, f0, Y):
    """Pilote natif « frame » qui porte une valeur par image"""
    import numpy as np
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
    o.update_tag()


def undrive(o, p):
    q = "delta_location" if p == "location" else p
    ad = o.animation_data
    if ad and any(d.data_path == q and d.driver.expression == "frame" for d in ad.drivers):
        if p != "location":
            o.driver_remove(q)
        else:
            from . import traj
            for i in [d.array_index for d in ad.drivers if d.data_path == q and d.driver.expression == "frame"]:      # le rang du calque a son propre pilote (index.py)
                o.driver_remove(q, i)
            o.delta_location[0] = o.delta_location[1] = 0
            if units.is_3d(o):
                o.delta_location[2] = 0
            if traj.on(o):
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


def ref(o, p, i=None):
    """La même propriété, écrite comme dans After"""
    from . import fx
    s = fx.spec(o, p)
    if s:
        t = f'effect("{fx.title(o, s[0], s[1])}")("{s[2][1]}")'
    else:
        t = {"location": "transform.position", "scale": "transform.scale", ROT: "transform.rotation", OPA: "transform.opacity", TEXT: "text.sourceText", anchor.PATH: "transform.anchorPoint"}.get(p)
    return t and f'thisComp.layer("{o.name}").{t}' + (f"[{i}]" if i is not None and p in {"location", "scale", anchor.PATH} else "")


# ---------------------------------------------------------------- commandes
def put(o, p, text, hold=False):
    """Écrit l'expression. Rend le message d'erreur, ou rien. hold : on est en train de taper, une faute ne fait pas sauter l'image"""
    from . import links
    if not js.available():
        return "Le moteur JavaScript manque à cette installation : seules les expressions simples marchent"
    text = re.sub(r"\bvaleur\b", "value", text)
    R = recs(o)
    if p not in R:
        links.remove(o, p)
        if p == OPA:
            T().prepare_opacity(o)
        if p == TEXT:
            o["ak_texte"] = o.get("ak_texte", 0.0)
        if p == anchor.PATH:
            anchor.ensure(o)
        R[p] = {"seed": random.randrange(9973), "base": None if p == "location" else base(o, p)}
    R[p] |= {"t": text, "on": True}
    R[p].pop("err", None)
    _save(o, R)
    _memo.clear()
    if hold:
        _held.add((o.name, p))
    else:
        _held.discard((o.name, p))
        _res.pop((o.name, p), None)
    _sig.pop((o.name, p), None)
    bake(o, p)
    o.update_tag()
    r = rec(o, p)
    return (f"Ligne {r['line']} : " if r.get("line") else "") + r["err"] if r.get("err") else None


def restore(o, p, r):
    """Rend l'expression telle qu'elle était, ou l'enlève (r vide)"""
    _held.discard((o.name, p))
    if not r:
        remove(o, p)
        return
    R = recs(o)
    R[p] = r
    _save(o, R)
    _memo.clear()
    for D in (_res, _sig):
        D.pop((o.name, p), None)
    bake(o, p) if r["on"] else write(o, p, r)
    o.update_tag()


def remove(o, p):
    R = recs(o)
    r = R.get(p)
    if r is None:
        return
    r["on"] = False
    _save(o, R)
    undrive(o, p)
    b = base(o, p)
    del R[p]
    _save(o, R)
    for D in (_deps, _sig, _res):
        D.pop((o.name, p), None)
    if p == TEXT:
        o.data.body = b
        from . import source_text
        source_text.apply(o)
    o.update_tag()


def switch(o, p, yes=None):
    """L'interrupteur « = » : éteinte, l'expression reste écrite mais ne commande plus"""
    R = recs(o)
    R[p]["on"] = not R[p]["on"] if yes is None else yes
    R[p].pop("err", None)
    _save(o, R)
    _memo.clear()
    if R[p]["on"]:
        _res.pop((o.name, p), None)
        bake(o, p)
    else:
        write(o, p, R[p])
    o.update_tag()


def freeze(o, p):
    """Convertir l'expression en images clés : une clé par image, là où la valeur change"""
    ensure(o, p)
    k = (o.name, p)
    if k not in _res or p == TEXT:
        return 0
    f0, rows = _res[k]
    s = bpy.context.scene
    rows = [list(v) if isinstance(v, list) else v for v in rows[:s.frame_end - s.frame_start + 1]]
    for fc in list(T().curves_for(o, p)):
        T().drop_curve(o, fc) if hasattr(T(), "drop_curve") else _drop(o, fc)
    remove(o, p)
    if p == "location":
        from . import traj
        traj.forget(o)
    S = [2] if p == ROT else [0, 1, 2] if p in {"location", "scale"} else S_all(o, p)
    for i in S:
        Y = [v if i is None else v[i] for v in rows]
        o.keyframe_insert(p, index=-1 if i is None else i, frame=f0)
        fc = next(c for c in T().curves_for(o, p) if i is None or c.array_index == i)
        P = fc.keyframe_points
        P.clear()
        P.add(len(Y))
        P.foreach_set("co", [w for n, y in enumerate(Y) for w in (f0 + n, y)])
        P.foreach_set("interpolation", [1] * len(Y))
        fc.update()
    o.update_tag()
    return len(rows)


def S_all(o, p):
    v = o.path_resolve(p)
    return list(range(len(v))) if hasattr(v, "__len__") else [None]


def _drop(o, fc):
    from .courbes import _drop as drop
    drop(o, fc.data_path)


def nudge(o, p, i, new):
    """On modifie à la main une propriété commandée : la valeur d'avant l'expression change, comme dans After"""
    r = rec(o, p)
    if not r or p in {"location", TEXT}:
        return new
    R = recs(o)
    b, f = R[p]["base"], bpy.context.scene.frame_current
    if "value" in r["t"] and on(o, p):                  # l'expression s'ajoute à la valeur : on garde ce qu'affichait le champ
        was, shown = raw(o, p, f), post(o, p, f)
        new += (was if i is None else was[i]) - (shown if i is None else shown[i])
    if i is None:
        b = new
    else:
        b[i] = new
    R[p]["base"] = b
    _save(o, R)
    return new


# ---------------------------------------------------------------- suivre les changements
def settle(s=None):
    s = s or bpy.context.scene
    if _busy[0] or not T() or not in_comp(s) or not js.available():
        return
    _busy[0] = True
    try:
        _memo.clear()
        for o in list(s.objects):
            if KEY in o:
                for p in recs(o):
                    if rec(o, p)["on"]:
                        ensure(o, p)
    finally:
        _busy[0] = False


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    try:
        if hasattr(scene, "objects") and scene == bpy.context.scene:
            settle(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _loaded(*_a):
    from . import fx
    fx.bad.clear()
    for D in (_deps, _sig, _res, _off, _memo, _held):
        D.clear()


HOOKS = (("depsgraph_update_post", _watch), ("load_post", _loaded), ("load_post", _watch), ("undo_post", _loaded), ("redo_post", _loaded))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    global _engine
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if _engine:
        _engine.close()
        _engine = None
