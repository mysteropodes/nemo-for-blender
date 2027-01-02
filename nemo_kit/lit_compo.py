"""Lire une compo de Nemo Kit et la dire dans les mots du contrat (CONTRAT.md).
ouvre(scene) trie les calques et prend leurs formes une fois ; image() ne relit ensuite que ce qui bouge. Ce qu'il faut envoyer au moteur (formes, images) attend dans envoie()."""
import numpy as np
import bpy
from . import lit_calculs, lit_effets, lit_formes, lit_instants, lit_lettres, lit_masques, lit_matieres, lit_perspective, lit_pile, lit_plume, lit_posees, lit_video, refus_2d as refus
from .moteur_2d import CALQUE, FERME, FLOU, LUEUR, OUVRE, PLEIN

NET = .3 / 100                                          # un flou plus court que ce tiers de pixel ne se voit pas : la forme nette suffit


class Compo:
    """Une compo prête à être dessinée ; fond : (r, v, b, a) linéaire. À fermer, ou à employer avec « with » : les effets que le moteur remplace sont éteints dans la vue en attendant"""

    def __init__(self, scene, flou=True, modeles=None):
        """modeles : dit si un modèle 3D importé se dessine à part, ou pourquoi non (modele3d_moteur.py) ; None : ces compos-là sont refusées"""
        self.scene, r = scene, scene.render
        ordre = self._ordre = refus.kit("fusion_ordre")
        refus.compo(scene, modeles is not None)
        self.hors, self._guette = (set(), ()) if flou else lit_posees.hors(scene)      # dans l'aperçu, les compos posées qui ne se voient pas ne se lisent pas
        objets = [o for o in ordre.drawn(scene, lambda o: o not in self.hors) if o.type != "EMPTY" or o.instance_type != "NONE"]
        self.modeles = [o for o in objets if modeles and refus.kit("decor_marques").modele(o)]
        for o in self.modeles:
            modeles(scene, o)
        objets = [o for o in objets if o not in self.modeles]
        caches = {x for o in objets for x in lit_masques.sources(o)}
        objets = [o for o in objets if refus.kit("caches").DRAWN not in o]
        self.decor = refus.kit("decor_marques").du(scene)        # le calque qui montre une scène 3D (tranches_3d.py)
        self.tranches, self.prise = None, 0             # qui dessine cette scène 3D, une fois le moteur ouvert ; le rang de la prise, dans une image qui en a plusieurs
        self.calques_kit = sorted((o for o in objets if o != self.decor), key=ordre.level)
        masques = refus.ranges()
        for o in self.calques_kit:
            refus.calque(scene, o, masques, lit_posees.TEMPS if not flou and o.type == "MESH" and not o.data.vertices else ())
            for x in lit_masques.sources(o):
                lit_masques.verifie(o, x)
        self.eclaires = {o for o in self.calques_kit if refus.kit("eclairage").est(o)}     # leur lumière vient du moteur 3D (modele3d_eclaires.py)
        if self.eclaires and modeles is None:
            refus.non("un calque éclairé par une lampe")
        self.largeur, self.hauteur = r.resolution_x, r.resolution_y
        self.fond = (*refus.kit("comp").get_background(scene), 0.0 if r.film_transparent else 1.0)
        self.objets, self._morceaux, self._numeros, self._attente, self._images, self._blocs = [], {}, {}, {}, [], {}
        self.pile = None                                # les dossiers d'un bloc et les calques d'effets, s'il y en a (lit_pile.py)
        self._textes = {}                               # les textes animés dont le moteur bouge lui-même les lettres (lit_lettres.py)
        self._habits = {}                               # ceux d'une couleur unie, déjà lus
        self._plumes = set()                            # les masques dont la largeur du bord se calcule ici
        self._reglee, self.peints, self._vus, self.pres = {}, {}, {}, 0.0   # {image: (habit, clarté)} ; ce que montre déjà chaque chose préparée pour un calque penché ; le plan le plus proche que voit la caméra
        self._eteint, self._leve, self._sales, self._note = lit_formes.Eteint(), lit_formes.Montre(()), set(), None
        self.instants = lit_instants.Instants(scene, flou)
        try:
            for o in self.modeles:
                self._eteint.prend(o, {m.name for m in o.modifiers})
            tous = {*self.calques_kit, *caches}
            for o in tous:
                self._eteint.prend(o, {lit_masques.CACHE, *(m.name for _i, _k, m in lit_effets.halos(o))})
            self._decoupe = {x: {o for o in self.calques_kit if x in lit_masques.sources(o)} for x in caches}
            self._vivants_caches = [x for x in caches if lit_masques.vif(x)]
            self._leve = lit_formes.Montre([x for x in self._vivants_caches if "hide_viewport" not in refus.courbes(x)])
            self._leve.leve()
            with lit_formes.Montre(tous):
                for o in tous:
                    self._releve(o)
                if self.decor is None and not self.modeles and not self.eclaires:      # une scène 3D a besoin des vraies lettres : elles y font de l'ombre
                    self._textes = lit_lettres.prends([o for o in self.calques_kit if o not in caches])
            self._vivants = [o for o in self.calques_kit if refus.courbes(o.data) or any(m.show_viewport for m in o.modifiers)]
            self._dormaient = set()
            self._monte()
            plan = lit_pile.plan(self, objets)
            if plan and self.modeles:
                refus.non("un modèle 3D avec un calque d'effets, ou un dossier d'un bloc")
            self.pile = lit_pile.Pile(self, plan) if plan else None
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
        for x in self._textes.values():
            x.ferme()
        self._textes = {}
        self._eteint.rend()
        self._leve.rend()
        if self.pile:
            self.pile.ferme()
        self.instants.ferme()
        lit_video.ferme()
        lit_matieres.oublie()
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
        L, avant = self._textes[o].morceaux() if o in self._textes else lit_formes.morceaux(o, self._eteint.touche(o)), self._morceaux.get(cle, [])
        if L is avant:                                  # la même surface que la fois d'avant
            self._morceaux[o] = L
            return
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

    def habit(self, o, q, adouci):
        """L'habit d'un morceau. Une couleur unie se relit telle quelle tant que ses marques ne changent pas : un texte animé redonne les mêmes à chaque image"""
        cle = o, q.matiere, lit_formes.signe(q.marques), adouci
        h = self._habits.get(cle)
        if h is None:
            h = lit_matieres.Habit(o, q, None, adouci)
            if not h.peint:
                if len(self._habits) > 2000:
                    self._habits.clear()
                self._habits[cle] = h
        h.morceau = q
        return h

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
        self.attends(n, (l, h), ("forme", [4], [(0, 0), (l, 0), (l, h), (0, h)]))
        return n

    def cadre(self, m, numero):
        """Le rectangle d'une forme, dans son repère, qu'elle soit déjà partie au moteur ou non. None si on ne sait pas"""
        q = self._attente.get(numero)
        if q is None:
            return m.cadres.get(numero)
        p = np.asarray(q[2], np.float32).reshape(-1, 2)
        return (*p.min(0), *p.max(0)) if len(p) else (0, 0, 0, 0)

    def attends(self, n, cle, quoi):
        """Met ceci dans ce qui part au moteur, sauf s'il l'a déjà. cle : de quoi le reconnaître ; None s'il faut le refaire"""
        if cle is None or self._vus.get(n) != cle:
            self._vus[n], self._attente[n] = cle, quoi

    def plume(self, o, q):
        """La même forme, avec la largeur de son bord progressif à chaque point"""
        self._plumes.add(o)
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

    def peins(self, o, q, habit, clarte=False, qui=None):
        """Le numéro de l'image qui remplit ce morceau ; refaite à chaque image si ses réglages sont animés"""
        q.habille = True
        n = self._numero(("image", q.numero, o.session_uid, clarte))
        self.peints[n] = habit, clarte
        vif = bool(habit.lus() & refus.courbes(o) or habit.anime or habit.flou)
        if habit.calcul(clarte):                        # la carte s'en charge, une fois connue sa taille à l'écran
            self._images.append([n, habit, clarte, None, vif, self.place(o, o) if qui is None else qui, self._pour])
            return n
        avant, self._attente[n] = habit.empreinte(), ("image", *habit.image(clarte))
        if vif:
            self._images.append([n, habit, clarte, avant, vif, None, self._pour])
        return n

    def images_de(self, numeros):
        return [q for q in self._images if q[0] in numeros]

    def prepare(self, q, points):
        """Fait calculer cette image si elle n'est plus la bonne. points : de l'écran, pour une unité du calque"""
        n, habit, clarte, avant, vif, _qui, _pour = q
        c = habit.calcul(clarte)
        if c:
            if c.regle(points) or vif or avant is None:
                q[3], etapes = c.etapes(self, n)
                if q[3] != avant or avant is None or self._reglee.get(n) != c.palier:
                    self._attente[n], self._reglee[n] = etapes, c.palier
            return
        q[3] = habit.empreinte()
        if q[3] is None or q[3] != avant:               # une vidéo plus lente que la compo montre deux fois la même image
            self._attente[n] = "image", *habit.image(clarte)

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
        self._sales.update(self._vivants_caches, (o for o in self._textes if not o.hide_viewport))
        if not self._sales:
            return
        allure = lambda o: [(q.matiere, q.z, q.uv is None, lit_formes.signe(q.marques), q.propre is None) for q in self._morceaux[o]]
        habille = lambda o: o in self._plumes or any(q.habille for q in self._morceaux[o])
        avant = {o: (allure(o), habille(o), self._morceaux[o]) for o in self._sales}
        with lit_formes.Montre(self._sales & set(self._vivants_caches)):
            for o in self._sales:
                self._releve(o)
        self._sales.clear()
        if any(bool(M) != bool(self._morceaux[o]) for o, (_L, _p, M) in avant.items()):      # un tracé vide qui se remplit, ou qui se vide : la pile n'est plus la même
            return self._monte()
        change = {o for o, (L, peint, M) in avant.items() if peint or self._morceaux[o] is not M and (allure(o) != L or len(L) > 1)}
        change = {o for x in change for o in (x, *self._decoupe.get(x, ())) if o in self._blocs}
        if change:
            self._monte(change)

    # ---------------------------------------------------------------- les lignes
    def _bloc(self, o):
        """Les lignes d'un calque, avec son mode de fusion, ses masques et ses caches"""
        self._pour, self._images = o, [i for i in self._images if i[6] is not o]      # un même cache peut servir à plusieurs calques
        q = lit_effets.lignes(self, o, self._morceaux[o], lambda: self.silhouette(o))
        for x in q:
            x.qui = self.place(o, o) if x.qui is o else x.qui
        mode = refus.mode(self._ordre.special(o))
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
        self._dehors = np.array([ici[o] for o in self._guette], np.intp)
        self._caches, self._voiles = np.empty(self._combien, bool), np.empty(self._combien, bool)
        self._cadre(self._oeil())
        self._camera_fixe = self.decor is None and not self.instants.large and not self._remue(self.scene.camera) and not refus.courbes(self.scene.camera.data)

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
        dg = bpy.context.view_layer.depsgraph
        e = c.evaluated_get(dg)
        self._vue = lit_instants.ecarte(np.array(camera.inverted(), np.float64), *self.instants.objectif(e))
        l, h = self.largeur, self.hauteur
        if c.data.type == "ORTHO" and self.decor is None:
            k = max(l, h) / c.data.ortho_scale
            self._objectif, self.pres = np.array([[k, 0, 0, l / 2], [0, -k, 0, h / 2], [0, 0, 0, 1]], np.float64), 1e-6
            return
        self.pres = c.data.clip_start
        P = np.array(e.calc_matrix_camera(dg, x=l, y=h), np.float64)[[0, 1, 3]]
        self._objectif = np.array([[l / 2, 0, l / 2], [0, -h / 2, h / 2], [0, 0, 1]], np.float64) @ P

    def _monde(self, x):
        """La place d'un objet masqué dans la vue : Blender ne l'a pas recalculée"""
        return refus.kit("masques").where(x) if refus.kit("caches").DRAWN in x else self._ordre.world(x)

    # ---------------------------------------------------------------- une image
    def _poses(self):
        """→ (du plan de chaque place à l'écran, et au monde ; visibles ; calques visibles, du plus loin au plus près). Lève Refus si deux se confondent"""
        O = self.scene.objects
        if len(O) != self._combien:
            raise refus.Refus("la compo a changé : l'ouvrir de nouveau")
        O.foreach_get("matrix_world", self._matrices)
        O.foreach_get("hide_render", self._caches)
        O.foreach_get("hide_viewport", self._voiles)
        if not self._caches[self._dehors].all():
            raise refus.Ailleurs("une autre compo posée se montre")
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
        V[np.abs(V[:, 2, :2]).max(1) < 1e-5, 2, :2] = 0
        penche = V[:, 2, :2].any(1)
        droit = not penche[vu].any()
        z = (V[:, 2, 3] + V[:, 2, 2] * self._z if droit else V[:, 2, 3])[:n]
        rang = np.flatnonzero(vu[:n])
        rang = rang[np.argsort(z[rang], kind="stable")]
        if (np.diff(z[rang]) < 1e-6).any():
            raise refus.Refus("deux calques sont à la même hauteur")
        if not droit:
            q = {self._maitres[i] for i, _d in self._decale} if self.decor is None else ()
            lit_perspective.verifie(self.objets, [self.objets[j] for j in q if vu[j] and penche[j]])
        self._niveaux = M[:n, 2, 3] + M[:n, 2, 2] * self._z[:n]
        V[:, :, 3] += V[:, :, 2] * self._z[:, None]     # le plan du calque
        V[n:, 2] = V[self._dessus[n:], 2]
        K = V[:, :3][:, :, [0, 1, 3]]
        for i in np.flatnonzero(vu[n:] & (penche[n:] | penche[self._dessus[n:]])) + n:
            O = V[self._dessus[i]]
            X = self._vue @ M[i]
            K[i] = lit_perspective.plan_du_cache(O, X)[:3]
        return self._objectif @ np.concatenate([K, np.broadcast_to([[[0.0, 0.0, 1.0]]], (len(K), 1, 3))], 1), K, vu, rang

    def image(self):
        """Ce que le moteur dessine pour l'image courante, du bas vers le haut. Le tableau rendu resservira à l'image suivante"""
        if self.tranches:
            self.tranches.avance()
        q = self._calques()
        if self.tranches:
            q = self.tranches.couleurs(q if self.pile else self.tranches.mele(q, self.hauteurs))
        return q

    def _calques(self):
        """Les calques, sans la scène 3D quand rien ne se compose d'un bloc"""
        self._rafraichit()
        for i, x in self._vifs:
            self._lit(i, x)
        E, K, vu, rang = self._poses()
        n = len(self.objets)
        H, fuit = E, lit_perspective.biais(E) & vu
        rang = rang[fuit[rang] | (E[rang, 2, 2] > self.pres)]    # le reste est derrière la caméra
        E = E[:, :2] / np.where(E[:, 2:, 2:] > 0, E[:, 2:, 2:], 1.0)      # bien en face, l'éloignement est le même partout sur un calque
        E = np.concatenate([E, np.eye(2, 3)[None]])     # la dernière place : l'image elle-même
        points = np.linalg.norm(E[:, :, :2], axis=1).max(1)
        calculs = []
        for q in self._images:
            if q[5] is None or vu[q[5]] and not (fuit[q[5]] or fuit[self._dessus[q[5]]]):      # un calque caché attend, un calque penché s'y prend autrement
                self.prepare(q, points[q[5]] if q[5] is not None else 0)
                if c := q[1].calcul(q[2]):
                    calculs.append((c, q[5]))
        self.surface = lit_calculs.tient(calculs, points)
        A = E[self._qui]
        for i, d in self._decale:
            A[i, :, 2] += A[i, :, :2] @ d()
        self.tout["matrice"] = A.transpose(0, 2, 1).reshape(-1, 6)
        if self.pile:
            return self._par_blocs(rang, fuit, H, K)
        if fuit[:n].any():
            debut = np.searchsorted(self._maitres, np.arange(n + 1))
            L = [(j, np.arange(debut[j], debut[j + 1])) for j in rang.tolist()]
            L = [(j, lit_perspective.penche(self, self.objets[j], q, H, K) if fuit[j] else self.tout[q]) for j, q in L]
            self.porteurs = np.repeat(np.array([j for j, _q in L], np.intp), [len(q) for _j, q in L])
            self.hauteurs = self._niveaux[self.porteurs]
            return np.concatenate([q for _j, q in L]) if L else self.calques[:0]
        if len(rang) == n and (np.diff(rang) > 0).all():
            ordre = slice(None)
        else:
            place = np.full(n, n)
            place[rang] = np.arange(len(rang))
            ordre = np.argsort(place[self._maitres], kind="stable")[:int((place[self._maitres] < n).sum())]
        self.porteurs = self._maitres[ordre]            # à quel calque est chaque ligne
        self.hauteurs = self._niveaux[self.porteurs]
        q = self.tout[ordre]
        self.calques[:len(q)] = q
        return self.calques[:len(q)]

    def niveau(self, o):
        return next((q.z for q in self._morceaux[o]), 0.0)

    def hauteur_de(self, j):
        """De combien la surface de ce calque est devant son origine, dans son repère"""
        return self._z[j]

    def _par_blocs(self, rang, fuit, H, K):
        """L'image d'une compo qui a des dossiers d'un bloc ou des calques d'effets"""
        debut = np.searchsorted(self._maitres, np.arange(len(self.objets) + 1))
        rangs = {self.objets[j]: (n, j) for n, j in enumerate(rang.tolist())}

        def lignes(o):
            n, j = rangs.get(o, (-1, None))
            if j is None:
                return self.calques[:0], 0.0, n
            q = np.arange(debut[j], debut[j + 1])
            return lit_perspective.penche(self, o, q, H, K) if fuit[j] else self.tout[q], self._niveaux[j], n
        return self.pile.monte(lignes)

    def attend(self):
        """Reste-t-il des formes ou des images à envoyer ?"""
        return bool(self._attente) or self.tranches is not None and self.tranches.temps["passages"] > 0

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


def ouvre(scene, flou=True, modeles=None):
    """Prépare une compo. flou : avec son flou de mouvement ; la vue, elle, le montre net. Lève Refus, avec sa raison, si l'essai ne sait pas la dessiner"""
    w = bpy.context.window_manager.windows[0]
    if w.scene != scene:
        w.scene = scene
    refus.kit("empile").sync_stack(scene)               # la hauteur de chacun, comme avant un rendu
    scene.frame_set(scene.frame_current)
    lit_matieres.oublie()
    lit_formes._dernieres.clear()
    lit_posees.oublie()
    c = Compo(scene, flou, modeles)
    try:
        c.image()                                       # un calque penché ou deux calques confondus se disent dès l'ouverture
    except BaseException:
        c.ferme()
        raise
    return c


def image(compo):
    """Le tableau des calques de l'image courante"""
    return compo.image()
