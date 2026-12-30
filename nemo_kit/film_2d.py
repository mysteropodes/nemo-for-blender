"""Un film dessiné par le moteur 2D et écrit par Blender (rendu_2d.py). Chargé au premier export seulement.
Pour Blender, le moteur est un moteur de rendu de plus : une scène de passage, vide, demande chaque image, et c'est la compo dessinée par la carte graphique qui arrive."""
import numpy as np
import bpy
from . import blur, comp, finesse, fusion, fusion_suivi, lit_compo, lit_instants, retard, tl_vue, tranches_3d
from .moteur_2d import SOI, Moteur, bibliotheque

NOM = "NEMO_KIT_2D"
EN_ROUTE = 2                                            # images que la carte finit pendant que Blender prépare la suivante
_film = []                                              # celui qui se fait


def _pret(scene):
    """Tout ce que le kit remet d'accord avant un rendu : expressions, cordes, vidéos d'origine, calques guides… Les modes de fusion, le moteur les dessine lui-même"""
    for f in list(bpy.app.handlers.render_init):
        if f.__module__.startswith(__package__) and f.__module__ != fusion_suivi.__name__:
            f(scene)


def _rend(scene):
    """Ce que _pret a changé le temps du film"""
    for f in (blur._after, tl_vue._after):
        f(scene)
    retard.leve()


def _assombri(scene):
    """Sur un fond transparent, une compo que le kit rend par tranches (un mode de fusion, un bloc…) sort avec ses couleurs multipliées deux fois par leur transparence : ses bords sont un peu plus sombres. Le moteur donne la même image, pour les compos d'avant"""
    if finesse.juste(scene) or not scene.render.film_transparent or not (fusion.wanted(scene) or fusion.films(scene)):
        return False
    objs = fusion.drawn(scene, lambda o: True)          # « wanted » regarde tout le fichier : une autre compo a peut-être un mode de fusion, pas celle-ci
    return bool(objs and fusion.program(scene, objs, fusion.straight(scene.camera.matrix_world) or 1))


class Film:
    """Les images d'une compo, dans l'ordre, une à la fois ; la suivante se prépare pendant que la carte finit"""

    def __init__(self, scene, a, b):
        self.scene, self.fin, self.suivante, self.rate = scene, b, a, None
        self.ici = scene.frame_current
        _pret(scene)
        self.compo = self.moteur = self.decor = None
        self.assombri = _assombri(scene)                # avant que la compo s'ouvre, comme le kit avant un rendu
        try:
            self.compo = lit_compo.ouvre(scene)
            self.moteur = m = Moteur(bibliotheque(), self.compo.largeur, self.compo.hauteur)
            self.octets, self.nombres = m.sortie.copy(), np.empty(m.sortie.size, np.float32)
            m.fond(*self.compo.fond)
            self.compo.envoie(m)
            self.decor = tranches_3d.Tranches(self.compo, m, 16) if self.compo.decor else None
        except BaseException:
            self.ferme()
            raise

    def image(self, f):
        """Prépare l'image f, la prochaine à écrire"""
        m = self.moteur
        while self.suivante <= min(self.fin, f + EN_ROUTE):
            lit_instants.dessine(self.compo, m, self.suivante, False)
            m.part()
            self.suivante += 1
        m.lineaire(m.arrive(self.octets), self.nombres)
        if self.assombri:
            n = self.nombres.reshape(-1, 4)
            n[:, :3] *= n[:, 3:]

    def ferme(self):
        for q in (self.decor, self.moteur, self.compo):
            if q:
                q.ferme()
        self.decor = self.moteur = self.compo = None
        _rend(self.scene)
        self.scene.frame_set(self.ici)


class AK_Moteur2D(bpy.types.RenderEngine):
    bl_idname, bl_label = NOM, "Nemo Kit"
    bl_use_preview, bl_use_postprocess = False, False

    def render(self, _depsgraph):
        x = _film[0] if _film else None
        if x is None or x.rate is not None:
            self.error_set("Nemo Kit : le moteur 2D s'arrête")
            return
        r = self.begin_result(0, 0, x.compo.largeur, x.compo.hauteur)
        r.layers[0].passes["Combined"].rect.foreach_set(x.nombres)
        self.end_result(r)


def _avant(scene, *_a):
    """Avant chaque image de la scène de passage : la compo avance, hors de l'appel du moteur, où Blender n'accepte aucun changement"""
    if _film and SOI in scene and _film[0].rate is None:
        try:
            _film[0].image(scene.frame_current)
        except Exception as e:                          # quel que soit le défaut, Blender sait rendre ce film
            _film[0].rate = e


def passage(s, moteur=NOM):
    """Une scène vide qui a le son, la durée et les réglages de fichier de la compo. moteur : celui qui donnera les images"""
    q = s.copy()
    q.name = "NEMO 2D · export"
    q[SOI] = s.session_uid
    if "ak_compo" in q:
        del q["ak_compo"]
    q.compositing_node_group = None
    for c in list(q.collection.children):
        q.collection.children.unlink(c)
    for o in list(q.collection.objects):
        q.collection.objects.unlink(o)
    q.collection.objects.link(s.camera)
    r, v = q.render, q.view_settings
    r.engine = moteur
    r.use_compositing = r.use_motion_blur = False
    v.view_transform, v.look, v.exposure, v.gamma, v.use_curve_mapping = "Standard", "None", 0, 1, False      # les couleurs de la compo sont déjà dans l'image
    return q


def ecrit(s, plage=None):
    """Tout le film de cette compo, dont les réglages de fichier sont déjà en place → None, ou l'erreur qui l'a arrêté. plage : ces images seulement (première, dernière)"""
    a, b = plage or (s.frame_start, s.frame_end)
    x, p = Film(s, a, b), None
    _film[:] = [x]
    bpy.utils.register_class(AK_Moteur2D)
    bpy.app.handlers.render_pre.append(_avant)
    try:
        p = passage(s)
        p.frame_start, p.frame_end = a, b
        bpy.ops.render.render(animation=True, scene=p.name)
    except RuntimeError as e:
        return x.rate or e
    finally:
        _film.clear()
        bpy.app.handlers.render_pre.remove(_avant)
        x.ferme()
        if p:
            comp.drop_scene(p)
        bpy.utils.unregister_class(AK_Moteur2D)
    return x.rate
