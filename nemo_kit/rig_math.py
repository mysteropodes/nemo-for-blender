"""Les calculs de Shapper Pins, en pixels de calque : influences, déformation, bras à deux os, ressorts et vent."""
import math
import numpy as np

EPS = 1e-9


def spans(chains):
    """Voisins de chaque pin dans sa chaîne : [(d'avant, d'après)], lui-même aux bouts"""
    out = []
    for k, c in enumerate(chains):
        a = max((j for j in range(k) if chains[j] == c), default=k)
        b = min((j for j in range(k + 1, len(chains)) if chains[j] == c), default=k)
        out.append((a, b))
    return out


def seg2(p, a, b):
    """Carré de la distance de chaque point de p au segment a-b"""
    d = b - a
    t = np.clip(((p - a) @ d) / max(d @ d, EPS), 0, 1)
    return ((p - a - t[:, None] * d) ** 2).sum(1)


def weights(p, rest, chains, stiff):
    """Influence de chaque pin sur chaque point (points × pins). D'abord la part de chaque chaîne, puis celle de ses pins."""
    p, rest = np.asarray(p, float).reshape(-1, 2), np.asarray(rest, float).reshape(-1, 2)
    W, ids = np.zeros((len(p), len(rest))), sorted(set(chains))
    share = []
    for c in ids:
        at = [k for k, x in enumerate(chains) if x == c]
        g = np.stack([1 / (((p - rest[k]) ** 2).sum(1) + 1) ** stiff for k in at], 1)
        W[:, at] = g / g.sum(1, keepdims=True)
        d = np.min([seg2(p, rest[a], rest[b]) for a, b in zip(at, at[1:])] or [((p - rest[at[0]]) ** 2).sum(1)], 0)
        share.append(1 / (d + 1) ** (2 * stiff + 1))
    share = np.stack(share, 1)
    share /= share.sum(1, keepdims=True)
    for n, c in enumerate(ids):
        W[:, [k for k, x in enumerate(chains) if x == c]] *= share[:, n:n + 1]
    return W


def turns(rest, now, chains, rot=None):
    """Angle de chaque pin : ce dont la corde entre ses voisins a tourné, plus sa rotation propre"""
    out = []
    for k, (a, b) in enumerate(spans(chains)):
        r, c = np.subtract(rest[b], rest[a]), np.subtract(now[b], now[a])
        t = math.atan2(r[0] * c[1] - r[1] * c[0], r[0] * c[0] + r[1] * c[1]) if a != b else 0.0
        out.append(t + (rot[k] if rot is not None else 0.0))
    return np.array(out)


def skin(p, W, rest, now, ang):
    """→ (points déplacés, partie linéaire A, B) : un vecteur t devient (A·tx − B·ty, B·tx + A·ty)"""
    p, rest, now = (np.asarray(v, float).reshape(-1, 2) for v in (p, rest, now))
    c, s = np.cos(ang), np.sin(ang)
    off = now - np.stack((c * rest[:, 0] - s * rest[:, 1], s * rest[:, 0] + c * rest[:, 1]), 1)
    A, B, C = W @ c, W @ s, W @ off
    return np.stack((A * p[:, 0] - B * p[:, 1], B * p[:, 0] + A * p[:, 1]), 1) + C, A, B


def swell(d, A, B, k):
    """Largeur rendue à un point écarté de d de son os : mélanger des rotations rétrécit, on remet à la bonne longueur"""
    k = (1 / np.maximum(np.hypot(A, B), 1e-3) - 1) * k
    return np.stack(((A * d[:, 0] - B * d[:, 1]) * k, (B * d[:, 0] + A * d[:, 1]) * k), 1)


def arm(root, mid, end, target, side=None):
    """Bras à deux os : le bout va vers la cible dans la limite du bras → (coude, bout)"""
    L1, L2 = math.dist(root, mid), math.dist(mid, end)
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = min(max(math.hypot(dx, dy), abs(L1 - L2), 1e-6), L1 + L2)
    if side is None:
        side = (end[0] - root[0]) * (mid[1] - root[1]) - (end[1] - root[1]) * (mid[0] - root[0]) >= 0
    a = math.atan2(dy, dx)
    b = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / max(2 * L1 * d, 1e-9)))) if L1 > 1e-9 else 0
    b = b if side else -b
    return (root[0] + L1 * math.cos(a + b), root[1] + L1 * math.sin(a + b)), (root[0] + d * math.cos(a), root[1] + d * math.sin(a))


def simulate(P, chains, st, q, mass):
    """Chaque os est un pendule à ressort, l'enfant part du résultat du parent. P : positions voulues (images × pins × 2), y vers le bas.
    q : amount, freq, damp (0-1), inertia, gravity, wind, mode (1 constant, 2 vague, 3 rafales, 4 les deux), wfreq, woff (0-1), wdir (degrés)."""
    F, n = P.shape[:2]
    up = spans(chains)
    dp = []
    for k in range(n):
        dp.append(0 if up[k][0] == k else dp[up[k][0]] + 1)
    out = P.astype(float).tolist()
    if not n or max(dp) < 1:
        return np.array(out)
    ph, om = q["amount"], 6.2831853 * max(.05, q["freq"])
    dz = min(1.0, max(.02, q["damp"]))
    sub = int(min(8, max(1, math.ceil(st * om / .3))))
    h = st / sub
    dk, ke = math.exp(-2 * dz * om * h), om * om
    inr, gv, wn, wm, wf, wl = max(0.0, q["inertia"]), q["gravity"], q["wind"], q["mode"], q["wfreq"], q["woff"]
    wa = math.radians(q["wdir"])
    wc, ws = math.cos(wa), math.sin(wa)
    th, vl, ox, oy, cum = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n
    ms = [max(.05, m) for m in mass]
    order = sorted(range(n), key=lambda k: dp[k])
    sin, cos, atan2 = math.sin, math.cos, math.atan2
    for f in range(F):
        R, S = P[f].tolist(), out[f]
        for k in order:
            if not dp[k]:
                cum[k] = 0.0
                continue
            j = up[k][0]
            bx, by = R[k][0] - R[j][0], R[k][1] - R[j][1]
            bl, ca, (px, py) = math.hypot(bx, by), atan2(by, bx) + cum[j], S[j]
            if f:
                fa = ca + th[k]
                r = atan2(oy[k] - py + bl * sin(fa), ox[k] - px + bl * cos(fa)) - fa
                th[k] += atan2(sin(r), cos(r)) * inr
                ff = 1.0
                if wn and wm > 1:
                    u = 6.2831853 * (f * st * wf - dp[k] * wl)
                    g = .5 + .5 * (.5 * sin(.63 * u + 1.3) + .3 * sin(1.71 * u + 4.1) + .2 * sin(3.37 * u + .5))
                    ff = sin(u) if wm == 2 else g if wm == 3 else .5 * sin(u) + .5 * g
                fw = wn * ff
                for _ in range(sub):
                    fb = ca + th[k]
                    vl[k] = (vl[k] + (gv * cos(fb) + fw * (ws * cos(fb) - wc * sin(fb)) - ke * th[k]) / ms[k] * h) * dk
                    th[k] += vl[k] * h
            ox[k], oy[k] = px, py
            cum[k] = cum[j] + th[k] * ph
            a = ca + th[k] * ph
            S[k] = [px + bl * cos(a), py + bl * sin(a)]
    return np.array(out)
