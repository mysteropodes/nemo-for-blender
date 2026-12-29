"""Reporter une correction d'un dessin sur les autres : on corrige un dessin avec n'importe quel outil, et ce qui a changé passe aux traits qui lui répondent ailleurs.
Le dessin corrigé porte deux repères invisibles : le numéro de chaque trait, et sa place le long du trait. Ils disent, une fois la correction finie, ce qui a bougé, ce qui a été gommé et ce qui est neuf.
Chaque dessin garde sa pose : la correction tourne et grandit avec le trait qui la reçoit."""
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from . import bucket, inbetween, tint, trait_rempli
from .anim2d import FIELD
from .traits_compares import along, carry, pick, similar, spots
from .traits_pose import add, take

RANG, PLACE = "ak_corr_rang", "ak_corr_place"           # sur le dessin corrigé : le numéro du trait (à partir de 1), et l'indice du point d'origine
LIEUX = ("position", "handle_left", "handle_right")
TRAIT = ("material_index", "fill_color", "fill_opacity", "cyclic", "start_cap", "end_cap", "softness", "hide_stroke")      # ce qui se reporte d'un trait entier
FIN = 8                                                 # pas de recherche entre deux points, là où la gomme a coupé


# ---------------------------------------------------------------- les repères
def marque(dr):
    """Pose les repères sur un dessin"""
    n = [len(s.points) for s in dr.strokes]
    for name, kind, domain, v in ((RANG, "INT", "CURVE", np.arange(1, len(n) + 1)), (PLACE, "FLOAT", "POINT", np.concatenate([np.arange(k) for k in n]) if n else np.zeros(0))):
        a = dr.attributes.get(name) or dr.attributes.new(name, kind, domain)
        a.data.foreach_set("value", v.astype(FIELD[kind][2]))


def marque_vu(dr):
    return dr is not None and dr.attributes.get(RANG) is not None


def demarque(dr):
    for name in (RANG, PLACE):
        a = dr.attributes.get(name)
        if a is not None:
            dr.attributes.remove(a)


def lit(dr):
    """[{attribut: (type, domaine, valeurs du trait)}, …], tel quel"""
    src = take(dr, range(len(dr.strokes)))
    at = np.cumsum([0] + src["sizes"])
    return [{n: (k, d, v[at[i]:at[i + 1]] if d == "POINT" else v[i:i + 1]) for n, (k, d, v) in src["attrs"].items()} for i in range(len(src["sizes"]))]


def val(q, name, usual=0.0):
    return float(q[name][2][0][0]) if name in q else usual


def ferme(q):
    return bool(val(q, "cyclic"))


# ---------------------------------------------------------------- ce qui a changé
def deroule(t, xy, n, base):
    """Les places d'un morceau de trait fermé, sans saut là où la boucle se referme"""
    t = t.astype(float).copy()
    for e, v, s in ((0, 1, -1), (-1, -2, 1)):           # un bout coupé entre le dernier point et le premier : Blender en fait une moyenne sans rapport
        if len(t) > 1 and abs(t[e] - t[v]) > 1.01:
            seg = np.linalg.norm(base[0] - base[-1])
            t[e] = t[v] + s * min(1.0, float(np.linalg.norm(xy[e] - xy[v])) / max(seg, 1e-9))
    return np.unwrap(t, period=n) if len(t) > 1 else t


