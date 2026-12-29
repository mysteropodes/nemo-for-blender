"""Les couleurs d'un calque de dessin : les lire dans tous ses dessins, les relier à une teinte de palette, les changer.
Chaque trait relié porte le numéro de sa teinte. Le retoucher, le copier ou calculer ses intermédiaires le garde ; sans le kit, ce numéro ne change rien."""
import zlib
from typing import NamedTuple
import numpy as np
from . import anim2d, bucket, liens, paint, planche, tween, tween_lu

TRAIT, FOND, FIN = "teinte_trait", *bucket.TEINTES      # rangés dans les traits : la teinte du crayon, celle de l'aplat, celle du bout de son dégradé


class Encre(NamedTuple):                                # une couleur du calque, avec les traits qui la portent
    couleur: tuple
    numero: int                                         # sa teinte de palette, 0 si elle n'en a pas
    ou: tuple                                           # ((dessin, genre, rangs), …)


# ---------------------------------------------------------------- lire
def _points(dr):
    n = np.array([len(s.points) for s in dr.strokes], int)
    return n, np.r_[0, np.cumsum(n)[:-1]].astype(int)


def _table(dr, name, k, m):
    a = dr.attributes.get(name)
    if a is None or len(a.data) != m:
        return np.tile(np.asarray(k, np.float32), (m, 1))
    f, w, typ = anim2d.FIELD[a.data_type]
    v = np.empty(m * w, typ)
    a.data.foreach_get(f, v)
    return v.reshape(m, w)


def _melange(c, own):
    """Ce qu'on voit : la couleur du trait par-dessus celle du calque"""
    return np.asarray(own[:3]) * (1 - c[:, 3:4]) + c[:, :3] * c[:, 3:4]


def _lit(o, dr):
    """[(genre, quels traits, leur couleur)] d'un dessin"""
    line, fill = planche.ink(o)
    n, at = _points(dr)
    m = len(n)
    mat, gid, hid = (bucket.column(dr, a).astype(int) for a in ("material_index", "fill_id", "hide_stroke"))
    C, A = _table(dr, "vertex_color", (0, 0, 0, 0), int(n.sum())), _table(dr, "opacity", (1,), int(n.sum()))
    uni = (np.maximum.reduceat(C, at) - np.minimum.reduceat(C, at)).max(1) < .004
    vu = np.maximum.reduceat(A, at)[:, 0] > 0
    plein = ((mat == paint.FILL) | (gid != 0)) & (bucket.column(dr, "fill_opacity", 1) > 0)
    F, D0 = _table(dr, "fill_color", (0, 0, 0, 0), m), _table(dr, bucket.D0, (0, 0, 0), m)
    out = [(TRAIT, (mat != paint.FILL) & (hid == 0) & uni & vu, _melange(C[at], line)), (FOND, plein, _melange(F, fill))]
    if (D0[:, 2] > .5).any():
        out.append((FIN, plein & (D0[:, 2] > .5), _table(dr, bucket.COL2, (0, 0, 0, 0), m)[:, :3]))
    return out


def dessins(o):
    return [f.drawing for lay in o.data.layers for f in liens.once(lay.frames) if f.drawing and len(f.drawing.strokes)]


def encres(o):
    """Toutes les couleurs du calque, de la plus à la moins utilisée. Un trait peint de plusieurs couleurs n'en donne aucune"""
    out = {}
    for dr in dessins(o) if anim2d.drawn(o) else ():
        for genre, on, C in _lit(o, dr):
            rangs = np.flatnonzero(on)
            if not len(rangs):
                continue
            C, N = C[rangs], bucket.column(dr, genre).astype(int)[rangs]
            V = np.where(C <= .0031308, C * 12.92, 1.055 * np.clip(C, 0, None) ** (1 / 2.4) - .055)
            _u, first, at = np.unique(np.c_[np.round(V * 255).astype(int), N], axis=0, return_index=True, return_inverse=True)
            for i, k in enumerate(first):
                key = tuple(_u[i])
                q = out.setdefault(key, [tuple(float(v) for v in C[k]), [], 0])
                R = rangs[at.ravel() == i]
                q[1].append((dr, genre, R))
                q[2] += len(R)
    return [Encre(c, int(k[3]), tuple(ou)) for k, (c, ou, _n) in sorted(out.items(), key=lambda q: -q[1][2])]


# ---------------------------------------------------------------- relier
def cle(numero):
    """L'endroit du calque, comme « fond » ou « d0 » pour les autres (teintes.py)"""
    return f"t{numero}"


def marque(e, uid, pris):
    """Donne à ces traits le numéro de cette teinte → l'endroit à relier. pris : les liens du calque ; un numéro déjà passé à une autre teinte ne ressert pas"""
    n = zlib.crc32(uid.encode()) & 0x3FFFFFFF or 1
    while pris.get(cle(n), uid) != uid:
        n += 1
    for dr, genre, rangs in e.ou:
        a = dr.attributes.get(genre) or dr.attributes.new(genre, "INT", "CURVE")
        v = bucket.column(dr, genre).astype(np.int32)
        v[rangs] = n
        a.data.foreach_set("value", v)
    return cle(n)


def _portent(o, s):
    n = int(s[1:])
    for dr in dessins(o) if anim2d.drawn(o) else ():
        for genre in (TRAIT, FOND, FIN):
            if dr.attributes.get(genre) is not None:
                rangs = np.flatnonzero(bucket.column(dr, genre) == n)
                if len(rangs):
                    yield dr, genre, rangs


def get(o, s):
    for dr, genre, rangs in _portent(o, s):
        return next((*(float(v) for v in C[rangs[0]]), 1.0) for g, _on, C in _lit(o, dr) + [(FIN, None, _table(dr, bucket.COL2, (0, 0, 0, 0), len(dr.strokes))[:, :3])] if g == genre)
    return None


# ---------------------------------------------------------------- changer
def _peint(dr, genre, rangs, c):
    """Écrit la couleur dans ces traits → vrai si elle a changé"""
    name = {TRAIT: "vertex_color", FOND: "fill_color", FIN: bucket.COL2}[genre]
    n, at = _points(dr)
    m = int(n.sum()) if genre == TRAIT else len(n)
    V = _table(dr, name, (0, 0, 0, 0), m).astype(np.float32)
    on = np.isin(np.repeat(np.arange(len(n)), n), rangs) if genre == TRAIT else np.isin(np.arange(m), rangs)
    new = V.copy()
    new[on, :3] = c[:3]
    if genre != FIN:                                    # la fin d'un dégradé garde sa transparence
        new[on, 3] = 1
    if np.allclose(new, V, atol=1e-6):
        return False
    a = dr.attributes.get(name) or dr.attributes.new(name, "FLOAT_COLOR", "POINT" if genre == TRAIT else "CURVE")
    a.data.foreach_set("color", new.ravel())
    return True


def put(o, s, c):
    """Change cette couleur dans tous les dessins du calque. Les intermédiaires calculés le restent : ce n'est pas une retouche à la main"""
    vu, change = False, False
    for dr, genre, rangs in list(_portent(o, s)):
        own = tween_lu.get(dr, tween_lu.OWN)
        calcule = own is not None and own.any() and not tween.touched(dr)
        vu = True
        if _peint(dr, genre, rangs, c):
            change = True
            if calcule:
                tween.seal(dr)
    if change:
        anim2d.touch(o)
    return vu
