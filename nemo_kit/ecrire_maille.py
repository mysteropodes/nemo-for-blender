"""La lettre découpée pour s'écrire : une surface à son contour exact, où chaque point sait à quel moment la plume y passe.
La plume suit les traits (ecrire_ordre.py) ; elle est aussi large que la lettre à cet endroit. Ce qu'un trait a rempli n'appartient plus aux suivants.
Les cases sont coupées en tranches de temps : pendant l'animation, les nœuds avancent le bord de la dernière tranche, l'encre coule sans à-coups."""
import math
import numpy as np
from mathutils.geometry import delaunay_2d_cdt
from .ecrire_ordre import strokes
from .ecrire_squelette import edge_distance, inked

GRID, BAND = .045, .035                                  # taille des cases et des tranches, en parts de la taille du texte
ROUND, SHARP, PART, SLOPE, APART, HOLD = .45, math.radians(48), .16, .08, .15, .12      # bombé du bout de la plume ; angle où elle repart ; longueur d'un pas ; ce que gagne au plus la largeur en avançant ; écart de deux passages ; tenue du front


def pen(P, loops):
    """Demi-largeur de la plume le long d'un trait : celle de la lettre, sans l'élargissement des carrefours"""
    R = edge_distance(P, loops)
    if len(R) < 3:
        return R * 1.05 + .006
    D = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    R = (R[None] + SLOPE * np.abs(D[:, None] - D[None])).min(1)          # une largeur qui gonfle d'un coup est celle d'un carrefour, pas celle du trait
    return np.convolve(np.pad(R, 1, "edge"), np.ones(3) / 3, "valid") * 1.04 + .003


def ahead(p, way, r, loops):
    """Jusqu'où la plume dépasse le bout du squelette : au bord de la lettre s'il est proche. Sinon ce bout est au milieu d'un autre trait, elle s'y arrête"""
    t = np.linspace(.2, 2.0, 10) * r
    out = ~inked(p + way * t[:, None], loops)
    return float(t[out.argmax()] + .3 * r) if out.any() else .2 * r


