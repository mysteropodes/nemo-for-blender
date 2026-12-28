"""Des clés aux positions d'une manette : la fabriquer, la brancher, la défaire"""
import json
import bpy
from . import bench, drawings, empile, expr_notes, fx_pile, fx_table, pen_points, trace, traj_cles
from .reperes import T

KEY, HAND, KIND, SIDE = "ak_manette", "ak_manche", "ak_manette_genre", 1.0
FREE = "ak_manette_libre"                               # créée à la main : elle reste quand plus rien ne la suit


def times(L):
    """Les instants où ces calques ont des clés, dans l'ordre"""
    return sorted({round(k.co.x, 2) for o in L for fc in T().curves_of(o) for k in fc.keyframe_points})


def ties(o):
    """[suffixe] des manettes que ce calque suit : la position peut en suivre une, l'opacité une autre"""
    return [k[len(KEY):] for k in o.keys() if k == KEY or k.startswith(KEY + "_") and k[len(KEY) + 1:].isdigit()]


def chosen(context):
    """→ (calques, instants, {(calque, propriété, rang)} ou rien) : les clés choisies dans la timeline, sinon toutes celles des calques choisis.
    Une clé seule ne compte pas : c'est celle qu'on vient de poser"""
    def look(L):
        X, P = set(), set()
        for o in L:
            for fc in T().curves_of(o):
                S = () if drawings.mine(fc) else {round(k.co.x, 2) for k in fc.keyframe_points if k.select_control_point}
                if S:
                    X |= S
                    P.add((o, fc.data_path, fc.array_index))
        W = {q[:2] for q in P if q[1] not in T().split_of(q[0])}       # une position entière, même si une seule de ses courbes est choisie
        return sorted(X), P | {(o, fc.data_path, fc.array_index) for o in {q[0] for q in W} for fc in T().curves_of(o) if (o, fc.data_path) in W}
    L = [o for o in bench.picked(context, True) if KIND not in o]
    X, P = look(L)
    if not L:                                           # seule la manette est choisie : les clés choisies disent quels calques
        X, P = look([o for o in T().layers(context) if KIND not in o and not o.hide_select])
    if len(X) < 2:
        return L, times(L), None
    return [o for o in T().layers(context) if any(q[0] is o for q in P)], X, P


def _save(fc):
    return {"p": fc.data_path, "i": fc.array_index, "k": [[k.co.x, k.co.y, k.interpolation, k.easing, k.handle_left_type, *k.handle_left, k.handle_right_type, *k.handle_right, k.back, k.amplitude, k.period] for k in fc.keyframe_points]}


def _load(o, c):
    v = o.path_resolve(c["p"])
    many = hasattr(v, "__len__")
    o.keyframe_insert(c["p"], index=c["i"] if many else -1, frame=c["k"][0][0])
    fc = next(f for f in T().curves_for(o, c["p"]) if not many or f.array_index == c["i"])
    P = fc.keyframe_points
    while len(P):
        P.remove(P[0], fast=True)
    for k in c["k"]:
        P.insert(k[0], k[1], options={"FAST"})
    for q, k in zip(P, c["k"]):
        q.interpolation, q.easing, q.back, q.amplitude, q.period = k[2], k[3], *k[10:13]
        q.handle_left_type, q.handle_right_type = k[4], k[7]
        q.handle_left, q.handle_right = k[5:7], k[8:10]
    fc.update()


def _var(d, name, hand, ch):
    v = d.variables.new()
    v.name, v.type = name, "TRANSFORMS"
    v.targets[0].id, v.targets[0].transform_type, v.targets[0].transform_space = hand, ch, "LOCAL_SPACE"


def drive(owner, path, i, V, hand, kind, step=""):
    """Un pilote qui passe par les valeurs V selon la place du manche. step : « i » nombre entier, « h » case ou liste, qui saute d'une valeur à l'autre"""
    try:
        fc = owner.driver_add(path, i) if i is not None else owner.driver_add(path)
    except TypeError:
        fc = owner.driver_add(path)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    d = fc.driver
    if kind == "SLIDER":
        d.type = "SUM"
        _var(d, "x", hand, "LOC_X")
        P = fc.keyframe_points
        while len(P):
            P.remove(P[0], fast=True)
        for n, v in enumerate(V):                       # un entier reçoit la valeur coupée à la virgule : une demie de plus l'arrondit
            P.insert(-SIDE + 2 * SIDE * n / (len(V) - 1), v + (v > 0) * .5 - (v < 0) * .5 if "i" in step else v, options={"FAST"}).interpolation = "CONSTANT" if "h" in step else "LINEAR"
        fc.extrapolation = "CONSTANT"
        fc.update()
        return
    d.type, e, used = "SCRIPTED", f"{V[0]:.6g}", set()
    for v, s in zip(V[1:], ("max(x,0)", "max(-x,0)", "max(y,0)", "max(-y,0)")):
        if abs(v - V[0]) > 1e-7:
            e += f"{v - V[0]:+.6g}*{s}"
            used.add("x" if "x,0" in s else "y")
    for n in sorted(used):
        _var(d, n, hand, "LOC_" + n.upper())
    d.expression = f"floor({e}+.5)" if step else e