class Change:
    """Ce qu'est devenu un trait du dessin corrigé : où ses points sont allés, ce qu'il en reste, et ce qui a changé d'aspect"""

    def __init__(self, q, morceaux):
        self.n, self.cyc, base = len(q["position"][2]), ferme(q), q["position"][2]
        T, self.bouts, V = [], [], {}
        for m in morceaux:
            t = m[PLACE][2][:, 0]
            t = deroule(t, m["position"][2], self.n, base) if self.cyc else t.astype(float)
            T.append(t)
            self.bouts.append((float(t.min()), float(t.max())))
            for name, (kind, domain, v) in m.items():
                if domain == "POINT" and name != PLACE and FIELD[kind][2] is np.float32:
                    V.setdefault(name, []).append(v)
        self.vide = not T
        self.entier = len(morceaux) == 1 and ferme(morceaux[0]) == self.cyc and self.bouts[0][0] < .01 and self.bouts[0][1] > self.n - 1.01
        self.d, self.neuf, self.trait = {}, {}, {}
        if self.vide:
            return
        self.t = np.concatenate(T)
        for name, L in V.items():
            if len(L) < len(morceaux):
                continue
            v, usual = np.concatenate(L).astype(float), 1.0 if name == "opacity" else 0.0
            was = self.avant(q[name][2], q[name][0]) if name in q else np.full_like(v, usual)
            if np.abs(v - was).max() > (1e-6 if name in LIEUX else 1e-3):
                self.d[name], self.neuf[name] = v / np.maximum(was, 1e-6) if name == "radius" else v - was, v
        m = morceaux[0]
        for name in TRAIT if self.entier else TRAIT[:3]:
            v = m[name][2] if name in m else None
            if v is not None and (name not in q and np.any(v) or name in q and np.abs(v.astype(float) - q[name][2]).max() > 1e-4):
                self.trait[name] = m[name]

    def avant(self, v, kind):
        """Ce que valait le trait à ces places, avant la correction"""
        t = self.t % self.n if self.cyc else np.clip(self.t, 0, self.n - 1)
        return pick(np.concatenate([v, v[:1]]) if self.cyc else v, t, kind).astype(float)

    def rien(self):
        return self.entier and not self.d and not self.trait

    def la(self, t, V):
        """Les valeurs V (une par point corrigé) aux places t"""
        o = np.argsort(self.t, kind="stable")
        x, V = self.t[o], V[o]
        if self.cyc:
            x, V = np.concatenate([x - self.n, x, x + self.n]), np.concatenate([V] * 3)
            t = x[len(o)] + (t - x[len(o)]) % self.n
        return np.column_stack([np.interp(t, x, V[:, k]) for k in range(V.shape[1])])

    def reste(self, t):
        """Ces places existent-elles encore ?"""
        if self.entier:
            return np.ones(len(t), bool)
        out = np.zeros(len(t), bool)
        for a, b in self.bouts:
            out |= ((t - a) % self.n <= b - a) if self.cyc else (t >= a - 1e-3) & (t <= b + 1e-3)
        return out


def compare(A0, A1):
    """Le dessin avant et après → ({trait: Change}, [(trait neuf, dessous ?)])"""
    got, neufs, seen = {}, [], False
    for q in A1:
        i = int(val(q, RANG)) - 1
        if 0 <= i < len(A0):
            seen = True
            L = got.setdefault(i, [])
            a, b = q[PLACE][2].min(), q[PLACE][2].max()
            if not any(min(b, m[PLACE][2].max()) - max(a, m[PLACE][2].min()) > .5 * max(b - a, .5) for m in L) or ferme(A0[i]) and not ferme(q):
                L.append(q)
                continue
        if not tint.poured({"at": q}):                  # un aplat du pot se reporte avec le pot
            neufs.append(({n: v for n, v in q.items() if n not in (RANG, PLACE)}, not seen))
    C = {i: Change(q, got.get(i, [])) for i, q in enumerate(A0)}
    return {i: c for i, c in C.items() if not c.rien()}, neufs


# ---------------------------------------------------------------- qui répond à qui
def suivi(L):
    """Chaque point sait d'où il vient, même quand un trait se coupe, s'ouvre ou change de départ : son indice, et son angle si le trait est fermé"""
    out = []
    for q in L:
        if tint.poured(q):
            continue
        k = 8 if "curve_type" in q["at"] and int(q["at"]["curve_type"][2][0][0]) == 2 and "handle_right" in q["at"] else 1
        t = np.arange(len(q["xy"])) / k
        n = len(t) / k if q["cyc"] else 1
        out.append({**q, "of": q["no"], "at": {**q["at"], "_t": ("FLOAT_VECTOR", "POINT", np.column_stack([t, np.cos(2 * np.pi * t / n), np.sin(2 * np.pi * t / n)]))}})
    return out


def places(q, at, n):
    """D'où viennent ces points : leur indice dans le trait de départ, qui a n points"""
    v = pick(q["at"]["_t"][2], at, "FLOAT_VECTOR")
    return np.arctan2(v[:, 2], v[:, 1]) / (2 * np.pi) % 1 * n if n else v[:, 0]


