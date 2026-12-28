"""Suivi du mouvement : ce qu'on en fait, attacher, épingler, stabiliser"""
import json
import bpy
import numpy as np
from mathutils import Vector
from . import expr_commandes, exprs, fx, fx_pile, track_math as tm
from .comp import PX
from .courbes import dense
from .reperes import ROT, T
from .track_points import AUTO, WAS, clip_of, corners, frame, local, marks, moment, run, shape, table


def path_of(src, t, scene, tab=None):
    """[(image de la compo, place du point dans le calque, coins)] là où le suivi a réussi"""
    M = marks(t)
    out = []
    for f, k in (tab or table(src, scene)).items():
        if k in M:
            out.append((f, local(src, M[k].co), local(src, corners(M[k]))))
    return out


def together(src, scene, P):
    """Les images communes à tous ces points → (images, places N×points×2, coins N×points×4×2)"""
    tab = table(src, scene)
    L = [{f: (a, b) for f, a, b in path_of(src, t, scene, tab)} for t in P]
    F = [f for f in tab if all(f in q for q in L)]
    return F, np.array([[q[f][0] for q in L] for f in F]), np.array([[q[f][1] for q in L] for f in F])


def turns(A, C, kind):
    """Rotation et échelle image par image, depuis la première : d'après l'écart entre les points, ou les coins du motif si un seul point"""
    Q = A if A.shape[1] > 1 else C[:, 0]
    M = [tm.fit(Q[0], q) for q in Q]
    z = np.array([complex(m[0, 0], m[1, 0]) for m in M])
    return np.unwrap(np.angle(z)), abs(z)


def up(o, f):
    return exprs.matrix(o.parent, f) @ o.matrix_parent_inverse if o.parent else None


def attach(context, src, target, P):
    """Donne à la cible le mouvement des points"""
    s = context.scene.ak_suivi
    F, A, C = together(src, context.scene, P)
    if len(F) < 2:
        return "Analyser d'abord : ces points n'ont pas deux images en commun"
    M = [exprs.matrix(src, f) for f in F]
    W = np.array([[(m @ Vector((*p, 0)))[:3] for p in a] for m, a in zip(M, A)])
    lead = W[:, 0]
    cur = min(range(len(F)), key=lambda k: abs(F[k] - context.scene.frame_current)) if s.keep else 0      # avec l'écart, ce qu'on voit maintenant est juste
    if s.loc:
        d = Vector((0, 0, 0))
        if s.keep:
            d = exprs.matrix(target, F[cur]).translation - Vector(lead[cur])
        L = []
        for f, p in zip(F, lead):
            q, u = Vector(p) + d, up(target, f)
            L.append((u.inverted_safe() @ q if u else q)[:2])
        L = np.array(L)
        for i in (0, 1):
            dense(target, "location", i, F, L[:, i])
    if s.rot or s.size:
        a, k = turns(W[..., :2], np.array([[[(m @ Vector((*p, 0)))[:2] for p in c] for c in q] for m, q in zip(M, C)]), s.kind)
        r0, s0 = exprs.post(target, ROT, F[cur]), exprs.post(target, "scale", F[cur])
        if s.rot:
            dense(target, ROT, 2, F, r0[2] + a - a[cur])
        if s.size:
            for i in (0, 1):
                dense(target, "scale", i, F, s0[i] * k / k[cur])
    return ""


def pin(context, src, target, P):
    """Quatre points, ou les quatre coins d'une surface : l'effet Quatre coins de la cible les épouse"""
    from .fx_points import CORNERS
    from .fx_cadre import frame as box
    F, A, C = together(src, context.scene, P)
    if len(F) < 2:
        return "Analyser d'abord : ces points n'ont pas deux images en commun"
    if len(P) >= 4:
        q = A[0, :4]
        c = q.mean(0)
        turn = sorted(range(4), key=lambda i: np.arctan2(q[i, 1] - c[1], q[i, 0] - c[0]))      # bas gauche, bas droite, haut droite, haut gauche
        Q = A[:, turn]
    elif context.scene.ak_suivi.kind == "PLANE":
        Q = C[:, 0]
    else:
        return "Choisir quatre points, ou le type « Surface plane »"
    i = next((i for i, k, on in fx_pile.stack(target) if k == "pin"), None)
    if i is None:
        if not fx_pile.fits(target, "pin"):
            return "Ce calque ne peut pas recevoir l'effet Perspective par les coins"
        i = fx.add(context, target, "pin")
        if i is None:
            return "Ce calque a déjà trop d'effets"
        fx.rebuild(target)
    x0, y0, x1, y1 = box(target)
    order = {(0, 0): 0, (1, 0): 1, (1, 1): 2, (0, 1): 3}
    V = np.empty((len(F), 4, 2))
    for n, f in enumerate(F):
        m, back = exprs.matrix(src, f), exprs.matrix(target, f).inverted_safe()
        V[n] = [(back @ (m @ Vector((*p, 0))))[:2] for p in Q[n]]
    for a, b, u, v in CORNERS:
        p = V[:, order[(u, v)]]
        dense(target, fx_pile.path(i, a), None, F, (p[:, 0] - (x1 if u else x0)) * PX)
        dense(target, fx_pile.path(i, b), None, F, -(p[:, 1] - (y1 if v else y0)) * PX)
    target.update_tag()
    return ""


