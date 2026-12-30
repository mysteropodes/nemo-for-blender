"""La leçon des parcours guidés sur les modèles 3D : une petite fusée, son animation, et l'image qui l'éclaire"""
import os
import bpy
from . import ambiance, ambiance_ui, eclairage, modele3d, modele3d_temps as temps, modele3d_ui, panes, parcours_lieux as at
from .decor_marques import modele
from .parcours_gestes import Course, S, Step, every, is_picked, pick, playing, show, yes
from .parcours_lecons_088 import PROPS
from .parcours_lieux import obj

FUSEE = "Fusée"
TOUR = f'["{eclairage.TOUR}"]'                           # la ligne « Rotation » de l'image d'ambiance, dans la timeline
FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fusee.glb")      # faite par outils/fusee.py


def decollage(_s):
    """La fusée, éclairée par une pièce claire"""
    o, _neuve = modele3d.ajoute(bpy.context, FICHIER)
    o.name = FUSEE
    ambiance.prete(bpy.context, "interior")
    pick()


def fusee():
    """La fusée choisie, ses réglages en vue"""
    panes.show(bpy.context, PROPS)
    return pick(FUSEE)


def image():
    o = ambiance.du(S())
    panes.show(bpy.context, PROPS)
    return pick(o.name) if o else False


def lue(cle, vide=0):
    o = obj(FUSEE)
    return o.get(cle, vide) if o and modele(o) else vide


def eclaire(cle):
    o = ambiance.du(S())
    return o.get(cle) if o else None


nom = lambda: ambiance.du(S()).name if ambiance.du(S()) else ""
reglages = lambda: at.pane(PROPS, modele3d_ui.AK_PT_modele3d.__name__)
lumiere = lambda: at.pane(PROPS, ambiance_ui.AK_PT_ambiance.__name__)

model = Course("modele3d", "Un modèle 3D dans la compo", decollage, [
    Step("Choisis la fusée", "C'est un modèle 3D, posé comme un calque. Clique sur Fusée, dans la liste.",
         lambda: at.label(FUSEE), is_picked(FUSEE), yes, lambda: pick()),
    Step("Change d'animation", "Le fichier en contient deux. Ouvre Animation et choisis Tourne.",
         reglages, lambda: lue(temps.CLIP, ""), None, fusee),
    Step("Accélère", "Tire Vitesse vers la droite.",
         reglages, lambda: round(lue(temps.VITESSE, 100.0)), None, fusee),
    Step("Regarde", "Lance la lecture : l'animation tourne en boucle.",
         lambda: at.play(), playing, yes, fusee),
    Step("Choisis l'image d'ambiance", "C'est elle qui éclaire la fusée. Clique sur son nom.",
         lambda: at.label(nom()), lambda: bool(ambiance.du(S())) and ambiance.du(S()).select_get(), yes, fusee),
    Step("Change la lumière", "Clique sur Couchant : la fusée est éclairée par ce ciel, et le reflète.",
         lumiere, lambda: eclaire("ak_ambiance_nom"), None, image),
    Step("Tourne-la", "Tire la valeur de Rotation, dans la timeline : la lumière fait le tour de la fusée.",
         lambda: at.value(nom(), TOUR), lambda: eclaire(eclairage.TOUR), None, lambda: every(image(), show(nom(), TOUR))),
], end="Pour le tien, glisse un fichier .glb, .gltf, .fbx ou .obj dans la compo.", tip="Une fusée animée, sa vitesse, et l'image qui l'éclaire")
