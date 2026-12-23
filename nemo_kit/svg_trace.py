"""Les tracés de l'export SVG, sans rien de Blender : écrire, couper à la longueur, retrouver des courbes de Bézier dans un contour en facettes,
faire le tour d'un trait au pinceau, poser des étapes de dégradé. Même repère que shapes2d.py : pixels, Y vers le bas ; un tracé est (fermé, [[x, y, gauche x, gauche y, droite x, droite y], …])."""
import math
import numpy as np
from .shapes2d import segments, straight


# ---------------------------------------------------------------- écriture
def num(v, n=2):
    t = f"{v:.{n}f}"
    t = t.rstrip("0").rstrip(".") if "." in t else t
    return "0" if t in ("-0", "") else t


def d(subs, n=2):
    """L'attribut « d » : des courbes là où la source en a, des droites ailleurs"""
    f, out = lambda *v: " ".join(num(x, n) for x in v), []
    for s in subs:
        z, P = s
        if len(P) < 2 and not z:
            continue
        t = ["M" + f(*P[0][:2])]
        for a, b in segments(s):
            last = z and b is P[0]
            if straight(a, b, 2e-3):
                if not last:
                    t.append("L" + f(*b[:2]))
            else:
                t.append("C" + f(a[4], a[5], b[2], b[3], b[0], b[1]))
        out.append("".join(t) + ("Z" if z else ""))
    return "".join(out)


def poly(P, closed=True):
    return closed, [[x, y, x, y, x, y] for x, y in P]


def moved(subs, f):
    """Le même tracé ailleurs. f : tableau n × 2 → tableau n × 2"""
    out = []
    for z, P in subs:
        q = f(np.asarray(P, float).reshape(-1, 2)).reshape(-1, 6)
        out.append((z, q.tolist()))
    return out


def halve(a, b, t):
    """Coupe une courbe en deux → (début, milieu, fin), poignées justes"""
    m = lambda p, q: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    p0, p1, p2, p3 = a[:2], a[4:], b[2:4], b[:2]
    u, v, w = m(p0, p1), m(p1, p2), m(p2, p3)
    x, y = m(u, v), m(v, w)
    c = m(x, y)
    return [*a[:4], *u], [*c, *x, *y], [*b[:2], *w, *b[4:]]


def finer(subs, k=2):
    """Coupe chaque courbe en 2^k : une perspective ne garde pas les courbes, mais sur un petit bout l'écart ne se voit plus"""
    for _ in range(k):
        out = []
        for z, P in subs:
            P = [list(p) for p in P]
            Q, n = [P[0]], len(P)
            for i in range(n if z else n - 1):
                a, c, b = halve(Q[-1], P[(i + 1) % n], .5)
                Q[-1] = a
                Q += [c, b]
            if z:
                Q[0][2:4] = Q.pop()[2:4]
            out.append((z, Q))
        subs = out
    return subs


# ---------------------------------------------------------------- couper à la longueur
_T = np.linspace(0, 1, 65)


def _lengths(a, b):
    p = np.array([a[:2], a[4:], b[2:4], b[:2]], float)
    u = 1 - _T
    q = (u ** 3)[:, None] * p[0] + (3 * u * u * _T)[:, None] * p[1] + (3 * u * _T * _T)[:, None] * p[2] + (_T ** 3)[:, None] * p[3]
    return np.concatenate(([0.0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))))


def length(sub):
    return sum(_lengths(a, b)[-1] for a, b in segments(sub))


