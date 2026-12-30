"""Les leçons des parcours guidés, suite : la console, qui trouve un effet, un calque ou une commande par son nom"""
import bpy
from . import parcours_lieux as at
from .parcours_gestes import Course, Step, every, is_picked, more, number, pick, take, yes
from .parcours_lecons_outils import effects
from .parcours_lieux import shape


def sun_and_moon(s):
    shape("Lune", "ELLIPSE", 240, (860, 380), at.SKY)
    shape("Soleil", "ELLIPSE", 260, (420, 380), at.SUN)


sun = lambda: every(pick("Soleil"), take("SELECT"))
middle = lambda: at.canvas()

finding = Course("chercher", "Tout trouver au clavier", sun_and_moon, [
    Step("Ajoute un effet", "La souris sur la compo, appuie sur ‹Ctrl+Espace›, tape flou, puis ‹Entrée› : l'effet va sur le calque choisi.",
         middle, effects, more, sun),
    Step("Trouve un calque", "‹Ctrl+Espace›, tape lune, puis ‹Entrée› : le calque est choisi, même tout en bas d'une longue liste.",
         middle, is_picked("Lune"), yes, sun),
    Step("Crée un calque", "‹Ctrl+Espace›, tape nul, puis ‹Entrée› : un objet nul s'ajoute à la compo.",
         middle, number, lambda was, now: now > was, sun),
    Step("Lance une commande", "‹Ctrl+Espace›, tape dupliquer, puis ‹Entrée›. Ce que montrent les menus se trouve ainsi, avec sa touche.",
         middle, number, lambda was, now: now > was, sun),
], end="Ce que tu utilises souvent remonte en tête. ‹Maj+Entrée› garde la console ouverte.", tip="Un effet, un calque ou une commande en trois lettres")
