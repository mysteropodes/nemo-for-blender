"""Expressions d'After, en JavaScript, sur n'importe quelle propriété.
Le moteur JavaScript calcule toute la durée de la compo d'un coup ; le résultat est rangé dans un pilote natif, image par image.
La lecture reste donc fluide, le rendu juste, et le fichier marche même sur un Blender sans Nemo Kit (sauf pour les textes).
On recalcule seulement quand ce que l'expression a lu change : clés, valeurs, autres calques, réglages d'effet, marqueurs."""
import json
import math
import random
import sys
import bpy
from mathutils import Euler, Matrix, Vector
from . import ancre, comp_lu, expr_3d, expr_actif, expr_notes, expr_places, expr_reflet, expr_sur, js, parents_lus, parents_matrices, valeurs
from .comp import get_background, pixels
from .decor_marques import rafraichit
from .expr_empreinte import courbes
from .expr_notes import KEY, TEXT, _deps, _held, _off, _res, _save, _sig, on, rec, recs
from .expr_valeurs import _own, base, curved, french, marks, out, raw, rect, shape, span, undrive, write
from .langue import ailleurs
from .reperes import OPA, ROT, T, backstage, in_comp

KEYS = {"TEXT": (TEXT, None), "ROT": (ROT, 2), "ROTX": (ROT, 0), "ROTY": (ROT, 1), "OPA": (OPA, None), "POSX": ("location", 0), "POSY": ("location", 1), "POSZ": ("location", 2), "ANCHOR": (ancre.PATH, None)}
_engine = None
_now, _open, _memo, _busy = [], [], {}, [False]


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
        return float(expr_sur.valeur(d.driver.expression, names))  # filtré : Nemo n'y écrit que des nombres et ses fonctions, un fichier piégé ne passe pas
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


# ---------------------------------------------------------------- empreinte de ce qui a été lu
def _prop_sig(o, p, own=False, depth=0):
    if not own and on(o, p):
        return ("E", id(_res.get((o.name, p))))
    s = courbes(o, p) if p != TEXT else [o.get("ak_textes", "")]
    have = {i for i in s if isinstance(i, int)}
    b = base(o, p)
    if p == TEXT or not have:
        s.append(tuple(b) if isinstance(b, list) else b)
    elif isinstance(b, list):
        s += [v for i, v in enumerate(b) if i not in have]
    if p == "location":
        from . import traj_cles
        s.append(bytes(memoryview(o[traj_cles.KEY])) if traj_cles.on(o) and hasattr(o[traj_cles.KEY], "typecode") else 0)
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


def _order(name=None):
    """Les calques de la compo ouverte, ou de celle qu'on nomme, dans l'ordre de la timeline"""
    s = _scene(name) or bpy.context.scene
    k = "order", s.name
    if k not in _memo:
        with bpy.context.temp_override(**({} if s == bpy.context.scene else {"scene": s, "view_layer": s.view_layers[0]})):
            _memo[k] = [o for o in T().layers(bpy.context) if o.type != "CAMERA"]
    return _memo[k]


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
            v = _comp(d[1], d[2]) if _scene(d[1]) else None      # une compo supprimée : son expression le dit, les autres se calculent
        elif k == "L":
            v = [bpy.data.objects.get(q) for q in d[1:]]
            v = expr_reflet.frere(*v).name if None not in v else None
        elif k == "O":
            v = tuple(o.name for o in _order(*d[1:]))
        elif k == "M":
            v = repr(marks(d[1]))
        elif k == "F":
            o = bpy.data.objects.get(d[1])
            # dict : le groupe que rend Blender est neuf à chaque lecture, et deux ne sont jamais égaux
            v = (o.get("ak_fx"), dict(o.get("ak_fxn", {})), tuple(o[n].name for n in o.keys() if n.startswith("fx") and isinstance(o[n], bpy.types.Object))) if o else None
        elif k == "D":
            o = bpy.data.objects.get(d[1])
            v = o.get(d[2][2:-2]) if o else None
        elif k == "R":
            o = bpy.data.objects.get(d[1])
            v = tuple(rect(o)) if o else None
        _memo[d] = v
    return _memo[d]