def piece(sub, u, v):
    """Le morceau ouvert entre deux longueurs"""
    out, at = [], 0.0
    for a, b in segments(sub):
        L = _lengths(a, b)
        ln = L[-1]
        lo, hi = max(u - at, 0.0), min(v - at, ln)
        at += ln
        if hi - lo < 1e-6:
            continue
        t0, t1 = (float(np.interp(x, L, _T)) for x in (lo, hi))
        a, b = list(a), list(b)
        if straight(a, b):
            a, b = ([a[0] + (b[0] - a[0]) * x / ln, a[1] + (b[1] - a[1]) * x / ln] * 3 for x in (lo, hi))
            t0, t1 = 0, 1
        if t1 < 1:
            a, b, _c = halve(a, b, t1)
        if t0 > 0:
            _c, a, b = halve(a, b, t0 / t1)
        if out:
            out[-1][4:] = a[4:]
            out.append(b)
        else:
            out += [a, b]
    return (False, out) if out else None


def trim(subs, a, b, turn=0.0, serial=False):
    """Garde de a à b (0 à 1), décalé de turn tours : les règles de « Tracé partiel » (fx_path.reduced)"""
    size = abs(b - a)
    if size > .99999:
        return list(subs)
    if size < 1e-6:
        return []
    s = (min(a, b) + turn + 1e-6) % 1.0
    e, L, out = s + size, [length(q) for q in subs], []
    whole, at = max(sum(L), 1e-9), 0.0
    for q, ln in zip(subs, L):
        if q[0] and not serial:
            one, two = piece(q, s * ln, min(e, 1.0) * ln), piece(q, 0.0, (e - 1.0) * ln) if e > 1 else None
            if one and two:                             # le tour passe par le premier point : une seule ligne, sans couture
                one[1][-1][4:] = two[1][0][4:]
                one = False, one[1] + two[1][1:]
            out += [x for x in (one or two,) if x]
        else:
            t0, k = (at / whole, ln / whole) if serial else (0.0, 1.0)
            for lo, hi in ((s, e), (s - 1, e - 1)):
                lo, hi = (min(max((x - t0) / max(k, 1e-9), 0.0), 1.0) for x in (lo, hi))
                x = piece(q, lo * ln, hi * ln) if hi - lo > 1e-6 else None
                out += [x] if x else []
        at += ln
    return out


# ---------------------------------------------------------------- des facettes aux courbes
def _unit(v):
    return v / max(math.hypot(*v), 1e-12)


def _cubic(P, t0, t1, tol, out):
    """Une courbe qui passe près de tous ces points (moindres carrés, puis on recale les paramètres) ; trop loin, on coupe au pire endroit"""
    n = len(P)
    a, b = P[0], P[-1]
    if n == 2:
        k = math.dist(a, b) / 3
        out.append((a + t0 * k, b + t1 * k, b))
        return
    u = np.concatenate(([0.0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))))
    long = u[-1]
    u = u / max(long, 1e-12)
    for turn in range(5):
        v = 1 - u
        b0, b1, b2, b3 = v ** 3, 3 * v * v * u, 3 * v * u * u, u ** 3
        A, B = b1[:, None] * t0, b2[:, None] * t1
        R = P - (b0 + b1)[:, None] * a - (b2 + b3)[:, None] * b
        c00, c01, c11, x0, x1 = (A * A).sum(), (A * B).sum(), (B * B).sum(), (A * R).sum(), (B * R).sum()
        k = c00 * c11 - c01 * c01
        l0, l1 = ((x0 * c11 - x1 * c01) / k, (c00 * x1 - c01 * x0) / k) if abs(k) > 1e-12 else (0, 0)
        if min(l0, l1) < 1e-3 * long:
            l0 = l1 = math.dist(a, b) / 3
        p1, p2 = a + t0 * l0, b + t1 * l1
        Q = b0[:, None] * a + b1[:, None] * p1 + b2[:, None] * p2 + b3[:, None] * b
        e = ((Q - P) ** 2).sum(1)
        i = int(e.argmax())
        if e[i] <= tol * tol:
            out.append((p1, p2, b))
            return
        if turn == 4 or e[i] > 400 * tol * tol:
            break
        D = 3 * ((v * v)[:, None] * (p1 - a) + (2 * v * u)[:, None] * (p2 - p1) + (u * u)[:, None] * (b - p2))
        E = 6 * (v[:, None] * (p2 - 2 * p1 + a) + u[:, None] * (b - 2 * p2 + p1))
        q = (D * D).sum(1) + ((Q - P) * E).sum(1)
        u = np.clip(u - np.where(np.abs(q) > 1e-9, ((Q - P) * D).sum(1) / np.where(np.abs(q) > 1e-9, q, 1), 0), 0, 1)
        u = np.maximum.accumulate(u)
        u[0], u[-1] = 0, 1
    i = min(max(i, 1), n - 2)
    t = _unit(P[i + 1] - P[i - 1])
    _cubic(P[:i + 1], t0, -t, tol, out)
    _cubic(P[i:], t, t1, tol, out)


