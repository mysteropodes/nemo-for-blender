"""Des lettres d'un seul tenant. Les polices tirées d'une police variable dessinent leurs lettres en morceaux qui se recouvrent (la barre d'un « t » posée sur son fût) :
une fois en tracés, là où deux morceaux se croisent, le remplissage laisse un trou. Ici, chaque lettre est redessinée par son seul bord ; celle qui ne s'y prête pas reste comme elle est."""
import math
import struct
import sys
import time
from array import array
import numpy as np
from .police_variable import MAX_GLYPHES, Dessins, Refus, _range

PAS = 32                                                # morceaux droits par courbe, pour chercher les croisements
PRES = .6                                               # unités de la police : plus près, deux points n'en font qu'un
T = np.linspace(0, 1, PAS + 1)


class Rate(Exception):                                  # cette lettre ne se referme pas : on la laisse
    pass


# ---------------------------------------------------------------- d'une lettre à ses arcs
def arcs(xs, ys, sur, bouts):
    """Ses courbes, contour par contour : (n, 3, 2), départ, poignée, arrivée. Un trait droit a sa poignée au milieu"""
    out, a = [], 0
    for z in bouts:
        P = [((x, y), s) for x, y, s in zip(xs[a:z + 1], ys[a:z + 1], sur[a:z + 1])]
        a = z + 1
        if len(P) < 3 and not (len(P) == 2 and not all(s for _p, s in P)):
            continue
        L = []                                          # les points sous-entendus, entre deux poignées
        for k, (p, s) in enumerate(P):
            q, u = P[k - 1]
            if not s and not u:
                L.append((((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), 1))
            L.append((p, s))
        d = next(k for k, q in enumerate(L) if q[1])
        L = L[d:] + L[:d + 1]
        k = 0
        while k + 1 < len(L):
            p, q = L[k][0], L[k + 1][0]
            if L[k + 1][1]:
                if p != q:
                    out.append((p, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), q))
                k += 1
            else:
                out.append((p, q, L[k + 2][0]))
                k += 2
    return np.array(out, float).reshape(-1, 3, 2)


def points(A, t):
    """Les points de ces arcs aux places t : (n, len(t), 2)"""
    t = np.asarray(t, float)[None, :, None]
    return A[:, None, 0] * (1 - t) ** 2 + A[:, None, 1] * 2 * t * (1 - t) + A[:, None, 2] * t * t


def tours(S, D, P):
    """Combien de fois ces petits traits (départs S, écarts D) tournent autour de chaque point de P"""
    y0, y1 = S[:, 1], S[:, 1] + D[:, 1]
    haut, bas = (y0[None] <= P[:, 1:]) & (y1[None] > P[:, 1:]), (y1[None] <= P[:, 1:]) & (y0[None] > P[:, 1:])
    cote = D[None, :, 0] * (P[:, 1:] - S[None, :, 1]) - D[None, :, 1] * (P[:, :1] - S[None, :, 0])
    return (haut & (cote > 0)).sum(1) - (bas & (cote < 0)).sum(1)


