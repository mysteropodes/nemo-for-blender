"""Trajectoire et vitesse séparées, comme dans After.
Les courbes X et Y ne disent plus que l'allure, en ligne droite d'une clé à l'autre ; la forme du chemin tient dans deux tangentes par clé.
Les tangentes se rangent dans la clé (réglages « amplitude » et « period », qui ne servent qu'aux courbes élastiques) : elles la suivent partout.
L'écart entre la ligne droite et le chemin est calculé image par image et posé en pilote natif sur le décalage du calque :
le fichier joue donc juste sans l'extension, et au rendu avec flou de mouvement."""
import json
import math
import bpy
import numpy as np
from mathutils import Vector
from . import courbes, expr_notes
from .reperes import T, gesture
from .traj_cles import KEY, curves, flat, key_at, on, pack, put, read, set_tangents, tangent, unpack
from .traj_modele import _S, Model, reader, solve, split

OFF = "delta_location"
_cache, _busy, _held = {}, [False], {}


def model(o):
    R = read(o)
    key = o.as_pointer()
    sig = pack(o, R).tobytes() + repr([round(v, 5) for v in o.location]).encode()
    if key in _cache and _cache[key][0] == sig:
        return _cache[key][1]
    if len(_cache) > 60:
        _cache.clear()
    M = Model(R, tuple(o.location))
    _cache[key] = sig, M
    return M


def offset(o, f):
    """Écart entre la ligne droite et le chemin, lu dans les pilotes"""
    out = Vector((0, 0, 0))
    if on(o) and expr_notes.on(o, "location"):               # les pilotes portent l'expression : la courbure est gardée à part
        if o.name not in expr_notes._off:
            expr_notes._off[o.name] = rows(o, curves(o))
        X, Y = expr_notes._off[o.name]
        return Vector((*(float(np.interp(f, X, [y[i] for y in Y])) for i in (0, 1)), 0)) if X else out
    if on(o) and o.animation_data:
        for d in o.animation_data.drivers:
            if d.data_path == OFF and d.array_index < 2:
                out[d.array_index] = d.evaluate(f)
    return out


def values(o):
    C = curves(o)
    return lambda i, f: C[i].evaluate(f)


def pace(o, f, side=0, M=None):
    """Vitesse le long du chemin à l'image f, en unités par image"""
    M = M or model(o)
    s = M.seg(f, side or 1)
    if s is None:
        return 0.0
    if side and abs(f - (s.f0 if side > 0 else s.f1)) < .01:
        r = s.rate(side)
        if r is not None:
            return abs(r)
    v, a, b = values(o), max(s.f0, f - .05), min(s.f1, f + .05)
    return abs(s.p(b, v) - s.p(a, v)) / max(b - a, 1e-6) * s.L


# ---------------------------------------------------------------- passer un calque au nouveau régime
def bends(o):
    """Ancien calque dont les poignées X et Y courbent déjà le chemin"""
    C = curves(o)
    if on(o) or 0 not in C or 1 not in C or any(m.type in ("GENERATOR", "FNGENERATOR") for fc in C.values() for m in fc.modifiers):
        return False
    a, b = C[0].keyframe_points, C[1].keyframe_points
    if len(a) != len(b) or len(a) < 2:
        return False
    for i in range(len(a) - 1):
        if a[i].interpolation != "BEZIER":
            continue
        d = b[i + 1].co.y - b[i].co.y, a[i].co.y - a[i + 1].co.y
        n = math.hypot(*d)
        for p, q in ((a[i].handle_right.y - a[i].co.y, b[i].handle_right.y - b[i].co.y), (a[i + 1].handle_left.y - a[i + 1].co.y, b[i + 1].handle_left.y - b[i + 1].co.y)):
            if (abs(p * d[0] + q * d[1]) / n if n > 1e-4 else math.hypot(p, q)) > .02:
                return True
    return False