def fit(P, closed=True, tol=.06, sharp=28.0):
    """Un contour en facettes → des droites et des courbes, à tol pixel près. Les vrais angles et les longues droites restent"""
    P = np.asarray(P, float)
    if closed and len(P) > 1 and math.dist(P[0], P[-1]) < 1e-6:
        P = P[:-1]
    keep = np.ones(len(P), bool)
    keep[1:] = np.hypot(*np.diff(P, axis=0).T) > 1e-3
    P = P[keep]
    if len(P) < 3:
        return poly(P.tolist(), closed)
    for _ in range(3):                                  # points posés au milieu d'une droite
        a, b = np.roll(P, 1, 0), np.roll(P, -1, 0)
        w = b - a
        off = np.abs(w[:, 0] * (P - a)[:, 1] - w[:, 1] * (P - a)[:, 0]) / np.maximum(np.hypot(*w.T), 1e-9)
        flat = (off < 1e-3) & (((P - a) * (b - P)).sum(1) > 0)
        flat[1::2] = False
        if not closed:
            flat[[0, -1]] = False
        if not flat.any() or len(P) - flat.sum() < 3:
            P = np.roll(P, 1, 0) if closed else P
            continue
        P = np.roll(P[~flat], 1, 0) if closed else P[~flat]
    n = len(P)
    S = np.roll(P, -1, 0) - P                           # côté qui part de chaque point
    ln = np.hypot(*S.T)
    ang = np.degrees(np.arctan2(S[:, 1], S[:, 0]))
    bend = (ang - np.roll(ang, 1) + 180) % 360 - 180
    cut, soft = np.abs(bend) > sharp, np.zeros(n, bool)
    near = np.minimum(np.maximum(np.roll(ln, 1), 1e-9), np.maximum(np.roll(ln, -1), 1e-9))
    line = (ln > 3 * near) & (ln > 1.5) | cut & np.roll(cut, -1)      # bien plus long que ses voisins, ou d'un angle à l'autre : une droite
    if not closed:
        line[-1] = False
        cut[[0, -1]] = True
    cut |= line | np.roll(line, 1)
    w = np.roll(P, -1, 0) - np.roll(P, 1, 0)            # un point là où la courbe est la plus haute, la plus basse, la plus à gauche, la plus à droite : comme on les pose à la main
    ext, v = np.zeros(n, bool), np.roll(w, 1, 0)
    for i, k in zip(*np.nonzero(w * v <= 0)):
        ext[i if abs(w[i, k]) <= abs(v[i, k]) else i - 1] = True
    ext &= ~cut
    if not closed:
        ext[[0, -1]] = False
    for i in np.flatnonzero(ext).tolist():              # mais pas à deux pas d'un autre
        if not (cut[(i - 1) % n] or cut[(i - 2) % n] or cut[(i + 1) % n] or cut[(i + 2) % n]):
            cut[i] = soft[i] = True
    K = np.flatnonzero(cut).tolist()
    if closed:
        K = K or [0]
        ends = K + [K[0] + n]
        soft |= not cut.any()
    else:
        ends = K
    out = [[*P[ends[0]], *P[ends[0]], *P[ends[0]]]]
    for i, j in zip(ends, ends[1:]):
        a, b = P[i % n], P[j % n]
        if j - i == 1:
            out.append([*b, *b, *b])
            continue
        Q = P[np.arange(i, j + 1) % n]

        def end(p, q, r, k):                            # au bout d'un arc, la tangente dépasse le premier côté d'un demi-angle
            if soft[k % n]:
                return _unit((P[(k + 1) % n] - P[(k - 1) % n]) * (1 if k == i else -1))
            u, v = _unit(q - p), _unit(r - q)
            k = math.atan2(u[0] * v[1] - u[1] * v[0], u @ v) * math.dist(p, q) / max(math.dist(p, q) + math.dist(q, r), 1e-9)
            return np.array([u[0] * math.cos(k) + u[1] * math.sin(k), u[1] * math.cos(k) - u[0] * math.sin(k)])
        t0, t1 = end(Q[0], Q[1], Q[2], i), end(Q[-1], Q[-2], Q[-3], j)
        B = []
        _cubic(Q, t0, t1, tol, B)
        for p1, p2, e in B:
            out[-1][4:] = p1.tolist()
            out.append([*e, *p2, *e])
    if closed:
        last = out.pop()
        out[0][2:4] = last[2:4]
    return closed, out


