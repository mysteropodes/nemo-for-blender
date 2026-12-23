"""Les calculs du suivi : similitudes (déplacement, rotation, échelle) entre deux nuages de points, lissage, recadrage. Tout en numpy."""
import numpy as np


def fit(P, Q, w=None):
    """Similitude qui mène au mieux P sur Q, en matrice 3×3. Un seul point : simple déplacement"""
    P, Q = np.asarray(P, float), np.asarray(Q, float)
    w = np.ones(len(P)) if w is None else np.asarray(w, float)
    w = w / max(w.sum(), 1e-12)
    a, b = (P * w[:, None]).sum(0), (Q * w[:, None]).sum(0)
    p, q = (P - a) @ (1, 1j), (Q - b) @ (1, 1j)
    n = (w * abs(p) ** 2).sum()
    z = (w * np.conj(p) * q).sum() / n if n > 1e-12 else 1 + 0j
    return build(z, b - np.array([z.real * a[0] - z.imag * a[1], z.imag * a[0] + z.real * a[1]]))


def build(z, t):
    return np.array([[z.real, -z.imag, t[0]], [z.imag, z.real, t[1]], [0, 0, 1.0]])


def go(M, P):
    P = np.asarray(P, float)
    return P @ M[:2, :2].T + M[:2, 2]


def robust(P, Q, tol):
    """Comme fit, sans se laisser entraîner par les points qui suivent autre chose (un passant, un reflet)"""
    P, Q = np.asarray(P, float), np.asarray(Q, float)
    n = len(P)
    if n < 3:
        return fit(P, Q), np.ones(n, bool)
    best, rng = None, np.random.default_rng(7)
    for _k in range(60):
        i, j = rng.choice(n, 2, replace=False)
        M = fit(P[[i, j]], Q[[i, j]])
        ok = np.linalg.norm(go(M, P) - Q, axis=1) < tol
        if best is None or ok.sum() > best.sum():
            best = ok
    if best.sum() < 2:
        best = np.ones(n, bool)
    M = fit(P[best], Q[best])
    for _k in range(6):                                 # puis on affine, chacun pesant selon son écart
        d = np.linalg.norm(go(M, P) - Q, axis=1)
        M = fit(P, Q, np.where(best | (d < tol), 1 / (1 + (d / (tol * .5)) ** 2) ** 2, 0))
    return M, best


def split(M, c):
    """Similitude → (déplacement du centre c, angle, logarithme de l'échelle)"""
    z = complex(M[0, 0], M[1, 0])
    return (*(go(M, [c])[0] - c), np.angle(z), np.log(max(abs(z), 1e-9)))


def join(v, c):
    z = np.exp(v[3] + 1j * v[2])
    c = np.asarray(c, float)
    return build(z, c + v[:2] - np.array([z.real * c[0] - z.imag * c[1], z.imag * c[0] + z.real * c[1]]))


def smooth(V, sigma):
    """Lissage doux, sans tirer les bouts vers zéro : la pente du début et de la fin est prolongée"""
    V = np.asarray(V, float)
    n = len(V)
    r = min(int(sigma * 3) + 1, 4 * n)
    if sigma <= 0 or n < 3:
        return V
    k = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    i = np.arange(-r, n + r)
    per = 2 * (n - 1)
    turn, m = np.floor_divide(i, per), np.mod(i, per)
    back = m > n - 1
    j = np.where(back, per - m, m)
    W = np.where(back[:, None], 2 * V[-1] - V[j], V[j]) + turn[:, None] * 2 * (V[-1] - V[0])      # miroir par point : la course continue
    return np.stack([np.convolve(W[:, q], k, "valid") for q in range(V.shape[1])], 1)


def cover(C, lo, hi, most=3.0):
    """Le plus petit agrandissement autour du centre qui cache les bords de l'image corrigée, sur toutes les images"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    c, K = (lo + hi) / 2, np.array([(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])])
    inv = [np.linalg.inv(M) for M in C]
    e = 1e-6 * float((hi - lo).max())

    def fits(z):
        P = (K - c) / z + c
        return all(((q := go(M, P)) >= lo - e).all() and (q <= hi + e).all() for M in inv)
    a, b = 1.0, most
    if fits(a):
        return 1.0
    for _k in range(24):
        m = (a + b) / 2
        a, b = (a, m) if fits(m) else (m, b)
    return b


def zoom(z, c):
    c = np.asarray(c, float)
    return build(complex(z, 0), c * (1 - z))