def same_pace(s, u, v, a, b):
    """Les deux poignées de temps qui rendent au mieux l'ancienne allure : mêmes vitesses aux clés, influences ajustées"""
    q = _S
    B1, B2, B3 = 3 * q * (1 - q) ** 2, 3 * q * q * (1 - q), q ** 3
    t = B1 * u + B2 * (1 - v) + B3
    goal, ra, rb = np.interp(np.linspace(0, 1, 41), t, s.arc / max(s.L, 1e-9)), a / max(u, 1e-4), b / max(v, 1e-4)
    best, step = (1e9, u, v), .2
    for _n in range(5):
        _e, cu, cv = best
        for x in np.linspace(cu - step, cu + step, 9):
            for y in np.linspace(cv - step, cv + step, 9):
                if .02 <= x and .02 <= y and x + y <= 1:
                    e = float(np.abs(np.interp(np.linspace(0, 1, 41), B1 * x + B2 * (1 - y) + B3, B1 * ra * x + B2 * (1 - rb * y) + B3) - goal).max())
                    if e < best[0]:
                        best = e, x, y
        step /= 3
    _e, x, y = best
    return (x, ra * x), (y, rb * y)


def adopt(o):
    """Le chemin dessiné par les poignées devient des tangentes ; la vitesse au passage de chaque clé reste la même"""
    C = curves(o)
    if on(o) or not C or not (0 in C or 1 in C):
        return on(o)
    if 0 not in C or 1 not in C:                        # une seule composante animée : l'autre reçoit les mêmes clés
        have, miss = (0, 1) if 0 in C else (1, 0)
        for k in list(C[have].keyframe_points):
            o.keyframe_insert("location", index=miss, frame=k.co.x)
        C = curves(o)
        for k, q in zip(C[have].keyframe_points, C[miss].keyframe_points):
            q.co.y, q.interpolation = o.location[miss], k.interpolation
            q.handle_left_type = q.handle_right_type = "FREE"
            q.handle_left, q.handle_right = (k.handle_left.x, q.co.y), (k.handle_right.x, q.co.y)
    F = sorted({round(k.co.x, 3) for i in (0, 1) for k in C[i].keyframe_points})
    for i in (0, 1):                                    # mêmes instants des deux côtés
        for f in F:
            if not key_at(C[i], f):
                C[i].keyframe_points.insert(f, C[i].evaluate(f), options={"FAST"})
        C[i].update()
    tan = {f: [np.zeros(2), np.zeros(2)] for f in F}
    for f0, f1 in zip(F, F[1:]):
        A, B = ([key_at(C[i], f) for i in (0, 1)] for f in (f0, f1))
        if A[0].interpolation != "BEZIER" and A[1].interpolation != "BEZIER":
            continue
        a, b = (np.array([getattr(k, h).y - k.co.y for k in K]) for K, h in ((A, "handle_right"), (B, "handle_left")))
        d = np.array([q.co.y - k.co.y for k, q in zip(A, B)])
        n = float(np.hypot(*d))
        off = max(abs(v[0] * d[1] - v[1] * d[0]) / n if n > 1e-4 else float(np.hypot(*v)) for v in (a, b))
        if off > 1e-3:
            tan[f0][1], tan[f1][0] = a, b
    for f in F:
        for i in (0, 1):
            put(key_at(C[i], f), tan[f][0][i], tan[f][1][i])
    paced(o, C, tan)
    for fc in C.values():
        fc.update()
    o[KEY] = [0.0]
    settle(o, True)
    return True


def paced(o, C, tan, only=None):
    """L'allure de chaque morceau courbe, mesurée le long du chemin au lieu de l'être sur X et Y. only : seulement entre ces clés"""
    M = Model(read(o), tuple(o.location))
    for s in M.segs:
        if s.bent and (only is None or s.f0 in only and s.f1 in only):
            n = s.f1 - s.f0
            u, v = (key_at(C[0], s.f0).handle_right.x - s.f0) / n, (s.f1 - key_at(C[0], s.f1).handle_left.x) / n
            u, v = (u / max(1, u + v), v / max(1, u + v))
            (u, a), (v, b) = same_pace(s, u, v, *(float(np.hypot(*t)) / max(s.L, 1e-9) for t in (tan[s.f0][1], tan[s.f1][0])))
            for f, h, x, part, sign in ((s.f0, "handle_right", s.f0 + u * n, a, 1), (s.f1, "handle_left", s.f1 - v * n, b, -1)):
                for i in s.rows:
                    if i < 2:
                        k = key_at(C[i], f)
                        k.handle_left_type = k.handle_right_type = "FREE"
                        setattr(k, h, (x, k.co.y + sign * part * s.vec[i]))


