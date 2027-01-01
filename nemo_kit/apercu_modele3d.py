"""Les modèles 3D importés dans l'aperçu : ouvre le moteur 3D à côté de celui des calques, et garde ce qu'il a déjà reçu d'une série d'images à l'autre.
S'il manque, ou s'il tombe en panne, ces compos-là restent à Blender ; les autres gardent le moteur 2D."""
import glob
import os
import threading
import bpy
from . import rangement
from .decor_marques import modele
from .eclairage import est
from .moteur_3d import Moteur, bibliotheque

NOM = " · 3D 1"                                         # dans la clé de chaque image d'une compo qui montre un modèle : à changer si ses images changent
_la = {"moteur": None, "taille": None, "magasin": None, "ouverts": None, "en_cours": False, "panne": None}


def montre(scene):
    """Un modèle, ou un calque qu'une lampe éclaire"""
    return any(modele(o) or est(o) for o in scene.objects)


def nom(scene):
    """À ajouter à la clé des images de cette compo"""
    return NOM if montre(scene) and permis() else ""


# ---------------------------------------------------------------- une panne ne se répète pas
def _temoin(pid=0):
    return os.path.join(rangement.dossier("moteur_2d"), f"ouverture3d-{pid or os.getpid()}")


def _version():
    q = os.stat(bibliotheque())
    return f"{bpy.app.version_string} {q.st_size} {int(q.st_mtime)}"


def _perdus():
    return [p for p in glob.glob(_temoin("*")) if not rangement.vivant(int(p.rsplit("-", 1)[1]))]


def permis():
    """Y a-t-il un moteur 3D ici, qui n'a pas emporté Blender la dernière fois ?"""
    if _la["panne"] is None:
        _la["panne"] = bibliotheque() is None
        for p in _perdus() if not _la["panne"] else ():
            with open(p, encoding="utf-8") as h:
                _la["panne"] |= h.read() == _version()
    return not _la["panne"]


def rallume():
    for p in _perdus():
        os.remove(p)
    oublie()
    _la["panne"] = None


def _range():
    if os.path.exists(_temoin()):
        os.remove(_temoin())


# ---------------------------------------------------------------- le moteur
def _ouvre(taille):
    try:
        m = Moteur(*taille)
        if _la["taille"] == taille:
            _la["moteur"] = m
        else:                                           # la compo a changé de taille pendant ce temps
            m.ferme()
    except Exception as e:                              # pas de carte qui convienne
        print("Nemo Kit, aperçu 3D :", e)
        _la["panne"] = True
    _range()


def pret(scene):
    """Le moteur est-il ouvert ? Il s'ouvre à côté, sans faire attendre. Une compo sans modèle n'en a pas besoin"""
    if not montre(scene) or not permis():
        return True
    r = scene.render
    taille = r.resolution_x, r.resolution_y
    if _la["taille"] != taille:
        oublie()
        _la["taille"] = taille
        with open(_temoin(), "w", encoding="utf-8") as h:
            h.write(_version())
        threading.Thread(target=_ouvre, args=(taille,), daemon=True).start()
    return _la["moteur"] is not None


def accepte():
    """Ce que demande lit_compo.ouvre : le juge de chaque modèle, ou None quand ils restent tous à Blender"""
    if not permis():
        return None
    from .modele3d_moteur import accepte as juge
    return juge


def ouvre(compo, m2):
    """Une série d'images commence : ses modèles se mêlent d'eux-mêmes à ses calques"""
    if not compo.modeles and not compo.eclaires:
        return
    from .modele3d_moteur import Modeles
    from .modele3d_pieces import Magasin
    _la["magasin"] = _la["magasin"] or Magasin()
    _la["en_cours"] = True
    _la["ouverts"] = Modeles(compo, m2, _la["moteur"], _la["magasin"])


def fautif():
    """Un défaut vient d'arriver : est-ce avec un modèle ? Les autres compos gardent alors le moteur 2D"""
    if _la["en_cours"]:
        _la["panne"] = True
    return _la["en_cours"]


def ferme():
    q, _la["ouverts"], _la["en_cours"] = _la["ouverts"], None, False
    if q is not None:
        q.ferme()
        _la["magasin"].menage(_la["moteur"])


def oublie():
    """Autre projet, autre taille, ou kit éteint"""
    ferme()
    if _la["moteur"] is not None:
        _la["moteur"].ferme()
    _la.update(moteur=None, taille=None, magasin=None)
