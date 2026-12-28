"""Lire une compo de Nemo Kit et la dire dans les mots du contrat (CONTRAT.md).
ouvre(scene) trie les calques et prend leurs formes une fois ; image() ne relit ensuite que ce qui bouge."""
import numpy as np
import bpy
try:
    from . import refus
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus

CALQUE = np.dtype([("forme", "<u4"), ("mode", "<u4"), ("opacite", "<f4"), ("couleur", "<f4", 3), ("matrice", "<f4", 6)])
assert CALQUE.itemsize == 48


# ---------------------------------------------------------------- les formes
def contours(m):
    """Les contours d'une surface : ses arêtes qui ne touchent qu'une face, mises bout à bout dans le sens de cette face.
    → (tailles, points), None sans surface. Un point où deux contours se touchent peut les échanger : le remplissage non nul n'en change pas"""
    n = len(m.loops)
    if not n or not len(m.polygons):
        return None
    bouts, debut, taille = np.empty(n, np.int32), np.empty(len(m.polygons), np.int32), np.empty(len(m.polygons), np.int32)
    m.loops.foreach_get("vertex_index", bouts)
    m.polygons.foreach_get("loop_start", debut)
    m.polygons.foreach_get("loop_total", taille)
    suite = np.arange(1, n + 1)
    suite[debut + taille - 1] = debut                   # le dernier coin d'une face revient au premier
    a, b = bouts.astype(np.int64), bouts[suite].astype(np.int64)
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
    if not tailles:
        raise refus.Refus("forme en volume, sans bord")
    xyz = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", xyz)
    xyz = xyz.reshape(-1, 3)
    if np.ptp(xyz[bouts, 2]) > refus.EPAISSEUR:
        raise refus.Refus("forme qui n'est pas à plat")
    return np.array(tailles, np.uint32), np.ascontiguousarray(xyz[ordre, :2])


def _forme(o):
    """(tailles, points, hauteur, rang de la matière) de la forme évaluée, ou None si rien ne se remplit"""
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = e.to_mesh()
    try:
        c = contours(m) if m is not None else None
        if c is None:
            return None
        rangs = {p.material_index for p in m.polygons} if len(o.material_slots) > 1 else {0}
        if len(rangs) > 1:
            raise refus.Refus("plusieurs matières dans le même calque")
        return *c, float(m.vertices[m.loops[0].vertex_index].co.z), rangs.pop()
    except refus.Refus as x:
        refus.non(str(x), o)
    finally:
        e.to_mesh_clear()


class Montre:
    """Le temps de prendre les formes : Blender n'évalue pas un calque masqué"""

    def __init__(self, objets):
        self.caches = [o for o in objets if o.hide_viewport]

    def __enter__(self):
        for o in self.caches:
            o.hide_viewport = False
        bpy.context.view_layer.update()

    def __exit__(self, *_a):
        for o in self.caches:
            o.hide_viewport = True