def attr(o, n, vieux=False):
    s, t = bpy.context.scene, T()
    fps = s.render.fps / s.render.fps_base
    loin = expr_3d.attr(o, n, s, fps)
    if loin is not None:
        return loin
    if n in {"inPoint", "outPoint", "startTime"}:
        r = t.span_of(o, s)
        return ((r[1] + 1 if n == "outPoint" else r[0]) - s.frame_start) / fps
    if n == "index":
        L = _order()
        if o not in L and o.users_scene and not vieux:                # le calque d'une autre compo
            L = _order(o.users_scene[0].name)
        return L.index(o) + 1 if o in L else 0
    if n in {"width", "height"}:
        a, b, c, d = rect(o)
        return round(c if n == "width" else d, 3)
    seen = not (o.hide_viewport if o.ak_guide else o.hide_render)
    return {"name": o.name, "hasParent": o.parent is not None, "parent": repr([p.name for p in parents_lus.ups(o)]) if parents_lus.on(o) else o.parent.name if o.parent else None, "active": seen, "enabled": seen, "oeil": expr_actif.oeil(o) if n == "oeil" else None,
            "hasVideo": o.type != "SPEAKER", "hasAudio": o.type == "SPEAKER", "sampleImageOk": False}.get(n)


def _scene(name):
    return bpy.data.scenes.get(name) if name else bpy.context.scene


def _comp(name, n):
    s = _scene(name)
    if s is None:
        raise ValueError(f"composition introuvable : {name}")
    fps = s.render.fps / s.render.fps_base
    w, h = pixels(s)
    return {"name": s.name, "bgColor": [0, 0, 0, 1], "width": w, "height": h, "duration": (s.frame_end - s.frame_start + 1) / fps, "frameDuration": 1 / fps,
            "numLayers": len(_order(name)), "pixelAspect": 1, "displayStartTime": s.ak_tc_start / fps, "camera": s.camera.name if s.camera else None, "fond": [*get_background(s), 1]}.get(n)


def matrix(o, f, depth=0):
    """Matrice du calque dans la compo à l'image f, expressions et parents compris"""
    if parents_lus.MARK in o:                           # le support d'un calque à plusieurs parents
        return parents_matrices.at(o, f, depth)
    lo, ro, sc = (post(o, p, f) for p in ("location", ROT, "scale"))
    m = Matrix.LocRotScale(Vector(lo), Euler(ro, o.rotation_mode if len(o.rotation_mode) == 3 else "XYZ"), Vector(sc))
    if o.parent and depth < 30:
        m = matrix(o.parent, f, depth + 1) @ o.matrix_parent_inverse @ m
        m = parents_matrices.turn(o, m, f, depth)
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
    elif "AK Point" in o.constraints and depth < 30:    # nul qui suit un point d'un tracé
        from . import nul_suit
        k = nul_suit.at(o, f)
        if k:
            m.translation += k if o.get("ak_3d") else Vector((k.x, k.y, 0))
    return m @ ancre.offset(o, post(o, ancre.PATH, f)) if ancre.on(o) else m


# ---------------------------------------------------------------- réponses au moteur
def _note(*d):
    if _now:
        _now[-1].add(d)


def _spot(key):
    """« ROTX » → (propriété, composante)"""
    return KEYS.get(key, (key, None))


def _read(o, key, f, own):
    p, i = _spot(key)
    if p == ancre.PATH and not ancre.on(o):           # sans chronomètre, l'ancrage est l'origine des autres mesures (toComp, sourceRectAtTime)
        return [0.0, 0.0]
    v = (raw if own else post)(o, p, f)
    v = valeurs.to_ae(o, p, i, v[i]) if i is not None and p in {"location", ROT} else out(o, p, v)
    return expr_actif.position(o, i, v, _open[-1], _note) if p == "location" and _open else v


