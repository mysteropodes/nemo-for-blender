"""La scène 3D d'une compo, calculée par Blender puis donnée au moteur comme des images.
Blender la dessine hors de l'écran, sans les calques, coupée en profondeur à leur hauteur : une image pour ce qui est derrière eux, une pour ce qui est devant.
Une image dont rien n'a bougé dans la scène 3D n'est pas recalculée. Rien ne passe par le disque."""
import math
import time
import numpy as np
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix
try:
    from . import couleurs_vue, place_3d, refus
except ImportError:                                     # lancé par un script, hors d'un paquet
    import couleurs_vue
    import place_3d
    import refus

NOM = "NEMO 2D · 3D"
PREMIER = 1_000_000                                     # numéros des images dans le moteur, loin de ceux des formes
SERRES = 200                                            # des calques plus proches entre eux que 1/200 de leur distance se coupent d'un seul coup, à la hauteur du plus bas
GARDEES = 4                                             # images 3D gardées au plus, si la compo n'en demande pas davantage
TOILES = 8                                              # toiles de tailles différentes gardées au plus
TUILE = 64                                              # points : le côté du motif de grain que Blender répète
OMBRE = "use_shadow_jitter_viewport"


def _vue():
    """(aire, région, vue 3D) : Blender en demande une pour dessiner, même sans fenêtre"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                return a.spaces.active, next(r for r in a.regions if r.type == "WINDOW")
    raise refus.Refus("aucune vue 3D dans ce projet pour dessiner la scène 3D")


def _agrandit(P, taille, grande, x, y):
    """Le même objectif sur une toile plus grande, dont l'image occupe le morceau qui commence en x, y"""
    kx, ky = taille[0] / grande[0], taille[1] / grande[1]
    return Matrix(((kx, 0, 0, kx - 1 + 2 * x / grande[0]), (0, ky, 0, ky - 1 + 2 * y / grande[1]), (0, 0, 1, 0), (0, 0, 0, 1))) @ P