def loops(P, faces):
    """Le tour d'un ensemble de faces. P : points n × 2 ; faces : [rangs des points] → contours qui se remplissent avec la règle « nonzero »"""
    _q, same = np.unique(np.round(P * 500).astype(np.int64), axis=0, return_inverse=True)
    same = same.ravel()
    count = {}
    for f in faces:
        Q = P[f]
        x, y = Q[:, 0] - Q[0, 0], Q[:, 1] - Q[0, 1]
        if (x * np.roll(y, -1) - y * np.roll(x, -1)).sum() < 0:
            f = f[::-1]
        g = same[f].tolist()
        for a, b in zip(g, (*g[1:], g[0])):
            if a != b:
                if count.get((b, a), 0) > 0:
                    count[b, a] -= 1
                else:
                    count[a, b] = count.get((a, b), 0) + 1
    where = np.empty((len(_q), 2))
    where[same] = P
    nxt = {}
    for (a, b), n in count.items():
        for _ in range(n):
            nxt.setdefault(a, []).append(b)
    out = []
    while nxt:
        a, L = next(iter(nxt)), []
        b = a
        while b in nxt:
            L.append(b)
            c = nxt[b]
            if len(c) > 1 and len(L) > 1:               # deux contours se touchent ici : on tourne au plus serré
                u = where[b] - where[L[-2]]
                turn = lambda e: math.atan2(u[0] * (where[e] - where[b])[1] - u[1] * (where[e] - where[b])[0], u @ (where[e] - where[b]))
                e = max(c, key=turn)
                c.remove(e)
            else:
                e = c.pop()
            if not c:
                del nxt[b]
            b = e
            if b == a:
                break
        if len(L) > 2:
            Q = where[L]
            if abs((Q[:, 0] * np.roll(Q[:, 1], -1) - Q[:, 1] * np.roll(Q[:, 0], -1)).sum()) > .02:
                out.append(Q)
    return out


