"""Les formes d'un calque : sa surface évaluée par Blender, dont il ne reste que les contours, une forme par matière.
Les effets que le moteur dessine lui-même (flou, ombre, lueur, cache) sont éteints le temps de l'essai : seule compte la forme nette."""
import numpy as np
import bpy
from . import refus_2d as refus
from .lit_surface import Surface, uv_de, valeurs

MIETTE = 1e-4                                           # les facettes invisibles qui donnent son cadre à un calque flou ne se dessinent pas


class Morceau:
    """Ce qu'une matière remplit dans un calque. cadre : (x0, y0, x1, y1) de tout le calque ; uv : du calque à l'image (2 × 3), ou None ; marques : les attributs de surface que lit la matière"""

    surface, regle, habille = None, 0, False
    propre, tour = None, None                           # une copie a son propre repère : du calque à elle (2 × 3), et le rectangle qu'elle prend dans le calque
    # regle : 0 non nul, 1 pair-impair ; habille : une image le remplit, à refaire si son cadre change

    def __init__(self, matiere, tailles, points, z, cadre, uv, marques):
        self.matiere, self.tailles, self.points, self.z, self.cadre, self.uv, self.marques = matiere, tailles, points, z, cadre, uv, marques

    @property
    def image(self):
        """Le rectangle que couvre l'image qui le remplit"""
        return self.tour or self.cadre

    def chez(self, ou):
        """Ces points du calque, dans le repère que lit sa matière"""
        return ou if self.propre is None else ou @ self.propre[:, :2].T + self.propre[:, 2]


# ---------------------------------------------------------------- les contours
_ordres = {}                                            # surface déjà suivie → l'ordre de ses points : d'une image à l'autre, ils ne font souvent que bouger


def _aretes(xy, bouts, debut, taille):
    """Ce qui sert à suivre les contours de toute matière de cette surface"""
    suite = np.arange(1, len(bouts) + 1)
    suite[debut + taille - 1] = debut                   # le dernier coin d'une face revient au premier
    a, b = bouts, bouts[suite]
    (x, y), k = xy.T.copy(), debut.astype(np.intp)
    xa, ya = x[a], y[a]
    envers = np.add.reduceat(xa * ya[suite] - xa[suite] * ya, k) < 0
    cle = bouts.tobytes(), taille.tobytes(), envers.tobytes()
    if cle not in _ordres:
        if len(_ordres) > 200:
            _ordres.clear()
        _ordres[cle] = {}, _iles(bouts, debut, taille)
    return a, b, taille, envers, *_ordres[cle]


def contours(xy, aretes, garde):
    """Les arêtes qui ne touchent qu'une face, mises bout à bout. garde : les faces voulues → (tailles, points)"""
    a, b, taille, envers, vus, (ile_face, ile_point) = aretes
    ici = garde.tobytes()
    if ici in vus:
        tailles, ordre = vus[ici]
        return tailles, xy[ordre].astype(np.float32)
    suit = lambda g: _suit(a.astype(np.int64), b.astype(np.int64), np.repeat(g, taille), np.repeat(envers, taille)) or _faces(a, taille, g, envers)
    iles = np.zeros(ile_face.max() + 1, bool)
    iles[ile_face[garde]] = True
    if not garde.all() and (iles[ile_face] == garde).all():
        # des lettres entières : leurs contours sont ceux de toute la surface, triés. Les suivre un par un coûterait à chaque lettre qui change d'opacité
        if None not in vus:
            tailles, ordre = suit(np.ones(len(garde), bool))
            vus[None] = tailles, ordre, ile_point[ordre[np.cumsum(tailles) - tailles]] if len(tailles) else tailles
        tailles, ordre, de = vus[None]
        ici = iles[de]
        return tailles[ici], xy[ordre[np.repeat(ici, tailles)]].astype(np.float32)
    if len(vus) > 50:
        vus.clear()
    tailles, ordre = vus[ici] = suit(garde)
    return tailles, xy[ordre].astype(np.float32)


