"""Les traits posés sur un décor en perspective le suivent quand il change : chacun se souvient seulement de sa face, le sol ou un mur.
Sa place dans le décor se relit sur le dessin au début du geste : un trait retouché entre-temps suit tel qu'il est."""
import numpy as np
from . import anim2d, bucket, liens, perspective
from .traits_pose import plane

FACE = "ak_face"                                        # sur un trait : sa face (perspective.PLAN), 0 pour un trait libre
LIEUX = ("position", "handle_left", "handle_right")
PRES = 14                                               # pixels : un aplat dont le bord longe les traits du décor le suit aussi


def _lit(dr, name):
    a = dr.attributes.get(name)
    if a is None or not len(a.data):
        return None
    champ, w, kind = anim2d.FIELD[a.data_type]
    v = np.empty(len(a.data) * w, kind)
    a.data.foreach_get(champ, v)
    return v.reshape(-1, w)


def _ecrit(dr, name, v):
    a = dr.attributes[name]
    a.data.foreach_set(anim2d.FIELD[a.data_type][0], v.ravel())


def bouts(dr):
    """Où commence chaque trait dans la liste des points, et où finit le dernier"""
    if not len(dr.strokes):                             # un dessin vide : Blender annonce un début, et n'en donne pas
        return np.zeros(1, np.int32)
    v = np.empty(len(dr.curve_offsets), np.int32)
    dr.curve_offsets.foreach_get("value", v)
    return v


def marque(s, D, o, dr, rows, k):
    """Ces traits neufs, k par geste, tiennent à la face où leur geste commence"""
    C, a = perspective.camera(D), dr.attributes.get(FACE)
    if C is None or not len(rows):
        return
    at, P = bouts(dr), _lit(dr, "position")
    go = plane(o, s)[0]
    N = np.repeat([perspective.tenue(D, C, go(P[at[i]:at[i + 1]])) for i in list(rows)[::k]], k)
    if a is None:
        if not N.any():
            return
        a = dr.attributes.new(FACE, "INT", "CURVE")
    for i, n in zip(rows, N):
        a.data[i].value = int(n)


def tient(dr):
    """La face de chaque trait, ou rien si aucun ne tient au décor"""
    v = _lit(dr, FACE)
    return v[:, 0] if v is not None and v.any() else None


