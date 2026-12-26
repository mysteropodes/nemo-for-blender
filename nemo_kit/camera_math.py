"""Les calculs du suivi de caméra 3D, sans Blender : trier ce qui bouge de ce qui est fixe, reconnaître un trépied, choisir deux images de départ, trouver le plan sous un clic. Tout en numpy."""
import numpy as np


def _norme(P):
    """Points centrés, à distance moyenne √2 : sans cela les moindres carrés sont instables"""
    c = P.mean(0)
    k = np.sqrt(2) / max(np.linalg.norm(P - c, axis=1).mean(), 1e-9)
    return np.array([[k, 0, -k * c[0]], [0, k, -k * c[1]], [0, 0, 1.0]])


def _un(P):
    return np.c_[P, np.ones(len(P))]


def fondamentale(P, Q):
    """Matrice F telle que q·F·p = 0 : deux vues d'une scène fixe"""
    A, B = _norme(P), _norme(Q)
    p, q = _un(P) @ A.T, _un(Q) @ B.T
    M = (q[:, :, None] * p[:, None, :]).reshape(len(P), 9)
    U, s, V = np.linalg.svd(np.linalg.svd(M)[2][-1].reshape(3, 3))
    return B.T @ (U * (s[0], s[1], 0)) @ V @ A


def ecart_f(F, P, Q):
    """Distance de Sampson, dans l'unité des points"""
    p, q = _un(P), _un(Q)
    a, b = p @ F.T, q @ F
    d = (q * a).sum(1) ** 2 / np.maximum(a[:, 0] ** 2 + a[:, 1] ** 2 + b[:, 0] ** 2 + b[:, 1] ** 2, 1e-18)
    return np.sqrt(d)


def homographie(P, Q):
    """Matrice H qui mène P sur Q : exacte si la caméra tourne sans se déplacer"""
    A, B = _norme(P), _norme(Q)
    p, q = _un(P) @ A.T, _un(Q) @ B.T
    z = np.zeros_like(p)
    M = np.r_[np.c_[p, z, -p * q[:, :1]], np.c_[z, p, -p * q[:, 1:2]]]
    return np.linalg.inv(B) @ np.linalg.svd(M)[2][-1].reshape(3, 3) @ A


def ecart_h(H, P, Q):
    r = _un(P) @ H.T
    w = np.where(abs(r[:, 2:]) < 1e-12, 1e-12, r[:, 2:])
    return np.linalg.norm(r[:, :2] / w - Q, axis=1)


def accord(P, Q, tol, modele="F", tours=160):
    """(matrice, points d'accord) : le modèle que suit le plus grand nombre de points. Un passant ou un reflet n'y est pas"""
    P, Q = np.asarray(P, float), np.asarray(Q, float)
    fait, ecart, k = (fondamentale, ecart_f, 8) if modele == "F" else (homographie, ecart_h, 4)
    n, best, M = len(P), None, None
    if n < k + 1:
        return None, np.ones(n, bool)
    rng = np.random.default_rng(3)
    for _ in range(tours):
        i = rng.choice(n, k, replace=False)
        try:
            ok = ecart(fait(P[i], Q[i]), P, Q) < tol
        except np.linalg.LinAlgError:
            continue
        if best is None or ok.sum() > best.sum():
            best = ok
    for _ in range(3):
        if best is None or best.sum() < k:
            return None, np.ones(n, bool)
        M = fait(P[best], Q[best])
        best = ecart(M, P, Q) < tol
    return M, best


def communs(M, a, b):
    """(numéros, points en a, points en b) des détails vus aux deux images. M : [{image: (x, y)}]"""
    i = [n for n, m in enumerate(M) if a in m and b in m]
    return i, np.array([M[n][a] for n in i], float).reshape(-1, 2), np.array([M[n][b] for n in i], float).reshape(-1, 2)


def mobiles(M, K, tol, pas=10):
    """Numéros des détails qui ne suivent pas la scène, sur plus de trois contrôles sur dix"""
    vus, bons = np.zeros(len(M)), np.zeros(len(M))
    for a in K[::max(1, pas // 2)]:
        i, P, Q = communs(M, a, a + pas)
        if len(i) < 12:
            continue
        ok = accord(P, Q, tol)[1] if len(i) else np.zeros(0, bool)
        if ok.mean() < .4:                              # aucun mouvement ne l'emporte : cette paire ne dit rien
            continue
        vus[i] += 1
        bons[np.array(i)[ok]] += 1
    return [n for n in range(len(M)) if vus[n] and bons[n] < .7 * vus[n]]


def colles(M, K, pas=10):
    """[vrai si ce détail est collé à l'écran] : un logo ou un titre incrusté, immobile alors que l'image bouge"""
    D = [[np.hypot(m[f + pas][0] - m[f][0], m[f + pas][1] - m[f][1]) for f in m if f in vus and f + pas in m] for vus in [set(K)] for m in M]
    if not any(D) or np.median([np.median(d) for d in D if d]) < 1.5:
        return [False] * len(M)
    return [bool(d) and max(d) < .35 for d in D]


def parallaxe(M, a, b, tol):
    """(écart moyen à une simple rotation, nombre de détails communs) entre deux images"""
    i, P, Q = communs(M, a, b)
    if len(i) < 12:
        return 0.0, len(i)
    H, _ok = accord(P, Q, tol, "H", 80)
    return (float(np.percentile(ecart_h(H, P, Q), 75)) if H is not None else 0.0), len(i)


def departs(M, K, tol, combien=4):
    """Paires d'images où la profondeur se lit le mieux : beaucoup de parallaxe, et assez de détails communs. [(note, a, b, parallaxe)]"""
    out, n = [], len(K)
    for d in sorted({max(4, round(n * k)) for k in (.12, .2, .3, .45, .65)}):
        for i in range(0, max(1, n - d), max(1, (n - d) // 6)):
            if i + d >= n:
                break
            a, b = K[i], K[i + d]
            p, c = parallaxe(M, a, b, tol)
            if c >= 16:
                out.append((p * min(1, c / 40), a, b, p))
    out.sort(reverse=True)
    choisis = []
    for q in out:                                       # des paires vraiment différentes
        if all(abs(q[1] - r[1]) + abs(q[2] - r[2]) > n * .15 for r in choisis):
            choisis.append(q)
        if len(choisis) == combien:
            break
    return choisis


def plan(P, tol=.12):
    """(centre, normale, tient) du plan qui passe au mieux par ces points ; tient : ils sont vraiment sur un plan"""
    P = np.asarray(P, float)
    c = np.median(P, 0)
    for _ in range(3):
        d = np.linalg.norm(P - c, axis=1)
        Q = P[d <= np.median(d) * 2.5 + 1e-9]
        c = Q.mean(0)
    s, V = np.linalg.svd(Q - c, full_matrices=False)[1:] if len(Q) >= 3 else (np.zeros(3), np.eye(3))
    return c, V[-1], len(Q) >= 4 and s[1] > 1e-9 and s[2] < tol * s[1]


def repere(normale, vers, haut):
    """Rotation 3×3 : Z le long de la normale, tournée vers la caméra ; Y au plus près du haut de l'image"""
    z = np.asarray(normale, float) / np.linalg.norm(normale)
    if z @ np.asarray(vers, float) < 0:
        z = -z
    y = np.asarray(haut, float) - (np.asarray(haut, float) @ z) * z
    if np.linalg.norm(y) < 1e-3:
        y = np.cross(z, (1.0, 0, 0))
    y /= np.linalg.norm(y)
    return np.stack([np.cross(y, z), y, z], 1)