def _iles(bouts, debut, taille):
    """Les morceaux d'une surface qui ne se touchent par aucun point → (celui de chaque face, celui de chaque point)"""
    v = np.arange(bouts.max() + 1)
    while True:
        f = np.minimum.reduceat(v[bouts], debut)
        w = v.copy()
        np.minimum.at(w, bouts, np.repeat(f, taille))
        w = w[w]
        if (w == v).all():
            break
        v = w
    n, rang = np.unique(f, return_inverse=True)
    ou = np.zeros(len(v), np.intp)
    ou[n] = np.arange(len(n))
    return rang.ravel(), ou[v]


def _suit(a, b, garde, envers):
    """Toutes les faces tournent dans le même sens : deux faces l'une sur l'autre ne se retirent pas.
    Un point où deux contours se touchent peut les échanger : le remplissage non nul n'en change pas.
    None : un contour ne se referme pas. Une face presque plate dit mal dans quel sens elle tourne"""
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
                return None
            q = L.pop()
            if not L:
                del vers[p]
            p = q
            if p == depart:
                break
        tailles.append(len(ordre) - avant)
    return np.array(tailles, np.uint32), np.array(ordre, np.intp)


def _faces(bouts, taille, garde, envers):
    """Chaque face pour elle-même, toutes dans le même sens : plus long à dessiner, mais leurs bords communs s'annulent et l'image est la même"""
    fin = np.cumsum(taille)
    n = np.arange(len(bouts))
    n = np.where(np.repeat(envers, taille), np.repeat(2 * fin - taille - 1, taille) - n, n)
    return taille[garde].astype(np.uint32), bouts[n[np.repeat(garde, taille)]].astype(np.intp)


def grands(tailles, points):
    """Ceux de ces contours qui se voient → (vrai ou faux pour chacun, leur premier point)"""
    debut = (np.cumsum(tailles) - tailles).astype(np.intp)
    x, y = points.T.copy()                              # colonne par colonne : bien plus vite que les deux ensemble
    return np.maximum(*(np.maximum.reduceat(q, debut) - np.minimum.reduceat(q, debut) for q in (x, y))) > MIETTE, debut


def _sans_miettes(tailles, points):
    grand = grands(tailles, points)[0] if len(tailles) else np.ones(0, bool)
    return (tailles, points) if grand.all() else (tailles[grand], points[np.repeat(grand, tailles)])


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


class _Lu:
    """Une surface de Blender, dont chaque liste ne se lit qu'une fois"""

    def __init__(self, m):
        self.m, self.nl, self.nf, self._vus = m, len(m.loops), len(m.polygons), {}
        self.xyz = _bloc(m, "position", "vector", len(m.vertices), 3)
        self.bouts, self.debut = _bloc(m, ".corner_vert", "value", self.nl, t=np.int32), _releve(m, m.polygons, "loop_start", self.nf, t=np.int32)
        self.rangs = _bloc(m, "material_index", "value", self.nf, t=np.int32)

    def attribut(self, nom):
        """(tout ce qu'il contient, son domaine) ; (None, "") s'il n'existe pas"""
        if nom not in self._vus:
            a = self.m.attributes.get(nom)
            self._vus[nom] = (None, "") if a is None else (valeurs(a), a.domain)
        return self._vus[nom]


def _attribut(m, nom, bouts, debut, face):
    """La valeur de cet attribut sur chaque face (faces, 1 à 4), None si elle varie dans une face, ou s'il est d'une autre sorte ; 0 s'il n'existe pas"""
    v, sorte = m.attribut(nom)
    if not sorte:
        return np.zeros((len(debut), 1), np.float32)
    if v is None or sorte not in {"FACE", "CORNER", "POINT"}:
        return None
    if sorte == "FACE":
        return v
    v = v[bouts] if sorte == "POINT" else v
    un, ici = v[debut], debut[face]
    return un if all(np.abs(q - q[ici]).max() < 2e-3 for q in v.T.copy()) else None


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