# ---------------------------------------------------------------- où ils se croisent
def _coupes(A, F):
    """Pour chaque arc, les places où un autre le croise ou le touche. F : leurs points"""
    n, C = len(A), [[] for _ in A]
    lo, hi = F.min(1), F.max(1)
    I, J = np.nonzero(np.triu(((lo[:, None] <= hi[None] + PRES) & (lo[None] <= hi[:, None] + PRES)).all(2), 1))
    coin = (np.minimum(hi[I], hi[J]) - np.maximum(lo[I], lo[J]) <= 0).all(1) & ((A[I, 2] == A[J, 0]).all(1) | (A[J, 2] == A[I, 0]).all(1))
    I, J = I[~coin], J[~coin]                           # deux arcs qui se suivent et ne partagent que leur bout ne se croisent pas
    for a in range(0, len(I), 256):                     # par paquets : la mémoire reste petite
        i, j = I[a:a + 256], J[a:a + 256]
        p, q = F[i, :-1, None], F[j, None, :-1]
        u, v = F[i, 1:, None] - p, F[j, None, 1:] - q
        det = u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]
        w, ok = q - p, np.abs(det) > 1e-9
        det = np.where(ok, det, 1)
        s, t = (w[..., 0] * v[..., 1] - w[..., 1] * v[..., 0]) / det, (w[..., 0] * u[..., 1] - w[..., 1] * u[..., 0]) / det
        for k, x, y in zip(*np.nonzero(ok & (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1))):
            C[i[k]].append((x + s[k, x, y]) / PAS)
            C[j[k]].append((y + t[k, x, y]) / PAS)
    for k in range(n):                                  # un bout d'arc posé sur un autre : deux bords confondus ne se croisent pas
        p, d = F[k, :-1], F[k, 1:] - F[k, :-1]
        ici = A[((A[:, 0] >= lo[k] - PRES) & (A[:, 0] <= hi[k] + PRES)).all(1), 0]
        if len(ici):
            s = np.clip(((ici[:, None] - p) * d).sum(2) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
            e = np.linalg.norm(p + d * s[..., None] - ici[:, None], axis=2)
            m = e.argmin(1)
            C[k] += [(m[q] + s[q, m[q]]) / PAS for q in range(len(ici)) if e[q, m[q]] < PRES]
    return C


def _bout(A, a, b):
    """Le morceau de cet arc entre deux places"""
    m = lambda s, t: A[0] * (1 - s) * (1 - t) + A[1] * (s * (1 - t) + t * (1 - s)) + A[2] * s * t
    return m(a, a), m(a, b), m(b, b)


# ---------------------------------------------------------------- le bord
def bord(A):
    """Les morceaux d'arcs qui séparent le plein du vide, le plein à droite → [(nœud, poignée, nœud)], ou None si la lettre est déjà d'un seul tenant"""
    F = points(A, T)
    S, D = F[:, :-1].reshape(-1, 2), (F[:, 1:] - F[:, :-1]).reshape(-1, 2)
    M = []                                              # (arc, de, à, nœud, nœud)
    noeud = lambda p: (round(float(p[0])), round(float(p[1])))
    C = [sorted(c) for c in _coupes(A, F)]
    k, t = np.repeat(np.arange(len(A)), [len(c) for c in C]), np.array([t for c in C for t in c], float)[:, None]
    Q = iter((A[k, 0] * (1 - t) ** 2 + A[k, 1] * 2 * t * (1 - t) + A[k, 2] * t * t).tolist())     # toutes les coupes d'un coup : une par une, une grande police prend vingt secondes
    for k, c in enumerate(C):
        L, fin = [(0.0, noeud(A[k, 0]))], noeud(A[k, 2])
        for t in c:
            p = noeud(next(Q))
            if p not in (L[-1][1], fin) and t > L[-1][0]:
                L.append((t, p))
        L.append((1.0, fin))
        M += [(k, a, b, p, q) for (a, p), (b, q) in zip(L, L[1:]) if p != q or b - a > .5]
    k = np.array([m[0] for m in M])
    mid = np.array([(m[1] + m[2]) / 2 for m in M])[:, None]
    B = A[k]
    P = B[:, 0] * (1 - mid) ** 2 + B[:, 1] * 2 * mid * (1 - mid) + B[:, 2] * mid ** 2
    d = (B[:, 1] - B[:, 0]) * (1 - mid) + (B[:, 2] - B[:, 1]) * mid
    n = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    g, r = tours(S, D, P + n * PRES * .8) != 0, tours(S, D, P - n * PRES * .8) != 0
    if (r & ~g).all():
        return None
    out, vus = [], []
    for m, p, gauche, droite in zip(M, P, g, r):
        if gauche == droite:
            continue
        cle = {m[3], m[4]}
        if any(cle == c and abs(p - q).max() < 2 for c, q in vus):      # deux bords confondus n'en font qu'un
            continue
        vus.append((cle, p))
        out.append(m if droite else (m[0], m[2], m[1], m[4], m[3]))
    return out


def _raccorde(L):
    """Deux morceaux qui se manquent d'un cheveu, à cause des arrondis, se rejoignent"""
    n = {}
    for m in L:
        n[m[3]], n[m[4]] = n.get(m[3], 0) + 1, n.get(m[4], 0) - 1
    departs, arrivees = [p for p, k in n.items() for _ in range(k)], [p for p, k in n.items() for _ in range(-k)]
    for p in departs:
        seul = next((m for m in L if m[3] == p and m[4] in arrivees), None)
        if seul:                                        # un bord compté pour rien, le long d'un vide plus mince qu'un arrondi
            arrivees.remove(seul[4])
            L.remove(seul)
            continue
        q = min(arrivees, key=lambda q: math.dist(p, q))
        if math.dist(p, q) > 4:
            raise Rate
        arrivees.remove(q)
        k = next(k for k, m in enumerate(L) if m[4] == q)
        L[k] = (*L[k][:4], p)


def _tourne(L):
    """Ces morceaux mis bout à bout → les contours"""
    _raccorde(L)
    de = {}
    for m in L:
        de.setdefault(m[3], []).append(m)
    out = []
    while de:
        p = next(iter(de))
        C = []
        while p in de:
            L = de[p]
            C.append(L.pop())
            if not L:
                del de[p]
            p = C[-1][4]
        if p != C[0][3]:
            raise Rate
        out.append(C)
    return out


def unit(xs, ys, sur, bouts):
    """La lettre redessinée par son bord → (xs, ys, sur la courbe ?, bouts), ou None si rien n'est à changer. Lève Rate"""
    A = arcs(xs, ys, sur, bouts)
    if len(A) < 3:
        return None
    L = bord(A)
    if L is None:
        return None
    if not L:
        raise Rate
    X, Y, U, B = [], [], [], []
    for C in _tourne(L):
        J = []                                          # les morceaux d'un même arc qui se suivent se recollent
        for m in C:
            if J and J[-1][0] == m[0] and abs(J[-1][2] - m[1]) < 1e-9:
                J[-1] = (m[0], J[-1][1], m[2], J[-1][3], m[4])
            else:
                J.append(m)
        for k, a, b, p, _q in J:
            X.append(p[0]), Y.append(p[1]), U.append(1)
            u, v, w = _bout(A[k], a, b)
            if abs((w - u)[0] * (v - u)[1] - (w - u)[1] * (v - u)[0]) > .5 * np.linalg.norm(w - u):      # une vraie courbe
                X.append(round(float(v[0]))), Y.append(round(float(v[1]))), U.append(0)
        B.append(len(X) - 1)
    _pareille(A, arcs(X, Y, U, B))
    return X, Y, U, B


def _pleins(Q, lo, hi, cote):
    """Le nombre de tours de ces contours autour de chaque point d'une grille, ligne par ligne"""
    F = points(Q, T[::2])
    S, D = F[:, :-1].reshape(-1, 2), (F[:, 1:] - F[:, :-1]).reshape(-1, 2)
    y = lo[1] + (np.arange(cote) + .5) * (hi[1] - lo[1]) / cote
    a, b = S[:, 1], S[:, 1] + D[:, 1]
    l, k = np.nonzero((a <= y[:, None]) != (b <= y[:, None]))
    x = S[k, 0] + (y[l] - a[k]) / D[k, 1] * D[k, 0]
    out = np.zeros((cote, cote + 1), int)
    np.add.at(out, (l, np.clip(np.ceil((x - lo[0]) / max(hi[0] - lo[0], 1e-9) * cote - .5), 0, cote).astype(int)), np.where(D[k, 1] > 0, 1, -1))
    return out.cumsum(1)[:, :-1]


def _pareille(A, N, cote=64):
    """La lettre refaite couvre-t-elle ce que couvrait l'autre ? Sinon, on n'y touche pas"""
    if not len(N):
        raise Rate
    lo, hi = A[:, ::2].reshape(-1, 2).min(0), A[:, ::2].reshape(-1, 2).max(0)
    a, n = _pleins(A, lo, hi, cote) != 0, _pleins(N, lo, hi, cote) % 2 != 0
    if (a != n).sum() > max(6, a.sum() * .008):
        raise Rate


# ---------------------------------------------------------------- la police entière
def _ecrit(X, Y, S, B):
    g = struct.pack(f">5h{len(B)}HH", len(B), min(X), min(Y), max(X), max(Y), *B, 0) + bytes(S)
    for L in (X, Y):
        g += struct.pack(f">{len(L)}h", *(v - u for u, v in zip([0, *L], L)))
    return g + b"\0" * (-len(g) % 4)


def _plat(d, i, fond=0):
    """Le dessin d'une lettre faite d'autres lettres, réunies"""
    q = d.glyphe(i)
    if q is None or q[0] == "simple" or fond > 6:
        return ([], [], [], []) if q is None or fond > 6 else tuple(map(list, q[1:]))
    X, Y, S, B = [], [], [], []
    for g, x, y, (a, b, c, e), f in q[1]:
        if not f & 2 or f & 0x800:                      # accrochée point sur point, ou décalage à l'échelle : rare
            raise Rate
        u, v, s, z = _plat(d, g, fond + 1)
        B += [len(X) + k for k in z]
        X, Y, S = X + [round(a * p + c * r + x) for p, r in zip(u, v)], Y + [round(b * p + e * r + y) for p, r in zip(u, v)], S + s
    return X, Y, S, B


def _boite(d, i):
    X, Y, _s, _b = _plat(d, i)
    return (min(X), min(Y), max(X), max(Y)) if X else None


def _a_part(d, pieces):
    """Les morceaux d'une lettre composée ne se touchent pas (un accent au-dessus de sa lettre) : chacun se refait chez lui"""
    L = []
    for g, x, y, (a, b, c, e), _f in pieces:
        q = _boite(d, g)
        if q:
            P = [(a * u + c * v + x, b * u + e * v + y) for u in q[::2] for v in q[1::2]]
            L.append((min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)))
    return all(q[2] < r[0] or r[2] < q[0] or q[3] < r[1] or r[3] < q[1] for k, q in enumerate(L) for r in L[:k])