def joined(o, F, speed):
    """Des clés neuves, à poignées ordinaires, sur un chemin déjà rangé en tangentes : elles prennent la même forme"""
    C, tan = curves(o), {f: [np.zeros(2), np.zeros(2)] for f in F}
    for n, f in enumerate(F if speed else ()):
        a, b = F[max(0, n - 1)] - f, F[min(len(F) - 1, n + 1)] - f
        tan[f] = [np.array(speed[f]) * a / 3, np.array(speed[f]) * b / 3]
        for i in (0, 1):
            put(key_at(C[i], f), tan[f][0][i], tan[f][1][i])
    paced(o, C, tan, set(F))
    for fc in C.values():
        fc.update()
    settle(o, True)


def guard(objs):
    """Avant de changer une allure : que le chemin courbe n'en souffre pas"""
    for o in objs:
        if o.animation_data and bends(o):
            try:
                adopt(o)
            except AttributeError:                      # Blender interdit d'écrire pendant un dessin : au prochain passage
                return


def forget(o):
    """Le calque n'a plus de position animée"""
    held = expr_notes.on(o, "location")
    d = offset(o, bpy.context.scene.frame_current) if held else o.delta_location.copy()
    for i in (0, 1):
        o.location[i] += d[i]
        if not held:
            o.driver_remove(OFF, i)
            o.delta_location[i] = 0
    expr_notes._off.pop(o.name, None)
    del o[KEY]


# ---------------------------------------------------------------- tenir à jour
def insert(o, old, C):
    """Une clé ajoutée au milieu garde la forme du chemin : on coupe la courbe à cet endroit, l'allure aussi"""
    fresh = sorted({round(k.co.x, 3) for i in (0, 1) if i in C for k in C[i].keyframe_points} - {round(k.co.x, 3) for i in (0, 1) if i in C for k in C[i].keyframe_points if not flat(k)})
    if not fresh:
        return False
    M = Model(old, tuple(o.location)) if old else None
    value = reader(M) if M else None
    for s in M.segs if M else ():
        mine = [f for f in fresh if s.f0 + .01 < f < s.f1 - .01]
        if not mine or not all(key_at(C.get(i), f) for f in (s.f0, s.f1) for i in s.rows if i < 2):
            continue
        P, T0, at_f, at_p = [np.array(v) for v in s.P], None, s.f0, 0.0
        if s.kind() == 2:
            (u, a), (v, b) = s.grip(1), s.grip(-1)
            n = s.f1 - s.f0
            T0 = [np.array(q) for q in ((s.f0, 0.0), (s.f0 + u * n, a), (s.f1 - v * n, 1 - b), (s.f1, 1.0))]
        s_done, pieces = 0.0, []
        for f in mine:
            p = s.p(f, value)
            q = max(0.0, min(1.0, (s.s(max(0, min(1, p))) - s_done) / max(1 - s_done, 1e-9)))
            left, P = split(P, q)
            s_done += (1 - s_done) * q
            tl = None
            if T0 is not None:
                w = (T0[0][0], T0[1][0], T0[2][0], T0[3][0])
                tl, T0 = split(T0, solve(f - w[0], w[3] - w[0], (w[1] - w[0]) / (w[3] - w[0]), (w[2] - w[0]) / (w[3] - w[0])))
            pieces.append((at_f, f, left, tl))
            here = s.pos(p)
            for i in (0, 1):
                k = key_at(C.get(i), f)
                if k:
                    e = here[i] - s.line(f, value, p)[i]
                    k.co.y, k.handle_left.y, k.handle_right.y = k.co.y + e, k.handle_left.y + e, k.handle_right.y + e
            at_f, at_p = f, p
        pieces.append((at_f, s.f1, P, T0))
        for f0, f1, Q, _t in pieces:
            for i in (0, 1):
                a, b = key_at(C.get(i), f0), key_at(C.get(i), f1)
                if a and b:
                    put(a, tangent(a)[0], float(Q[1][i] - Q[0][i]))
                    put(b, float(Q[2][i] - Q[3][i]), tangent(b)[1])
        R = Model(read(o), tuple(o.location))
        kind = {0: "CONSTANT", 1: "LINEAR", 2: "BEZIER"}.get(s.kind())
        for f0, f1, _q, tl in pieces:
            g = R.seg(f0 + .02)
            for i in g.rows if g and kind else ():
                a, b = key_at(C[i], f0), key_at(C[i], f1)
                a.interpolation = kind
                if tl is not None:
                    n = max(tl[3][1] - tl[0][1], 1e-6)
                    for k in (a, b):
                        k.handle_left_type = k.handle_right_type = "FREE"
                    a.handle_right = tl[1][0], a.co.y + (tl[1][1] - tl[0][1]) / n * g.vec[i]
                    b.handle_left = tl[2][0], b.co.y + (tl[2][1] - tl[3][1]) / n * g.vec[i]
    for f in fresh:                                     # au-delà des clés connues : un angle, en ligne droite
        for i in (0, 1):
            k = key_at(C.get(i), f)
            if k and flat(k):
                put(k, 0, 0)
    return True


