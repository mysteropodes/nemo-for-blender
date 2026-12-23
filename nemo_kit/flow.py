"""Intervalles « Enchaînés » : le mouvement traverse les dessins clés au lieu de s'arrêter sur chacun.
Chaque point garde en passant la vitesse qu'il a de part et d'autre du dessin. Il ne ralentit que là où il change de direction, ou là où le voisin
est tenu : les parties d'un personnage n'arrivent donc plus toutes en même temps."""
from collections import OrderedDict
import numpy as np

FLOW = (-1.0, -1.0, -1.0, -1.0)                         # rangé à la place de la courbe de vitesse
H = 1e-3


def is_flow(q):
    return q["step"] > 0 and not q.get("pts") and q["curve"][0] < -.5


def leave(q):
    """Vitesse de chaque point au départ (0) ou à l'arrivée (1), par intervalle entier"""
    return lambda X0, X1: (X1[id(q)] - X0[id(q)])[:, :2] / H


def speeds(L, arc, frame, end):
    """{rang du trait dans le dessin commun: (points, vitesses)}"""
    a, b = (frame(L, 1 - H, arc), frame(L, 1, arc)) if end else (frame(L, 0, arc), frame(L, H, arc))
    out = {}
    for q in L:
        no = (q.b if end else q.a).get("no")
        p, v = (b if end else a)[id(q)][:, :2], leave(q)(a, b)
        old = out.get(no)
        out[no] = (p, v) if old is None else (np.concatenate([old[0], p]), np.concatenate([old[1], v]))
    return out


def meet(va, vb, da, db):
    """Vitesse au passage d'un dessin : va avant, vb après, en unités de compo par image"""
    na, nb = np.linalg.norm(va, axis=1), np.linalg.norm(vb, axis=1)
    m = (va * db + vb * da) / (da + db)
    way = m / np.maximum(np.linalg.norm(m, axis=1), 1e-12)[:, None]
    same = np.clip((va * vb).sum(1) / np.maximum(na * nb, 1e-12), 0, 1) ** .5          # demi-tour : on s'arrête
    return way * (2 * na * nb / np.maximum(na + nb, 1e-12) * same)[:, None]


def plain(P, v):
    """Le même champ de vitesse, sans plier le trait : déplacement, rotation, étirement"""
    if len(P) < 4:
        return np.repeat(v.mean(0)[None], len(P), 0)
    c = P.mean(0)
    M = np.column_stack([P - c, np.ones(len(P))])
    return M @ np.linalg.lstsq(M, v, rcond=1e-3)[0]


class Flow:
    """Corrige les intermédiaires d'un intervalle pour qu'ils prolongent l'intervalle d'avant et préparent celui d'après.
    before, after : (paires de l'intervalle voisin, son arc, sa durée), ou rien quand le mouvement part ou s'arrête ici"""

    def __init__(self, L, arc, frame, d, before, after):
        self.add = {}
        ends = []
        for end, near in ((0, before), (1, after)):
            mine = [q for q in L]
            a, b = (frame(L, 1 - H, arc), frame(L, 1, arc)) if end else (frame(L, 0, arc), frame(L, H, arc))
            other = speeds(near[0], near[1], frame, not end) if near else {}
            G = []
            for q in mine:
                own = leave(q)(a, b)
                P = (b if end else a)[id(q)][:, :2]
                hit = other.get((q.b if end else q.a).get("no"))
                want = np.zeros_like(own)
                if hit is not None:
                    k = ((P[:, None] - hit[0][None]) ** 2).sum(2).argmin(1)
                    va, vb = (own / d, hit[1][k] / near[2]) if end else (hit[1][k] / near[2], own / d)
                    want = plain(P, meet(va, vb, *((d, near[2]) if end else (near[2], d))) * d)
                G.append((own, want))
            ends.append(G)
        self.s = []
        for G in ends:                                  # ce qui est commun à tout le dessin règle l'allure, le reste décale les parties
            w = [1 / len(own) for own, _w in G]
            up, down = sum(k * (own * want).sum() for k, (own, want) in zip(w, G)), sum(k * (own ** 2).sum() for k, (own, _w) in zip(w, G))
            self.s.append(float(np.clip(up / down, 0, 2)) if down > 1e-12 else 0.0)
        for q, g0, g1 in zip(L, *ends):
            self.add[id(q)] = tuple(want - s * own for s, (own, want) in zip(self.s, (g0, g1)))

    def pace(self, t):
        a, b = self.s
        return (t ** 3 - 2 * t * t + t) * a + (3 * t * t - 2 * t ** 3) + (t ** 3 - t * t) * b

    def shift(self, q, t):
        """Décalage des points d'un trait à l'instant t (dans le temps, avant l'allure)"""
        a, b = self.add[id(q)]
        z = np.zeros((len(a), 3))
        z[:, :2] = (t ** 3 - 2 * t * t + t) * a + (t ** 3 - t * t) * b
        return z


class Memory(OrderedDict):
    """Les paires déjà cherchées entre deux dessins : une suite enchaînée les redemande trois fois"""

    def get_or(self, key, make):
        if key not in self:
            self[key] = make()
            while len(self) > 24:
                self.popitem(last=False)
        self.move_to_end(key)
        return self[key]
