"""Les modèles 3D importés d'une compo, dessinés par le moteur 3D du kit pour l'aperçu (apercu_moteur.py) : là où Blender calcule chaque image seize fois, une seule passe suffit ici.
Le moteur 2D garde les calques ; les modèles lui arrivent en images transparentes, coupées à la place de chaque calque : un texte peut passer entre les deux bras d'un personnage.
L'export, lui, reste à Blender, comme toute compo où quelque chose n'est pas reconnu."""
import numpy as np
import bpy
from . import modele3d_eclaires as eclaires, modele3d_lumieres as lumieres, modele3d_pieces as pieces, place_3d, refus_2d as refus
from .reperes import TRANCHE
from .moteur_3d import EFFACE, OMBRE, PLACE, PLEIN, RECOIT, VUE

NOM = "NEMO 3D · aperçu"
PREMIER = 2_000_000                                     # numéros des images dans le moteur 2D, loin de ceux des formes et de tranches_3d.py

LUMIERES = 1000                                         # le premier numéro, parmi elles, de celles qui éclairent un calque


def accepte(scene, o):
    """Ce calque, qui montre un modèle, se dessine-t-il ici ?"""
    if o.library or o.override_library or o.get("ak_cp_de") is not None:
        refus.non("modèle lié, ou dans une compo posée", o)
    if [m.name for m in o.modifiers] != [refus.kit("modele3d_copie").NOM]:
        refus.non("un effet change sa forme", o)
    if any(actif for _i, _k, actif, _d in refus.kit("fx_pile").full(o)):
        refus.non("un effet change le modèle", o)
    if refus.kit("fusion_ordre").special(o) or refus.kit("caches").live(o) or refus.kit("fx_dosage_lu").dessinees(o):
        refus.non("un modèle fondu dans les autres calques, ou découpé", o)
    if o.instance_type != "NONE" or not (o.visible_camera and o.visible_diffuse and o.visible_glossy) or o.is_holdout or o.light_linking.receiver_collection or o.light_linking.blocker_collection:
        refus.non("un modèle vu d'une façon particulière", o)
    autres = {c for c in refus.courbes(o) if not refus.suivie(c) and c != f'["{refus.kit("matiere3d").VOILE}"]' and not c.startswith('["ak_modele3d')}
    if autres:
        refus.non(f"animation que le moteur ne suit pas ({', '.join(sorted(autres))})", o)


def _utile(points, x, y):
    """Ce morceau d'image sans ses bords vides → (lui, et où il commence). Il n'en reste rien : une image de taille nulle"""
    q = points.view(np.uint32)[..., 0]
    L = np.flatnonzero(q.any(1))
    if not len(L):
        return points[:0, :0], x, y
    a, b = int(L[0]), int(L[-1]) + 1
    C = np.flatnonzero(q[a:b].any(0))
    c, d = int(C[0]), int(C[-1]) + 1
    return points[a:b, c:d], x + c, y + a


