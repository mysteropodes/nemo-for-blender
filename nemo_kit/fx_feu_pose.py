"""Calculer un feu et le donner à son calque : le fluide avance à côté pendant qu'on travaille, ses images s'écrivent dans un dossier près du projet,
et ses braises dans un maillage caché. Les images s'appellent feu_00001.jpg, feu_00002.jpg…, une par image de la compo."""
import os
import shutil
import tempfile
import threading
from functools import partial
import bpy
import numpy as np
from . import fx, ralenti
from .film import Echec
from .fx_feu import garde
from .fx_feu_fluide import HAUT, Air
from .fx_feu_foyer import Foyer, Forme
from .fx_feu_image import feuille
from .fx_feu_releve import Releve, empreinte
from .fx_feu_table import FOYER, KIND, SURFACE
from .fx_pile import stack
from .pixels import safe
from .reperes import in_comp

PAS = 1 / 60                                            # le fluide avance par pas de cette durée, à peu près


def _dossier(o, s):
    """Les images d'une leçon guidée partent avec Blender : rien ne reste à côté du projet de la personne"""
    if "ak_parcours" in s:
        return tempfile.mkdtemp(prefix="feu", dir=bpy.app.tempdir)
    return ralenti.dossier(f"{safe(o.name, 'calque')} - feu")


class Calcul:
    # Un feu en route. part : ce qui est fait, de 0 à 1 ; fini, faute : comment il s'est terminé

    def __init__(self, o, i, s=None):
        self.q = Releve(o, i, s)
        self.d = _dossier(o, s or bpy.context.scene)
        self.part, self.fini, self.faute, self.stop = 0.0, False, None, False
        self.points = []                                # les braises : une ligne par braise et par image
        self.grille = 0, 0
        self.fil = None

    def lance(self):
        self.fil = threading.Thread(target=self.suit, daemon=True)
        self.fil.start()

    def suit(self):
        try:
            self.tourne()
        except Exception as e:                          # dit par l'interface, qui ferme ensuite
            self.faute = e
        self.fini = True

    def _source(self):
        q, f = self.q, self.q.fixe
        taille, graine = f["taille"] * .01, int(f["graine"])
        return Foyer(taille, graine) if q.source == FOYER else Forme(q.pas, HAUT, taille, graine, q.source == SURFACE)

    def tourne(self):
        """Tout le calcul. Rien de Blender : il peut tourner à côté"""
        q = self.q
        air = Air(q.large, q.fin, int(q.fixe["graine"]), max(1, min((os.cpu_count() or 2) - 1, 8)))
        self.grille = air.H, air.W
        n = max(1, int(np.ceil(1 / q.ips / PAS - .25)))
        dt, feu, avant = 1 / q.ips / n, self._source(), int(round(q.fixe["avance"] * q.ips))
        total, vu, m = len(q.F) + avant, None, None
        try:
            for k in range(-avant, len(q.F)):
                f = max(k, 0)
                R = {a: float(q.R[a][f]) * .01 for a in ("intensite", "vie", "turbulence", "vent")}
                if q.formes and q.formes[f] is not vu:
                    vu, m = q.formes[f], q.masque(f)
                a, b = q.lieu[max(k - 1, 0)], q.lieu[f]
                v = (b - a) * q.ips
                for e in range(n):
                    if self.stop:
                        return
                    c = a + (b - a) * ((e + 1) / n)
                    feu.place(*c, *v, dt) if q.source == FOYER else feu.place(m, *v)
                    air.avance(dt, feu, R)
                if k >= 0:
                    self._range(k, air)
                self.part = (k + avant + 1) / total
        finally:
            air.ferme()

    def _range(self, k, air):
        a = np.clip(feuille(air.chaud, air.fume) + .5, 0, 255)
        ralenti._ecrit(self.chemin(k), a)
        for x, y, age, graine in air.k[air.k[:, 2] < 1]:
            self.points.append((x, y, age, graine, k))
        if not len(self.points) or self.points[-1][4] != k:      # une image sans braise tient quand même sa place
            self.points.append((0, -9, 1, 0, k))

    def chemin(self, k):
        return os.path.join(self.d, f"feu_{k + 1:05d}.jpg")

    def ferme(self, garde_=False):
        """garde_ : le feu va servir. Sinon ses images, écrites ici, s'en vont"""
        self.stop = True
        if self.fil:
            self.fil.join()
        if not garde_:
            shutil.rmtree(self.d, ignore_errors=True)


# ---------------------------------------------------------------- poser
def _maille(c, nom):
    """Les braises : un point par braise et par image, dans les unités de la compo"""
    q, P = c.q, np.array(c.points, np.float32)
    h = q.h / 100
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(P))
    co = np.column_stack([(P[:, 0] - q.large / 2) * h, (.5 - P[:, 1]) * h, np.zeros(len(P))]).astype(np.float32)
    me.vertices.foreach_set("co", co.ravel())
    for n, a in (("f_image", P[:, 4] + int(q.F[0])), ("f_age", P[:, 2]), ("f_graine", P[:, 3]), ("f_qui", P[:, 3] * 7919 % 1)):
        me.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", np.ascontiguousarray(a, np.float32))
    me.update()
    return me


def pose(o, i, c):
    """Le calque montre le feu que vient de finir c"""
    nom = f"AK Feu · {o.name}"
    p = c.chemin(0)
    if bpy.data.filepath:                               # le projet et ses images se déplacent ensemble
        try:
            p = bpy.path.relpath(p)
        except ValueError:                              # deux disques différents, sous Windows
            pass
    img = bpy.data.images.load(p, check_existing=False)
    img.name, img.source, img["ak_fabrique"] = nom, "SEQUENCE", True
    img.colorspace_settings.name = "Non-Color"
    h = bpy.data.objects.new(nom, _maille(c, nom))
    h["ak_interne"], h["image"], h["signe"] = 1, img, c.q.signe
    h["taille"], h["debut"], h["images"], h["grille"] = c.q.taille, int(c.q.F[0]), len(c.q.F), list(c.grille)
    o[f"ak_feu{i}"] = h
    fx.rebuild(o)


def feux(o):
    return [i for i, k, _on in stack(o) if k == KIND]


def a_refaire(o, i, s=None):
    """Rien de calculé, ou plus le bon"""
    h = garde(o, i)
    return h is None or h["signe"] != empreinte(o, i, s)


def calcule(o, i, s=None):
    """Tout d'un coup, sans fenêtre : le terminal, une IA, un rendu en arrière-plan"""
    c = Calcul(o, i, s)
    c.suit()
    if c.faute:
        c.ferme()
        raise c.faute if isinstance(c.faute, Echec) else Echec(str(c.faute))
    pose(o, i, c)
    return c


def tout_de_suite(nom, i):
    """Un feu qu'on vient d'ajouter se calcule sans qu'on le demande"""
    o = bpy.context.object
    if o and o.name == nom and i in feux(o) and garde(o, i) is None and bpy.ops.nemo_kit.feu.poll():
        w = bpy.context.window or next(iter(bpy.context.window_manager.windows), None)
        if w:
            with bpy.context.temp_override(window=w):
                bpy.ops.nemo_kit.feu("INVOKE_DEFAULT", i=i)


def ajoute(o, i):
    """Appelé par la commande qui ajoute un effet (fx_ops.py)"""
    if not bpy.app.background and in_comp(bpy.context.scene):
        bpy.app.timers.register(partial(tout_de_suite, o.name, i), first_interval=.2)
