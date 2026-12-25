"""Jeu de dessins : les formes de chaque dessin, pour sa vignette. Un calque dessiné donne ses traits, une forme ou un texte sa surface et son contour, une image une version réduite, un dossier
tout ce qu'il contient. C'est le dessin au repos : ni les effets ni les os n'y sont. Le peintre est celui de la planche (planche_traits.py)"""
import zlib
import bpy
import numpy as np
from mathutils import Matrix
from . import anim2d, aplats, dossiers_lus, fond_contour, jeu, jeu_dessin, planche, planche_traits
from .comp import PX
from .fx_noeuds import image_node

PETIT = 128                                             # côté d'une image réduite, en pixels
_images = {}                                            # image réduite, avec ce dont elle dépend


# ---------------------------------------------------------------- les formes d'un calque
def _reduite(img):
    """(l'image en petit, ligne du bas d'abord ; sa couleur moyenne), ou None si elle ne se lit pas"""
    w, h = img.size
    sig = (img.filepath, w, h, img.source, img.is_dirty)
    if img.name in _images and _images[img.name][0] == sig:
        return _images[img.name][1]
    out = None
    if w and h and w * h <= 64_000_000 and img.channels == 4:
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        k = max(1, -(-max(w, h) // PETIT))
        px = px.reshape(h, w, 4)[:h // k * k or h, :w // k * k or w]
        if min(w, h) >= k:                              # la moyenne de chaque pavé, transparence comprise
            q = px.copy()
            q[..., :3] *= q[..., 3:]
            q = q.reshape(q.shape[0] // k, k, q.shape[1] // k, k, 4).mean((1, 3))
            q[..., :3] /= np.maximum(q[..., 3:], 1e-6)
            px = q
        a = px[..., 3:]
        out = px.astype(np.float32), (*(px[..., :3] * a).sum((0, 1)) / max(float(a.sum()), 1e-6), 1.0)
    _images[img.name] = sig, out
    return out


def _image(x, img, M):
    """L'image posée sur le maillage du calque : ("IMAGE", ses coins dans la compo, ses pixels, de la compo à l'image, couleur)"""
    r, me = _reduite(img), x.data
    if r is None or not me.uv_layers.active or not len(me.loops):
        return []
    n = len(me.loops)
    v, uv, co = np.empty(n, np.int32), np.empty(n * 2, np.float32), np.empty(len(me.vertices) * 3, np.float32)
    me.loops.foreach_get("vertex_index", v)
    me.uv_layers.active.uv.foreach_get("vector", uv)
    me.vertices.foreach_get("co", co)
    P = co.reshape(-1, 3)[v] @ M[:3, :3].T + M[:3, 3]
    A = np.c_[P[:, :2], np.ones(n)]
    T, *_q = np.linalg.lstsq(A, uv.reshape(-1, 2), rcond=None)
    return [("IMAGE", P, r[0], T, r[1])]


def _bords(me, P):
    """Les contours d'un maillage : [(points, fermé ?)]"""
    if len(me.polygons):
        seen = {}
        for p in me.polygons:
            for a, b in p.edge_keys:
                seen[a, b] = seen.get((a, b), 0) + 1
        E = [k for k, n in seen.items() if n == 1]
    else:
        E = [tuple(e.vertices) for e in me.edges]
    near, out = {}, []
    for a, b in E:
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    for start in sorted(near, key=lambda q: len(near[q]) != 1):      # d'abord les bouts des tracés ouverts
        L, at = [], start
        while near.get(at):
            L.append(at)
            b = near[at].pop()
            near[b].remove(at)
            at = b
        if L:
            out.append((P[L if at == start else [*L, at]], at == start))
    return out


def _surface(x, M):
    """Une forme, un texte, un solide"""
    me = x.to_mesh()
    try:
        if me is None or not len(me.vertices):
            return []
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        P = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        out, s = [], fond_contour.stroke(x) if x.type in {"CURVE", "FONT"} else None
        if len(me.polygons) and fond_contour.fill_get(x):
            face = [p for p in me.polygons if p.normal.z > 0] or me.polygons      # le dessous d'une forme pleine effacerait le dessus
            out.append(("FILL", [P[list(p.vertices)] for p in face], (*planche.as_seen((*_couleur(x), 1)), 1.0)))
        if s and s[2] or not len(me.polygons):
            big = abs(M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]) ** .5
            r = float(fond_contour.value(x, "largeur")) / PX * big / 2 if s else .02
            c = (*planche.as_seen((*tuple(fond_contour.value(x, "couleur"))[:3], 1)), 1.0) if s else (*planche.as_seen((*_couleur(x), 1)), 1.0)
            out += [("LINE", q, np.full(len(q), r), shut, c) for q, shut in _bords(me, P)]
        return out
    finally:
        x.to_mesh_clear()


def _couleur(x):
    n = aplats.color_source(x)
    if n is not None and n.type == "VALTORGB":          # un dégradé : sa couleur moyenne
        return tuple(np.mean([e.color[:3] for e in n.color_ramp.elements], 0))
    return aplats.flat_color(x)


def formes(x, f, B):
    """Les formes d'un calque, de dessous à dessus, vues de B (la place du dossier) : déplacer tout le jeu ne change pas ses vignettes"""
    M = B @ np.array(x.matrix_world)
    if x.type == "GREASEPENCIL":
        ks = [k for k, s in anim2d.keys(x).items() if s != "EMPTY"]
        if jeu.lu(x):
            f = (jeu_dessin.cartes(x) or [None])[0]
            f = f.frames[0] if f else 0
        return planche.shapes(x, planche.drawn_at(x, max((k for k in ks if k <= f), default=min(ks, default=0))), Matrix(M))
    n = image_node(x) if x.type == "MESH" else None
    if n:
        return _image(x, n.image, M)
    return _surface(x, M) if x.type in {"MESH", "CURVE", "FONT", "SURFACE"} else []


def dessins(o, scene):
    """[(nom, [formes])] : les dessins du jeu, dans l'ordre"""
    if o.type == "GREASEPENCIL":
        return [(n, c.shapes()) for n, c in zip(jeu.noms(o), jeu_dessin.cartes(o))]
    c = next((c for c, k in jeu.jeux(scene).items() if k == o), None)
    out, M = [], o.matrix_world
    B = np.array(M.inverted() if abs(M.determinant()) > 1e-9 else Matrix())
    for x, L in jeu.membres(dossiers_lus.tree(scene), c) if c else ():
        S = [q for y in sorted((y for y in L if y.type in jeu.DRAWN and jeu.vu(y, o)), key=lambda y: (-y.ak_ordre, y.name)) for q in formes(y, scene.frame_current, B)]
        out.append((x.name, S))
    return out


# ---------------------------------------------------------------- peindre
def empreinte(S):
    n = 0
    for s in S:
        for q in s[1:]:
            for v in q if isinstance(q, list) else (q,):
                n = zlib.crc32(np.round(np.asarray(v, np.float32), 4).tobytes(), n)
    return n


def peint(S, box, size, ground):
    """Comme planche_traits.picture, avec des images en plus"""
    out, run = np.tile(np.asarray(ground, np.float32), (size, size, 1)), []
    for s in [*S, None]:
        if s is not None and s[0] != "IMAGE":
            run.append(s)
            continue
        if run:
            out, run = planche_traits.picture(run, box, size, out), []
        if s is not None:
            c = (np.arange(size) + .5) / size * box[2]
            X, Y = np.meshgrid(c + box[0], c + box[1])
            uv = np.stack((X, Y, np.ones_like(X)), -1) @ s[3]
            h, w = s[2].shape[:2]
            on = ((uv >= 0) & (uv < 1)).all(-1)
            q = s[2][np.clip((uv[..., 1] * h).astype(int), 0, h - 1), np.clip((uv[..., 0] * w).astype(int), 0, w - 1)]
            a = (q[..., 3] * on)[..., None]
            out[..., :3] = q[..., :3] * a + out[..., :3] * (1 - a)
            out[..., 3:] = a + out[..., 3:] * (1 - a)
    return out


def oublie():
    _images.clear()
