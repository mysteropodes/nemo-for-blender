"""Les formes des modèles 3D importés, pour le moteur 3D de l'aperçu. Une forme part une fois ; un personnage n'envoie ensuite que ses os, et la carte graphique le plie elle-même."""
import numpy as np
from . import refus_2d as refus
from .moteur_3d import POINT

TROP = 65000                                            # un os a un numéro sur deux octets
COINS = np.array([(i & 1, i >> 1 & 1, i >> 2 & 1) for i in range(8)], np.float64)


def lu(c, nom, n, sorte=np.float32):
    x = np.empty(n, sorte)
    c.foreach_get(nom, x)
    return x


class Forme:
    """Un maillage, rangé comme le veut le moteur : un point par coin différent, une suite de triangles par matière"""

    def __init__(self, me, poids=None):
        nl = len(me.loops)
        me.calc_loop_triangles()
        n = len(me.loop_triangles)
        self.taille = len(me.vertices), nl, n
        self.sommets = lu(me.loops, "vertex_index", nl, np.int32)
        T, M = lu(me.loop_triangles, "loops", n * 3, np.int32), lu(me.loop_triangles, "material_index", n, np.int32)
        P = self._coins(me)
        if me.uv_layers:
            u = next((u for u in me.uv_layers if u.active_render), me.uv_layers[0])
            P["uv"] = lu(u.uv, "vector", nl * 2).reshape(-1, 2)
        if poids is None:
            P["poids"][:, 0] = 65535
        else:
            P["qui"], P["poids"] = poids[0][self.sommets], poids[1][self.sommets]
        cle = np.zeros(nl, np.uint64)                   # les coins pareils ne font qu'un point
        for c in P.view(np.uint32).reshape(nl, -1).T:
            cle = (cle ^ c) * np.uint64(0x9E3779B97F4A7C15)
            cle ^= cle >> np.uint64(29)
        _c, self.garde, tous = np.unique(cle, return_index=True, return_inverse=True)
        self.points, T = P[self.garde], tous.reshape(-1)[T].reshape(-1, 3).astype(np.uint32)
        ordre = np.argsort(M, kind="stable")
        K, debuts = np.unique(M[ordre], return_index=True)
        self.morceaux = list(zip(K.tolist(), np.split(T[ordre], debuts[1:])))         # [(rang de matière, ses triangles)]
        self.boite = boite(self.points["p"])

    def _coins(self, me):
        nl = self.taille[1]
        P = np.zeros(nl, POINT)
        P["p"] = lu(me.vertices, "co", self.taille[0] * 3).reshape(-1, 3)[self.sommets]
        P["n"] = lu(me.corner_normals, "vector", nl * 3).reshape(-1, 3)
        return P

    def bouge(self, me):
        """Le même maillage, plié autrement → faux si ce n'est plus le même"""
        if (len(me.vertices), len(me.loops)) != self.taille[:2]:
            return False
        self.points["p"] = lu(me.vertices, "co", self.taille[0] * 3).reshape(-1, 3)[self.sommets[self.garde]]
        self.points["n"] = lu(me.corner_normals, "vector", self.taille[1] * 3).reshape(-1, 3)[self.garde]
        self.boite = boite(self.points["p"])
        return True


def _dedans(p, T):
    """Ce point est-il dans ce tracé ?"""
    a, b = T, np.roll(T, -1, 0)
    k = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    a, b = a[k], b[k]
    return bool((p[0] < a[:, 0] + (p[1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])).sum() & 1)


def ilots(traces):
    """Chaque tracé plein, avec les trous qu'il contient : un « o » et son milieu, chaque lettre à part"""
    B = [(x.min(0), x.max(0)) for x in traces]
    dans = [[j for j, t in enumerate(traces) if j != i and (B[j][0] <= x[0]).all() and (x[0] <= B[j][1]).all() and _dedans(x[0], t)] for i, x in enumerate(traces)]
    pleins = {i: [traces[i]] for i, L in enumerate(dans) if not len(L) % 2}
    for i, L in enumerate(dans):
        if len(L) % 2:                                  # un trou : dans le plein le plus profond de ceux qui le contiennent
            k = max((j for j in L if j in pleins), key=lambda j: len(dans[j]), default=None)
            if k is not None:
                pleins[k].append(traces[i])
    return pleins.values()


