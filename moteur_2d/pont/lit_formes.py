"""Les formes d'un calque : sa surface évaluée par Blender, dont il ne reste que les contours, une forme par matière.
Les effets que le moteur dessine lui-même (flou, ombre, lueur, cache) sont éteints le temps de l'essai : seule compte la forme nette."""
import numpy as np
import bpy
try:
    from . import refus
    from .lit_surface import Surface, uv_de, valeurs
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus
    from lit_surface import Surface, uv_de, valeurs

MIETTE = 1e-4                                           # les facettes invisibles qui donnent son cadre à un calque flou ne se dessinent pas


class Morceau:
    """Ce qu'une matière remplit dans un calque. cadre : (x0, y0, x1, y1) de tout le calque ; uv : du calque à l'image (2 × 3), ou None ; marques : les attributs de surface que lit la matière"""

    surface, regle, habille = None, 0, False                           # regle : 0 non nul, 1 pair-impair ; habille : une image le remplit, à refaire si son cadre change

    def __init__(self, matiere, tailles, points, z, cadre, uv, marques):
        self.matiere, self.tailles, self.points, self.z, self.cadre, self.uv, self.marques = matiere, tailles, points, z, cadre, uv, marques


# ---------------------------------------------------------------- les contours
_ordres = {}                                            # surface déjà suivie → l'ordre de ses points : d'une image à l'autre, ils ne font souvent que bouger


def contours(xy, bouts, debut, taille, garde):
    """Les arêtes qui ne touchent qu'une face, mises bout à bout. garde : les faces voulues → (tailles, points)"""
    suite = np.arange(1, len(bouts) + 1)
    suite[debut + taille - 1] = debut                   # le dernier coin d'une face revient au premier
    a, b = bouts, bouts[suite]
    envers = np.add.reduceat(xy[a, 0] * xy[b, 1] - xy[b, 0] * xy[a, 1], debut) < 0
    cle = bouts.tobytes(), taille.tobytes(), garde.tobytes(), envers.tobytes()
    if cle not in _ordres:
        if len(_ordres) > 200:
            _ordres.clear()
        _ordres[cle] = _suit(a.astype(np.int64), b.astype(np.int64), np.repeat(garde, taille), np.repeat(envers, taille))
    tailles, ordre = _ordres[cle]
    return tailles, xy[ordre].astype(np.float32)


def _suit(a, b, garde, envers):
    """Toutes les faces tournent dans le même sens : deux faces l'une sur l'autre ne se retirent pas.
    Un point où deux contours se touchent peut les échanger : le remplissage non nul n'en change pas"""
    a, b = np.where(envers, b, a), np.where(envers, a, b)
    la = garde & (a != b)
    a, b = a[la], b[la]
    cle = np.minimum(a, b) << 32 | np.maximum(a, b)
    _u, rang, fois = np.unique(cle, return_inverse=True, return_counts=True)
    seul = fois[rang] == 1
    vers = {}
    for p, q in zip(a[seul].tolist(), b[seul].tolist()):
        vers.setdefault(p, []).append(q)
    ordre, tailles = [], []
    while vers:
        p = depart = next(iter(vers))
        avant = len(ordre)
        while True:
            ordre.append(p)
            L = vers.get(p)
            if not L:
                raise refus.Refus("un contour n'est pas fermé")
            q = L.pop()
            if not L:
                del vers[p]
            p = q
            if p == depart:
                break
        tailles.append(len(ordre) - avant)
    return np.array(tailles, np.uint32), np.array(ordre, np.intp)


def _sans_miettes(tailles, points):
    if not len(tailles):
        return tailles, points
    debut = (np.cumsum(tailles) - tailles).astype(np.intp)
    grand = (np.maximum.reduceat(points, debut) - np.minimum.reduceat(points, debut)).max(1) > MIETTE
    return tailles[grand], points[np.repeat(grand, tailles)]