def ensemble(parts):
    """Le mouvement du dessin entier, d'après les traits ouverts et le milieu des autres : un rond ne dit pas de combien il a tourné"""
    rond = [q.a["cyc"] and q.b["cyc"] for q in parts]
    if len(parts) < 2:
        return None
    P, Q = (np.concatenate([getattr(q, k).mean(0, keepdims=True)[:, :2] if r else getattr(q, k)[:, :2] for q, r in zip(parts, rond)]) for k in "PQ")
    w = np.concatenate([[1.0] if r else np.full(len(q.P), 1 / len(q.P)) for q, r in zip(parts, rond)])
    return similar(P, Q, w)


def boucle(q, G, n=96):
    """Deux traits fermés se répondent en tenant compte du mouvement du dessin : le haut de la tête reste le haut de la tête → (indices, indices, points, points)"""
    ia = spots(q.a, n)
    p = along(q.a, ia)
    z = (p - p.mean(0))[:, :2] @ (1, 1j) * G[2] / max(abs(G[2]), 1e-9)
    turn = lambda ta, m: np.unwrap(ta / m * 2 * np.pi)[-1] - ta[0] / m * 2 * np.pi
    back = turn(q.ia % len(q.a["xy"]), len(q.a["xy"])) * turn(q.ib % len(q.b["xy"]), len(q.b["xy"])) < 0
    y = along(q.b, spots(q.b, n, 0.0, back))
    y = (y - y.mean(0))[:, :2] @ (1, 1j)
    z *= np.sqrt((abs(y) ** 2).mean() / max((abs(z) ** 2).mean(), 1e-18))
    s = int(np.argmin([(abs(z - np.roll(y, -k)) ** 2).mean() for k in range(n)])) / n
    ib = spots(q.b, n, -s if back else s, back)
    return ia, ib, p, along(q.b, ib)


class Report:
    """D'un dessin à l'autre : pour chaque trait de B, à quel endroit de quel trait de A répondent ses points"""

    def __init__(self, dA, dB, A, B):
        la, lb = suivi(dA), suivi(dB)
        self.B, self.L = B, {}
        parts = inbetween.pair_up(la, lb, seuls=False)[0] if la and lb else []
        G = ensemble(parts)
        parts = [(q, *(boucle(q, G) if G is not None and q.a["cyc"] and q.b["cyc"] else (q.ia, q.ib, q.P, q.Q))) for q in parts]
        self.P, self.Q = (np.concatenate([q[k][:, :2] for q in parts]) if parts else np.zeros((0, 2)) for k in (3, 4))
        self.w = np.concatenate([np.full(len(P), np.linalg.norm(np.diff(P, axis=0), axis=1).sum() / len(P) + 1e-9) for _q, _a, _b, P, _Q in parts]) if parts else np.zeros(0)
        self.norm = max(float(np.linalg.norm(np.ptp(self.P, axis=0))), 1e-6) if parts else 1.0
        self.vus = set()
        for q, ia, ib, _P, _Q in parts:
            i, j = int(q.a["of"]), int(q.b["of"])
            na, nb = (len(Z["position"][2]) if ferme(Z) else 0 for Z in (A[i], B[j]))
            self.vus.add(i)
            self.L.setdefault(j, []).append((i, na, places(q.a, ia, na), places(q.b, ib, nb)))

    def ou(self, j, u):
        """Points u (indices à virgule) du trait j de B → (trait de A, place dans ce trait) pour chacun"""
        nb = len(self.B[j]["position"][2]) if ferme(self.B[j]) else 0
        I, T, best = np.full(len(u), -1), np.zeros(len(u)), np.full(len(u), np.inf)
        for i, na, ta, tb in self.L.get(j, ()):
            o = np.argsort(tb, kind="stable")
            x, y = tb[o], ta[o]
            if na:
                y = np.unwrap(y, period=na)
            if nb:
                turn = na * (1 if y[-1] >= y[0] else -1) if na else 0
                x, y = np.concatenate([x - nb, x, x + nb]), np.concatenate([y - turn, y, y + turn])
            far = np.maximum(np.maximum(x[0] - u, u - x[-1]), 0)
            near = far < best
            best[near], I[near], T[near] = far[near], i, np.interp(u, x, y)[near]
        return I, T

    def pose(self, P, wide=.12):
        """Comment A se pose sur B autour de ces points"""
        c, r = P.mean(0), .5 * float(np.linalg.norm(np.ptp(P, axis=0)))
        d = np.maximum(np.linalg.norm(self.P - c, axis=1) - r, 0) / (wide * self.norm)
        G = similar(self.P, self.Q, self.w * (np.exp(-d ** 2) + 1e-4))
        k = abs(G[2])
        return (G[0], G[1], G[2] / k * min(max(k, .4), 2.5)) if k > 1e-6 else (G[0], G[1], 1 + 0j)