def roving(k):
    return round((k.back - courbes.REST) / courbes.STEP) & 16 > 0


def set_roving(k, yes):
    n = max(0, round((k.back - courbes.REST) / courbes.STEP))
    k.back = courbes.REST + ((n & ~16) | (16 if yes else 0)) * courbes.STEP


def rove(o, C):
    """Clés flottantes : leur instant se cale pour que la vitesse coule sans à-coup entre les deux clés fixes qui les entourent"""
    lead = C.get(0) or C.get(1)
    K = list(lead.keyframe_points)
    if not any(roving(k) for k in K):
        o.pop("ak_rove", None)
        return
    for k in (K[0], K[-1]):
        if roving(k):
            for fc in C.values():
                q = key_at(fc, k.co.x)
                if q:
                    set_roving(q, False)
    try:
        was = json.loads(o.get("ak_rove", "[]"))
    except ValueError:
        was = []
    M, runs, i, note = Model(read(o), tuple(o.location)), [], 0, []
    F = [round(k.co.x, 3) for k in K]
    while i < len(K) - 1:
        j = i + 1
        while j < len(K) - 1 and roving(K[j]):
            j += 1
        if j > i + 1:
            runs.append((i, j))
        i = j
    for n, (i, j) in enumerate(runs):
        S = [M.seg(f + .004) for f in F[i:j]]
        if any(s is None for s in S):
            continue
        f0, f1, L = F[i], F[j], sum(s.L for s in S)
        if L < 1e-6:
            continue
        ends = []
        for s, side in ((S[0], 1), (S[-1], -1)):
            u, a = s.grip(side) if s.kind() == 2 else (1 / 3, 1 / 3)
            now = [round(u * (s.f1 - s.f0), 3), round(a * s.L, 4)]
            m = was[n][0 if side > 0 else 1] if n < len(was) else None
            if m and m["span"] == j - i and all(abs(x - y) < 2e-2 * max(1, abs(y)) for x, y in zip(now, m["now"])) and s.kind() == 2:
                ends.append(tuple(m["full"]))            # rien n'a changé de ce côté depuis notre dernier passage
            else:                                       # influence donnée par l'utilisateur : elle vaut pour tout le trajet
                rate = a * s.L / max(u * (s.f1 - s.f0), 1e-6) if s.kind() == 2 else None
                ends.append((u, None if rate is None else rate / (L / (f1 - f0))))
        if S[0].kind() != 2:                            # allure droite : la même du début à la fin
            ends = [(1 / 3, 1.0), (1 / 3, 1.0)]
        (u, a), (v, b) = ((q[0], 1.0 if q[1] is None else q[1]) for q in ends)
        a, b = min(a, 1 / max(u, 1e-3)), min(b, 1 / max(v, 1e-3))
        W = [np.array(q) for q in ((f0, 0.0), (f0 + u * (f1 - f0), a * u), (f1 - v * (f1 - f0), 1 - b * v), (f1, 1.0))]
        done, full, new = 0.0, list(W), [f0]
        parts = []
        for s in S[:-1]:
            done += s.L / L
            lo, hi = 0.0, 1.0
            for _q in range(40):
                q = (lo + hi) / 2
                y = (1 - q) ** 3 * W[0][1] + 3 * q * (1 - q) ** 2 * W[1][1] + 3 * q * q * (1 - q) * W[2][1] + q ** 3 * W[3][1]
                lo, hi = (q, hi) if y < done else (lo, q)
            left, W = split(W, (lo + hi) / 2)
            parts.append(left)
            new.append(float(left[3][0]))
        parts.append(W)
        for c, fc in C.items():
            Q = [key_at(fc, f) for f in F[i:j + 1]]
            for k, x in zip(Q, new + [f1]):
                if k:
                    k.handle_left_type = k.handle_right_type = "FREE"
                    k.co.x = x
            for s, w, k, q in zip(S, parts, Q, Q[1:]):
                if k and q:
                    k.interpolation, h = "BEZIER", max(s.L / L, 1e-9)
                    k.handle_right = w[1][0], k.co.y + (w[1][1] - w[0][1]) / h * s.vec[c]
                    q.handle_left = w[2][0], q.co.y + (w[2][1] - w[3][1]) / h * s.vec[c]
            fc.update()
        F[i:j + 1] = [round(x, 3) for x in new + [f1]]
        w0, w1 = parts[0], parts[-1]
        note.append([{"span": j - i, "now": [round(w0[1][0] - w0[0][0], 3), round((w0[1][1] - w0[0][1]) * L, 4)], "full": [u, a]},
                     {"span": j - i, "now": [round(w1[3][0] - w1[2][0], 3), round((w1[3][1] - w1[2][1]) * L, 4)], "full": [v, b]}])
        M = Model(read(o), tuple(o.location))
    o["ak_rove"] = json.dumps(note)