# ---------------------------------------------------------------- la surface
def _releve(m, sorte, quoi, n, large=1, t=np.float32):
    v = np.empty(n * large, t)
    sorte.foreach_get(quoi, v)
    return v.reshape(-1, large) if large > 1 else v


COPIE = "copie "                                        # devant le nom d'un attribut que porte la copie entière, et non sa surface
def _bloc(m, nom, champ, n, large=1, t=np.float32):
    """Un attribut que Blender range d'un bloc : bien plus court que de passer ses points un par un. Absent, il vaut zéro"""
    a, v = m.attributes.get(nom), np.zeros(n * large, t)
    if a is not None:
        a.data.foreach_get(champ, v)
    return v.reshape(-1, large) if large > 1 else v


PARTS = 400                                             # une lettre qui a sa propre opacité fait sa propre forme ; au-delà de ce nombre, ce n'est plus du texte


def _attribut(m, nom, bouts, debut, face):
    """La valeur de cet attribut sur chaque face (faces, 1 à 4), None si elle varie dans une face, ou s'il est d'une autre sorte ; 0 s'il n'existe pas"""
    a = m.attributes.get(nom)
    if a is None:
        return np.zeros((len(debut), 1), np.float32)
    v = valeurs(a) if a.domain in {"FACE", "CORNER", "POINT"} else None
    if v is None or a.domain == "FACE":
        return v
    v = v[bouts] if a.domain == "POINT" else v
    return v[debut] if np.abs(v - v[debut][face]).max() < 2e-3 else None


def _valeurs(m, mat, garde, *surface):
    """Les faces d'une matière, rangées selon ce que valent les attributs qu'elle lit → [(faces, {nom: valeur})]"""
    lus = {n: _attribut(m, n, *surface) for n in sorted(_lus(mat))}
    rien = {n: None for n, v in lus.items() if v is None}
    lus = {n: np.round(v * 1024) / 1024 for n, v in lus.items() if v is not None}
    if not lus:
        return [(garde, rien)]
    tout = np.concatenate(list(lus.values()), 1)
    tout = tout[garde]
    neuf = np.r_[True, (tout[1:] != tout[:-1]).any(1)]  # les faces d'une même lettre se suivent : une seule suffit à la ranger
    tete = tout[neuf]
    if len(tete) == 1:
        rangs, combien = np.zeros(len(tout), int), 1
    else:
        _u, rangs = np.unique(tete, axis=0, return_inverse=True)
        combien = rangs.max() + 1
        rangs = rangs.ravel()[np.cumsum(neuf) - 1]
    if combien > PARTS:
        return [(garde, dict.fromkeys(_lus(mat)))]
    ou, out = np.flatnonzero(garde), []
    for k in range(combien):
        f = ou[rangs == k]
        ici = np.zeros(len(garde), bool)
        ici[f] = True
        out.append((ici, rien | {n: float(v[f[0], 0]) if v.shape[1] == 1 else v[f[0]].astype(float) for n, v in lus.items()}))
    return out


def _uv(m, xy, coins, bouts):
    """La part d'image que montre chaque point, si elle suit une règle droite"""
    c = uv_de(m)
    if c is None:
        return None
    uv = _releve(m, c.uv, "vector", len(m.loops), 2)[coins].astype(float)
    P = np.c_[xy[bouts[coins]], np.ones(len(coins))]
    k, *_ = np.linalg.lstsq(P, uv, rcond=None)
    return k.T if np.abs(P @ k - uv).max() < 1e-4 else None


def _lus(mat, sorte="GEOMETRY"):
    """Les attributs de surface que lit une matière, ou ceux de la copie (INSTANCER)"""
    return {n.attribute_name for n in mat.node_tree.nodes if n.type == "ATTRIBUTE" and n.attribute_type == sorte} if mat and mat.node_tree else set()


def _images(mat):
    return bool(mat and mat.node_tree and any(n.type == "TEX_IMAGE" or n.type == "TEX_COORD" and n.outputs["UV"].is_linked for n in mat.node_tree.nodes))