def controller(context, kind, name, at):
    """Le cadre et son manche : deux nuls. Le manche va de -100 à 100 et ne sort pas du cadre"""
    base, hand = bpy.data.objects.new(name, None), bpy.data.objects.new(f"{name} · manche", None)
    base.empty_display_type, hand.empty_display_type = "PLAIN_AXES", "PLAIN_AXES"      # c'est _draw qui les montre
    base.empty_display_size, hand.empty_display_size = .01, .01
    empile.add_layer(context, base)
    empile.add_layer(context, hand)
    base.location = at
    base.scale = (.9, .9, .9) if kind == "JOY" else (1.2, .14, .14)
    hand.parent = base
    if kind == "SLIDER":
        hand.scale = (.14 / 1.2 * 5, 5, 5)
        hand.lock_location[1] = True
    c = hand.constraints.new("LIMIT_LOCATION")
    c.name, c.owner_space, c.use_transform_limit = "Cadre", "LOCAL", True
    y = SIDE if kind == "JOY" else 0
    for k, v in (("min_x", -SIDE), ("max_x", SIDE), ("min_y", -y), ("max_y", y)):
        setattr(c, k, v)
        setattr(c, "use_" + k, True)
    if kind == "SLIDER":
        hand.location.x = -SIDE
    hand.color = base.color = (1, .55, .1, 1)
    base[KIND], hand[KIND] = kind, kind
    return base, hand


def make(context, kind, free=False):
    """Une manette ou un curseur, en bas à droite, à côté de ceux qui y sont déjà. → le manche"""
    s, name, n = context.scene, "Manette" if kind == "JOY" else "Curseur", 1
    W, H = s.render.resolution_x / 200, s.render.resolution_y / 200
    while f"{name} {n}" in bpy.data.objects:
        n += 1
    x, y = W - 1.4, -H + (1.4 if kind == "JOY" else .5)
    B = [(o.location, o.scale) for o in s.objects if KIND in o and o.parent is None]
    while hit := [(p, e) for p, e in B if abs(p.x - x) < e.x + 1 and abs(p.y - y) < e.y + (.9 if kind == "JOY" else .14)]:
        x = min(p.x - e.x for p, e in hit) - (1.2 if kind == "JOY" else 1.5)
        if x < -W + 1:                                  # la rangée est pleine : celle du dessus
            x, y = W - 1.4, y + 2.3
    base, hand = controller(context, kind, f"{name} {n}", (x, y, 0))
    if free:
        base[FREE] = 1
        T().pick(context, [hand])
    return hand


def build(context, L, kind, X=None, P=None, hand=None):
    """X : instants des poses ; P : {(calque, propriété, rang)} à prendre, sinon tout ; hand : manche existant. → (manche, propriétés prises, [ce qui n'a pas pu l'être])"""
    X = times(L) if X is None else X
    X = X[:5] if kind == "JOY" else X
    work, lost = [], []
    for o in L:
        for fc in list(T().curves_of(o)):
            p, i = fc.data_path, fc.array_index
            if P is not None and (o, p, i) not in P:
                continue
            if expr_notes.on(o, p) or p == "location" and traj_cles.KEY in o:
                lost.append(f"{o.name} : trajectoire courbe" if p == "location" else f"{o.name} : expression")
            elif p == trace.PATH and o.type == "CURVE":
                S = [trace.at(o, x) for x in X]
                shape = lambda q: [len(t) for t in q]
                if any(q is None or shape(q) != shape(S[0]) for q in S):
                    lost.append(f"{o.name} : tracés sans le même nombre de points")
                else:
                    work.append((o, fc, p, i, S))
            elif not p.startswith("pose") and fc.driver is None:
                work.append((o, fc, p, i, [fc.evaluate(x) for x in X]))
    if not work:
        return None, 0, lost
    hand = hand or make(context, kind)
    keep = {}
    for o, fc, p, i, V in work:
        d = keep.setdefault(o, {"k": [], "t": None})
        d["k"].append(_save(fc))
        if p == trace.PATH:
            d["t"], d["tient"] = pen_points.poses(o), sorted(trace.tenues(o))
    for o, fc, p, i, V in work:
        many = p != trace.PATH and hasattr(o.path_resolve(p), "__len__")
        T_remove(o, fc)
        if p == trace.PATH:
            _path(o, V, hand, kind)
        elif max(V) - min(V) < 1e-7:
            v = o.path_resolve(p)
            if many:
                v[i] = V[0]
            else:
                _set(o, p, V[0])
        else:
            q = fx_pile.spec(o, p)
            drive(o, p, i if many else None, V, hand, kind, ("i" if q[2][2] == fx_table.I else "") + ("h" if (q[1], q[2][0]) in fx_table.STEP else "") if q else "")
    for o, d in keep.items():
        t = next((t for t in ties(o) if o.get(HAND + t) == hand), None)
        if t is None:
            t = next(t for t in ("", *(f"_{n}" for n in range(2, 99))) if KEY + t not in o)
        else:                                           # d'autres propriétés suivent déjà cette manette
            old = json.loads(o[KEY + t])
            d = {"k": old["k"] + d["k"], "t": d["t"] if d["t"] is not None else old["t"]}
        o[KEY + t], o[HAND + t] = json.dumps(d), hand
        o.update_tag()
    return hand, len(work), lost


