"""Ce que l'effet Feu lit dans la compo avant de calculer : les réglages et la place du calque à chaque image, sa forme, et l'empreinte qui dit si un feu déjà calculé est encore le bon."""
import hashlib
import json
import math
import bpy
import numpy as np
from . import exprs, fx_time
from .comp import PX, pixels
from .courbes import lanes
from .fx_feu_fluide import HAUT
from .fx_feu_foyer import tache
from .fx_feu_table import BOUGE, FINESSES, FIXED, FOYER, KIND, START
from .fx_noeuds import image_node
from .fx_pile import path, prop, stack
from .reperes import scenes

MARQUE = "ak_feu"                                       # sur les surfaces que l'effet ajoute au calque : elles ne font pas partie de sa forme
HEURE = "ak_feu_image"                                  # sur le calque : l'image de la compo, au temps de son dossier
PLACE = {"location", "rotation_euler", "scale", "delta_location", '["ak_opacite"]', '["ak_vis"]', "hide_viewport", "hide_render", "ak_visible", f'["{HEURE}"]'}
MONTRE = "Montrer le calque"                            # et l'entrée du groupe de nœuds qui laisse voir le calque
MAILLE = 2                                              # cases du feu dans une case de la forme
SEMIS = 400000                                          # points semés sur la forme, au plus


def valeur(o, i, k):
    return o.get(prop(i, k), START[k])


def compo(o):
    return next(iter(scenes(o)), bpy.context.scene)


def images(s):
    return np.arange(s.frame_start, s.frame_end + 1)


def mobiles(o):
    return {c.data_path for c in lanes(o)} | ({d.data_path for d in o.animation_data.drivers} if o.animation_data else set())


def _suivi(o, i, k, live):
    p = path(i, k)
    return p in live or exprs.on(o, p)


def serie(o, i, k, F, live):
    """Un réglage à chaque image"""
    if _suivi(o, i, k, live):
        return np.array([exprs.post(o, path(i, k), int(f)) for f in F], float).reshape(len(F))
    return np.full(len(F), float(valeur(o, i, k)))


# ---------------------------------------------------------------- l'empreinte
def _dessin(o):
    """Ce qui fait la forme du calque, sans l'évaluer"""
    d = o.data
    if o.type == "FONT":
        return [d.body, d.size, d.space_character, d.space_line, d.align_x, d.font and d.font.name]
    if o.type == "CURVE":
        return [[round(v, 4) for p in (*s.bezier_points, *s.points) for v in p.co] for s in d.splines]
    if o.type == "MESH":
        a = np.empty(len(d.vertices) * 3, np.float32)
        d.vertices.foreach_get("co", a)
        n = image_node(o)
        return [hashlib.md5(a.round(4).tobytes()).hexdigest(), n.image.name if n else ""]
    return []