def _host(op, *a):
    s, age = bpy.context.scene, _open[-1][4] if _open else expr_actif.NEUF
    vieux = not age                                     # écrite avant la 0.8.7 : « comp("B") » y compte et y cherche encore dans la compo ouverte
    fps = s.render.fps / s.render.fps_base
    frame = lambda t: t * fps + s.frame_start
    if op == "layer":
        name, n = a
        expr_actif.connue(name, age, _scene(name), _note)
        ici = None if vieux else name
        _note(*(("O", ici) if ici else ("O",)))
        L = _order(ici)
        if isinstance(n, (int, float)):
            n = L[int(n) - 1].name if 1 <= n <= len(L) else ""
        o = (_scene(ici) or s).objects.get(str(n)) or s.objects.get(str(n)) or comp_lu.within(s, name, str(n)) or (expr_3d.trouve(_scene(ici) or s, str(n)) if age >= expr_actif.JUSTE else None)
        moi = bpy.data.objects.get(_open[-1][0]) if _open else None
        if o and moi:
            _note("L", moi.name, o.name)
            o = expr_reflet.frere(moi, o)
        return o.name if o else None
    if op == "comp":
        a = a[0], "fond" if a[1] == "bgColor" and age >= expr_actif.JUSTE else a[1]
        _note("C", *a)
        if vieux and a[1] == "numLayers":
            _note("O")
        return len(_order()) if vieux and a[1] == "numLayers" and _scene(a[0]) else _comp(*a)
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
        if a[1] in {"parent", "hasParent"} and parents_lus.on(o):      # plusieurs parents : celui qui compte le plus à cette image
            for p in parents_lus.paths(o):
                _note("P", o.name, p, False)
            q = parents_lus.main(o, frame(a[2]))
            return q is not None if a[1] == "hasParent" else q and q.name
        if a[1] in expr_actif.MOTS and age >= expr_actif.NEUF:
            return expr_actif.lit(o, a[1], frame(a[2]), _note, s)
        if vieux and a[1] == "index":
            _note("O")
        return attr(o, a[1], vieux)
    if op == "rect":
        _note("R", o.name)
        x, y, w, h = rect(o)
        if ancre.on(o):
            _note("P", o.name, ancre.PATH, False)
            x, y = (v + a - b for v, a, b in zip((x, y), o[ancre.HOME], ancre.zero(o)))
        return {"left": x, "top": y, "width": w, "height": h}
    if op == "mat":
        return expr_places.ou(s, o, frame(a[1]), a[2], a[3] if len(a) > 3 else "", _open[-1] if _open else None, _note)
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
    from . import fx_pile, fx_table
    st = [q for q in fx_pile.stack(o) if q[1] in fx_table.FX]
    for k, (i, kind, active) in enumerate(st, 1):
        names = fx_pile.names(o, i, kind)
        if k == n or isinstance(n, str) and n.lower() in {x.lower() for x in names}:
            return {"name": names[0], "on": active, "params": settings(o, i, kind)}
    return None


def settings(o, i, kind):
    """[[propriété, ses noms, 0 : valeur, 1 : calque, 2 : texte, 3 : donnée, 4 : plusieurs réglages en un tableau]] : ce qu'une expression voit d'un effet"""
    from . import fx_pile, fx_table
    out = [[fx_pile.path(i, q[0]), [q[1], *ailleurs(q[1]), q[0], *fx_table.WORDS.get((kind, q[0]), ())], {fx_table.L: 1, fx_table.S: 2, fx_table.J: 3}.get(q[2], 0)] for q in fx_table.FX[kind][3] if q[0] != "elements"]
    if kind in fx_table.GROUP:
        name, keys, *more = fx_table.GROUP[kind]
        out.insert(0 if fx_pile.prop(i, "groupe") in o else len(out), [[fx_pile.path(i, k) for k in keys], [name, *ailleurs(name), *more], 4])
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
        _engine = js.Engine(_host, *js.FICHIERS, limit=1.5)
    return _engine