def T_remove(o, fc):
    """Enlève cette courbe de l'action du calque"""
    from bpy_extras import anim_utils
    a = o.animation_data
    bag = anim_utils.action_get_channelbag_for_slot(a.action, a.action_slot)
    bag.fcurves.remove(fc)


def _set(o, p, v):
    if p.startswith('["'):
        o[p[2:-2]] = int(v + .5) if type(o.get(p[2:-2])) is int else v
    else:
        head, _, tail = p.rpartition(".")
        setattr(o.path_resolve(head) if head else o, tail, v)


def _path(o, S, hand, kind):
    """Chaque coordonnée du tracé qui change d'une pose à l'autre reçoit son pilote"""
    trace.put(o, S[0])
    for s, sp in enumerate(S[0]):
        for n in range(len(sp) - 1):
            q = o.data.splines[s].bezier_points[n]
            q.handle_left_type = q.handle_right_type = "FREE"
            for c in range(6):
                V = [P[s][n + 1][c + 1] for P in S]
                if max(V) - min(V) > 1e-6:
                    drive(o.data, f"splines[{s}].bezier_points[{n}]." + ("co", "handle_left", "handle_right")[c // 2], c % 2, V, hand, kind)


def _undrive(o, hand):
    """→ [(porteur, chemin, rang)] des pilotes de cette manette"""
    out = []
    for w in (o, o.data):
        for fc in list(w.animation_data.drivers) if w and w.animation_data else ():
            if any(t.id == hand for v in fc.driver.variables for t in v.targets):
                out.append((w, fc.data_path, fc.array_index))
    return out


def release(context, o, bake, tie=""):
    """Rend ses clés au calque, ou garde le mouvement joué par la manette en vraies clés"""
    D, s, d = _undrive(o, o.get(HAND + tie)), context.scene, json.loads(o[KEY + tie])
    line = any(c["p"] == trace.PATH for c in d["k"])
    a, b = s.frame_start, s.frame_end
    R = {}
    if bake:
        now = s.frame_current
        R, P = {q: [] for q in D if q[0] is o}, []
        for f in range(a, b + 1):
            s.frame_set(f)
            for q in R:
                v = o.path_resolve(q[1])
                R[q].append(v[q[2]] if hasattr(v, "__len__") else v)
            if line:
                P.append(trace.flat(o))
        s.frame_set(now)
    for w, p, i in D:
        w.driver_remove(p, i) if hasattr(w.path_resolve(p), "__len__") else w.driver_remove(p)
    del o[KEY + tie], o[HAND + tie]
    if not bake:
        for c in d["k"]:
            if c["p"] == trace.PATH:
                o["ak_poses"], o[trace.TIENT] = json.dumps(d["t"]), json.dumps(d.get("tient", []))
            try:
                _load(o, c)
            except (ValueError, TypeError):             # un effet enlevé depuis
                pass
        s.frame_set(s.frame_current)
        return
    X = list(range(a, b + 1))
    for (_w, p, i), V in R.items():
        tol = .003 if p == "location" else .002 if "euler" in p or p == "scale" else max(1e-4, (max(V) - min(V)) * .003)
        bench.write(o, p, i, bench.fit(X, V, tol, bench.breaks(V, tol)))
        q = fx_pile.spec(o, p)
        if q and (q[1], q[2][0]) in fx_table.STEP:            # une case, une liste : une clé par changement, qui tient
            F = next(f for f in T().curves_for(o, p))
            while len(F.keyframe_points):
                F.keyframe_points.remove(F.keyframe_points[0], fast=True)
            for x, v, w in zip(X, V, [None, *V]):
                if v != w:
                    F.keyframe_points.insert(x, v, options={"FAST"}).interpolation = "CONSTANT"
            F.update()
    if P and any(q != P[0] for q in P):                 # le tracé : une pose par changement de direction
        import numpy as np
        A = np.array([[c for sp in q for p in sp[1:] for c in p[1:]] for q in P])
        cuts, todo = {0, len(X) - 1}, [(0, len(X) - 1)]
        while todo:
            u, v = todo.pop()
            if v - u > 1:
                t = np.linspace(0, 1, v - u + 1)[:, None]
                e = np.abs(A[u:v + 1] - (A[u] * (1 - t) + A[v] * t)).max(1)
                if e.max() > .01:
                    k = u + int(np.clip(e.argmax(), 1, v - u - 1))
                    cuts.add(k)
                    todo += [(u, k), (k, v)]
        o["ak_poses"] = "{}"
        for k in sorted(cuts):
            trace.put(o, P[k])
            trace.key(o, X[k])
        for q in trace.curve(o).keyframe_points:
            q.interpolation = "LINEAR"
    s.frame_set(s.frame_current)