def rows(o, C):
    """Écart entre la droite et le chemin, image par image"""
    M = Model(read(o), tuple(o.location))
    _cache.clear()
    mute = [m for fc in C.values() for m in fc.modifiers if not m.mute]
    X, Y = [], []
    if any(s.bent for s in M.segs):
        for m in mute:
            m.mute = True
        try:
            v = lambda i, f: C[i].evaluate(f)
            for s in M.segs:
                n0, n1 = math.ceil(s.f0 + 1e-3), math.floor(s.f1 - 1e-3)
                X.append(s.f0)
                Y.append((0.0, 0.0))
                for f in range(n0, n1 + 1) if s.bent else ():
                    p = s.p(f, v)
                    X.append(f)
                    Y.append(tuple(s.pos(p) - s.line(f, v, p)))
                if s.kind() == 0:                       # maintien : l'écart ne glisse pas vers la clé suivante
                    X.append(s.f1 - .001)
                    Y.append((0.0, 0.0))
            X.append(M.segs[-1].f1)
            Y.append((0.0, 0.0))
        finally:
            for m in mute:
                m.mute = False
        cyc = next((m for fc in C.values() for m in fc.modifiers if m.type == "CYCLES" and not m.mute), None)
        if cyc:
            X, Y = tile(X, Y, cyc, bpy.context.scene)
    return X, Y


def bake(o, C):
    """Écrit l'écart image par image dans les deux pilotes"""
    X, Y = rows(o, C)
    if expr_notes.on(o, "location"):
        expr_notes._off[o.name] = X, Y
        expr_notes._deps.pop((o.name, "location"), None)
        return
    expr_notes._off.pop(o.name, None)
    drv = {d.array_index: d for d in o.animation_data.drivers if d.data_path == OFF}
    for i in (0, 1):
        d = drv.get(i)
        if not X:
            if d:
                o.driver_remove(OFF, i)
            o.delta_location[i] = 0
            continue
        if d is None:
            d = o.driver_add(OFF, i)
            d.driver.type, d.driver.expression, d.extrapolation = "SCRIPTED", "frame", "CONSTANT"
        P = d.keyframe_points
        if len(P) != len(X):
            P.clear()
            P.add(len(X))
        P.foreach_set("co", [w for x, y in zip(X, Y) for w in (x, y[i])])
        P.foreach_set("interpolation", [1] * len(X))
        d.update()
        o.delta_location[i] = d.evaluate(bpy.context.scene.frame_current_final)
    o.update_tag()