class Modeles:
    """À ouvrir une fois la compo lue (lit_compo.py). Elle les mêle d'elle-même à ses calques jusqu'à la fermeture, comme les tranches d'une scène 3D"""

    def __init__(self, compo, m2, m3, magasin):
        self.compo, self.m, self.m3, self.magasin = compo, m2, m3, magasin
        self.temps, self.avant, self.faites, self.forts = {"passages": 0}, None, {}, {}
        s = compo.scene
        if s.eevee.use_raytracing:
            refus.non("le lancer de rayons est allumé")
        self.ambiance = lumieres.Ambiance(s)
        self.lampes = [o for o in s.objects if o.type == "LIGHT"]
        self.scene = None
        self.pieces = []
        try:
            self.scene = t = bpy.data.scenes.new(NOM)
            t[TRANCHE] = 1                              # une scène de travail : le kit n'y cache ni n'y règle rien
            t.render.fps, t.render.fps_base = s.render.fps, s.render.fps_base
            self.pieces = [pieces.Modele(o, t, magasin) for o in compo.modeles]
            bpy.app.handlers.frame_change_post.append(self._note)
            self._voit(s.frame_current_final)
            self.ombres = pieces.Ecrans(compo, magasin) if self._ombres() else None     # None : personne ne porte d'ombre
            self.eclaires = eclaires.Eclaires(compo, magasin)
            compo.tranches = self
            self.avance()
        except BaseException:
            self.ferme()
            raise

    def _ombres(self):
        """Une lampe, ou le soleil de l'ambiance, fait-elle des ombres ?"""
        s = self.compo.scene
        if not s.eevee.use_shadows or refus.kit("ombres").inutiles(s):
            return False
        return any(o.data.use_shadow for o in self.lampes) or self.ambiance.image is not None and s.world.use_sun_shadow

    def _note(self, scene, dg):
        """Blender dit quelles formes il vient de recalculer"""
        if scene == self.scene:
            change = {u.id.original for u in dg.updates if u.is_updated_geometry}
            for p in self.pieces:
                p.sale |= change

    def _voit(self, quand):
        self.scene.frame_set(int(quand), subframe=quand - int(quand))

    def prevoit(self, _prises):
        """Comme tranches_3d.py ; l'aperçu n'a qu'une prise par image"""

    # ---------------------------------------------------------------- une image
    def avance(self, quand=None):
        """Amène les modèles à l'image courante de la compo"""
        s = self.compo.scene
        self._voit(s.frame_current_final if quand is None else quand)
        self.temps["passages"] = 0
        dg = self.scene.view_layers[0].depsgraph
        self.vus = [p for p in self.pieces if not p.calque.hide_render]
        self.places, self.quoi, self.os, self.boites = [], [], [], []
        loin = self._oeil()
        sorte = EFFACE
        for p in sorted(self.vus, key=loin):            # le plus loin d'abord : à moitié effacé, un modèle laisse voir celui de derrière
            opacite = p.regle(self.m3)
            if opacite <= 0:
                continue
            objets, avant = p.objets(dg, self.m3), None
            for forme, matiere, M, os_, b, i in objets if opacite >= 1 else sorted(objets, key=lambda x: x[5]):
                if i != avant:                          # à moitié effacées, les matières d'un calque se dessinent l'une après l'autre, comme dans Blender
                    sorte, avant = sorte + 1, i
                self.boites.append(b)
                self._ajoute(forme, matiere, M, PLEIN if opacite >= 1 else sorte, p.calque.visible_shadow, opacite, os_)

    def _ajoute(self, forme, matiere, M, sorte, ombre, opacite, os_=None):
        x = np.zeros((), PLACE)
        x["matrice"], A = M.T, M[:3, :3]
        d = np.linalg.det(A)
        x["normale"][:, :3] = np.linalg.inv(A) if abs(d) > 1e-30 else np.eye(3)
        debut = 0
        if os_ is not None:                             # les morceaux d'un même maillage ont les mêmes os
            if not any(q is os_ for q, _n in self.os):
                self.os.append((os_, sum(len(q) for q, _n in self.os)))
            debut = next(n for q, n in self.os if q is os_)
        x["os"], x["opacite"] = (debut, os_ is not None, d < 0), opacite
        self.places.append(x)
        self.quoi.append((forme, matiere, sorte, bool(ombre)))

    def _oeil(self):
        M = np.array(self.compo._oeil())
        return lambda p: float((np.array(p.calque.matrix_world)[:3, 3] - M[:3, 3]) @ M[:3, 2])

    def _vue(self):
        """La caméra de la compo, comme la voit Blender, et ce qui vient de l'ambiance"""
        c, dg = self.compo.scene.camera, bpy.context.view_layer.depsgraph
        e = c.evaluated_get(dg)
        W = np.array(e.matrix_world.normalized())
        P = np.array(e.calc_matrix_camera(dg, x=self.compo.largeur, y=self.compo.hauteur)) @ np.linalg.inv(W)
        v = np.zeros((), VUE)
        self.projette = P
        self.oeil = (*W[:3, 3], 1.0) if c.data.type == "PERSP" else (*W[:3, 2], 0.0)
        v["projection"], v["oeil"], v["tour"][:, :3] = P.T, self.oeil, self.ambiance.tour().T
        return v

    def _eclaire(self, devant):
        """→ (la force de l'ambiance, les lampes et leurs ombres)"""
        s, w, L = self.compo.scene, self.compo.scene.world, lumieres.Lampes(np.array(self.boites + self.recoivent), devant)
        force = self.ambiance.force()
        ciel = self.magasin.ciel(self.m3, self.ambiance, w.sun_threshold / force if w and force > 0 and w.sun_threshold > 0 else 1e30)
        if force > 0 and ciel[4:7].sum() > 1e-4:
            L.soleil(self.ambiance.tour().T @ ciel[:3], w.sun_angle / 2, ciel[4:7] * force, ombre=self.ombres is not None and w.use_sun_shadow)
        dg = bpy.context.view_layer.depsgraph
        for o in self.lampes:
            if not o.hide_render:
                L.ajoute(o.evaluated_get(dg), s.eevee.light_threshold, self.ombres is not None)
        return force, *L.rangees()

    def _plans(self):
        """Les calques à plat qui coupent les modèles, du plus loin au plus près → (un plan chacun, la fin de leurs lignes)"""
        qui, c = self.compo.porteurs, self.compo
        debuts = np.flatnonzero(np.r_[True, qui[1:] != qui[:-1]]) if len(qui) else np.zeros(0, int)
        fins, N = np.r_[debuts[1:], len(qui)].astype(int), []
        for d in debuts:
            M = np.array(c.objets[qui[d]].matrix_world)
            n = M[:3, :3] @ (0, 0, 1)
            n /= max(np.linalg.norm(n), 1e-12)
            p = M[:3, 3] + M[:3, 2] * c.hauteur_de(qui[d])
            w = -n @ p
            vers = n @ self.oeil[:3] + w * self.oeil[3]
            N.append((*n, w) if vers >= 0 else (*-n, -w))
        return np.array(N).reshape(-1, 4), fins

    def mele(self, calques, _z, _bas=None, _haut=None):
        """Ces calques, avec les modèles à leur place"""
        recus = self.eclaires.places(self.m3) if self.compo.eclaires else []
        if not self.quoi and not recus:
            return calques
        vue = self._vue()
        B = np.array(self.boites).reshape(-1, 8, 3)
        plans, fins = self._plans()
        if len(plans) and len(B):                          # un calque qui n'est devant aucun modèle, ni derrière, ne coupe rien
            a, b = place_3d.des_calques(lambda n: self.compo.cadre(self.m, n), calques), np.array([self._rectangle(x[None]) for x in B])
            sert = [place_3d.se_touchent(a[d:f], b) for d, f in zip(np.r_[0, fins[:-1]].astype(int), fins)]
            plans, fins = plans[sert], fins[sert]
        devant = np.einsum("bij,pj->bpi", np.concatenate([B, np.ones((*B.shape[:2], 1))], 2), plans) > 0 if len(plans) and len(B) else np.zeros((len(B), 0, 8), bool)
        ici = [self._rangs(x) for x in devant]
        self._envoie(vue, plans if len(B) else plans[:0], recus)
        coupes = []
        rangs = sorted(set().union(*ici))
        places = [self._morceau(self._rectangle(B[[rang in q for q in ici]])) for rang in rangs]
        for n, (rang, ou) in enumerate(zip(rangs, places)):
            if ou:
                coupes.append((int(fins[rang]) if rang >= 0 else 0, self._image(n, (rang, ou), ou, lambda r=rang, ou=ou: self.m3.tranche(r, *ou), calques.dtype)))
        ouvrent, ferment = self.eclaires.lignes(calques, lambda n: self._lumiere(n, calques.dtype), lambda n: self.forts.get(n, 0)) if recus else ([], [])
        self.avant = self.ce
        L = sorted([*ferment, *coupes, *ouvrent], key=lambda x: x[0])         # au même endroit : un calque se ferme, le modèle passe, le calque suivant s'ouvre
        return np.insert(calques, np.repeat([d for d, _q in L], [len(q) for _d, q in L]), np.concatenate([q for _d, q in L])) if L else calques

    def _lumiere(self, n, sorte):
        """Les lignes qui éclairent ce calque : une image de ce qu'il reçoit, une autre quand cela dépasse sa pleine couleur"""
        ou = self._morceau(self._rectangle(self.recoivent[n][None]))
        if ou is None:
            return None
        rang, out = self.premier + n, []
        for trop in (False, True):
            if trop and not self.forts.get(n):
                break
            def rend(trop=trop):
                p = self.m3.lumiere(rang, trop, *ou)
                self.forts[n] = 1 / (1 - min(254, p[..., :3].max()) / 255) if trop else float(p[..., :3].max() == 255)
                return p
            out.append(eclaires.pose(self._image(LUMIERES + 2 * n + trop, ou, ou, rend, sorte), trop))
        return out

    @staticmethod
    def _rangs(devant):
        """devant : pour chaque calque, quels coins d'une boîte sont devant lui → les tranches où elle peut être"""
        tout, un = devant.all(1), devant.any(1)
        bas = int(np.flatnonzero(tout)[-1]) if tout.any() else -1
        return {bas, *(int(i) for i in np.flatnonzero(un) if i > bas)}

    def _rectangle(self, B):
        """Ce que couvrent ces boîtes à l'écran, depuis le haut"""
        p = np.c_[B.reshape(-1, 3), np.ones(B.size // 3)] @ self.projette.T
        if p[:, 3].min() <= 1e-6:
            return place_3d.TOUT
        x, y = (p[:, 0] / p[:, 3] + 1) / 2 * self.compo.largeur, (1 - p[:, 1] / p[:, 3]) / 2 * self.compo.hauteur
        return np.array([x.min(), y.min(), x.max(), y.max()]) + (-2, -2, 2, 2)

    def _morceau(self, r):
        """Le même, en points entiers et dans l'image → (x, y, largeur, hauteur), ou None"""
        l, h = self.compo.largeur, self.compo.hauteur
        x0, y0, x1, y1 = np.clip(r, 0, (l, h, l, h))
        x0, y0, x1, y1 = int(x0), int(y0), int(np.ceil(x1)), int(np.ceil(y1))
        return (x0, y0, x1 - x0, y1 - y0) if x1 > x0 and y1 > y0 else None

    def _envoie(self, vue, plans, recus):
        """Donne au moteur tout ce qui change ; ce : de quoi savoir que rien n'a bougé"""
        places, quoi, devant = self.places, self.quoi, []
        if self.ombres:
            for forme, matiere, M, opacite, b in self.ombres.objets(self.m3):
                self._ajoute(forme, matiere, M, OMBRE, True, opacite)
                devant.append(b)
        self.premier, self.recoivent = len(places), [b for *_q, b in recus]
        for forme, matiere, M, _b in recus:
            self._ajoute(forme, matiere, M, RECOIT, False, 1.0)
        force, lampes, ombres = self._eclaire(devant)
        vue["force"] = force, len(lampes), len(plans), 0
        os_ = np.concatenate([q for q, _n in self.os]).transpose(0, 2, 1) if self.os else np.zeros((0, 4, 4))
        T = vue, np.array(places, PLACE), np.array(quoi, np.uint32), os_.astype(np.float32), lampes, ombres, plans.astype(np.float32)
        self.ce = self.magasin.version, *(x.tobytes() for x in T)
        if self.ce != self.avant:
            self.faites.clear()
            self.m3.prepare(*T)

    def _image(self, n, cle, ou, rend, sorte):
        """Ce que rend le moteur 3D, dans le moteur 2D, comme une image posée sur un rectangle"""
        if self.faites.get(n, (None,))[0] != cle:
            points, (x, y, l, h) = rend(), ou
            if n < LUMIERES:                            # une tranche est souvent presque vide : la carte n'a pas de place à perdre
                points, x, y = _utile(points, x, y)
                h, l = points.shape[:2]
            if l and h:
                self.m.forme(PREMIER + n, [4], np.array([(x, y), (x + l, y), (x + l, y + h), (x, y + h)], np.float32))
                self.m.peinture(PREMIER + n, points, (1, 0, 0, 1, x, y))
            self.faites[n] = cle, bool(l and h)
            self.temps["passages"] += 1
        if not self.faites[n][1]:                       # aucun modèle n'y passe
            return np.zeros(0, sorte)
        p = np.zeros(1, sorte)
        p["forme"] = p["peinture"] = PREMIER + n
        p["opacite"], p["matrice"] = 1.0, (1, 0, 0, 1, 0, 0)
        return p

    def couleurs(self, calques):
        return calques

    def ferme(self):
        if self.compo.tranches is self:
            self.compo.tranches = None
        if self._note in bpy.app.handlers.frame_change_post:
            bpy.app.handlers.frame_change_post.remove(self._note)
        for p in self.pieces:
            p.ferme()
        self.pieces = []
        if self.scene is not None:
            refus.kit("comp").drop_scene(self.scene)
            self.scene = None