class Tranches:
    """Les images de la scène 3D d'une compo, à une taille donnée ; le moteur m les reçoit. serres : nul pour couper entre tous les calques, comme le kit. ombres : celles que les calques font sur les objets 3D, comme dans le kit ; sans elles, une scène 3D immobile ne se redessine pas quand un calque bouge.
    La compo les mêle d'elle-même à ses calques jusqu'à la fermeture"""

    def __init__(self, compo, m, finesse, echelle=1, serres=SERRES, ombres=True):
        gpu.init()
        self.m, self.serres, self.echelle = m, serres, echelle
        c = compo.scene
        self.compo, self.finesse, self.taille = compo, finesse, (compo.largeur * echelle, compo.hauteur * echelle)
        self.clair = refus.kit("fusion_ordre").plain(c) or c.render.film_transparent
        self.scene = s = c.copy()
        s.name = NOM
        for k in ("ak_compo", refus.kit("decor_marques").MARQUE):
            if k in s:
                del s[k]
        s.compositing_node_group = None
        s.render.use_motion_blur = False                # chaque prise est nette (lit_instants.py)
        for q in list(s.collection.children):
            s.collection.children.unlink(q)
        for o in list(s.collection.objects):
            s.collection.objects.unlink(o)
        s.collection.objects.link(compo.decor)
        self._ombres(ombres)
        self.camera = v = c.camera.copy()
        v.data = v.data.copy()
        for n in ("clip_start", "clip_end"):
            v.data.driver_remove(n)
        v.data.dof.use_dof = False                      # lit_instants.py s'en charge, pour la 3D et les calques à la fois
        s.collection.objects.link(v)
        s.camera = v
        s.eevee.taa_samples = finesse
        if hasattr(s.eevee, OMBRE):
            setattr(s.eevee, OMBRE, True)               # les ombres douces du rendu, pas celles, plus dures, de la vue
        self.toiles, self.nuanceur = {}, None
        self.vue = None if couleurs_vue.simple(c) else couleurs_vue.table(s)      # la table des couleurs ; les images 3D arrivent alors linéaires et sans plafond
        self.faites, self._change, self._ici = {}, True, set()          # {ses coupes: son rang} : ce que le moteur a déjà ; ce que demande l'image courante
        self.temps, self.cadre, self.quand = {}, False, None
        self.legere = False                             # chaque prise de l'image a sa 3D à elle : quelques échantillons suffisent
        bpy.app.handlers.frame_change_post.append(self._note)
        s.view_layers[0].update()
        compo.tranches = self

    def _ombres(self, voulues):
        """Les calques du kit entrent dans la scène sans que la caméra les voie, jusqu'à la fermeture : il en reste l'ombre"""
        self.dossier = None
        if voulues and any(o.type == "LIGHT" for o in self.compo.decor.instance_collection.all_objects) or voulues and any(o.type == "LIGHT" for o in self.compo.scene.objects):
            self.dossier = q = bpy.data.collections.new(NOM)
            self.scene.collection.children.link(q)
            for o in self.compo.calques_kit:
                q.objects.link(o)
                o.visible_camera = False

    def _note(self, scene, dg):
        """Blender dit ce qu'il vient de recalculer : rien, et l'image d'avant vaut encore"""
        if scene == self.scene and any(not isinstance(u.id, (bpy.types.Scene, bpy.types.Collection)) for u in dg.updates):
            self._change = True

    # ---------------------------------------------------------------- où couper
    def _coupes(self, z, oeil):
        """Les hauteurs où un objet 3D peut passer : entre deux paquets de calques → [(rang du premier calque du paquet, hauteur)]"""
        if not len(z):
            return []
        loin = max(1e-3, oeil - float(z[0]))
        out, bas = [(0, float(z[0]))], float(z[0])
        for i in range(1, len(z)):
            if z[i] > bas and (not self.serres or z[i] - bas > loin / self.serres):
                out.append((i, float(z[i])))
                bas = float(z[i])
        return out

    def _tranches(self, calques, z, bas, haut):
        """Les images 3D à demander entre ces deux hauteurs, du fond vers l'avant → [(combien de calques derrière elle, hauteur du bas, hauteur du haut)]
        Rien entre deux paquets : pas d'image. Ce qui passe devant un paquet sans le toucher à l'écran se dessine avec ce qui est derrière lui"""
        B, coupes, taille = self.boites, self._coupes(z, self.oeil), (self.compo.largeur, self.compo.hauteur)
        hauteurs = [bas, *(min(max(h, bas), haut) for _i, h in coupes), haut]
        rangs, fond = [*(i for i, _h in coupes), len(calques)], bas <= self.oeil - self.loin
        vus, out = place_3d.des_calques(lambda n: self.compo.cadre(self.m, n), calques) if self.serres else None, []
        for n, rang in enumerate(rangs):
            bas, haut = hauteurs[n], hauteurs[n + 1]
            if haut <= bas or (n or not fond) and not ((B[:, :, 2].min(1) < haut) & (B[:, :, 2].max(1) > bas)).any():
                continue                                # aucun objet 3D entre ces deux paquets
            if out and self.serres and not place_3d.se_touchent(vus[out[-1][0]:rang], place_3d.un_par_un(B, self.projette, bas, haut, taille)):
                out[-1] = *out[-1][:2], haut
            else:
                out.append((rang, bas, haut))
        return out

    # ---------------------------------------------------------------- dessiner
    def _dessine(self, pres, loin, clair, ou):
        """ou : le morceau de l'image à calculer (x, y, largeur, hauteur), depuis le bas"""
        s, v = self.scene, self.camera
        l = s.view_layers[0]
        espace, region = _vue()
        finesse = max(1, round(self.finesse / self.legere)) if self.legere else self.finesse
        if s.eevee.taa_samples != finesse:
            s.eevee.taa_samples = finesse
        s.render.film_transparent = clair
        v.data.clip_start, v.data.clip_end = pres, loin
        l.update()
        o, e = espace.overlay, espace.shading
        avant = o.show_overlays, e.type, e.use_compositor
        (w, h), (x, y) = ou[2:], (0, 0)
        try:
            o.show_overlays, e.type = False, "RENDERED"
            e.use_scene_lights_render = e.use_scene_world_render = True
            e.use_compositor = "DISABLED"
            t = time.perf_counter()
            vue, P = self._vue_de(l.depsgraph)
            grand, d = (w, h), (0, 0)
            if self.legere:                             # de quoi décaler l'image : le grain des ombres, fixé à la toile, change alors de place d'une prise à l'autre
                grand = w + TUILE, h + TUILE
                x, y = (self.compo.prise * 37 % TUILE, self.compo.prise * 23 % TUILE)
                d = [self.compo.prise * a % 1 - .5 for a in (.7548776662, .5698402910)]        # et un peu moins d'un point : les bords s'adoucissent
            if grand != self.taille:
                P = _agrandit(P, self.taille, grand, x + d[0] - ou[0], y + d[1] - ou[1])
            toile = self._toile(grand)
            toile.draw_view3d(s, l, espace, region, vue, P, do_color_management=self.vue is None, draw_background=not clair)
            if self.vue is not None:
                toile, x, y, w = self._range(toile, x, y, w, h), 0, 0, 2 * w
            with toile.bind():                          # lire attend la carte : le calcul se compte donc ici aussi
                q = gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, "UBYTE")
                u = time.perf_counter()
                q = gpu.state.active_framebuffer_get().read_color(x, y, w, h, 4, 0, "UBYTE")
            q = np.array(q, dtype=np.uint8, copy=False).reshape(h, w, 4)[::-1].copy()
        finally:
            o.show_overlays, e.type, e.use_compositor = avant
        self.temps["calcul"] += u - t
        self.temps["retour"] += time.perf_counter() - u
        return q

    def _toile(self, taille, sorte=None):
        """Une toile de cette taille : celles qui ont déjà servi se reprennent"""
        cle = taille, sorte or ("RGBA8" if self.vue is None else "RGBA16F")
        q = self.toiles.pop(cle, None) or gpu.types.GPUOffScreen(*taille, format=cle[1])
        self.toiles[cle] = q                            # la dernière employée passe à la fin
        while len(self.toiles) > TOILES:
            self.toiles.pop(next(iter(self.toiles))).free()
        return q

    def _range(self, toile, x, y, w, h):
        """Le même morceau d'image, en nombres courts : chaque point en occupe deux, de quatre octets chacun"""
        if self.nuanceur is None:
            i = gpu.types.GPUShaderCreateInfo()
            i.vertex_in(0, "VEC2", "pos")
            i.push_constant("IVEC2", "coin")
            i.sampler(0, "FLOAT_2D", "vue")
            i.fragment_out(0, "VEC4", "sort")
            i.vertex_source("void main() { gl_Position = vec4(pos, 0.0, 1.0); }")
            i.fragment_source("""void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec4 c = clamp(texelFetch(vue, coin + ivec2(p.x / 2, p.y), 0), 0.0, 60000.0);
    uint n = packHalf2x16((p.x & 1) == 0 ? c.rg : c.ba);
    sort = vec4(n & 255u, (n >> 8) & 255u, (n >> 16) & 255u, n >> 24) / 255.0;
}""")
            self.nuanceur = gpu.shader.create_from_info(i)
            self.plaque = batch_for_shader(self.nuanceur, "TRI_STRIP", {"pos": [(-1, -1), (1, -1), (-1, 1), (1, 1)]})
        q = self._toile((2 * w, h), "RGBA8")
        with q.bind():
            gpu.state.blend_set("NONE")
            self.nuanceur.bind()
            self.nuanceur.uniform_int("coin", (x, y))
            self.nuanceur.uniform_sampler("vue", toile.texture_color)
            self.plaque.draw(self.nuanceur)
        return q

    def _vue_de(self, dg):
        """(la vue, l'objectif) de la caméra. Si l'œil s'écarte dans l'objectif, l'image glisse d'autant : ce qui est à la distance nette ne bouge pas"""
        v = self.camera.evaluated_get(dg)
        x, y, loin = self.compo.instants.objectif(self.compo.scene.camera.evaluated_get(bpy.context.view_layer.depsgraph))
        P = v.calc_matrix_camera(dg, x=self.taille[0], y=self.taille[1])
        for i in range(2):
            P[i][2] -= P[i][i] * (x, y)[i] / loin
        return Matrix.Translation((-x, -y, 0)) @ v.matrix_world.normalized().inverted(), P

    def prevoit(self, prises):
        """Avant une image en plusieurs prises : la scène 3D y bouge-t-elle ? Sinon une seule image fine servira à toutes"""
        self.legere = 0
        if self.compo.instants.large:
            self.legere = len(prises)
            return
        self.avance(prises[-1][0])
        self.avance(prises[0][0])
        if self.temps["bouge"]:
            self.legere = len(prises)
        self.quand = None

    def avance(self, quand=None):
        """Amène la scène 3D à l'image courante de la compo, ou à cet instant"""
        t = time.perf_counter()
        self.temps = dict.fromkeys(("place", "calcul", "retour", "envoi", "passages", "bouge"), 0.0)
        c, s = self.compo.scene, self.scene
        quand = c.frame_current_final if quand is None else quand
        if self.quand != quand or self._change:
            s.frame_set(math.floor(quand), subframe=quand - math.floor(quand))
            self.quand = quand
        self._ici = set()
        if self._change or self.legere:
            self.temps["bouge"] = float(self._change)
            self.faites.clear()
            self._change = False
        dg = s.view_layers[0].depsgraph
        d = c.camera.evaluated_get(bpy.context.view_layer.depsgraph).data
        self.pres, self.loin, self.oeil = d.clip_start, d.clip_end, self.camera.evaluated_get(dg).matrix_world.translation.z
        V, P = self._vue_de(dg)
        self.projette, self.boites, self.tenues = np.array(P @ V), place_3d.boites(dg), place_3d.tenues(dg)
        self.temps["place"] = time.perf_counter() - t

    def mele(self, calques, z, bas=-np.inf, haut=np.inf):
        """Ces calques, avec les images 3D à leur place. z : la hauteur de chacun, du bas vers le haut ; bas, haut : où s'arrêter, dans un dossier"""
        t, oeil = time.perf_counter(), self.oeil
        bas, haut = max(bas, oeil - self.loin), min(haut, oeil - self.pres)
        tranches = self._tranches(calques, z, bas, haut)
        self.temps["place"] += time.perf_counter() - t
        out, avant, cles = [], 0, []
        for rang, b, h in tranches:
            devant = oeil - h
            if self.serres and h < oeil - self.pres:
                devant = max(self.pres, devant - devant / self.serres)   # deux images voisines se recouvrent un peu : bord à bord, un filet clair suivrait la coupe
            clair, ou = self.clair or b > oeil - self.loin, (0, 0, *self.taille)
            if clair and self.serres and self.tenues:   # rien d'autre à montrer que ces objets : Blender ne calcule que leur morceau d'image
                ou = place_3d.cadrage(place_3d.a_l_ecran(self.boites, self.projette, b, oeil - devant, self.taille), self.taille, TUILE)
            if ou:
                cles.append((rang, (round(devant, 5), round(oeil - b, 5), clair, ou)))
        self._ici.update(cle for _rang, cle in cles)
        for rang, cle in cles:
            out.append(calques[avant:rang])
            avant = rang
            n = self._numero(cle)
            out.append(self._plein(n, calques.dtype, n + 1))
        out.append(calques[avant:])
        return np.concatenate(out)

    def _cadre(self):
        if not self.cadre:
            self.cadre = True
            w, h = self.taille
            self.m.forme(PREMIER, [4], np.array([(0, 0), (w, 0), (w, h), (0, h)], np.float32))
            if self.vue is not None:
                self.m.peinture(PREMIER - 1, self.vue, (1, 0, 0, 1, 0, 0), vue=True)

    def couleurs(self, calques):
        """Ajoute, par-dessus toute l'image, les réglages de couleur de Blender"""
        if self.vue is None:
            return calques
        self._cadre()
        return np.concatenate([calques, self._plein(PREMIER - 1, calques.dtype)])

    def _plein(self, peinture, sorte, forme=PREMIER):
        p = np.zeros(1, sorte)
        p["forme"], p["peinture"], p["opacite"], p["matrice"] = forme, peinture, 1.0, (1 / self.echelle, 0, 0, 1 / self.echelle, 0, 0)
        return p

    def _numero(self, cle):
        """Le numéro, dans le moteur, de l'image coupée ainsi. Elle se dessine si le moteur ne l'a plus ; il en garde quelques-unes d'avance, pour une scène immobile où les calques bougent"""
        if cle not in self.faites:
            if len(self.faites) >= max(GARDEES, len(self._ici)):
                rang = self.faites.pop(next(k for k in self.faites if k not in self._ici))
            else:
                rang = next(i for i in range(len(self.faites) + 1) if i not in self.faites.values())
            q = self._dessine(*cle)
            t = time.perf_counter()
            x, y, w, h = cle[-1]
            y = self.taille[1] - y - h                  # compté depuis le haut
            self.m.forme(PREMIER + 1 + rang, [4], np.array([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], np.float32))
            self.m.peinture(PREMIER + rang, q, (1 if self.vue is None else .5, 0, 0, 1, x, y), large=self.vue is not None)
            self.faites[cle] = rang
            self.temps["envoi"] += time.perf_counter() - t
            self.temps["passages"] += 1
        return PREMIER + self.faites[cle]

    def ferme(self):
        if self.compo.tranches is self:
            self.compo.tranches = None
        bpy.app.handlers.frame_change_post.remove(self._note)
        v = self.camera
        refus.kit("comp").drop_scene(self.scene)
        d = v.data
        bpy.data.objects.remove(v)
        bpy.data.cameras.remove(d)
        if self.dossier:
            for o in self.dossier.objects:
                o.visible_camera = True                 # refus.py n'accepte que ceux-là
            bpy.data.collections.remove(self.dossier)
        for q in self.toiles.values():
            q.free()