# ---------------------------------------------------------------- stabiliser
KEYS = (("location", (0, 1)), (ROT, (2,)), ("scale", (0, 1)))


def remember(o):
    """Garde les clés d'avant la stabilisation, pour pouvoir la refaire ou l'enlever"""
    if WAS in o:
        return
    out = {}
    for p, I in KEYS:
        v = o.path_resolve(p)
        for i in I:
            fc = next((c for c in T().curves_for(o, p) if c.array_index == i), None)
            out[f"{p}|{i}"] = {"v": v[i], "k": [(*k.co, *k.handle_left, *k.handle_right, k.interpolation, k.handle_left_type, k.handle_right_type) for k in fc.keyframe_points] if fc else []}
    o[WAS] = json.dumps(out)


def restore(o):
    """Remet les clés d'avant"""
    if WAS not in o:
        return False
    for name, q in json.loads(o[WAS]).items():
        p, i = name.split("|")
        i = int(i)
        fc = next((c for c in T().curves_for(o, p) if c.array_index == i), None)
        if q["k"]:
            if fc is None:
                o.keyframe_insert(p, index=i)
                fc = next(c for c in T().curves_for(o, p) if c.array_index == i)
            while len(fc.keyframe_points):
                fc.keyframe_points.remove(fc.keyframe_points[-1], fast=True)
            fc.keyframe_points.add(len(q["k"]))
            for k, r in zip(fc.keyframe_points, q["k"]):
                k.co, k.interpolation, k.handle_left_type, k.handle_right_type = r[:2], r[6], r[7], r[8]
                k.handle_left, k.handle_right = r[2:4], r[4:6]
            fc.update()
        elif fc is not None:
            while len(fc.keyframe_points):
                fc.keyframe_points.remove(fc.keyframe_points[-1], fast=True)
            expr_commandes._drop(o, fc)
        o.path_resolve(p)[i] = q["v"]
    del o[WAS]
    o.update_tag()
    return True


def correct(o, F, C):
    """Compose chaque image du calque avec sa correction (matrices 3×3 dans son repère) et l'écrit en clés"""
    from mathutils import Matrix
    L, R_, S_ = [], [], []
    for f, c in zip(F, C):
        b = [exprs.post(o, p, f) for p in ("location", ROT, "scale")]
        a = b[1][2]
        th, k = np.arctan2(c[1, 0], c[0, 0]), np.hypot(c[0, 0], c[1, 0])
        q = Matrix.Rotation(a, 2) @ Vector((c[0, 2] * b[2][0], c[1, 2] * b[2][1]))
        L.append((b[0][0] + q.x, b[0][1] + q.y))
        R_.append(a + th)
        S_.append((b[2][0] * k, b[2][1] * k))
    L, R_, S_ = np.array(L), np.array(R_), np.array(S_)
    for i in (0, 1):
        dense(o, "location", i, F, L[:, i])
    if np.ptp(R_) > 1e-6 or abs(R_[0] - exprs.post(o, ROT, F[0])[2]) > 1e-6:
        dense(o, ROT, 2, F, R_)
    if np.ptp(S_[:, 0]) > 1e-6 or abs(S_[0, 0] - exprs.post(o, "scale", F[0])[0]) > 1e-6:
        for i in (0, 1):
            dense(o, "scale", i, F, S_[:, i])


def settle(scene, lo, hi, H):
    """Corrections d'après le chemin de l'image H (matrices : première image → chaque image) → (matrices, agrandissement)"""
    s, c = scene.ak_suivi, (lo + hi) / 2
    V = np.array([tm.split(m, c) for m in H])
    V[:, 2] = np.unwrap(V[:, 2])
    W = np.zeros_like(V) if s.result == "STILL" else tm.smooth(V, s.soft / 100 * scene.render.fps / scene.render.fps_base)
    C = [tm.join(w, c) @ np.linalg.inv(m) for w, m in zip(W, H)]
    z = 1.0
    if s.crop:
        z = tm.cover(C, lo, hi)
        C = [tm.zoom(z, c) @ m for m in C]
    return C, z