def _maillage(o, m, place, sortie, copie=None):
    """Ajoute les morceaux d'une surface. place : sa matrice dans le calque ; copie : ce que valent les attributs de la copie qu'elle est"""
    nl, nf = len(m.loops), len(m.polygons)
    if not nl or not nf:
        return
    xyz = _bloc(m, "position", "vector", len(m.vertices), 3).astype(float)
    if place is not None:
        P = np.array(place)
        xyz = xyz @ P[:3, :3].T + P[:3, 3]
    bouts, debut = _bloc(m, ".corner_vert", "value", nl, t=np.int32), _releve(m, m.polygons, "loop_start", nf, t=np.int32)
    taille, rangs = np.diff(debut, append=nl), _bloc(m, "material_index", "value", nf, t=np.int32)
    face = np.repeat(np.arange(nf), taille)
    s = o.material_slots
    for r in np.unique(rangs).tolist():
        mat = s[r].material if r < len(s) and (s[r].link == "OBJECT" or r >= len(m.materials) or m.materials[r] is None) else m.materials[r] if r < len(m.materials) else None
        mat = mat.original if mat else None
        propres = {COPIE + n: (copie or {}).get(n, o.get(n, 0.0)) for n in _lus(mat, "INSTANCER")}
        for garde, vu in _valeurs(m, mat, rangs == r, bouts, debut, face):
            coins = np.flatnonzero(garde[face])
            z = xyz[bouts[coins], 2]
            if np.ptp(z) > refus.EPAISSEUR:
                raise refus.Refus("forme qui n'est pas à plat")
            tailles, points = _sans_miettes(*contours(xyz[:, :2], bouts, debut, taille, garde))
            if len(tailles):
                images, L = _images(mat), [n for n, v in vu.items() if v is None]
                uv = _uv(m, xyz[:, :2], coins, bouts) if images else None
                surface = Surface.prend(m, xyz[:, :2], garde, L) if L or images and (uv is None or place is not None) else None
                sortie.append((mat, tailles, points, float(z.mean()), uv, vu | propres, surface))
            elif np.ptp(xyz[bouts[coins], :2], axis=0).max() > MIETTE:
                raise refus.Refus("forme en volume, sans bord")
    sortie.cadres.append((xyz[bouts, :2].min(0), xyz[bouts, :2].max(0)))


class _Sortie(list):
    def __init__(self):
        super().__init__()
        self.cadres = []


def _copies(o, g, place, sortie, copie=None):
    """Les lettres et les copies, posées une par une par un effet"""
    from mathutils import Matrix
    n = g.instances_pointcloud()
    if n is None or not len(n.points):
        return
    refs, A = g.instance_references(), n.attributes
    qui, M = np.empty(len(n.points), np.int32), np.empty(len(n.points) * 16, np.float32)
    A[".reference_index"].data.foreach_get("value", qui)
    A["instance_transform"].data.foreach_get("value", M)
    porte = {a.name: v for a in A if a.name.startswith("ak") and (v := valeurs(a)) is not None}
    for i, (k, q) in enumerate(zip(qui.tolist(), M.reshape(-1, 4, 4))):
        propre = {n: float(v[i, 0]) if v.shape[1] == 1 else v[i].astype(float) for n, v in porte.items()} | (copie or {})
        x, ici = refs[k], place @ Matrix(q.tolist()).transposed()
        if isinstance(x, bpy.types.Object):
            raise refus.Refus("copies d'un autre calque")
        if x.mesh is not None:
            _maillage(o, x.mesh, ici, sortie, propre)
        if x.curves is not None:
            raise refus.Refus("copies de tracés nus")
        _copies(o, x, ici, sortie, propre)