_notes = None                                           # le temps de prendre les formes, aucune matière ne change : ce qui s'en lit se garde (Montre)


def _une_fois(calcule):
    def lit(mat, *quoi):
        if _notes is None or mat is None:
            return calcule(mat, *quoi)
        cle = calcule, mat.as_pointer(), *quoi
        if cle not in _notes:
            _notes[cle] = calcule(mat, *quoi)
        return _notes[cle]
    return lit


@_une_fois
def _lus(mat, sorte="GEOMETRY"):
    """Les attributs de surface que lit une matière, ou ceux de la copie (INSTANCER)"""
    return {n.attribute_name for n in mat.node_tree.nodes if n.type == "ATTRIBUTE" and n.attribute_type == sorte} if mat and mat.node_tree else set()


@_une_fois
def _images(mat):
    return bool(mat and mat.node_tree and any(n.type == "TEX_IMAGE" or n.type == "TEX_COORD" and n.outputs["UV"].is_linked for n in mat.node_tree.nodes))


@_une_fois
def _situee(mat):
    """Cette matière se place-t-elle selon l'objet qu'elle habille ? Sur une copie, Blender repart alors de la copie : chacune a son dégradé entier"""
    return bool(mat and mat.node_tree and any(n.type == "TEX_COORD" and n.object is None and n.outputs["Object"].is_linked for n in mat.node_tree.nodes))


def _propre(mat, place):
    """Le repère d'une copie (du calque à elle, sur deux lignes) ; None si sa matière n'en dépend pas"""
    if place is None or not _situee(mat):
        return None
    P = np.array(place)[:2, [0, 1, 3]]
    if np.allclose(P, np.eye(2, 3), atol=1e-6) or abs(np.linalg.det(P[:, :2])) < 1e-9:
        return None
    A = np.linalg.inv(P[:, :2])
    return tuple(np.round(np.c_[A, -A @ P[:, 2]], 6).ravel().tolist())


def _maillage(o, m, place, sortie, copie=None, lu=None):
    """Ajoute les morceaux d'une surface. place : sa matrice dans le calque ; copie : ce que valent les attributs de la copie qu'elle est"""
    lu = lu or _Lu(m)
    nl, nf = lu.nl, lu.nf
    if not nl or not nf:
        return
    xyz = lu.xyz.astype(float)
    if place is not None:
        P = np.array(place)
        xyz = xyz @ P[:3, :3].T + P[:3, 3]
    bouts, debut, rangs = lu.bouts, lu.debut, lu.rangs
    taille = np.diff(debut, append=nl)
    face = np.repeat(np.arange(nf), taille)
    aretes = _aretes(xyz[:, :2], bouts, debut, taille)
    plat = np.ptp(xyz[:, 2]) == 0                       # le cas d'un texte : la hauteur d'un seul point suffit
    s = o.material_slots
    for r in np.unique(rangs).tolist() if rangs.any() else [0]:
        mat = s[r].material if r < len(s) and (s[r].link == "OBJECT" or r >= len(m.materials) or m.materials[r] is None) else m.materials[r] if r < len(m.materials) else None
        mat = mat.original if mat else None
        propre = _propre(mat, place)
        propres = {COPIE + n: (copie or {}).get(n, o.get(n, 0.0)) for n in _lus(mat, "INSTANCER")}
        for garde, vu in _valeurs(lu, mat, rangs == r, bouts, debut, face):
            images = _images(mat)
            coins = None if plat and not images else np.flatnonzero(garde[face])
            z = xyz[:1, 2] if plat else xyz[bouts[coins], 2]
            if not plat and np.ptp(z) > refus.EPAISSEUR:
                raise refus.Refus("forme qui n'est pas à plat")
            tailles, points = _sans_miettes(*contours(xyz[:, :2], aretes, garde))
            if len(tailles):
                L = [n for n, v in vu.items() if v is None]
                uv = _uv(m, xyz[:, :2], coins, bouts) if images else None
                surface = Surface.prend(m, xyz[:, :2], garde, L) if L or images and (uv is None or place is not None) else None
                sortie.append((mat, tailles, points, float(z.mean()), uv, vu | propres, surface, propre))
            elif np.ptp(xyz[bouts[garde[face]], :2], axis=0).max() > MIETTE:
                raise refus.Refus("forme en volume, sans bord")
    x, y = xyz[bouts, 0], xyz[bouts, 1]
    sortie.cadres.append((np.array((x.min(), y.min())), np.array((x.max(), y.max()))))


