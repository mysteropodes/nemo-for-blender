"""Un rendu à plusieurs machines, côté second Blender : il ouvre la copie du projet et la garde ouverte, puis rend les suites d'images qu'on lui demande, l'une après l'autre. À la fin, chez celui qui a lancé le rendu, il fait le film avec toutes les images et le son.
Lancé par rendu_partage_atelier.py. Un projet reçu d'une autre machine est vérifié et désarmé avant de s'ouvrir, comme quand on rejoint un partage."""
import os
import re
import time
import types
import bpy
import numpy as np
from . import comp, export, export_images, film_2d, partage_colis, partage_medias, partage_messages, partage_sur, rendu_2d, renders
from .rangement import vivant
from .rendu_fond_fils import COPIE, ETAT, STOP, TRAVAIL, lit, note, remet
from .rendu_partage_images import numero
from .rendu_partage_plan import trous

COLIS, SORTIE, IMAGES = "projet.colis", "sortie", "images"       # le projet reçu, serré ; ce que ce Blender a rendu ; toutes les images d'un film, d'où qu'elles viennent
FAITE = re.compile(r"(ok|pris)_(\d+)_(-?\d+)\.\w+")               # une image entière, pas encore prise par l'autre Blender, ou déjà
NOM, AVANCE = "NEMO_KIT_IMAGES", 30                     # images rendues pour un autre qui peuvent attendre leur départ
_film = []                                              # (dossier des images, leurs nombres) pendant qu'un film se fait


def ordre(k):
    return f"ordre_{k:06d}.json"


def rendues(d, i):
    """Les images de ce fichier déjà rendues ici"""
    return {int(m[3]) for f in os.listdir(os.path.join(d, SORTIE)) if (m := FAITE.fullmatch(f)) and int(m[2]) == i}


# ---------------------------------------------------------------- ouvrir un projet reçu
def _ouvre(d, t):
    p, colis = os.path.join(d, COPIE), os.path.join(d, COLIS)
    if os.path.isfile(colis):
        with open(colis, "rb") as f:
            partage_colis.desserre(f.read(), p, partage_messages.COMPO)
        os.remove(colis)
    medias, refuses = partage_medias.Medias(t["base"]), []
    medias.fichiers = t["fichiers"]

    def desarme():
        L = partage_sur.tout()
        medias.pose(L)
        refuses.append(partage_sur.nettoie(L, medias))
        medias.polices()
        medias.polices_d_ici()
    with partage_sur.muet(True) as reprend:
        partage_sur.ouvre(p, desarme)
    if refuses[0]:
        raise partage_sur.Refuse("ce projet a des calculs que Nemo Kit coupe quand il vient d'une autre machine : l'image ne serait pas la même")
    reprend(p)
    for s in bpy.data.scenes:                           # ni chemin ni date de cette machine dans les images
        for k in ("date", "time", "render_time", "frame", "camera", "scene", "filename", "memory", "hostname"):
            if hasattr(s.render, "use_stamp_" + k):
                setattr(s.render, "use_stamp_" + k, False)


# ---------------------------------------------------------------- le film, à partir des images
class AK_MoteurImages(bpy.types.RenderEngine):
    bl_idname, bl_label = NOM, "Nemo Kit"
    bl_use_preview, bl_use_postprocess = False, False

    def render(self, _depsgraph):
        if not _film or _film[0][1] is None:
            self.error_set("Nemo Kit : une image manque")
            return
        n = _film[0][1]
        r = self.begin_result(0, 0, n.shape[1], n.shape[0])
        r.layers[0].passes["Combined"].rect.foreach_set(n.ravel())
        self.end_result(r)


def lineaire(i):
    """Les points d'une image déjà en couleurs d'écran, tels que Blender les attend d'un moteur : linéaires, et multipliés par leur transparence"""
    n = np.empty(len(i.pixels), np.float32)
    i.pixels.foreach_get(n)
    n = n.reshape(i.size[1], i.size[0], 4)
    c = n[:, :, :3]
    c[:] = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    c *= np.where(n[:, :, 3:] == 0, 1, n[:, :, 3:])     # sous un point invisible, Blender écrit la couleur telle quelle
    return n


def _avant(scene, *_a):
    if _film and film_2d.SOI in scene:
        d = _film[0][0]
        _film[0][1] = None
        i = bpy.data.images.load(os.path.join(d, numero(scene.frame_current) + ".png"), check_existing=False)
        try:
            i.alpha_mode = "STRAIGHT"
            _film[0][1] = lineaire(i)
        finally:
            bpy.data.images.remove(i)