def empreinte(o, i, s=None):
    """Elle change dès que le feu calculé ne serait plus le même"""
    s, live = s or compo(o), mobiles(o)
    q = [fx_time.sign(o, s), list(pixels(s)), [valeur(o, i, k) for k in FIXED if k != "couche"]]
    q += [repr(exprs._prop_sig(o, path(i, k))) if _suivi(o, i, k, live) else round(float(valeur(o, i, k)), 4) for k in BOUGE]
    if int(valeur(o, i, "source")) != FOYER:
        autres = [[j, k, [[c, repr(o.get(c))] for c in sorted(o.keys()) if c.startswith(f"fx{j}_")]] for j, k, on in stack(o) if on and k != KIND]
        q += [_dessin(o), autres, sorted(p for p in live if p not in PLACE)]
    return hashlib.md5(json.dumps(q, default=str, sort_keys=True).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- la forme
def remue(o, i):
    """La forme elle-même change-t-elle d'une image à l'autre ? Un déplacement du calque ne compte pas"""
    d = o.data
    a_nous = {path(i, k) for k in START}
    return any(p not in PLACE and p not in a_nous for p in mobiles(o)) or bool(getattr(d, "shape_keys", None) or d.animation_data and d.animation_data.action)


def _alpha(o, me, ou, tri):
    """La transparence de l'image du calque sous chaque point semé"""
    n = image_node(o)
    if n is None or n.image is None or not me.uv_layers.active:
        return None
    im = n.image
    w, h = im.size
    if im.channels < 4 or not w or not h or w * h > 4e7:
        return None
    A = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(A)
    A = A.reshape(h, w, 4)[..., 3]
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.uv.foreach_get("vector", uv)
    L = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", L)
    q = np.einsum("nk,nkd->nd", ou, uv.reshape(-1, 2)[L.reshape(-1, 3)[tri]])
    return A[np.clip((q[:, 1] * h).astype(int), 0, h - 1), np.clip((q[:, 0] * w).astype(int), 0, w - 1)] > .5


def _montre(o, i):
    """L'entrée du modificateur qui montre ou cache le calque sous son feu"""
    for m in o.modifiers:                               # par son entrée : le nom du modificateur dépend de la langue où l'effet a été posé
        if m.type == "NODES" and m.node_group and m.name.endswith(f" {i}"):
            for it in m.node_group.interface.items_tree:
                if it.item_type == "SOCKET" and it.name == MONTRE:
                    return getattr(m.properties.inputs, it.identifier)
    return None


def semis(o, i, pas):
    """Des points semés serrés sur la forme du calque, dans son repère. pas : l'écart voulu entre eux, une fois dans la compo"""
    from .fx_table import FX
    from .langue import fr
    prise = _montre(o, i)
    was = prise and prise.value
    if prise and was < .5:                              # caché par l'effet lui-même : le temps de le lire, il revient
        prise.value = 1.0
        o.update_tag()
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        if me is None:
            return np.zeros((0, 3))
        me.calc_loop_triangles()
        n = len(me.loop_triangles)
        T, V, P = np.empty(n * 3, np.int32), np.empty(len(me.vertices) * 3, np.float32), np.empty(n, np.int32)
        me.loop_triangles.foreach_get("vertices", T)
        me.loop_triangles.foreach_get("polygon_index", P)
        me.vertices.foreach_get("co", V)
        T, V = T.reshape(-1, 3), V.reshape(-1, 3)
        garde = np.ones(n, bool)
        a = me.attributes.get(MARQUE)
        if a is not None and n:
            v = np.empty(len(me.vertices), np.float32)
            a.data.foreach_get("value", v)
            garde &= v[T[:, 0]] < .5
        ombres = tuple(f"AK {fr(FX[q][0])} " for q in ("shadow", "glow"))
        m = np.array([bool(x and x.name.startswith(ombres)) for x in me.materials] or [False])
        c = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", c)
        garde &= ~m[np.clip(c, 0, len(m) - 1)][P] if n else garde
        S = V[T]
        M = np.array(e.matrix_world)[:3, :3]
        aire = np.linalg.norm(np.cross((S[:, 1] - S[:, 0]) @ M.T, (S[:, 2] - S[:, 0]) @ M.T), axis=1) / 2 * garde
        nb = min(SEMIS, int(aire.sum() / pas ** 2 * 3) + 1) if aire.sum() > 0 else 0
        if not nb:
            return np.zeros((0, 3))
        des = np.random.Generator(np.random.PCG64(7))
        c = np.cumsum(aire)
        tri = np.minimum(np.searchsorted(c, (np.arange(nb) + des.random(nb)) / nb * c[-1]), n - 1)
        r, q = np.sqrt(des.random(nb)), des.random(nb)
        ou = np.stack([1 - r, r * (1 - q), r * q], 1)
        out = np.einsum("nk,nkd->nd", ou, S[tri])
        vu = _alpha(o, me, ou, tri)
        return out if vu is None else out[vu]
    finally:
        o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
        if prise and was < .5:
            prise.value = was
            o.update_tag()


# ---------------------------------------------------------------- tout ce qu'il faut au calcul
class Releve:
    # Lu d'un coup, au départ : la compo peut changer ensuite, le calcul en cours ne la regarde plus

    def __init__(self, o, i, s=None):
        s = s or compo(o)
        self.nom, self.i, self.scene, self.signe = o.name, i, s.name, empreinte(o, i, s)
        self.taille = [int(v) for v in pixels(s)]
        w, self.h = self.taille
        self.F, self.ips, live = images(s), s.render.fps / s.render.fps_base, mobiles(o)
        self.R = {k: serie(o, i, k, self.F, live) for k in BOUGE}
        self.fixe = {k: valeur(o, i, k) for k in FIXED}
        self.source, self.large = int(self.fixe["source"]), w / self.h
        cote = FINESSES[int(self.fixe["finesse"])]
        self.fin = max(192, min(cote, int(cote * math.sqrt(1.78 / max(self.large, .2))) if self.large > 1.78 else cote))      # une compo très large garde le même nombre de cases
        M = np.array([exprs.matrix(o, int(f)) for f in self.F])
        self.formes = None
        if self.source == FOYER:
            c = np.stack([self.R["x"] / PX, -self.R["y"] / PX], 1) + self._milieu(o)
            p = np.concatenate([c, np.zeros((len(c), 1)), np.ones((len(c), 1))], 1)
        else:
            p = np.tile([0.0, 0, 0, 1], (len(self.F), 1))
        self.lieu = self.vers(np.einsum("nij,nj->ni", M, p))
        if self.source != FOYER:
            self._formes(o, i, s, M)

    def _milieu(self, o):
        """Le milieu du calque : c'est de là que part un foyer"""
        from .fx_cadre import frame
        try:
            x0, y0, x1, y1 = frame(o)
        except (TypeError, ValueError):
            return np.zeros(2)
        return np.array([(x0 + x1) / 2, (y0 + y1) / 2])

    def vers(self, p):
        """Unités de Blender, depuis le centre → hauteurs de compo, depuis le coin en haut à gauche"""
        return np.stack([p[:, 0] * PX / self.h + self.large / 2, .5 - p[:, 1] * PX / self.h], 1)

    def _formes(self, o, i, s, M):
        """Le masque de la forme à chaque image ; le même tableau tant que rien ne bouge"""
        self.pas = MAILLE / self.fin
        forme = int((1 + HAUT) / self.pas), int(self.large / self.pas)
        bouge, ici = remue(o, i), s.frame_current
        self.formes, P, avant = [], None, None
        try:
            for n, f in enumerate(self.F):
                if P is None or bouge:
                    if bouge:
                        s.frame_set(int(f))
                    P, avant = semis(o, i, self.pas * self.h / PX), None
                if avant is None or not np.allclose(M[n], avant, atol=1e-5):
                    q = np.concatenate([P, np.ones((len(P), 1))], 1) @ M[n].T
                    self.formes.append(np.packbits(tache(self.vers(q), forme, self.pas, HAUT) > 0, axis=1))
                    avant = M[n]
                else:
                    self.formes.append(self.formes[-1])
            self.forme = forme
        finally:
            if bouge:
                s.frame_set(ici)

    def masque(self, n):
        return np.unpackbits(self.formes[n], axis=1, count=self.forme[1]).astype(np.float32)