def _nu(o, m):
    """Un tracé sans remplissage : celui d'un calque dont l'effet éteint le remplissait. Blender le remplit une région sur deux"""
    n = len(m.vertices)
    xyz = _releve(m, m.vertices, "co", n, 3)
    if np.ptp(xyz[:, 2]) > refus.EPAISSEUR:
        raise refus.Refus("forme qui n'est pas à plat")
    a = _releve(m, m.edges, "vertices", len(m.edges), 2, np.int32)
    a = a.min(1)[np.abs(a[:, 0] - a[:, 1]) == 1]        # les points d'un tracé se suivent
    fin = np.ones(n, bool)
    fin[a] = False
    fins = np.flatnonzero(fin)
    q = Morceau(o.active_material, np.diff(fins, prepend=-1).astype(np.uint32), xyz[:, :2].copy(), float(xyz[:, 2].mean()), (*xyz[:, :2].min(0).tolist(), *xyz[:, :2].max(0).tolist()), None, {})
    q.regle = 1
    return [q]


def morceaux(o, remplit=False):
    """Les morceaux de la forme évaluée, du bas vers le haut ; aucun si rien ne se remplit. remplit : un tracé nu se remplit, comme l'aurait fait l'effet éteint"""
    from mathutils import Matrix
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m, sortie = e.to_mesh(), _Sortie()
    try:
        if remplit and m is not None and not len(m.polygons) and len(m.edges):
            return _nu(o, m)
        if m is not None:
            _maillage(o, m, None, sortie)
        if o.modifiers:
            _copies(o, e.evaluated_geometry(), Matrix(), sortie)
    except refus.Refus as x:
        refus.non(str(x), o)
    finally:
        e.to_mesh_clear()
    if not sortie:
        return []
    cadre = (*np.min([c[0] for c in sortie.cadres], 0), *np.max([c[1] for c in sortie.cadres], 0))
    par = {}                                            # les lettres d'une même matière, et de même valeur, font une seule forme
    for mat, tailles, points, z, uv, vu, s in sortie:
        par.setdefault((mat, round(z, 5), signe(vu)), []).append((tailles, points, uv, vu, s))
    out = []
    for (mat, z, _v), L in sorted(par.items(), key=lambda q: q[0][1]):
        uv = L[0][2] if L[0][2] is not None and all(u[2] is not None and np.allclose(u[2], L[0][2], atol=1e-4) for u in L) else None
        out.append(Morceau(mat, np.concatenate([q[0] for q in L]), np.concatenate([q[1] for q in L]), z, cadre, uv, L[0][3]))
        out[-1].surface = Surface.ensemble([q[4] for q in L])
    return out


def signe(marques):
    """Ces valeurs, sous une forme qui se compare"""
    return tuple((n, tuple(np.ravel(v).tolist()) if v is not None else None) for n, v in sorted(marques.items()))


# ---------------------------------------------------------------- le temps de l'essai
class Montre:
    """Le temps de prendre les formes : Blender n'évalue pas un calque masqué"""

    def __init__(self, objets):
        self.caches = [o for o in objets if o.hide_viewport]

    def leve(self):
        for o in self.caches:
            o.hide_viewport = False
        if self.caches:
            bpy.context.view_layer.update()

    def rend(self):
        for o in self.caches:
            o.hide_viewport = True

    def __enter__(self):
        self.leve()

    def __exit__(self, *_a):
        self.rend()


class Eteint:
    """Les effets que le moteur prend à son compte, éteints dans la vue jusqu'à la fermeture"""

    def __init__(self):
        self.eteints = []

    def prend(self, o, noms):
        for m in o.modifiers:
            if m.name in noms and m.show_viewport:
                m.show_viewport = False
                self.eteints.append((o, m.name))

    def touche(self, o):
        """Un effet de ce calque a-t-il été éteint ?"""
        return any(x == o for x, _nom in self.eteints)

    def rend(self):
        for o, nom in self.eteints:
            m = o.modifiers.get(nom)
            if m is not None:
                m.show_viewport = True
        self.eteints.clear()
