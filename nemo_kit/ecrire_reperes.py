"""Les repères de l'écriture : une pastille numérotée au départ de chaque trait et une flèche le long de son chemin, comme sur un cahier d'écriture"""
import functools
import math
import numpy as np
from .ecrire_glyphe import filled, loops

COLORS = ((.83, .02, .04), (.02, .2, .9), (.02, .42, .08), (.95, .3, .0), (.4, .05, .7), (.0, .4, .45))      # rouge, bleu, vert, orange, violet, sarcelle
WHITE, DARK = (1, 1, 1), (.01, .015, .04)
DISC, RIM, WIDE, HALO, HEAD, STEP = .066, .009, .013, .009, .05, .02     # en parts de la taille du texte
FOLD, SIDE = math.radians(60), .3                       # un pli aussi vif entre deux longs côtés : deux numéros (V, W, M)


@functools.lru_cache(16)
def digit(c):
    V, F = filled(loops(None, c))
    lo, hi = V.min(0), V.max(0)
    k = 1.15 * DISC / (hi[1] - lo[1])
    return (V - (lo + hi) / 2) * k, F, (hi[0] - lo[0]) * k


def _even(P, step):
    D = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    t = np.linspace(0, D[-1], max(1, round(D[-1] / step)) + 1)
    return np.stack([np.interp(t, D, P[:, k]) for k in (0, 1)], 1)


def folded(P):
    """Le trait en gestes : [points], coupé à ses plis"""
    P = _even(P, STEP)
    k, side, out, last = 4, round(SIDE / STEP), [], 0
    if len(P) > 2 * k + 1:
        d = P[k:] - P[:-k]
        ang = np.arctan2(d[:, 1], d[:, 0])
        turn = np.abs((ang[k:] - ang[:-k] + math.pi) % (2 * math.pi) - math.pi)      # au point i + k
        for i in np.flatnonzero(turn > FOLD):
            n, near = int(i) + k, turn[max(0, i - 2 * k):i + 2 * k + 1]
            before, after = P[max(last, n - side):n - 1], P[n + 2:n + side + 1]
            if turn[i] == near.max() and turn[i] > turn[max(0, i - 2 * k):i].max(initial=0) and min(n - last, len(P) - 1 - n) >= side and _flat(before) and _flat(after):
                out.append(P[last:n + 1])
                last = n
    return [*out, P[last:]]


def _flat(P):
    """Presque droit : un arrondi n'est pas un côté de V"""
    return math.dist(P[0], P[-1]) > .96 * float(np.hypot(*np.diff(P, axis=0).T).sum())


def _soft(P):
    Q = P.copy()
    for _ in range(4):
        Q[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
    return Q


def _arrow(Q, more):
    """Un trait d'épaisseur constante, sa pointe au bout ; more : de combien l'élargir, pour son liseré"""
    d = np.gradient(Q, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    wide, k = WIDE / 2 + more, len(Q)
    way = Q[-1] - Q[max(0, k - 4)]
    way = way / max(np.hypot(*way), 1e-9)
    side = np.array([-way[1], way[0]])
    end = Q[-1] + way * HEAD * .3
    tip = [end - way * (HEAD + more) + side * (HEAD * .5 + 1.6 * more), end - way * (HEAD + more) - side * (HEAD * .5 + 1.6 * more), end + way * 2 * more]
    return np.concatenate([Q + n * wide, Q - n * wide, tip]), [[i, k + i, k + i + 1, i + 1] for i in range(k - 1)] + [[2 * k, 2 * k + 1, 2 * k + 2]]


def drawn(cut):
    """→ (points, cases, couleur de chaque point) des repères d'une lettre découpée. Ce qui vient après se dessine devant"""
    V, F, C = [], [], []

    def add(P, faces, color):
        n, high = sum(map(len, V)), len(V) * 1e-5
        V.append(np.pad(np.asarray(P, float), ((0, 0), (0, 1)), constant_values=high))
        F.extend([n + int(i) for i in f] for f in faces)
        C.append(np.tile([*color, 1.0], (len(P), 1)))
    moves = [_soft(Q) for P in cut["lines"] for Q in folded(np.asarray(P))]
    for back in (True, False):
        for k, Q in enumerate(moves):
            if len(Q) > 3:
                add(*_arrow(Q, HALO if back else 0.0), WHITE if back else COLORS[k % len(COLORS)])
    a = np.linspace(0, 2 * math.pi, 32, endpoint=False)
    ring = np.stack([np.cos(a), np.sin(a)], 1)
    at = []
    for Q in moves:                                     # deux traits qui partent du même endroit : la pastille du second avance sur son chemin
        at.append(next((p for p in Q if all(math.dist(p, q) > 1.9 * DISC for q in at)), Q[-1]))
    for k, spot in reversed([*enumerate(at, 1)]):
        add(spot + (DISC + RIM) * ring, [range(32)], DARK)
        add(spot + DISC * ring, [range(32)], COLORS[(k - 1) % len(COLORS)])
        marks = [digit(c) for c in str(k)]
        x = -sum(w for _v, _f, w in marks) / 2 - .008 * (len(marks) - 1)
        for D, f, w in marks:
            add(spot + D * (.8 if len(marks) > 1 else 1) + (x + w / 2, 0), f, WHITE)
            x += w + .016
    return np.concatenate(V), F, np.concatenate(C)