class _Sortie(list):
    def __init__(self):
        super().__init__()
        self.cadres = []


_dernieres = {}                                         # calque → (sa surface telle qu'il l'avait, ses morceaux) : un texte animé redit souvent la même


def _empreinte(o, m, lu):
    """Tout ce dont dépendent les morceaux de cette surface ; None s'ils tiennent aussi à autre chose"""
    mats = [(s.link, s.material) for s in o.material_slots] + [("", x) for x in m.materials]
    if any(x and (_images(x.original) or _lus(x.original, "INSTANCER")) for _l, x in mats):
        return None
    lus = sorted(set().union(*(_lus(x.original) for _l, x in mats if x)))
    v = [lu.attribut(n)[0] for n in lus]
    return ([(l, x and x.session_uid) for l, x in mats], lus, [None if q is None else q.tobytes() for q in v], *(q.tobytes() for q in (lu.xyz, lu.bouts, lu.debut, lu.rangs)))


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
        g = e.evaluated_geometry() if o.modifiers else None
        n = g.instances_pointcloud() if g else None
        lu = _Lu(m) if m is not None and len(m.polygons) else None
        trace = _empreinte(o, m, lu) if lu and (n is None or not len(n.points)) else None
        avant = _dernieres.pop(o.session_uid, None)
        if trace and avant and avant[0] == trace:
            _dernieres[o.session_uid] = avant
            return avant[1]
        if m is not None:
            _maillage(o, m, None, sortie, lu=lu)
        if g:
            _copies(o, g, Matrix(), sortie)
    except refus.Refus as x:
        refus.non(str(x), o)
    finally:
        e.to_mesh_clear()
    if not sortie:
        return []
    cadre = (*np.min([c[0] for c in sortie.cadres], 0), *np.max([c[1] for c in sortie.cadres], 0))
    par = {}                                            # les lettres d'une même matière, et de même valeur, font une seule forme
    for mat, tailles, points, z, uv, vu, s, propre in sortie:
        par.setdefault((mat, round(z, 5), signe(vu), propre), []).append((tailles, points, uv, vu, s))
    out = []
    if sum(k[3] is not None for k in par) > PARTS:
        refus.non("trop de copies, chacune avec son dégradé", o)
    for (mat, z, _v, propre), L in sorted(par.items(), key=lambda q: q[0][1]):
        uv = L[0][2] if L[0][2] is not None and all(u[2] is not None and np.allclose(u[2], L[0][2], atol=1e-4) for u in L) else None
        out.append(Morceau(mat, np.concatenate([q[0] for q in L]), np.concatenate([q[1] for q in L]), z, cadre, uv, L[0][3]))
        out[-1].surface = Surface.ensemble([q[4] for q in L])
        if propre:
            out[-1].propre, p = np.reshape(propre, (2, 3)), out[-1].points
            out[-1].tour = *p.min(0).tolist(), *p.max(0).tolist()
    if trace:
        if len(_dernieres) > 500:
            _dernieres.clear()
        _dernieres[o.session_uid] = trace, out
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
        global _notes
        self.leve()
        _notes = {}

    def __exit__(self, *_a):
        global _notes
        _notes = None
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