def _assemble(d):
    """→ de quoi écrire le film avec les images du dossier d, à la place d'un rendu"""
    def ecrit(s, _q):
        bpy.utils.register_class(AK_MoteurImages)
        bpy.app.handlers.render_pre.append(_avant)
        _film[:], p = [[d, None]], None
        try:
            p = film_2d.passage(s, NOM)
            p.render.dither_intensity = 0               # elles l'ont déjà
            bpy.ops.render.render(animation=True, scene=p.name)
        finally:
            _film.clear()
            bpy.app.handlers.render_pre.remove(_avant)
            if p:
                comp.drop_scene(p)
            bpy.utils.unregister_class(AK_MoteurImages)
    return ecrit


# ---------------------------------------------------------------- le travail
class Ouvrier:
    def __init__(self, d, t, deja):
        self.d, self.t, self.scene, self.i, self.fin = d, t, None, 0, ""
        self.e = {"pret": False, "fait": deja.get("fait", 0), "moteur_2d": False, "rate": ""}

    def ecrit(self):
        note(os.path.join(self.d, ETAT), self.e)

    def veille(self):
        """Plus personne n'attend ce travail : ce Blender se ferme"""
        if os.path.exists(os.path.join(self.d, STOP)) or not vivant(self.t["maitre"]):
            os._exit(3)

    def image(self, scene, *_a):
        """Blender vient d'écrire une image : elle prend son nom d'image entière"""
        if self.scene != rendu_2d.pour(scene) or not self.fin:
            return
        d, n = os.path.join(self.d, SORTIE), numero(scene.frame_current)
        os.replace(os.path.join(d, f"i{self.i}_{n}{self.fin}"), os.path.join(d, f"ok_{self.i}_{n}{self.fin}"))
        self.veille()
        while self.t.get("recu") and sum(f.startswith("ok_") for f in os.listdir(d)) > AVANCE:       # l'hôte ne les prend plus : on n'en remplit pas le disque
            time.sleep(.2)
            self.veille()

    def essai(self, oui):
        self.e["moteur_2d"] = oui
        self.ecrit()

    def fait(self, o):
        """Un ordre : une suite d'images, ou le fichier à finir"""
        q = self.t["liste"][o["i"]]
        s = bpy.data.scenes[q["scene"]]
        bpy.context.window_manager.windows[0].scene = s
        self.scene, self.i = s.session_uid, o["i"]
        if o["quoi"] == "images":
            c = types.SimpleNamespace(**q["passage"])
            self.fin = export_images.SORTES.get(c.image, export_images.SORTES["PNG8"])[5]

            def suite(s, _q):
                for a, b in trous(o["de"], o["a"], rendues(self.d, o["i"])):       # relancé après une chute : seulement ce qui manque
                    if not rendu_2d.fait(s, c.kind, *(export.pick(c, k) for k in ("moteur", "image", "size")), plage=(a, b)):
                        bpy.ops.render.render(animation=True, scene=s.name, frame_start=a, frame_end=b)
            return renders.once(bpy.context, c, os.path.join(self.d, SORTIE, f"i{o['i']}"), suite)
        self.fin = ""
        c = types.SimpleNamespace(**q["choix"])
        par = {} if c.kind == "SOUND" else {"par": _assemble(os.path.join(self.d, IMAGES))}
        return renders.once(bpy.context, c, export.stem(o["fichier"]), **par)


def fait(d):
    """Reste là, le projet ouvert, jusqu'à ce qu'on n'ait plus besoin de lui"""
    if hasattr(os, "nice"):
        os.nice(5)
    t = lit(os.path.join(d, TRAVAIL))
    w = Ouvrier(d, t, lit(os.path.join(d, ETAT)) or {})
    w.ecrit()
    try:
        if t.get("recu"):
            _ouvre(d, t)
        remet(d, t["racine"])
    except (partage_sur.Refuse, OSError, RuntimeError) as x:
        w.e["rate"] = str(x)[:300] if isinstance(x, partage_sur.Refuse) or not t.get("recu") else "le projet n'a pas pu s'ouvrir"       # le reste dirait un chemin de cette machine
        print("Nemo Kit, rendu :", x, flush=True)
        w.ecrit()
        raise
    bpy.app.handlers.render_write.append(w.image)
    rendu_2d.ESSAI.append(w.essai)
    if t.get("sans_2d"):
        rendu_2d.COUPE.append(True)
    w.e["pret"] = True
    w.ecrit()
    while True:
        w.veille()
        o = lit(os.path.join(d, ordre(w.e["fait"] + 1)))
        if o is None:
            time.sleep(.05)
            continue
        try:
            bon = w.fait(o)
        except (OSError, RuntimeError, TypeError, ValueError, KeyError) as x:
            print("Nemo Kit, rendu :", x, flush=True)
            bon = False
        if not bon:
            w.e["rate"] = "une image n'a pas pu se rendre" if o["quoi"] == "images" else "le fichier n'a pas pu s'écrire"
            w.ecrit()
            raise SystemExit(1)
        w.e["fait"] += 1
        w.ecrit()