def parts(P, R, loops):
    """Le trait en petits pas : [(points, largeurs, dépassement au début, à la fin ; 0 : le trait continue)]. Un angle vif arrête la plume, elle repart ensuite : le « V » se fait en deux gestes"""
    if len(P) == 1:
        return [[(np.array([P[0] + (0, .01), P[0] - (0, .01)]), np.repeat(R, 2), 1.5 * R[0], 1.5 * R[0])]]
    seg = np.diff(P, axis=0)
    ang = np.arctan2(seg[:, 1], seg[:, 0])
    k = max(1, min(4, len(P) // 6))
    bend = np.zeros(len(P))
    for i in range(k, len(seg) - k + 1):
        d = ang[min(i + k - 1, len(seg) - 1)] - ang[i - k]
        bend[i] = abs((d + math.pi) % (2 * math.pi) - math.pi)
    stops = [i for i in range(1, len(P) - 1) if bend[i] > SHARP and bend[i] == bend[max(0, i - 2 * k):i + 2 * k + 1].max() and bend[i] > bend[max(0, i - 2 * k):i].max(initial=0)]
    out = []
    for a, b in zip([0, *stops], [*stops, len(P) - 1]):
        if b - a < 1:
            continue
        n, turn, cut = a, 0.0, [a]
        for i in range(a + 1, b):
            turn += abs((ang[i] - ang[i - 1] + math.pi) % (2 * math.pi) - math.pi)
            if (math.dist(P[n], P[i]) > PART or turn > .7) and b - i > 1:
                cut.append(i)
                n, turn = i, 0.0
        cut.append(b)
        out.append([(P[u:v + 1], R[u:v + 1], ahead(P[u], _way(P[u:v + 1]), R[u], loops) if u == a else 0.0, ahead(P[v], _way(P[u:v + 1][::-1]), R[v], loops) if v == b else 0.0) for u, v in zip(cut, cut[1:])])
    return out


def field(V, part, start):
    """→ (écart à la largeur de la plume, négatif dedans ; moment du passage) en chaque point de V"""
    P, R, free_a, free_b = part
    if free_a or free_b:                                # le squelette s'arrête avant le bord : la plume, elle, va jusqu'au bout
        first, last = _way(P), _way(P[::-1])
        P, R = np.array(P), np.array(R)
        if free_a:
            P, R, start = np.concatenate([[P[0] + first * free_a], P]), np.concatenate([[R[0]], R]), start - free_a
        if free_b:
            P, R = np.concatenate([P, [P[-1] + last * free_b]]), np.concatenate([R, [R[-1]]])
    A, S = P[:-1], np.diff(P, axis=0)
    ln = np.maximum(np.hypot(*S.T), 1e-9)
    at = np.concatenate([[0], np.cumsum(ln)])
    W = V[:, None] - A[None]
    t = np.clip((W * S[None]).sum(2) / ln ** 2, 0, 1)
    d = np.sqrt(((W - t[..., None] * S[None]) ** 2).sum(2))
    r = R[:-1] + t * (R[1:] - R[:-1])
    k = d.argmin(1)
    i = np.arange(len(V))
    d, r, s = d[i, k], r[i, k], at[k] + t[i, k] * ln[k]
    off = d - r
    if not free_b:
        off = np.maximum(off, (V - P[-1]) @ -_way(P[::-1]) * -1)
    return off, start + s - ROUND * r * np.maximum(1 - (d / r) ** 2, 0)


def _way(P):
    """La direction qui sort du trait à son premier point"""
    n = min(len(P) - 1, 3)
    v = P[0] - P[n]
    return v / (np.hypot(*v) or 1)


class Cells:                                            # des cases convexes qui se partagent leurs points : couper un côté coupe aussi la case d'en face, jamais de fente
    def __init__(self, V, F):
        self.V, self.F = [tuple(p) for p in V], [list(f) for f in F]
        self.mid = {}

    def split(self, keep, value):
        """Coupe les cases de keep là où value(point) change de signe → {case : signe} ; les nouveaux points valent 0"""
        side = {}
        for f in list(keep):
            L = self.F[f]
            v = [value[p] for p in L]
            lo, hi = min(v), max(v)
            if lo >= -1e-7 or hi <= 1e-7:
                side[f] = 1 if hi > 1e-7 else -1
                continue
            ring, marks = [], []
            for i, p in enumerate(L):
                q, a, b = L[(i + 1) % len(L)], v[i], v[(i + 1) % len(L)]
                ring.append(p)
                if abs(a) <= 1e-7:
                    marks.append(len(ring) - 1)
                elif abs(b) > 1e-7 and (a < 0) != (b < 0):
                    ring.append(self._between(p, q, a / (a - b), value))
                    marks.append(len(ring) - 1)
            if len(marks) != 2:                         # case à peine effleurée
                side[f] = 1 if sum(v) > 0 else -1
                continue
            i, j = marks
            one, two = ring[i:j + 1], ring[j:] + ring[:i + 1]
            self.F[f] = one
            self.F.append(two)
            for g, R in ((f, one), (len(self.F) - 1, two)):
                side[g] = 1 if sum(value[p] for p in R) > 0 else -1
        return side

    def _between(self, p, q, t, value):
        key = (p, q) if p < q else (q, p)
        n = self.mid.get(key)
        if n is None or abs(value.get(n, 1)) > 1e-7:
            a, b = self.V[p], self.V[q]
            self.V.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            n = len(self.V) - 1
            self.mid[key] = n
        value[n] = 0.0
        return n


def surface(loops, lines):
    """Points et triangles de la lettre, assez serrés pour suivre la plume ; des points au milieu des traits, pour que la plume y trouve toujours de quoi remplir"""
    B, E = [], []
    for L in loops:
        n0 = len(B)
        for a, b in zip(L, np.roll(L, -1, 0)):
            k = max(1, math.ceil(math.dist(a, b) / GRID))
            B += [tuple(a + (b - a) * j / k) for j in range(k)]
        n = len(B) - n0
        E += [(n0 + i, n0 + (i + 1) % n) for i in range(n)]
    lo, hi = np.min(B, 0), np.max(B, 0)
    ys = np.arange(lo[1] + GRID / 2, hi[1], GRID * .866)
    G = np.array([(x + (j % 2) * GRID / 2, y) for j, y in enumerate(ys) for x in np.arange(lo[0], hi[0], GRID)] or [(0.0, 0.0)])
    G = G[inked(G, loops)]
    G = G[edge_distance(G, loops) > GRID * .4] if len(G) else G
    mid = []
    for p in np.concatenate(lines)[::2]:
        if not mid or np.hypot(*(np.array(mid) - p).T).min() > GRID * .5:
            mid.append(p)
    mid = np.array(mid)
    mid = mid[inked(mid, loops)]
    if len(G) and len(mid):
        G = np.concatenate([G[np.hypot(*(G[:, None] - mid[None]).T).min(0) > GRID * .5], mid])
    V, _e, F, *_ = delaunay_2d_cdt([*B, *map(tuple, G)], E, [], 0, 1e-6)
    V = np.array([tuple(v) for v in V])
    F = np.array([f for f in F if len(f) == 3])
    return V, F[inked(V[F].mean(1), loops)]


def carved(loops, char=""):
    """→ {points, moments, ancres, moments des ancres, cases, trait de chaque case, premier moment de chaque case, longueur, nombre de traits, lignes} ; None si la lettre ne se dessine pas"""
    loops = [np.asarray(L, float) for L in loops if len(L) > 2]
    if not loops:
        return None
    lines = strokes(loops, char)
    if not lines:
        return None
    V, F = surface(loops, lines)
    if not len(F):
        return None
    cells = Cells(V, F)
    todo, when, owner, steps = set(range(len(F))), [], {}, []           # steps : [(geste, pas, départ)] ; chaque pas a ses propres moments, deux passages au même endroit ne se mêlent pas
    gestures = [g for P in lines for g in parts(P, pen(P, loops), loops)]
    for g, gesture in enumerate(gestures):
        s = 0.0
        for part in gesture:
            steps.append((g, part, s))
            when.append({})
            pts = sorted({p for f in todo for p in cells.F[f]})
            if pts:
                off, _t = field(np.array([cells.V[p] for p in pts]), part, s)
                side = cells.split(todo, dict(zip(pts, off.tolist())))
                mine = _touching(cells, {f for f, v in side.items() if v < 0}, part)
                todo = set(side) - mine
                _clock(cells, mine, steps, when, len(steps) - 1)
                owner.update(dict.fromkeys(mine, len(steps) - 1))
            s += float(np.hypot(*np.diff(part[0], axis=0).T).sum())
    _orphans(cells, sorted(todo), steps, when, owner)
    return _timed(cells, steps, when, owner, lines)


def _clock(cells, some, steps, when, n):
    fresh = sorted({p for f in some for p in cells.F[f]} - set(when[n]))
    if fresh:
        when[n].update(zip(fresh, field(np.array([cells.V[p] for p in fresh]), *steps[n][1:])[1].tolist()))


def _bunches(cells, some):
    """Ces cases, en groupes qui se touchent"""
    near, todo = {}, set(some)
    for f in todo:
        for p in cells.F[f]:
            near.setdefault(p, []).append(f)
    while todo:
        heap, group = [todo.pop()], []
        while heap:
            f = heap.pop()
            group.append(f)
            for p in cells.F[f]:
                for q in near[p]:
                    if q in todo:
                        todo.discard(q)
                        heap.append(q)
        yield group


def _touching(cells, mine, part):
    """Ce que la plume remplit vraiment : pas le trait d'en face, de l'autre côté d'un vide"""
    P, R = part[:2]
    out = set()
    for group in _bunches(cells, mine):
        X = np.array([cells.V[p] for p in {p for f in group for p in cells.F[f]}])
        d = np.sqrt(((X[:, None] - P[None]) ** 2).sum(2)) - 1.05 * R[None]
        if d.min() < 0:
            out |= set(group)
    return out


def _orphans(cells, todo, steps, when, owner):
    """Les coins que la plume n'a pas touchés vont avec la case voisine, de proche en proche ; un morceau isolé va au pas le plus proche"""
    if not todo:
        return
    X = np.array([np.mean([cells.V[p] for p in cells.F[f]], 0) for f in todo])
    off = np.stack([field(X, (P, R, a, b or 1e-6), s)[0] for _g, (P, R, a, b), s in steps])
    row, left, side = {f: i for i, f in enumerate(todo)}, set(todo), {}
    for f, L in enumerate(cells.F):
        for p, q in zip(L, L[1:] + L[:1]):
            side.setdefault((min(p, q), max(p, q)), []).append(f)
    while left:
        got = {}
        for f in left:
            L = cells.F[f]
            near = {owner[h] for p, q in zip(L, L[1:] + L[:1]) for h in side[min(p, q), max(p, q)] if h in owner}
            if near:
                got[f] = min(near, key=lambda n: (off[n, row[f]], n))
        if not got:
            f = next(iter(left))
            got = {f: int(off[:, row[f]].argmin())}
        owner.update(got)
        left -= set(got)
    for n in {owner[f] for f in todo}:
        _clock(cells, [f for f in todo if owner[f] == n], steps, when, n)


def _sheet(cells, own, when):
    """Un geste à part, avec ses propres points : deux pas qui se suivent partagent les leurs ; quand le geste repasse au même endroit, le point est double → (cases, moments)"""
    spots = {}
    for f, n in own.items():
        for p in cells.F[f]:
            spots.setdefault(p, set()).add((when[n][p], n))
    name, V, T = {}, [], []
    for p, got in spots.items():
        last = None
        for t, n in sorted(got):
            if last is None or t - last > APART:
                V.append(cells.V[p])
                T.append([])
            last = t
            T[-1].append(t)
            name[p, n] = len(V) - 1
    F = [[name[p, n] for p in cells.F[f]] for f, n in own.items()]
    return Cells(V, F), _smooth(np.array([np.mean(t) for t in T]), F)


def _smooth(T, F):
    """Le front de l'encre sans marche d'un pas à l'autre"""
    E = np.array(sorted({(p, q) for L in F for i, p in enumerate(L) for q in (L[i - 1], L[(i + 1) % len(L)])}))
    many = np.bincount(E[:, 0], minlength=len(T))
    out = T
    for _ in range(14):
        out = (HOLD * T + np.bincount(E[:, 0], out[E[:, 1]], len(T)) / np.maximum(many, 1)) / (1 + HOLD)
    return out


def _timed(cells, steps, when, owner, lines):
    """Les gestes mis bout à bout, puis coupés en tranches de temps ; chaque point sait d'où l'encre lui arrive"""
    out, base, count = {k: [] for k in ("V", "T", "K", "A", "TA", "F", "T0", "KF")}, 0.0, 0
    for g in range(steps[-1][0] + 1):
        own = {f: n for f, n in owner.items() if steps[n][0] == g}
        if not own:
            continue
        sheet, W = _sheet(cells, own, when)
        lo, hi = W.min(), W.max()
        size = max(1, round((hi - lo) / BAND))
        step = max(hi - lo, 1e-4) / size
        W, rest, layer = dict(enumerate(((W - lo) / step).tolist())), set(range(len(sheet.F))), {}
        for k in range(1, size):
            value = {p: W[p] - k for f in rest for p in sheet.F[f]}
            before = set(value)
            side = sheet.split(rest, value)
            W.update(dict.fromkeys(set(value) - before, k))
            low = {f for f, v in side.items() if v < 0}
            layer.update(dict.fromkeys(low, k - 1))
            rest = set(side) - low
        layer.update(dict.fromkeys(rest, size - 1))
        _pack(out, sheet, W, layer, base, step, count)
        base += size * step
        count += 1
    return {**{k: v if k == "F" else np.array(v) for k, v in out.items()}, "length": base, "count": count, "lines": lines}


def _pack(out, sheet, W, layer, base, step, stroke):
    """Ajoute un geste. Un point est rangé une fois par tranche dont il est le bout : l'encre lui arrive d'un point de la même tranche, au plus court"""
    first, low, V = len(out["V"]), {}, sheet.V
    for f, k in layer.items():
        for n in sheet.F[f]:
            for m in sheet.F[f]:
                if W[m] < W[n] - 1e-6 and W[n] > k + 1e-6:
                    v = (W[n] - W[m]) / max(math.dist(V[n], V[m]), 1e-9)
                    if v > low.get(n, (0,))[0]:
                        low[n] = (v, m, k)
    for n in range(len(V)):
        m, k = low.get(n, (0, n, 0))[1:]
        while W[m] > k + 1e-6 and m in low and low[m][2] == k:           # d'un point au milieu de la tranche : remonter jusqu'à son début
            m = low[m][1]
        out["V"].append(V[n])
        out["T"].append(base + W[n] * step)
        out["K"].append(stroke)
        out["A"].append(V[m])
        out["TA"].append(base + W[m] * step)
    for f, k in layer.items():
        out["F"].append([first + n for n in sheet.F[f]])
        out["T0"].append(base + k * step)
        out["KF"].append(stroke)