# ---------------------------------------------------------------- le nouveau dessin
def tourne(z, d):
    v = d[:, :2] @ (1, 1j) * z
    return np.column_stack([v.real, v.imag, d[:, 2:]])


def restes(q, dedans):
    """Les morceaux d'un trait qui restent : [indices à virgule]. dedans(indices) dit lesquels ; None : le trait est entier"""
    n, cyc = len(q["position"][2]), ferme(q)
    last = n if cyc else n - 1
    u = np.linspace(0, last, last * FIN + 1) if last else np.zeros(1)
    on = dedans(u)
    if on.all():
        return None
    if not on.any():
        return []
    if cyc:                                             # on part d'un endroit gommé : les morceaux ne passent plus par le départ
        k = int(np.flatnonzero(~on[:-1])[0])
        u, on = np.concatenate([u[k:-1], u[:k + 1] + n]), np.concatenate([on[k:-1], on[:k + 1]])

    def bord(a, b):
        """Entre a (gommé) et b (gardé), l'endroit de la coupe"""
        for _k in range(12):
            m = (a + b) / 2
            a, b = (a, m) if dedans(np.array([m % n if cyc else m]))[0] else (m, b)
        return b
    edge, out = np.flatnonzero(np.diff(on.astype(int))), []
    ouvre = [0] if on[0] else []
    for e in [*edge, None]:
        if e is not None and on[e + 1]:
            ouvre = [bord(u[e], u[e + 1])]
        elif ouvre:
            a, b = ouvre[0], u[-1] if e is None else bord(u[e + 1], u[e])
            ouvre = []
            if b - a > .05 or n == 1:
                mid = np.arange(np.floor(a) + 1, np.ceil(b))
                out.append(np.concatenate([[a], mid[(mid > a + .05) & (mid < b - .05)], [b]]))
    if "curve_type" in q and int(val(q, "curve_type")) == 2:      # un tracé à poignées se coupe sur ses points
        out = [np.unique(np.rint(w)) for w in out]
        out = [w for w in out if len(w) > 1]
    return out


def refait(q, j, R, C, force):
    """Le trait j de B, corrigé → les traits qui le remplacent, ou None s'il ne change pas"""
    n = len(q["position"][2])
    who = set(R.ou(j, np.arange(n))[0].tolist()) & set(C)
    if not who:
        return None

    def dedans(u):
        I, T = R.ou(j, u % n if ferme(q) else u)
        out = np.ones(len(u), bool)
        for i in who:
            out[I == i] = C[i].reste(T[I == i])
        return out
    bouts = None if all(C[i].entier for i in who) else restes(q, dedans)
    out = []
    for u in [np.arange(n)] if bouts is None else bouts:
        new = {m: (k, d, pick(np.concatenate([v, v]), u, k).astype(float) if d == "POINT" else v.copy()) for m, (k, d, v) in q.items()}
        if bouts is not None and "cyclic" in new:
            new["cyclic"][2][:] = 0
        I, T = R.ou(j, u % n if ferme(q) else u)
        for i in who:
            on = I == i
            if on.any() and not C[i].vide:
                aspect(new, C[i], on, T[on], R, force)
        out.append(new)
    return out


def aspect(new, c, on, t, R, force):
    """La correction c sur les points « on » d'un trait, aux places t"""
    for name, d in c.d.items():
        if name not in new:
            if name in LIEUX:
                continue
            new[name] = "FLOAT_COLOR" if d.shape[1] == 4 else "FLOAT", "POINT", np.full((len(on), d.shape[1]), 1.0 if name == "opacity" else 0.0)
        v = new[name][2]
        if name in LIEUX:
            v[on] += tourne(c.z, c.la(t, d)) * force
        elif name == "radius":
            v[on] *= 1 + (c.la(t, d) - 1) * force
        elif v.shape[1] == 4:                           # une couleur se reprend, elle ne s'ajoute pas
            k = np.clip(np.abs(c.la(t, d)).max(1, keepdims=True) * 20, 0, 1) * force
            v[on] += (c.la(t, c.neuf[name]) - v[on]) * k
        else:
            v[on] = np.clip(v[on] + c.la(t, d) * force, 0, 1) if name == "opacity" else v[on] + c.la(t, d) * force
    for name, (k, d, v) in c.trait.items():
        w = new[name][2] if name in new else np.zeros_like(v)
        soft = FIELD[k][2] is np.float32
        new[name] = k, d, (w + (v - w) * force if soft else v if force >= .5 else w).astype(v.dtype)


