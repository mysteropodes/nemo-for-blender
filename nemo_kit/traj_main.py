"""Un geste de la main, enregistré à son rythme, devient des clés de position : le moins possible, et le chemin reste à moins de l'écart demandé.
Entre deux clés, X et Y sont chacun une courbe du troisième degré dans le temps : c'est exactement ce que Blender joue quand les poignées sont au tiers."""
import numpy as np
from . import expr_notes, traj, traj_cles
from .reperes import T


# ---------------------------------------------------------------- le geste
def per_frame(S, rate):
    """[(secondes, x, y)] prises quand la souris bouge → une position par image"""
    S = np.asarray(S, float)
    t = np.maximum.accumulate(S[:, 0]) - S[0, 0]
    n = max(1, int(round(t[-1] * rate)))
    x = np.arange(n + 1) / rate
    return np.stack([np.interp(x, t, S[:, i]) for i in (1, 2)], 1)


def calm(P, s):
    """Efface le tremblement de la main, sans déplacer le départ ni l'arrivée ; s en images"""
    n = len(P)
    if s <= 0 or n < 4:
        return P
    r = min(n - 1, int(np.ceil(3 * s)))
    w = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    Q = np.concatenate([2 * P[0] - P[r:0:-1], P, 2 * P[-1] - P[-2:-r - 2:-1]])
    return np.stack([np.convolve(Q[:, i], w / w.sum(), "valid") for i in (0, 1)], 1)


def solve(P, K):
    """(places, vitesses, écart de chaque image) des clés K, au plus près du geste"""
    n, m, K = len(P), 2 * len(K), np.asarray(K)
    f = np.arange(n)
    i = np.clip(np.searchsorted(K, f, "right") - 1, 0, len(K) - 2)
    h = (K[i + 1] - K[i]).astype(float)
    u = (f - K[i]) / h
    # ce que pèsent, à chaque image, la place et la vitesse des deux clés qui l'entourent
    W = np.stack([(1 + 2 * u) * (1 - u) ** 2, h * u * (1 - u) ** 2, u * u * (3 - 2 * u), h * u * u * (u - 1)], 1)
    J = 2 * i[:, None] + np.arange(4)
    N, B = np.zeros((m, m)), np.zeros((m, 2))
    np.add.at(N, (J[:, :, None], J[:, None, :]), W[:, :, None] * W[:, None, :])
    np.add.at(B, J, W[:, :, None] * P[:, None, :])
    X, ends = np.zeros((m, 2)), [0, m - 2]              # le départ et l'arrivée sont ceux de la main
    X[ends] = P[0], P[-1]
    free = np.setdiff1d(np.arange(m), ends)
    G = N[np.ix_(free, free)]
    G[np.diag_indices_from(G)] += 1e-9 + 1e-9 * np.trace(G) / len(G)
    X[free] = np.linalg.solve(G, (B - N[:, ends] @ X[ends])[free])
    return X[::2], X[1::2], np.hypot(*(np.einsum("nk,nkd->nd", W, X[J]) - P).T)


def fit(P, far):
    """(images des clés, places, vitesses par image) : on coupe là où l'écart dépasse « far », puis on retire les clés dont on peut se passer"""
    K = [0, len(P) - 1]
    while True:
        off, more = solve(P, K)[2], set()
        for a, b in zip(K, K[1:]):
            if b - a > 1 and off[a:b + 1].max() > far:
                w = off[a:b + 1] ** 2
                j = a + int(round(float((w * np.arange(b - a + 1)).sum() / w.sum())))      # le milieu de ce qui déborde : pas de clés collées
                more.add(min(max(j, a + 1), b - 1))
        if not more:
            break
        K = sorted({*K, *more})
    less = lambda k: float(solve(P, [q for q in K if q != k])[2].max())
    for _e, k in sorted((less(k), k) for k in K[1:-1]):
        if less(k) <= far:
            K.remove(k)
    X, V, _off = solve(P, K)
    return K, X, V


# ---------------------------------------------------------------- les clés
def write(o, f0, P, far, shake):
    """Pose les clés du geste à partir de l'image f0, au temps du calque. Les clés déjà là pendant le geste sont remplacées, les autres restent. Rend leur nombre"""
    K, X, V = fit(calm(np.asarray(P, float), shake), far) if far > 0 else (list(range(len(P))), np.asarray(P, float), None)
    f1 = f0 + K[-1]
    C = traj_cles.curves(o)
    alone = all(f0 - .5 < k.co.x < f1 + .5 for fc in C.values() for k in fc.keyframe_points)
    if alone and traj_cles.on(o):
        traj.forget(o)
    if 0 not in C or 1 not in C:                        # X et Y ensemble : le geste va dans les deux sens
        for i in (range(3) if not C else {0, 1} - set(C)):
            o.keyframe_insert("location", index=i, frame=f0)
            if (F := [k.co.x for fc in C.values() for k in fc.keyframe_points]) and not alone:      # hors du geste, l'axe neuf garde sa valeur
                for f in (min(F), max(F)):
                    o.keyframe_insert("location", index=i, frame=f)
        C = traj_cles.curves(o)
    rows = {}
    for i, fc in C.items():
        rows[i] = [X[n, i] if i < 2 else fc.evaluate(f0 + k) for n, k in enumerate(K)]
    for i, fc in C.items():
        Q = fc.keyframe_points
        for n in reversed(range(len(Q))):
            if f0 - .5 < Q[n].co.x < f1 + .5:
                Q.remove(Q[n], fast=True)
        for k, v in zip(K, rows[i]):
            Q.insert(f0 + k, v, options={"FAST"})
        fc.update()
        k = [q for q in Q if f0 - .5 < q.co.x < f1 + .5]
        for n, q in enumerate(k):
            q.interpolation, q.handle_left_type, q.handle_right_type = "LINEAR" if V is None else "BEZIER", "FREE", "FREE"
            a, b = ((K[m] - K[n]) / 3 for m in (max(0, n - 1), min(len(K) - 1, n + 1)))
            v = 0 if V is None or i > 1 else V[n, i]
            q.handle_left = q.co.x + (a or -1), q.co.y + v * a
            q.handle_right = q.co.x + (b or 1), q.co.y + v * b
            if 0 < n < len(k) - 1 and V is not None:
                q.handle_left_type = q.handle_right_type = "ALIGNED"
            traj_cles.put(q, 0, 0)
        fc.update()
    if traj_cles.on(o):                                 # le reste du chemin est déjà courbe : ce morceau prend la même forme de rangement
        traj.joined(o, [f0 + k for k in K], {f0 + k: V[n] for n, k in enumerate(K)} if V is not None else {})
    return len(K)


def ready(o):
    """Ce qui empêche d'enregistrer un geste sur ce calque, ou rien"""
    if o.hide_select:
        return "Ce calque est verrouillé"
    if expr_notes.on(o, "location"):
        return "La position de ce calque suit une expression : la retirer d'abord"
    return ""


def muted(o):
    """[(courbe ou pilote)] à taire pendant le geste, pour que la main seule place le calque"""
    out = [fc for fc in T().curves_of(o) if fc.data_path == "location"]
    if o.animation_data:
        out += [d for d in o.animation_data.drivers if d.data_path == "location" or d.data_path == traj.OFF and d.array_index < 2]
    return [q for q in out if not q.mute]