# ---------------------------------------------------------------- pinceau
def brush(P, R, closed=False, tol=.06):
    """Le contour d'un trait dont l'épaisseur change, bouts ronds compris. P : points n × 2, R : rayon à chaque point → tracés à remplir (« nonzero »)"""
    P, R = np.asarray(P, float), np.asarray(R, float)
    keep = np.ones(len(P), bool)
    keep[1:] = np.hypot(*np.diff(P, axis=0).T) > 1e-3
    P, R = P[keep], R[keep]
    if closed and len(P) > 2 and math.dist(P[0], P[-1]) < 1e-3:
        P, R = P[:-1], R[:-1]
    arc = lambda c, r, a, b, k: [c + r * np.array([math.cos(t), math.sin(t)]) for t in np.linspace(a, b, k)]
    if len(P) < 2:
        return [fit(arc(P[0], R[0], 0, 2 * math.pi, 33)[:-1], True, tol)] if len(P) and R[0] > .01 else []
    n = len(P)
    side = []
    for sgn in (1, -1):                                 # un bord, puis l'autre
        L, own = [], []
        for i in range(n):
            here = []
            for a, b in ((i - 1, i), (i, i + 1)):       # où la droite tangente aux deux cercles touche celui-ci
                if closed or 0 <= a and b < n:
                    v = P[b % n] - P[a % n]
                    q = math.hypot(*v)
                    if q < 1e-9:
                        continue
                    k = min(max((R[a % n] - R[b % n]) / q, -1.0), 1.0)
                    here.append(math.atan2(v[1], v[0]) + sgn * math.acos(k))
            if not here:
                continue
            x, y = here[0], here[-1]
            w = (y - x + math.pi) % (2 * math.pi) - math.pi
            m = max(1, math.ceil(abs(w) / .2)) if w * sgn < 0 and abs(w) > .3 else 0      # à l'extérieur d'un angle, on suit le cercle
            new = arc(P[i], R[i], x, x + w, m + 1) if m else arc(P[i], R[i], x + w / 2, x + w / 2, 1)
            L += new
            own += [i] * len(new)
        L, own = np.array(L), np.array(own)
        ok, at = np.ones(len(L), bool), np.concatenate(([0.0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))))
        whole = at[-1] + math.dist(P[0], P[-1])
        for q in range(0, len(L), 512):                 # à l'intérieur d'un virage serré, un point tombe dans le trait lui-même : il ne compte pas
            j = own[q:q + 512]
            gap = np.abs(at[j][:, None] - at[None])
            gap = np.minimum(gap, whole - gap) if closed else gap
            in_ = np.hypot(L[q:q + 512, None, 0] - P[None, :, 0], L[q:q + 512, None, 1] - P[None, :, 1]) < R[None] - .02 - .002 * R[None]
            ok[q:q + 512] = ~(in_ & (gap < 3 * (R[j][:, None] + R[None]))).any(1)
        side.append(L[ok] if ok.sum() > 1 else L)
    A, B = side
    if closed:
        return [fit(A, True, tol), fit(B[::-1], True, tol)]
    cap = []
    for i, a, b in ((n - 1, A[-1], B[-1]), (0, B[0], A[0])):      # bout rond, du premier bord vers l'autre
        x, y = (math.atan2(*(q - P[i])[::-1]) for q in (a, b))
        w = (y - x) % (2 * math.pi) - 2 * math.pi
        cap.append(arc(P[i], R[i], x, x + w, max(3, math.ceil(-w / .2)))[1:-1] if R[i] > .02 else [])
    return [fit(np.array([*A, *cap[0], *B[::-1], *cap[1]]), True, tol)]


# ---------------------------------------------------------------- dégradés
def stops(f, knots=(), most=40):
    """Étapes d'un dégradé. f(t) → (r, v, b, opacité) sRVB. Un SVG mélange les couleurs telles qu'on les voit, Blender en lumière : on en ajoute là où l'écart se verrait"""
    T = sorted({0.0, 1.0, *(min(max(k, 0.0), 1.0) for k in knots)})
    S = [(t, np.array(f(t), float)) for t in T]
    while len(S) < most:
        G = []
        for (t, a), (u, b) in zip(S, S[1:]):
            m = (t + u) / 2
            G.append(np.abs(np.array(f(m), float) - (a + b) / 2).max() if u - t > .004 else 0.0)
        i = int(np.argmax(G))
        if G[i] < .004:
            break
        m = (S[i][0] + S[i + 1][0]) / 2
        S.insert(i + 1, (m, np.array(f(m), float)))
    return S