def ajoute(q, R, z_=None):
    """Un trait neuf, posé à la même place par rapport aux traits voisins"""
    if not len(R.P):
        return q
    G = R.pose(q["position"][2][:, :2], .06)
    out = dict(q)
    for name in LIEUX:
        if name in q:
            k, d, v = q[name]
            out[name] = k, d, np.column_stack([carry(G, v[:, :2].astype(float)), v[:, 2:]])
    if "radius" in q:
        out["radius"] = *q["radius"][:2], q["radius"][2] * abs(G[2])
    return out


def pose(dr, L):
    """Ajoute ces traits au dessin → leurs numéros"""
    names, attrs = {}, {}
    for q in L:
        for n, (k, d, _v) in q.items():
            names.setdefault(n, (k, d))
    size = [len(q["position"][2]) for q in L]
    for n, (k, d) in names.items():
        w, typ = FIELD[k][1:]
        v = np.concatenate([q[n][2] if n in q else np.full((m if d == "POINT" else 1, w), n == "opacity", typ) for q, m in zip(L, size)])
        attrs[n] = k, d, v.astype(typ)
    return add(dr, {"sizes": size, "attrs": attrs})


def pairees(L, avant):
    """Les dessins de L face à celui qu'on corrige : (ses traits, Report) pour chacun. C'est le plus long sur un dessin chargé : plusieurs à la fois,
    après avoir tout lu, car Blender ne se lit pas depuis un autre fil"""
    lus = [(inbetween.strokes(dr), lit(dr)) for dr in L]
    with ThreadPoolExecutor(min(4, max(1, len(L)))) as fils:
        return [(B, R) for (_l, B), R in zip(lus, fils.map(lambda q: Report(avant[0], q[0], avant[1], q[1]), lus))]


def reporte(dr, avant, C, neufs, force=1.0, face=None):
    """face : ce qu'en dit pairees(), si on l'a déjà. Corrige ce dessin comme l'a été l'autre. avant : (traits comparables, traits tels quels) de l'autre, avant sa correction → (traits corrigés, sans pendant)"""
    B, R = face or pairees([dr], avant)[0]
    for i, c in C.items():
        c.z = R.pose(avant[1][i]["position"][2][:, :2].astype(float))[2] if len(R.P) else 1 + 0j
    todo = {j: L for j, q in enumerate(B) if (L := refait(q, j, R, C, force)) is not None}
    new = [(ajoute(q, R), low) for q, low in neufs] if B else [(q, low) for q, low in neufs]
    n, rows, order = len(B), [], []
    for j in range(n):
        order.append(list(range(n + len(rows), n + len(rows) + len(todo[j]))) if j in todo else [j])
        rows += todo.get(j, [])
    low, high = ([q for q, d in new if d == way] for way in (True, False))
    k = n + len(rows)
    front, top = list(range(k, k + len(low))), list(range(k + len(low), k + len(low) + len(high)))
    rows += low + high
    if rows:
        pose(dr, rows)
    if low + high:
        trait_rempli.neufs(dr, front + top)
    if rows or todo:
        dr.reorder_strokes(new_indices=[*front, *(i for L in order for i in L), *top, *sorted(todo)])
        if todo:
            total = len(dr.strokes)
            dr.remove_strokes(indices=list(range(total - len(todo), total)))
        dr.tag_positions_changed()
    return len(todo) + len(new), len([i for i in C if i not in R.vus and not tint.poured({"at": avant[1][i]})])


def copie(dr):
    """Ce qu'il faut garder d'un dessin avant de le corriger"""
    return inbetween.strokes(dr), lit(dr)


def aplats(context, o, f):
    """Les aplats du pot reprennent leur place entre les traits corrigés"""
    if any(bucket.groups(dr) for dr in bucket.drawings_at(o, f)):
        bucket.refresh(context, o, f)
    else:
        for dr in bucket.drawings_at(o, f):
            trait_rempli.suit(dr)