class Suite:
    """Les traits qui suivent, tels qu'ils étaient avant que le décor change"""

    def __init__(self, s, D):
        self.s, self.D, self.lu, self.L = s, D, {}, []
        for o in s.objects:
            if o.type != "GREASEPENCIL" or "ak_espace" in o or o.library or o.data.library:
                continue
            L = [(lay, f) for lay in o.data.layers for f in liens.once(lay.frames)]
            par = {}
            for lay, f in L:                            # ce que tiennent les traits, image par image : un aplat peut être sur un autre sous-calque
                if f.drawing and tient(f.drawing) is not None:
                    par.setdefault(f.frame_number, []).append(f.drawing)
            if par:
                self.L += [(o, lay, f.frame_number, par) for lay, f in L if f.drawing and not lay.lock]

    def la(self):
        """Les dessins visibles à cette image"""
        for q in self.L:
            n = q[2]
            if not q[1].hide and n <= self.s.frame_current and n == max(f.frame_number for f in q[1].frames if f.frame_number <= self.s.frame_current):
                yield q

    def releve(self, o, lay, n, par):
        """(places d'avant à l'écran, face et place dans le décor de chaque point qui suit) d'un dessin"""
        cle = o.name, lay.name, n
        if cle in self.lu:
            return self.lu[cle]
        dr, go = self.dessin(lay, n), plane(o, self.s)[0]
        at, face = bouts(dr), tient(dr)
        N = np.repeat(face, np.diff(at)) if face is not None else np.zeros(at[-1], int)
        out = {"face": N, "avant": {}, "place": {}, "pot": None}
        aplats = [i for g in bucket.groups(dr).values() for i in g if face is None or not face[i]]
        if aplats:
            self.aplats(o, dr, go, at, N, aplats, par, n)
        for name in LIEUX:
            v = _lit(dr, name)
            if v is not None:
                out["avant"][name], out["place"][name] = v, self.entiers(perspective.releve(self.D, go(v), N), N, at)
        if aplats:
            q = [i for i in aplats if N[at[i]]]
            if q:
                out["pot"] = (q, {m: (v, perspective.releve(self.D, go(v[q]), perspective.faces_sous(self.D, perspective.camera(self.D), go(v[q])))) for m in (bucket.SEED, bucket.D0, bucket.D1) if (v := _lit(dr, m)) is not None})
        self.lu[cle] = out if N.any() else None
        return self.lu[cle]

    def aplats(self, o, dr, go, at, N, rows, par, n):
        """Un aplat du pot suit si son bord longe des traits qui suivent. Chacun de ses points prend la face du trait le plus proche : il peut passer d'un mur à l'autre"""
        T, F = [], []
        for d in par.get(n) or par.get(max((k for k in par if k <= n), default=None), ()):
            f, b = tient(d), bouts(d)
            P, q = go(_lit(d, "position")), np.flatnonzero(f)
            for i in q:
                Q = _serre(P[b[i]:b[i + 1]], PRES * self.D.u / 2)
                T.append(Q), F.append(np.full(len(Q), f[i]))
        if not T:
            return
        T, F = np.concatenate(T), np.concatenate(F)
        S = go(_lit(dr, "position"))
        for i in rows:
            P = S[at[i]:at[i + 1]]
            q, d = _proches(P, T)
            if len(P) and (d < PRES * self.D.u).mean() > .6:
                N[at[i]:at[i + 1]] = F[q]

    @staticmethod
    def entiers(X, N, at):
        """Un trait dont un seul point ne touche pas sa face reste entier où il est"""
        faux = np.isnan(X[:, 0]) & (N > 0)
        if faux.any():
            rang = np.repeat(np.arange(len(at) - 1), np.diff(at))
            X[np.isin(rang, rang[faux])] = np.nan
        return X

    @staticmethod
    def dessin(lay, n):
        return next(f.drawing for f in lay.frames if f.frame_number == n)

    def pose(self, D, tout=False):
        """Les traits à leur place dans ce décor. tout : tous les dessins, et plus seulement ceux qu'on voit"""
        vus = set()
        for q in self.L if tout else list(self.la()):
            o, lay, n, _par = q
            z = self.releve(*q)
            if z is None:
                continue
            dr, home, go = self.dessin(lay, n), plane(o, self.s)[1], plane(o, self.s)[0]
            at = bouts(dr)
            for name, v in z["avant"].items():
                _ecrit(dr, name, self.mene(D, v, z["place"][name], z["face"], home, at))
            if z["pot"]:
                rows, P = z["pot"]
                for m, (v, X) in P.items():
                    N = perspective.faces_sous(self.D, perspective.camera(self.D), go(v[rows]))
                    w = v.copy()
                    w[rows] = self.mene(D, v[rows], X, N, home)
                    _ecrit(dr, m, w)
            dr.tag_positions_changed()
            vus.add(o)
        for o in vus:
            anim2d.touch(o)
        return len(vus)

    def mene(self, D, v, X, N, home, at=None):
        out, i = v.copy(), (N > 0) & ~np.isnan(X[:, 0])
        if i.any():
            P = np.full((len(v), 2), np.nan)
            P[i] = perspective.repose(D, X[i].copy(), N[i])
            if at is not None:
                P = self.entiers(P, N, at)
            i = ~np.isnan(P[:, 0])
            out[i, :2] = home(P[i])
        return out

    def rend(self):
        """Le geste est abandonné : tout revient comme avant"""
        for (o, lay, n), z in ((k, z) for k, z in self.lu.items() if z):
            o = self.s.objects[o]
            dr = self.dessin(o.data.layers[lay], n)
            for name, v in z["avant"].items():
                _ecrit(dr, name, v)
            for m, (v, _X) in z["pot"][1].items() if z["pot"] else ():
                _ecrit(dr, m, v)
            dr.tag_positions_changed()
            anim2d.touch(o)


def _serre(P, pas):
    """Le même trait, avec un point tous les « pas » au moins"""
    if len(P) < 2:
        return P
    d = np.linalg.norm(np.diff(P, axis=0), axis=1)
    n = np.clip(np.ceil(d / pas), 1, 200).astype(int)
    i = np.repeat(np.arange(len(n)), n)
    t = (np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n)) / n[i]
    return np.r_[P[i] + (P[i + 1] - P[i]) * t[:, None], P[-1:]]


def _proches(P, T, pas=512):
    """Pour chaque point de P : (rang du plus proche dans T, distance)"""
    q, d = np.zeros(len(P), int), np.zeros(len(P))
    T = T.astype(np.float32)
    for a in range(0, len(P), pas):
        e = ((P[a:a + pas, None].astype(np.float32) - T[None]) ** 2).sum(-1)
        q[a:a + pas] = e.argmin(1)
        d[a:a + pas] = np.sqrt(e.min(1))
    return q, d


def dessine(s):
    """Un dessin de cette compo tient-il au décor ?"""
    return any(o.type == "GREASEPENCIL" and any(f.drawing and tient(f.drawing) is not None for lay in o.data.layers for f in lay.frames) for o in s.objects)
