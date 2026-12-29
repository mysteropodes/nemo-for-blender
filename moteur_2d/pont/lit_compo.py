"""Lire une compo de Nemo Kit et la dire dans les mots du contrat (CONTRAT.md).
ouvre(scene) trie les calques et prend leurs formes une fois ; image() ne relit ensuite que ce qui bouge. Ce qu'il faut envoyer au moteur (formes, images) attend dans envoie()."""
import numpy as np
import bpy
try:
    from . import lit_effets, lit_formes, lit_instants, lit_masques, lit_plume, lit_video, refus
    from .moteur import CALQUE, FERME, FLOU, LUEUR, OUVRE, PLEIN
except ImportError:                                     # lancé par un script, hors d'un paquet
    import lit_effets
    import lit_formes
    import lit_instants
    import lit_masques
    import lit_plume
    import lit_video
    import refus
    from moteur import CALQUE, FERME, FLOU, LUEUR, OUVRE, PLEIN

NET = .3 / 100                                          # un flou plus court que ce tiers de pixel ne se voit pas : la forme nette suffit


class Compo:
    """Une compo prête à être dessinée ; fond : (r, v, b, a) linéaire. À fermer, ou à employer avec « with » : les effets que le moteur remplace sont éteints dans la vue en attendant"""

    def __init__(self, scene):
        self.scene, r = scene, scene.render
        ordre = self._ordre = refus.kit("fusion_ordre")
        refus.compo(scene)
        objets = [o for o in ordre.drawn(scene, lambda o: True) if o.type != "EMPTY" or o.instance_type != "NONE"]
        caches = {x for o in objets for x in lit_masques.sources(o)}
        objets = [o for o in objets if refus.kit("caches").DRAWN not in o]
        refus.pile(scene, objets)
        self.decor = refus.kit("decor_marques").du(scene)        # le calque qui montre une scène 3D (tranches_3d.py)
        self.calques_kit = sorted((o for o in objets if o != self.decor), key=ordre.level)
        for o in self.calques_kit:
            refus.calque(scene, o)
            for x in lit_masques.sources(o):
                lit_masques.verifie(o, x)
        self.largeur, self.hauteur = r.resolution_x, r.resolution_y
        self.fond = (*refus.kit("comp").get_background(scene), 0.0 if r.film_transparent else 1.0)
        self.objets, self._morceaux, self._numeros, self._attente, self._images, self._blocs = [], {}, {}, {}, [], {}
        self._eteint, self._sales, self._note = lit_formes.Eteint(), set(), None
        self.instants = lit_instants.Instants(scene)
        try:
            tous = {*self.calques_kit, *caches}
            for o in tous:
                self._eteint.prend(o, {lit_masques.CACHE, *(m.name for _i, _k, m in lit_effets.halos(o))})
            with lit_formes.Montre(tous):
                for o in tous:
                    self._releve(o)
            self._vivants = [o for o in self.calques_kit if refus.courbes(o.data) or any(m.show_viewport for m in o.modifiers)]
            self._dormaient = set()
            self._monte()
            bpy.app.handlers.frame_change_post.append(self._ecoute)
            self._note = self._ecoute
        except BaseException:
            self.ferme()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        self.ferme()

    def ferme(self):
        self._eteint.rend()
        self.instants.ferme()
        lit_video.ferme()
        if self._note:
            bpy.app.handlers.frame_change_post.remove(self._note)
            self._note = None

    # ---------------------------------------------------------------- les formes
    def _numero(self, cle):
        """Le numéro d'une forme ou d'une image : le même pour la même chose"""
        return self._numeros.setdefault(cle, len(self._numeros) + 1)

    def _releve(self, o):
        """Prend la forme d'un calque. Des calques qui partagent la même, sans effet, ne l'envoient qu'une fois"""
        seul = bool(o.modifiers) or bool(refus.courbes(o.data))
        cle = o.session_uid if seul else -o.data.session_uid - 1
        nus = [(s.link, s.material) for s in o.material_slots if s.link == "OBJECT"]
        if not seul and not nus and cle in self._morceaux:
            self._morceaux[o] = self._morceaux[cle]
            return
        L, avant = lit_formes.morceaux(o, self._eteint.touche(o)), self._morceaux.get(cle, [])
        for n, q in enumerate(L):
            q.numero = self._numero(("forme", cle, n))
            if n >= len(avant) or not np.array_equal(q.points, avant[n].points) or not np.array_equal(q.tailles, avant[n].tailles):
                self._attente[q.numero] = "forme", q.tailles, q.points, q.regle
        self._morceaux[o] = self._morceaux[cle] = L

    def formes_de(self, o):
        return self._morceaux[o]

    def points(self):
        """Combien de points dessinent la compo"""
        return sum(len(q.points) for L in {id(L): L for L in self._morceaux.values()}.values() for q in L)

    def silhouette(self, o):
        """Toutes les matières d'un calque en une seule forme : d'elle partent les ombres"""
        L = self._morceaux[o]
        if len(L) == 1:
            return L[0].numero
        n = self._numero(("silhouette", o.session_uid))
        self._attente[n] = "forme", np.concatenate([q.tailles for q in L]), np.concatenate([q.points for q in L])
        return n

    def ecran(self):
        """Un rectangle qui couvre l'image"""
        n = self._numero("écran")
        l, h = self.largeur, self.hauteur
        self._attente[n] = "forme", [4], [(0, 0), (l, 0), (l, h), (0, h)]
        return n

    def plume(self, o, q):
        """La même forme, avec la largeur de son bord progressif à chaque point"""
        n = self._numero(("plume", q.numero))
        self._attente[n] = "forme", *lit_plume.garnit(o, q)
        return n

    def aplat(self, q):
        """Un rectangle bien plus grand que ce morceau : un flou y découpe sa couleur"""
        x0, y0, x1, y1 = q.cadre
        l = x1 - x0 + y1 - y0
        n = self._numero(("aplat", q.numero))
        self._attente[n] = "forme", [4], [(x0 - l, y0 - l), (x1 + l, y0 - l), (x1 + l, y1 + l), (x0 - l, y1 + l)]
        return n

    def peins(self, o, q, habit, clarte=False):
        """Le numéro de l'image qui remplit ce morceau ; refaite à chaque image si ses réglages sont animés"""
        q.habille = True
        n = self._numero(("image", q.numero, o.session_uid, clarte))
        c = habit.calcul(clarte)
        if c:
            avant, self._attente[n] = c.etapes(self, n)
        else:
            avant, self._attente[n] = habit.empreinte(), ("image", *habit.image(clarte))
        if habit.lus() & refus.courbes(o) or habit.anime or habit.flou:
            self._images.append([n, habit, clarte, avant])
        return n

    def place(self, x, o):
        """Le rang de la place d'un cache, lu à la hauteur du calque qu'il découpe"""
        return self._places_de.setdefault((x, o), len(self._places_de))

    def _ecoute(self, scene, dg):
        """Blender dit ce qu'il vient de recalculer : la forme d'un calque a pu changer si ses données changent, ou s'il lui reste un effet"""
        if scene != self.scene:
            return
        vus = {u.id.original for u in dg.updates if u.is_updated_geometry}
        self._sales |= {o for o in self.calques_kit if o in vus and (o.data in vus or any(m.show_viewport for m in o.modifiers))}

    def _rafraichit(self):
        """Reprend les formes qui viennent de changer, et les lignes des calques qui n'ont plus les mêmes morceaux.
        Blender ne calcule pas un calque masqué : le sien attend qu'il se montre"""
        dort = {o for o in self._vivants if o.hide_viewport}
        self._sales |= self._dormaient - dort
        self._sales -= dort
        self._dormaient = dort
        if not self._sales:
            return
        allure = lambda o: [(q.matiere, q.z, q.uv is None, lit_formes.signe(q.marques)) for q in self._morceaux[o]]
        avant = {o: allure(o) for o in self._sales}
        for o in self._sales:
            self._releve(o)
        self._sales.clear()
        change = {o for o, L in avant.items() if allure(o) != L or len(L) > 1 or any(q.habille for q in self._morceaux[o])}
        if change:
            self._monte(change)

    # ---------------------------------------------------------------- les lignes
    def _bloc(self, o):
        """Les lignes d'un calque, avec son mode de fusion, ses masques et ses caches"""
        self._images = [i for i in self._images if i[1].o not in {o, *lit_masques.sources(o)}]
        q = lit_effets.lignes(self, o, self._morceaux[o], lambda: self.silhouette(o))
        for x in q:
            x.qui = self.place(o, o) if x.qui is o else x.qui
        mode = refus.kit("fusion_modes").ORDER.index(self._ordre.special(o) or "NORMAL")
        if refus.kit("caches").live(o):
            q = lit_masques.enveloppe(self, o, q)
            q[0].mode = mode
        elif mode and len(q) == 1:
            q[0].mode = mode
        elif mode:
            q = [lit_effets.ouvre(mode), *q, lit_effets.ferme()]
        return q

    def _monte(self, change=None):
        """Les lignes de toute la compo, du bas vers le haut. change : les seuls calques à refaire"""
        dessus = [o for o in self.calques_kit if self._morceaux[o]]            # un tracé sans fond ne se dessine pas
        if change is None or dessus != self.objets:
            self.objets, self._images, self._places_de, self._blocs, change = dessus, [], {}, {}, dessus
            for o in dessus:
                self.place(o, o)
        for o in change:
            self._blocs[o] = self._bloc(o)
        L, maitres = [], []
        for i, o in enumerate(self.objets):
            L += self._blocs[o]
            maitres += [i] * len(self._blocs[o])
        self._lignes, self._maitres = L, np.array(maitres, np.intp)
        P = list(self._places_de)
        self._qui = np.array([len(P) if x.qui is None else x.qui for x in L], np.intp)
        self._z = np.array([next((q.z for q in self._morceaux[x]), 0.0) if x is o else 0.0 for x, o in P], np.float64)
        self._dessus = np.array([self.place(o, o) for _x, o in P], np.intp)     # le calque dont chaque place prend la hauteur
        n = len(L)
        self.tout, self.calques = np.zeros(n, CALQUE), np.zeros(n, CALQUE)
        self._decale, self._vifs = [], []
        for i, x in enumerate(L):
            self.tout[i]["forme"], self.tout[i]["mode"], self.tout[i]["genre"], self.tout[i]["peinture"], self.tout[i]["tendu"] = x.forme, x.mode, x.genre, x.peinture, x.tendu
            self._lit(i, x)
            if x.vif:
                self._vifs.append((i, x))
            if x.decale:
                self._decale.append((i, x.decale))
        ici = {o: i for i, o in enumerate(self.scene.objects)}
        self._combien, self._rangs, self._sujets = len(ici), np.array([ici[x] for x, _o in P], np.intp), [x for x, _o in P]
        self._matrices = np.empty(self._combien * 16, np.float32)
        self._caches, self._voiles = np.empty(self._combien, bool), np.empty(self._combien, bool)
        self._cadre(self._oeil())
        self._camera_fixe = self.decor is None and not self._remue(self.scene.camera)

    def _lit(self, i, x):
        t = self.tout
        t["opacite"][i], t["couleur"][i] = x.opacite(), x.couleur()
        if x.rayon:
            r = x.rayon()
            t["rayon"][i] = r
            court = r * .447 < NET
            t["genre"][i] = PLEIN if court and x.genre == FLOU else x.genre
            if court and x.genre == LUEUR:
                t["rayon"][i], t["opacite"][i] = NET, 0

    @staticmethod
    def _remue(o):
        """Cet objet peut-il changer de place d'une image à l'autre ?"""
        while o is not None:
            if refus.courbes(o) or o.constraints or o.ak_orient:
                return True
            o = o.parent
        return False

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

    def _monde(self, x):
        """La place d'un objet masqué dans la vue : Blender ne l'a pas recalculée"""
        return refus.kit("masques").where(x) if refus.kit("caches").DRAWN in x else self._ordre.world(x)

    # ---------------------------------------------------------------- une image
    def _poses(self):
        """→ (matrices des places dans l'œil, visibles). Lève Refus si la pile n'est plus à plat"""
        O = self.scene.objects
        if len(O) != self._combien:
            raise refus.Refus("la compo a changé : l'ouvrir de nouveau")
        O.foreach_get("matrix_world", self._matrices)
        O.foreach_get("hide_render", self._caches)
        O.foreach_get("hide_viewport", self._voiles)
        if not self._camera_fixe:
            self._cadre(self._oeil())
        M = self._matrices.reshape(-1, 4, 4)[self._rangs].transpose(0, 2, 1).astype(np.float64)      # Blender range par colonnes
        n = len(self.objets)
        cache, voile = self._caches[self._rangs], self._voiles[self._rangs]
        cache[n:] = cache[self._dessus[n:]]             # un cache est masqué, mais il sert dès que son calque se voit
        for i in np.flatnonzero(voile & ~cache):        # masqué dans la vue seulement
            M[i] = np.array(self._monde(self._sujets[i]))
        vide = np.ones(n, bool)
        vide[self._maitres[(self.tout["opacite"] > 0) & ~np.isin(self.tout["genre"], (OUVRE, FERME))]] = False
        V, vu = self._vue @ M, ~cache
        vu[:n] &= ~vide
        vu[n:] &= vu[self._dessus[n:]]
        if (np.abs(V[vu, 2, :2]) > 1e-5).any():
            raise refus.Refus("un calque penche : il n'est plus à plat")
        z = (V[:, 2, 3] + V[:, 2, 2] * self._z)[:n][vu[:n]]
        if (np.diff(z) < 1e-6).any():
            raise refus.Refus("deux calques sont à la même hauteur, ou ont changé d'ordre")
        self._niveaux = M[:n, 2, 3] + M[:n, 2, 2] * self._z[:n]
        V[:, :, 3] += V[:, :, 2] * self._z[:, None]     # le plan du calque
        V[n:, 2] = V[self._dessus[n:], 2]
        return V, vu

    def image(self):
        """Les calques de l'image courante, du bas vers le haut. Le tableau rendu resservira à l'image suivante"""
        self._rafraichit()
        for i, x in self._vifs:
            self._lit(i, x)
        for q in self._images:
            n, habit, clarte, avant = q
            c = habit.calcul(clarte)
            if c:
                q[3], etapes = c.etapes(self, n)
                if q[3] != avant:
                    self._attente[n] = etapes
                continue
            q[3] = habit.empreinte()
            if q[3] is None or q[3] != avant:           # une vidéo plus lente que la compo montre deux fois la même image
                self._attente[n] = "image", *habit.image(clarte)
        V, vu = self._poses()
        E = self._objectif @ V[:, :, [0, 1, 3]]         # bien en face, l'éloignement est le même partout sur un calque
        if (E[vu, 2, 2] <= 0).any():
            raise refus.Refus("un calque est derrière la caméra")
        E = E[:, :2] / np.where(E[:, 2:, 2:] > 0, E[:, 2:, 2:], 1.0)
        E = np.concatenate([E, np.eye(2, 3)[None]])     # la dernière place : l'image elle-même
        A = E[self._qui]
        for i, d in self._decale:
            A[i, :, 2] += A[i, :, :2] @ d()
        self.tout["matrice"] = A.transpose(0, 2, 1).reshape(-1, 6)
        garde = vu[:len(self.objets)][self._maitres]
        self.hauteurs = self._niveaux[self._maitres[garde]]
        n = int(garde.sum())
        np.compress(garde, self.tout, out=self.calques[:n])
        return self.calques[:n]

    def attend(self):
        """Reste-t-il des formes ou des images à envoyer ?"""
        return bool(self._attente)

    def _etape(self, m, sorte, numero, *quoi):
        """Un ordre de lit_calculs.py. Une image déjà envoyée à ce moteur ne repart pas"""
        if sorte != "source":
            getattr(m, sorte)(numero, *quoi)
            return
        vue, (_arbre, nom, _image), habit = quoi
        if m.sources.get(numero) != vue:
            n = next(n for n in habit.m.node_tree.nodes if n.name == nom)
            m.source(numero, habit.lecture.octets(n))
            m.sources[numero] = vue

    def envoie(self, m):
        """Donne au moteur les formes et les images qu'il n'a pas encore. → combien"""
        n = len(self._attente)
        for numero, quoi in self._attente.items():
            if isinstance(quoi, list):
                for e in quoi:
                    self._etape(m, *e)
                continue
            sorte, *quoi = quoi
            if sorte == "forme":
                m.forme(numero, *quoi)
            else:
                pixels, matrice, photo = quoi
                m.peinture(numero, pixels, matrice, droite=True, reduit=photo)
        self._attente.clear()
        return n


def ouvre(scene):
    """Prépare une compo. Lève Refus, avec sa raison, si l'essai ne sait pas la dessiner"""
    w = bpy.context.window_manager.windows[0]
    if w.scene != scene:
        w.scene = scene
    refus.kit("empile").sync_stack(scene)               # la hauteur de chacun, comme avant un rendu
    scene.frame_set(scene.frame_current)
    c = Compo(scene)
    try:
        c.image()                                       # un calque penché ou deux calques confondus se disent dès l'ouverture
    except BaseException:
        c.ferme()
        raise
    return c


def image(compo):
    """Le tableau des calques de l'image courante"""
    return compo.image()
