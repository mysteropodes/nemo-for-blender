"""La scène 3D d'une compo, calculée par Blender puis donnée au moteur comme des images.
Blender la dessine hors de l'écran, sans les calques, coupée en profondeur à leur hauteur : une image pour ce qui est derrière eux, une pour ce qui est devant.
Une image dont rien n'a bougé dans la scène 3D n'est pas recalculée. Rien ne passe par le disque."""
import time
import numpy as np
import bpy
import gpu
try:
    from . import refus
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus

NOM = "NEMO 2D · 3D"
PREMIER = 1_000_000                                     # numéros des images dans le moteur, loin de ceux des formes
SERRES = 200                                            # des calques plus proches entre eux que 1/200 de leur distance se coupent d'un seul coup, à la hauteur du plus bas
OMBRE = "use_shadow_jitter_viewport"


def _vue():
    """(aire, région, vue 3D) : Blender en demande une pour dessiner, même sans fenêtre"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                return a.spaces.active, next(r for r in a.regions if r.type == "WINDOW")
    raise refus.Refus("aucune vue 3D dans ce projet pour dessiner la scène 3D")


class Tranches:
    """Les images de la scène 3D d'une compo, à une taille donnée. serres : nul pour couper entre tous les calques, comme le kit. À fermer"""

    def __init__(self, compo, finesse, echelle=1, serres=SERRES):
        gpu.init()
        self.serres = serres
        c = compo.scene
        self.compo, self.finesse, self.taille = compo, finesse, (compo.largeur * echelle, compo.hauteur * echelle)
        self.clair = refus.kit("fusion_ordre").plain(c) or c.render.film_transparent
        self.scene = s = c.copy()
        s.name = NOM
        for k in ("ak_compo", refus.kit("decor_marques").MARQUE):
            if k in s:
                del s[k]
        s.compositing_node_group = None
        for q in list(s.collection.children):
            s.collection.children.unlink(q)
        for o in list(s.collection.objects):
            s.collection.objects.unlink(o)
        s.collection.objects.link(compo.decor)
        self.camera = v = c.camera.copy()
        v.data = v.data.copy()
        for n in ("clip_start", "clip_end"):
            v.data.driver_remove(n)
        s.collection.objects.link(v)
        s.camera = v
        s.eevee.taa_samples = finesse
        if hasattr(s.eevee, OMBRE):
            setattr(s.eevee, OMBRE, True)               # les ombres douces du rendu, pas celles, plus dures, de la vue
        self.toile = gpu.types.GPUOffScreen(*self.taille, format="RGBA8")
        self.faites, self._change = {}, True            # {rang de l'image: ses coupes} : ce que le moteur a déjà
        self.temps, self.cadre = {}, False
        bpy.app.handlers.frame_change_post.append(self._note)
        s.view_layers[0].update()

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

    def _etendues(self):
        """[(bas, haut)] de chaque objet 3D, vers la caméra"""
        out = []
        for q in self.scene.view_layers[0].depsgraph.object_instances:
            o = q.object
            if q.is_instance and o.type != "LIGHT" and o.type != "EMPTY":
                M = np.array(q.matrix_world)
                b = np.array(o.bound_box) @ M[2, :3] + M[2, 3]
                out.append((b.min(), b.max()))
        return out

    # ---------------------------------------------------------------- dessiner
    def _dessine(self, pres, loin, clair):
        s, v = self.scene, self.camera
        l = s.view_layers[0]
        espace, region = _vue()
        s.render.film_transparent = clair
        v.data.clip_start, v.data.clip_end = pres, loin
        l.update()
        o, e = espace.overlay, espace.shading
        avant = o.show_overlays, e.type, e.use_compositor
        try:
            o.show_overlays, e.type = False, "RENDERED"
            e.use_scene_lights_render = e.use_scene_world_render = True
            e.use_compositor = "DISABLED"
            dg = l.depsgraph
            w = v.evaluated_get(dg)
            t = time.perf_counter()
            self.toile.draw_view3d(s, l, espace, region, w.matrix_world.inverted(), w.calc_matrix_camera(dg, x=self.taille[0], y=self.taille[1]), do_color_management=True, draw_background=not clair)
            with self.toile.bind():                     # lire attend la carte : le calcul se compte donc ici aussi
                q = gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, "UBYTE")
                u = time.perf_counter()
                q = gpu.state.active_framebuffer_get().read_color(0, 0, *self.taille, 4, 0, "UBYTE")
            q = np.array(q, dtype=np.uint8, copy=False).reshape(self.taille[1], self.taille[0], 4)[::-1].copy()
        finally:
            o.show_overlays, e.type, e.use_compositor = avant
        self.temps["calcul"] += u - t
        self.temps["retour"] += time.perf_counter() - u
        return q

    def image(self, m, calques, z):
        """Les calques de l'image courante, avec les images 3D à leur place. m : le moteur, qui les reçoit ; z : la hauteur de chaque calque, du bas vers le haut"""
        t = time.perf_counter()
        self.temps = dict.fromkeys(("place", "calcul", "retour", "envoi", "passages"), 0.0)
        c, s = self.compo.scene, self.scene
        if s.frame_current != c.frame_current or self._change:
            s.frame_set(c.frame_current)
        if self._change:
            self.faites.clear()
            self._change = False
        d, oeil = c.camera.evaluated_get(bpy.context.view_layer.depsgraph).data, self.camera.evaluated_get(s.view_layers[0].depsgraph).matrix_world.translation.z
        pres, loin, E = d.clip_start, d.clip_end, self._etendues()
        self.temps["place"] = time.perf_counter() - t
        out, avant, coupes = [], 0, self._coupes(z, oeil)
        for n in range(len(coupes) + 1):
            bas = oeil - coupes[n - 1][1] if n else loin
            haut = oeil - coupes[n][1] if n < len(coupes) else pres
            fin = coupes[n][0] if n < len(coupes) else len(calques)
            if n:
                out.append(calques[avant:fin])
                avant = fin
            if haut >= bas or n and not any(oeil - b < bas and oeil - a > haut for a, b in E):
                continue                                # aucun objet 3D entre ces deux paquets
            if self.serres and n < len(coupes):
                haut = max(pres, haut - haut / self.serres)      # deux images voisines se recouvrent un peu : bord à bord, un filet clair suivrait la coupe
            cle = round(haut, 5), round(bas, 5)
            if self.faites.get(n) != cle:
                self.faites[n] = cle
                q = self._dessine(haut, bas, self.clair or n > 0)
                t = time.perf_counter()
                if not self.cadre:
                    self.cadre = True
                    w, h = self.taille
                    m.forme(PREMIER, [4], np.array([(0, 0), (w, 0), (w, h), (0, h)], np.float32))
                m.peinture(PREMIER + n, q, (1, 0, 0, 1, 0, 0))
                self.temps["envoi"] += time.perf_counter() - t
                self.temps["passages"] += 1
            p = np.zeros(1, calques.dtype)
            p["forme"], p["peinture"], p["opacite"], p["matrice"] = PREMIER, PREMIER + n, 1.0, (1, 0, 0, 1, 0, 0)
            out.append(p)
        return np.concatenate(out) if out else calques

    def ferme(self):
        bpy.app.handlers.frame_change_post.remove(self._note)
        v = self.camera
        refus.kit("comp").drop_scene(self.scene)
        d = v.data
        bpy.data.objects.remove(v)
        bpy.data.cameras.remove(d)
        self.toile.free()