def ensure(o, p, ici=False):
    """Calcule l'expression si ce n'est pas fait, ou si ce qu'elle lit a changé. ici : sans demander à son calque d'origine"""
    k = (o.name, p)
    if any(q[:2] == k for q in _open) or not ici and expr_reflet.suit(o, p) or expr_3d.suit(o, p):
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
    _open.append((*k, f0, n, r.get("v", 0)))
    S = shape(o, p)
    try:
        engine().limit(min(6, 1.5 + n * .002))          # une longue compo sur un ordinateur lent : il lui faut plus de temps, ce n'est pas une boucle sans fin
        q = json.loads(engine().call("__bake", r["t"], o.name, "ROT" if p == ROT else "OPA" if p == OPA else "TEXT" if p == TEXT else p, "text" if p == TEXT else len(S) if S else 0, 0, 1 / fps, n, seed, 1 / fps, not r.get("v"), r.get("v", 0) >= expr_actif.JUSTE))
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
                    b[i] = valeurs.from_ae(o, p, i, v[j] if S else v)
                done.append(b)
            _res[k] = f0, done
        elif p == ancre.PATH:
            z, full = ancre.zero(o), [raw(o, p, f0 + i) for i in range(n)]
            _res[k] = f0, [[v[S.index(i)] + z[i] if i in S else a[i] for i in range(3)] for a, v in zip(full, rows)]
        else:
            from . import fx_pile, fx_table
            q = fx_pile.spec(o, p)
            _res[k] = f0, [fx_pile.cast(q[2], v, o, q[0]) for v in rows] if q and q[2][2] == fx_table.I else rows
    if p == TEXT or old != (r.get("err"), r.get("line")):
        R = recs(o)
        R[p] = r
        _save(o, R)
    if not keep:
        write(o, p, r)
    _memo.clear()
    _sig[k] = [_dep_sig(d) for d in _deps[k]]


def ref(o, p, i=None):
    """La même propriété, écrite comme dans After"""
    from . import fx_pile
    s = fx_pile.spec(o, p)
    if s:
        t = f'effect("{fx_pile.title(o, s[0], s[1])}")("{s[2][1]}")'
    else:
        t = {"location": "transform.position", "scale": "transform.scale", ROT: "transform.rotation", OPA: "transform.opacity", TEXT: "text.sourceText", ancre.PATH: "transform.anchorPoint"}.get(p)
    return t and f'thisComp.layer("{o.name}").{t}' + (f"[{i}]" if i is not None and p in {"location", "scale", ancre.PATH} else "")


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
    rafraichit(o)


def nudge(o, p, i, new):
    """On modifie à la main une propriété commandée : la valeur d'avant l'expression change, comme dans After"""
    r = rec(o, p)
    if not r or p == TEXT or r.get("base") is None:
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
        expr_reflet.oublie()
        for o in list(s.objects):
            if KEY in o:
                for p in recs(o):
                    if rec(o, p)["on"]:
                        ensure(o, p)
        for o, p in expr_3d.porteurs(s):
            ensure(o, p)
    finally:
        _busy[0] = False


def chez(s):
    """Les expressions de cette compo, qu'elle soit ouverte ou non : elles se lisent depuis la compo du contexte"""
    if s == bpy.context.scene or not _busy[0] and in_comp(s) and not backstage(s) and (any(KEY in o for o in s.objects) or expr_3d.porteurs(s)):
        with expr_reflet.chez(s), expr_3d.garde(s):
            settle(s)
    for c in expr_3d.compos(s) if not _busy[0] and not in_comp(s) else ():      # la scène 3D elle-même est ouverte
        chez(c)


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    """Une compo peut changer sans être ouverte : son calque d'origine a bougé et un viewer la montre. Blender ne le signale qu'une fois ; sans calcul ici,
    l'expression garderait son ancienne valeur, jusque dans le rendu"""
    try:
        if hasattr(scene, "objects") and (scene == bpy.context.scene or not bpy.app.is_job_running("RENDER")):
            chez(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _ouvert(*_a):
    if bpy.context.scene is not None:
        chez(bpy.context.scene)


@bpy.app.handlers.persistent
def _rendu(scene, *_a):
    if hasattr(scene, "objects"):
        chez(scene)


@bpy.app.handlers.persistent
def _loaded(*_a):
    from . import fx_table
    fx_table.bad.clear()
    for D in (_deps, _sig, _res, _off, _memo, _held):
        D.clear()


HOOKS = (("depsgraph_update_post", _watch), ("load_post", _loaded), ("load_post", _ouvert), ("render_init", _rendu), ("undo_post", _loaded), ("redo_post", _loaded))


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


expr_notes._E[:] = [sys.modules[__name__]]