def tile(X, Y, cyc, sc):
    """Boucles d'After (cycle, va-et-vient, avec décalage) : l'écart se répète avec elles"""
    a, b = X[0], X[-1]
    n, ox, oy = b - a, list(X), list(Y)
    side = []
    for mode, k0, step, stop in ((cyc.mode_after, 1, 1, lambda k: a + k * n > sc.frame_end + 1), (cyc.mode_before, -1, -1, lambda k: a + (k + 1) * n < sc.frame_start - 1)):
        k = k0
        while mode != "NONE" and n > .5 and not stop(k) and abs(k) < 2000:
            back = mode == "MIRROR" and k % 2
            side.append((k, [(2 * b - x + (k - 1) * n, y) for x, y in zip(reversed(ox), reversed(oy))] if back else [(x + k * n, y) for x, y in zip(ox, oy)]))
            k += step
    out = [q for _k, L in sorted(side + [(0, list(zip(ox, oy)))], key=lambda q: q[0]) for q in L]
    clean = [q for i, q in enumerate(out) if not i or q[0] > out[i - 1][0] + 1e-6]
    return [q[0] for q in clean], [q[1] for q in clean]


def settle(o, force=False):
    """Recalcule le chemin si une clé a changé, d'où que vienne le changement"""
    C = curves(o)
    if not C or not (0 in C or 1 in C):
        forget(o)
        return True
    now, old = pack(o, read(o)), np.asarray(o[KEY], np.float64)
    if not force and len(now) == len(old) and np.array_equal(now, old):
        return False
    _busy[0] = True
    try:
        if insert(o, unpack(old) if len(old) > 2 else None, C):
            for fc in C.values():
                fc.update()
        rove(o, C)
        bake(o, C)
        o[KEY] = pack(o, read(o)).tolist()
    finally:
        _busy[0] = False
    return True


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    if _busy[0] or not T() or not hasattr(scene, "objects"):
        return
    L = [o for o in scene.objects if o and KEY in o]
    if L and gesture():
        for o in L:
            preview(o)
        if not bpy.app.timers.is_registered(_after):
            bpy.app.timers.register(_after, first_interval=.05)
        return
    for o in L:
        settle(o)


def preview(o):
    """Pendant un geste qui tient des clés : le chemin suit, les clés ne sont ni ajoutées ni triées"""
    C = curves(o)
    if not (0 in C or 1 in C):
        return
    now = pack(o, read(o))
    was = _held.get(o.name, o[KEY])
    if len(now) == len(was) and np.array_equal(now, np.asarray(was, np.float64)):
        return
    _held[o.name], _busy[0] = now, True
    try:
        bake(o, C)
    finally:
        _busy[0] = False


def _after():
    """Le geste est fini : les chemins se règlent pour de bon"""
    if gesture():
        return .05
    _held.clear()
    for w in bpy.context.window_manager.windows:
        _watch(w.scene)


@bpy.app.handlers.persistent
def _saving(*_a):
    if not T():
        return
    for sc in bpy.data.scenes:
        for o in sc.objects:
            if o and KEY in o:
                preview(o) if gesture() else settle(o)


# ---------------------------------------------------------------- outils
def smooth(o, frames=None, C=None):
    """Bézier automatique d'After : chaque clé regarde ses deux voisines"""
    C = C or curves(o)
    F = model(o).F
    P = {f: np.array([key_at(C[i], f).co.y for i in (0, 1)]) for f in F}
    for n, f in enumerate(F):
        if frames is None or any(abs(f - g) < .02 for g in frames):
            a, b = F[max(0, n - 1)], F[min(len(F) - 1, n + 1)]
            v = (P[b] - P[a]) / 6 if 0 < n < len(F) - 1 else np.zeros(2)
            set_tangents(o, f, -v, v, C)


def register():
    bpy.app.handlers.depsgraph_update_post.append(_watch)
    bpy.app.handlers.save_pre.append(_saving)


def unregister():
    if bpy.app.timers.is_registered(_after):
        bpy.app.timers.unregister(_after)
    for h, f in ((bpy.app.handlers.depsgraph_update_post, _watch), (bpy.app.handlers.save_pre, _saving)):
        if f in h:
            h.remove(f)