# ---------------------------------------------------------------- la compo
class Compo:
    """Une compo prête à être dessinée. formes : [(numéro, tailles, points)] à envoyer une fois ; fond : (r, v, b, a) linéaire"""

    def __init__(self, scene):
        self.scene, r = scene, scene.render
        ordre = refus.kit("fusion_ordre")
        self._monde = ordre.world
        refus.compo(scene)
        objets = [o for o in ordre.drawn(scene, lambda o: True) if o.type != "EMPTY" or o.instance_type != "NONE"]
        refus.pile(scene, objets)
        self.decor = refus.kit("decor_marques").du(scene)        # le calque qui montre une scène 3D (tranches_3d.py)
        objets = [o for o in objets if o != self.decor]
        objets.sort(key=ordre.level)
        self.largeur, self.hauteur = r.resolution_x, r.resolution_y
        self.fond = (*refus.kit("comp").get_background(scene), 0.0 if r.film_transparent else 1.0)
        self.formes, self.objets = [], []
        self._lit = []                                  # par calque : (opacité, prise de couleur), relues si elles bougent
        self._bouge_o, self._bouge_c, fixes, deja = [], [], [], {}
        for o in objets:
            refus.calque(scene, o)
        with Montre(objets):
            for o in objets:
                self._ajoute(o, fixes, deja, refus.kit("fusion_modes").ORDER, ordre.special(o) or "NORMAL")
        n = len(self.objets)
        self.tout, self.calques = np.zeros(n, CALQUE), np.zeros(n, CALQUE)
        self._z = np.array([f[2] for f in fixes], np.float64)
        for i, (forme, mode, _z) in enumerate(fixes):
            self.tout[i]["forme"], self.tout[i]["mode"] = forme, mode
            self._opacite(i)
            self._couleur(i)
        self._places()
        self._cadre(self._oeil())
        self._camera_fixe = self.decor is None and not self._remue(scene.camera)

    def _ajoute(self, o, fixes, deja, modes, mode):
        cle = o.data.session_uid                        # des calques qui partagent la même forme ne l'envoient qu'une fois
        if cle not in deja:
            deja[cle] = f = _forme(o)
            if f:
                self.formes.append((len(self.formes), f[0], f[1]))
                deja[cle] = (len(self.formes) - 1, f[2], f[3])
        if not deja[cle]:
            return                                      # un tracé sans fond : il ne se dessine pas
        numero, z, rang = deja[cle]
        m = o.material_slots[rang].material if len(o.material_slots) > rang else None
        couleur, alpha = refus.matiere(o, m)
        i = len(self.objets)
        self.objets.append(o)
        self._lit.append((refus.opacite(o, alpha), couleur))
        fixes.append((numero, modes.index(mode), z))
        anime = bool(refus.courbes(m.node_tree) or refus.courbes(m))
        if anime or refus.courbes(o):
            self._bouge_o.append(i)
        if anime:
            self._bouge_c.append(i)

    @staticmethod
    def _remue(o):
        """Cet objet peut-il changer de place d'une image à l'autre ?"""
        while o is not None:
            if refus.courbes(o) or o.constraints or o.ak_orient:
                return True
            o = o.parent
        return False

    def _places(self):
        """Où sont nos calques dans la liste de la compo : Blender donne alors toutes les matrices d'un seul coup"""
        ici = {o: i for i, o in enumerate(self.scene.objects)}
        self._combien = len(ici)
        self._rangs = np.array([ici[o] for o in self.objets], np.intp)
        self._matrices = np.empty(self._combien * 16, np.float32)
        self._caches, self._voiles = np.empty(self._combien, bool), np.empty(self._combien, bool)

    def _oeil(self):
        """La place de la caméra, prise au calcul de Blender : l'objet garde parfois l'ancienne quand la compo vient d'arriver à l'écran"""
        return self.scene.camera.evaluated_get(bpy.context.view_layer.depsgraph).matrix_world

    def _cadre(self, camera):
        """Du monde de Blender aux pixels de l'image, y vers le bas. Une caméra en perspective suit celle de la scène 3D : Blender donne son objectif"""
        c = self.scene.camera
        self._vue = np.array(camera.inverted(), np.float64)
        l, h = self.largeur, self.hauteur
        if c.data.type == "ORTHO" and self.decor is None:
            k = max(l, h) / c.data.ortho_scale
            self._objectif = np.array([[k, 0, 0, l / 2], [0, -k, 0, h / 2], [0, 0, 0, 1]], np.float64)
            return
        dg = bpy.context.view_layer.depsgraph
        P = np.array(c.evaluated_get(dg).calc_matrix_camera(dg, x=l, y=h), np.float64)[[0, 1, 3]]
        self._objectif = np.array([[l / 2, 0, l / 2], [0, -h / 2, h / 2], [0, 0, 1]], np.float64) @ P

    def _opacite(self, i):
        self.tout["opacite"][i] = min(1.0, max(0.0, self._lit[i][0]()))

    def _couleur(self, i):
        self.tout["couleur"][i] = tuple(self._lit[i][1].default_value)[:3]

    def image(self):
        """Les calques de l'image courante, du bas vers le haut. Le tableau rendu resservira à l'image suivante"""
        O = self.scene.objects
        if len(O) != self._combien:
            raise refus.Refus("la compo a changé : l'ouvrir de nouveau")
        O.foreach_get("matrix_world", self._matrices)
        O.foreach_get("hide_render", self._caches)
        O.foreach_get("hide_viewport", self._voiles)
        if not self._camera_fixe:
            self._cadre(self._oeil())
        M = self._matrices.reshape(-1, 4, 4)[self._rangs].transpose(0, 2, 1).astype(np.float64)      # Blender range par colonnes
        cache, voile = self._caches[self._rangs], self._voiles[self._rangs]
        for i in np.flatnonzero(voile & ~cache):        # masqué dans la vue seulement : Blender n'a pas recalculé sa place
            M[i] = np.array(self._monde(self.objets[i]))
        for i in self._bouge_o:
            self._opacite(i)
        for i in self._bouge_c:
            self._couleur(i)
        V = self._vue @ M
        vu = ~cache & (self.tout["opacite"] > 0)
        if (np.abs(V[vu, 2, :2]) > 1e-5).any():
            raise refus.Refus("un calque penche : il n'est plus à plat")
        z = V[vu, 2, 3] + V[vu, 2, 2] * self._z[vu]
        if (np.diff(z) < 1e-6).any():
            raise refus.Refus("deux calques sont à la même hauteur, ou ont changé d'ordre")
        self.hauteurs = M[vu, 2, 3] + M[vu, 2, 2] * self._z[vu]
        V[:, :, 3] += V[:, :, 2] * self._z[:, None]     # le plan du calque
        E = self._objectif @ V[:, :, [0, 1, 3]]         # bien en face, l'éloignement est le même partout sur un calque
        if (E[vu, 2, 2] <= 0).any():
            raise refus.Refus("un calque est derrière la caméra")
        E = E[:, :2] / np.where(E[:, 2:, 2:] > 0, E[:, 2:, 2:], 1.0)
        self.tout["matrice"] = E.transpose(0, 2, 1).reshape(-1, 6)
        n = int(vu.sum())
        np.compress(vu, self.tout, out=self.calques[:n])
        return self.calques[:n]


def ouvre(scene):
    """Prépare une compo. Lève Refus, avec sa raison, si l'essai ne sait pas la dessiner"""
    w = bpy.context.window_manager.windows[0]
    if w.scene != scene:
        w.scene = scene
    refus.kit("empile").sync_stack(scene)               # la hauteur de chacun, comme avant un rendu
    scene.frame_set(scene.frame_current)
    c = Compo(scene)
    c.image()                                           # un calque penché ou deux calques confondus se disent dès l'ouverture
    return c


def image(compo):
    """Le tableau des calques de l'image courante"""
    return compo.image()
