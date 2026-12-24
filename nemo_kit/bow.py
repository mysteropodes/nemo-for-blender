"""La trajectoire d'un trait, courbée à la main par ses deux poignées comme dans Nemo : l'une au départ, l'autre à l'arrivée.
Une poignée est rangée sur le trait de départ, comme un décalage par rapport au tiers du chemin en ligne droite. Deux zéros : l'arc de l'intervalle décide."""
import numpy as np

NAMES = "ak_poignee_a", "ak_poignee_b"
STILL = 2e-3                                            # un trait qui ne bouge pas (dessin tenu, dessin recopié) n'a pas de trajectoire


def read(q):
    """[[x, y] de la poignée de départ, [x, y] de celle d'arrivée], zéros si rien n'est réglé"""
    return np.array([q["at"][n][2][0] if n in q["at"] else (0, 0) for n in NAMES], float)


def marked(q, v):
    at = {n: a for n, a in q["at"].items() if n not in NAMES}
    if np.any(v):
        at.update({n: ("FLOAT2", "CURVE", np.array([p], np.float32)) for n, p in zip(NAMES, v)})
    return {**q, "at": at}


def of(q, d, size):
    """Les poignées dont le calcul se sert, ou rien. d : le chemin du trait ; size : sa taille"""
    v = read(q)
    return v if v.any() and np.linalg.norm(d) > STILL * size else None


def push(v, t):
    """L'écart à la ligne droite, à l'instant t"""
    return np.array([*(3 * (1 - t) ** 2 * t * v[0] + 3 * (1 - t) * t * t * v[1]), 0.0])


def of_arc(d, arc):
    """Les poignées qui donnent la même trajectoire que l'arc de l'intervalle"""
    return np.array([(-d[1], d[0])] * 2) * arc * 4 / 3


def cut(v, a, b):
    """Les poignées du morceau de trajectoire qui va de a à b, quand l'intervalle est coupé"""
    c = np.array([(0, 0), v[0], v[1], (0, 0)], float)

    def spot(*T):
        p = c
        for t in T:
            p = p[:-1] * (1 - t) + p[1:] * t
        return p[0]
    p, q = spot(a, a, a), spot(b, b, b)
    return np.array([spot(a, a, b) - (2 * p + q) / 3, spot(a, b, b) - (p + 2 * q) / 3])


def put(dr, V):
    """Range les poignées de tous les traits d'un dessin : V[trait] = deux points"""
    for k, name in enumerate(NAMES):
        a = dr.attributes.get(name)
        if a is None and not np.any(V):
            continue
        (a or dr.attributes.new(name, "FLOAT2", "CURVE")).data.foreach_set("vector", np.asarray(V, np.float32)[:, k].ravel())
