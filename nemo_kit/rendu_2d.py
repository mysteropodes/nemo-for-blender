"""L'export par le moteur 2D. Il dessine la compo, et Blender écrit le fichier comme d'habitude : mêmes formats, même son, même avancement.
Au premier refus, au premier défaut, rien n'est perdu : Blender rend tout le film lui-même."""
from . import decor_marques, finesse
from .moteur_2d import SOI, bibliotheque

CHOIX = [("AUTO", "Automatique", "Le moteur 2D, bien plus rapide, quand il sait dessiner la compo ; sinon Blender. Un projet plus ancien se rend comme avant"),
         ("RAPIDE", "Moteur 2D", "Le moteur 2D même pour un projet plus ancien ; Blender prend le relais s'il ne sait pas le dessiner"), ("BLENDER", "Blender", "Toujours Blender")]
FINS = {"PNG16", "EXR16", "EXR32", "TIFF16"}
ESSAI = []                                              # appelées avec vrai quand le moteur commence un film, faux quand il a fini
COUPE = []                                              # rempli quand il a fait tomber Blender : plus d'essai jusqu'à la fin
REPRISE = []                                            # appelées quand Blender recommence le film
dernier = {}                                            # le dernier export : par qui, et pourquoi


def pour(s):
    """La compo que rend cette scène : elle-même, ou celle dont elle est la scène de passage"""
    return s.get(SOI, s.session_uid)


def voulu(s, genre, choix, image, taille):
    """Pourquoi ne pas essayer ? → None, ou la raison"""
    if COUPE:
        return "le moteur 2D a fait tomber Blender"
    if choix == "BLENDER":
        return "Blender est choisi"
    if choix == "AUTO" and finesse.MARQUE not in s:
        return "projet plus ancien"
    if genre == "PNG" and image in FINS:
        return "le moteur 2D dessine en 8 bits"
    if s.render.resolution_percentage != 100 or taille != "100":
        return "une autre taille que celle de la compo"
    if s.display_settings.display_device != "sRGB" or s.render.use_multiview or s.render.use_border or s.frame_step != 1:
        return "un réglage de sortie particulier"
    if decor_marques.du(s) is not None or s.camera is not None and s.camera.type == "CAMERA" and s.camera.data.dof.use_dof:
        return "une scène 3D, ou un flou de profondeur"  # le moteur sait les dessiner, mais pas encore tout à fait comme Blender
    return None if bibliotheque() else "pas de moteur 2D pour cet ordinateur"


def fait(s, *choix):
    """choix : comme voulu(). Essaie d'écrire tout le film par le moteur 2D → vrai s'il est écrit. Sinon, à Blender de le faire"""
    raison = voulu(s, *choix)
    essai = raison is None
    if essai:
        for f in ESSAI:
            f(True)
        try:
            from . import film_2d
            raison = film_2d.ecrit(s)
        except Exception as e:                          # un refus, ou un défaut du moteur : le film se fait quand même
            raison = e
        for f in ESSAI:
            f(False)
    if essai and raison is not None:
        for f in REPRISE:
            f()
    dernier.update(par="Blender" if raison is not None else "moteur 2D", raison=str(raison or ""))
    print("Nemo Kit, rendu par", dernier["par"], *([f": {raison}"] if raison is not None else ()), flush=True)
    return raison is None