class Rempli:
    """Le dedans de tracés à plat, tels que les dessine le moteur 2D"""

    def __init__(self, morceaux, z):
        from mathutils.geometry import tessellate_polygon
        P, T, n = [], [], 0
        for L in (L for q in morceaux for L in ilots([x for x in np.split(np.asarray(q.points, np.float64).reshape(-1, 2), np.cumsum(q.tailles)[:-1]) if len(x) > 2])):
            p = [np.c_[x, np.full(len(x), z)] for x in L]
            T.append(np.array(tessellate_polygon([x.tolist() for x in p]), np.uint32).reshape(-1, 3) + n)
            P += p
            n += sum(len(x) for x in p)
        P, T = np.concatenate(P or [np.zeros((1, 3))]), T or [np.zeros((0, 3), np.uint32)]
        self.points = np.zeros(len(P), POINT)
        self.points["p"], self.points["n"], self.points["poids"][:, 0] = P, (0, 0, 1), 65535
        self.morceaux, self.boite = [(0, np.concatenate(T))], boite(P)


def boite(p):
    """Les huit coins de ce qui contient ces points"""
    if not len(p):
        return np.zeros((8, 3))
    return p.min(0) + COINS * np.ptp(p, 0)


# ---------------------------------------------------------------- un personnage et ses os
def squelette(o):
    """Le modificateur qui plie ce maillage avec des os, si la carte graphique sait le faire à sa place, ou None"""
    L = [m for m in o.modifiers if m.show_viewport]
    if len(L) != 1 or L[0].type != "ARMATURE" or o.data.shape_keys or refus.courbes(o.data):
        return None
    m = L[0]
    if m.object is None or m.object.type != "ARMATURE" or not m.use_vertex_groups or m.use_bone_envelopes or m.use_deform_preserve_volume or m.vertex_group or m.use_multi_modifier:
        return None
    return None if any(b.bbone_segments > 1 for b in m.object.data.bones) or m.object.data.pose_position != "POSE" or len(m.object.data.bones) >= TROP else m


def poids(o, arm):
    """Les quatre os qui comptent le plus pour chaque sommet, et leur part → (rangs, parts). Le rang qui suit le dernier os ne bouge rien"""
    os_ = {b.name: i for i, b in enumerate(arm.data.bones) if b.use_deform}
    rang, n = np.full(len(o.vertex_groups) + 1, -1), len(o.data.vertices)
    for g in o.vertex_groups:
        rang[g.index] = os_.get(g.name, -1)
    qui, part = np.full((n, 4), len(arm.data.bones), np.uint16), np.zeros((n, 4), np.float32)
    part[:, 0] = 1
    a = [(i, r, g.weight) for i, v in enumerate(o.data.vertices) for g in v.groups if (r := rang[g.group]) >= 0 and g.weight > 0]
    if a:
        v, r, w = (np.array(x) for x in zip(*a))
        ordre = np.lexsort((-w, v))
        v, r, w = v[ordre], r[ordre], w[ordre]
        place = np.arange(len(v)) - np.searchsorted(v, v)
        tout = np.bincount(v, w, n)
        part[tout > 0] = 0
        pris = place < 4
        qui[v[pris], place[pris]], part[v[pris], place[pris]] = r[pris], w[pris]
        reste = part.sum(1)
        if (reste < .9 * tout).any():                   # cinq os ou plus qui comptent vraiment : Blender le plie mieux
            return None
        part /= reste[:, None]
    out = np.rint(part * 65535).astype(np.int64)
    out[:, 0] += 65535 - out.sum(1)
    return qui, out.astype(np.uint16)


class Plie:
    """Ce qu'il faut pour replier un personnage : ses os au repos, et où sont les points que chacun tient"""

    def __init__(self, arm, points):
        self.n = n = len(arm.data.bones)
        self.repos = np.linalg.inv(np.array([b.matrix_local for b in arm.data.bones]).reshape(-1, 4, 4))
        self.boites, self.pris = np.zeros((n + 1, 8, 4)), np.zeros(n + 1, bool)
        for k in np.unique(points["qui"]):
            self.boites[k] = np.c_[boite(points["p"][((points["qui"] == k) & (points["poids"] > 0)).any(1)]), np.ones(8)]
            self.pris[k] = True

    def pose(self, arm, avant):
        """arm : les os calculés par Blender ; avant : du maillage à son squelette → (une matrice par os, la boîte du tout)"""
        M = np.empty(self.n * 16, np.float32)
        arm.pose.bones.foreach_get("matrix", M)
        M = np.concatenate([M.reshape(-1, 4, 4).transpose(0, 2, 1) @ self.repos, np.eye(4)[None]]) @ avant
        p = np.einsum("bij,bkj->bki", M[self.pris], self.boites[self.pris])[..., :3].reshape(-1, 3)
        return M, boite(p)