def _tenues(d):
    """Les lettres auxquelles une autre s'accroche par un numéro de point : leurs points ne bougent pas"""
    out = set()
    for i in range(d.n):
        q = d.glyphe(i)
        if q and q[0] == "compose" and any(not c[4] & 2 for c in q[1]):
            out |= {c[0] for c in q[1]} | {i}
    return out


def _une(d, i, L):
    """Cette lettre refaite, ou None. L reçoit les morceaux qu'elle emprunte, à refaire aussi"""
    q = d.glyphe(i)
    if not q:
        return None
    if q[0] == "compose":
        L += [c[0] for c in q[1]]
        if _a_part(d, q[1]):
            return None
    return unit(*_plat(d, i))


def police(b, stop=lambda: False, limite=40):
    """Les octets de la même police, chaque lettre d'un seul tenant. None : il n'y a rien à refaire, ou elle ne se lit pas ici. limite, en secondes : les lettres qui restent gardent leur dessin"""
    fin = time.monotonic() + limite
    try:
        d = Dessins(b)
        L, faits = [i for i in d.utiles()], _tenues(d)
    except (Refus, struct.error, IndexError, ValueError, KeyError):
        return None
    if "gvar" in d.t or len(L) > MAX_GLYPHES:           # une police variable garde ses axes
        return None
    neufs, plus = {}, (0, 0)
    L.reverse()                                         # les lettres courantes d'abord
    while L and not stop() and time.monotonic() < fin:
        i = L.pop()
        if i in faits or i >= d.n:
            continue
        faits.add(i)
        try:
            r = _une(d, i, L)
        except (Rate, struct.error, IndexError, ValueError):
            continue
        if r:
            neufs[i], plus = _ecrit(*r), (max(plus[0], len(r[0])), max(plus[1], len(r[3])))
    if not neufs or stop():
        return None
    glyf, loca, brut = bytearray(), array("I", [0]), d.t["glyf"]
    for i in range(d.n):
        g = neufs.get(i) or brut[d.loca[i]:d.loca[i + 1]]
        glyf += g + b"\0" * (-len(g) % 4)
        loca.append(len(glyf))
    if sys.byteorder == "little":
        loca.byteswap()
    head = bytearray(d.t["head"])
    head[8:12], head[50:52] = b"\0\0\0\0", b"\0\1"
    maxp = bytearray(d.t["maxp"])                       # le plus de points et de contours par lettre
    a, c = struct.unpack_from(">2H", maxp, 6)
    struct.pack_into(">2H", maxp, 6, max(a, plus[0]), max(c, plus[1]))
    t = {k: v for k, v in d.t.items() if k not in {"fpgm", "prep", "cvt ", "gasp", "DSIG", "hdmx", "VDMX", "LTSH"}}
    return _range(t | {"glyf": bytes(glyf), "loca": loca.tobytes(), "head": bytes(head), "maxp": bytes(maxp)})
