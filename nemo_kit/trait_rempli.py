"""Le remplissage d'un trait : la forme que dessine le geste se remplit de la couleur de Fond, sous son contour, pendant qu'on dessine.
C'est un aplat ordinaire, posé juste sous le trait. Un numéro commun les relie : quand le trait bouge, son remplissage le suit. Le pot de peinture ne le recalcule pas."""
import numpy as np
from . import anim2d, fill2d, paint

LIEN, ECART = "trait_lien", "trait_ecart"               # sur le trait et son remplissage : leur numéro ; sur le remplissage : (du milieu du trait au sien, points du trait)
KIND = {LIEN: "INT", ECART: "FLOAT_VECTOR"}


def _lit(dr, name, width=1):
    a = dr.attributes.get(name)
    if a is None or not len(a.data):
        return np.zeros((len(dr.strokes), width))
    f, w, typ = anim2d.FIELD[a.data_type]
    v = np.empty(len(a.data) * w, typ)
    a.data.foreach_get(f, v)
    return v.reshape(-1, w)


def _note(dr, name, i, v):
    a = dr.attributes.get(name) or dr.attributes.new(name, KIND[name], "CURVE")
    setattr(a.data[i], anim2d.FIELD[KIND[name]][0], v)


def points(dr, i):
    p = dr.strokes[i].points
    return np.array([q.position[:2] for q in p], float).reshape(-1, 2)


def ouvre(dr, color, alpha):
    """Pose un remplissage encore vide par-dessus le reste → son rang"""
    i, gid = len(dr.strokes), int(_lit(dr, "fill_id").max(initial=0)) + 1
    dr.add_strokes([1])
    s = dr.strokes[i]
    s.points[0].radius = .01
    s.cyclic, s.material_index, s.hide_stroke = True, paint.FILL, True
    s.fill_id, s.fill_opacity, s.fill_color = gid, alpha, (*color[:3], 1)
    dr.set_types(type="POLY", indices=[i])
    return i


def met(dr, i, Q):
    """Donne ces points au remplissage"""
    s, Q = dr.strokes[i], np.asarray(Q, float)[:, :2]
    d = len(Q) - len(s.points)
    s.add_points(d) if d > 0 else s.remove_points(-d) if d < 0 else None
    for p, q in zip(dr.strokes[i].points, Q):
        p.position, p.radius, p.opacity = (*q, 0), .01, 1
    dr.tag_positions_changed()


def sous(dr, i, Q):
    """Le remplissage i prend la forme du geste, ou exactement celle de son trait s'il n'y en a qu'un par-dessus"""
    met(dr, i, points(dr, i + 1) if len(dr.strokes) == i + 2 else Q)


def lie(dr, i):
    """Le geste est fini : le remplissage i et tout ce qui a été posé dessus ne font plus qu'un"""
    k = int(_lit(dr, LIEN).max(initial=0)) + 1
    for r in range(i, len(dr.strokes)):
        _note(dr, LIEN, r, k)


def paires(dr):
    """[(remplissage, [ses traits])]. Deux copies côte à côte ont le même numéro : chacune reprend les siens, et reçoit un numéro à elle"""
    if dr is None or dr.attributes.get(LIEN) is None:
        return []
    k, mat, out = _lit(dr, LIEN)[:, 0].astype(int), _lit(dr, "material_index")[:, 0], []
    top, gid = int(k.max(initial=0)), int(_lit(dr, "fill_id").max(initial=0))
    for n in sorted(set(k.tolist()) - {0}):
        F, L = (np.flatnonzero((k == n) & ((mat == paint.FILL) == fond)).tolist() for fond in (True, False))
        if not F or not L or len(L) % len(F):
            continue
        m = len(L) // len(F)
        for c, i in enumerate(F):
            mine = L[c * m:(c + 1) * m]
            if c:
                top, gid = top + 1, gid + 1
                dr.strokes[i].fill_id = gid
                for r in (i, *mine):
                    _note(dr, LIEN, r, top)
            out.append((i, mine))
    return out


def neufs(dr, rows):
    """Des traits qu'on vient de copier : leurs aplats et leurs remplissages prennent des numéros à eux"""
    rows = list(rows)
    for name in ("fill_id", LIEN):
        v = _lit(dr, name)[:, 0].astype(int)
        top, new = int(v.max(initial=0)), {}
        for i in rows:
            if v[i]:
                n = new.setdefault(int(v[i]), top + len(new) + 1)
                if name == LIEN:
                    _note(dr, LIEN, i, n)
                else:
                    dr.strokes[i].fill_id = n


def _milieux(dr, i, L):
    P = [points(dr, r) for r in L]
    return np.concatenate(P).mean(0), points(dr, i).mean(0), sum(map(len, P))


def recale(dr):
    """Note où est chaque remplissage par rapport à son trait"""
    for i, L in paires(dr):
        a, b, n = _milieux(dr, i, L)
        _note(dr, ECART, i, (float(b[0] - a[0]), float(b[1] - a[1]), float(n)))


def suit(dr):
    """Les remplissages rejoignent leur trait s'il a bougé. Un trait gommé ou coupé garde le sien où il est → vrai si l'un d'eux a changé"""
    done = False
    for i, L in paires(dr):
        a, b, n = _milieux(dr, i, L)
        x, y, was = _lit(dr, ECART, 3)[i]
        if n != int(was):
            continue
        P = points(dr, i)
        Q = points(dr, L[0]) if len(L) == 1 and n == len(P) else P + (a + (x, y) - b)
        if np.abs(Q - P).max() > 1e-5:
            met(dr, i, Q)
            done = True
    return done


def numeros(dr, rows):
    """Le numéro que portent ces traits, avant qu'on les refasse"""
    v = _lit(dr, LIEN)[:, 0].astype(int)
    return {i: int(v[i]) for i in rows if v[i]}


def rend(dr, i, n):
    _note(dr, LIEN, i, n)


def dessous(dr, at):
    """Le remplissage de trait le plus haut qui contient ce point, ou None"""
    return next((i for i, _L in sorted(paires(dr), reverse=True) if len(dr.strokes[i].points) > 2 and fill2d.inside(at, [points(dr, i)])), None)


def repeint(dr, i, look, names, put):
    """Le pot, dans une forme ouverte : son remplissage prend la couleur"""
    s = dr.strokes[i]
    s.fill_color, s.fill_opacity = look["color"], look["alpha"]
    for n in names:
        put(dr, n, [i], look[n])
    return True