def steady(context, o, src, P):
    """Stabilise d'après des points posés à la main : un point fixe la position, deux ou plus aussi la rotation et l'échelle"""
    s = context.scene.ak_suivi
    F, A, _C = together(src, context.scene, P)
    if len(F) < 2:
        return "Analyser d'abord : ces points n'ont pas deux images en commun"
    H = []
    for a in A:
        m = tm.fit(A[0], a)
        th, k = np.arctan2(m[1, 0], m[0, 0]) if s.rot else 0.0, np.hypot(m[0, 0], m[1, 0]) if s.size else 1.0
        z = k * np.exp(1j * th)
        p, q = A[0].mean(0), a.mean(0)
        H.append(tm.build(z, q - np.array([z.real * p[0] - z.imag * p[1], z.imag * p[0] + z.real * p[1]])))
    restore(o)
    remember(o)
    lo, hi = frame(src)
    C, _z = settle(context.scene, lo, hi, H)
    correct(o, F, C)
    return ""


STEP = 24


def scan(context, src, note=lambda k: None):
    """Suit tout seul une centaine de détails par morceaux de vidéo → gardé dans le clip"""
    s, c = context.scene, clip_of(src, True)
    K = sorted(set(table(src, s).values()))
    if len(K) < 2:
        return False
    tr = c.tracking.tracks
    for t in [t for t in tr if t.name.startswith(AUTO)]:
        tr.remove(t) if hasattr(tr, "remove") else None
    w, h = c.size
    for a in range(K[0], K[-1], STEP):
        note((a - K[0]) / max(1, K[-1] - K[0]))
        old = {t.name for t in tr}
        for t in tr:
            t.select = False
        with moment(context, c, a):
            for th in (.3, .06, .01, .001):             # d'abord les détails francs ; s'il y en a peu, on est moins exigeant
                bpy.ops.clip.detect_features("EXEC_DEFAULT", placement="FRAME", margin=int(w * .02), threshold=th, min_distance=int(w * .055))
                new = [t for t in tr if t.name not in old]
                if len(new) >= 25:
                    break
        for n, t in enumerate(new):
            t.name = f"{AUTO} {a}.{n}"
            t.motion_model, t.pattern_match, t.use_brute, t.use_normalization, t.correlation_min = "Loc", "KEYFRAME", True, True, .75
            t.select, t.hide = True, False
            m = t.markers[0]
            r = np.array((max(10, w * .008) / w, max(10, w * .008) / h))
            shape(m, np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * r, r * 3)
        if new:
            run(context, c, a, min(STEP, K[-1] - a))
        for t in new:
            t.select, t.hide = False, True
    src["ak_suivi_auto"] = json.dumps([K[0], K[-1]])
    return True


def journey(src, scene):
    """Chemin de l'image d'après les détails suivis : [(image de la vidéo, matrice)] et part de détails d'accord"""
    M = [{k: local(src, m.co) for k, m in marks(t).items()} for t in src.ak_clip.tracking.tracks if t.name.startswith(AUTO)]
    K = sorted({k for m in M for k in m})
    lo, hi = frame(src)
    tol, H, good = float((hi - lo).max()) * .0025, {K[0]: np.eye(3)} if K else {}, []
    for a, b in zip(K, K[1:]):
        P = [(m[a], m[b]) for m in M if a in m and b in m]
        if len(P) >= 2:
            S_, ok = tm.robust([p for p, _q in P], [q for _p, q in P], tol)
            good.append(ok.mean())
        else:
            S_ = np.eye(3)
        H[b] = S_ @ H[a]
    return H, float(np.mean(good)) if good else 0.0


def automatic(context, o, src, note=lambda k: None):
    s = context.scene
    K = sorted(set(table(src, s).values()))
    try:
        clip_of(src, True)
    except ValueError as e:                             # la vidéo n'est plus là
        return str(e), 1
    done = json.loads(src.get("ak_suivi_auto", "[0,-1]"))
    if not any(t.name.startswith(AUTO) for t in src.ak_clip.tracking.tracks) or done[0] > K[0] or done[1] < K[-1]:
        try:
            if not scan(context, src, note):
                return "Cette vidéo n'a qu'une image", 1
        except ValueError as e:
            return str(e), 1
    H, good = journey(src, s)
    if good < .2:
        return "Pas assez de détails à suivre dans cette vidéo. Poser des points à la main", 1
    tab = {f: k for f, k in table(src, s).items() if k in H}
    F = list(tab)
    restore(o)
    remember(o)
    lo, hi = frame(src)
    C, z = settle(s, lo, hi, [H[tab[f]] for f in F])
    correct(o, F, C)
    return "", z
