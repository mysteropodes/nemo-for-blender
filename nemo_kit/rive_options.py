"""Comment un calque Rive se joue : sa taille, le cadrage de l'artboard dedans, son fond, la boucle d'une animation, l'instance du ViewModel, la souris.
Tout est rangé dans la fiche du calque (rive_calque) ; ce qui n'y est pas vaut « comme le fichier », et un calque d'avant ne se recalcule pas.
« lie » : une animation jouée seule suit aussi les réglages du ViewModel. Un calque de la 0.8.3 ou d'avant ne l'a pas, et garde son image."""

CLE = "ak_riv"                                          # la fiche du calque : fichier, artboard, ce qu'il joue, et quel contrôle porte quel réglage
CADRES = ((1, "Contenir", "Tout l'artboard, sans le déformer"), (2, "Couvrir", "Tout le calque est rempli, les bords de l'artboard peuvent dépasser"), (0, "Étirer", "L'artboard prend la forme du calque"),
          (5, "Taille réelle", "Un pixel de l'artboard reste un pixel"), (7, "Remettre en page", "L'artboard prend la taille du calque et se réorganise, si son auteur l'a prévu"))
PLACES = (((0, 0), "Centre"), ((0, -1), "Haut"), ((0, 1), "Bas"), ((-1, 0), "Gauche"), ((1, 0), "Droite"), ((-1, -1), "Haut gauche"), ((1, -1), "Haut droite"), ((-1, 1), "Bas gauche"), ((1, 1), "Bas droite"))
BOUCLES = ((-1, "Comme le fichier"), (0, "Une fois"), (1, "En boucle"), (2, "Aller-retour"))
SOURIS = ((2, "Souris", "point"), (2, "Clic", "boolean"))      # deux contrôles de plus : où elle est, en pixels du calque, et si son bouton est enfoncé


def facon(d, planche):
    """(cadre, instance, boucle) pour le moteur. Le cadre est None quand le calque a la taille de l'artboard et garde son fond"""
    w, h = d["taille"]
    pareil = [w, h] == [planche["w"], planche["h"]]
    cadre = None if pareil and not d.get("nu") and not d.get("souris") else (w, h, 1 if pareil else d.get("cadre", 1), *d.get("place", (0, 0)), 1, int(bool(d.get("nu"))))
    return cadre, d.get("inst", -2 if d.get("lie") else -1), d.get("boucle", -1) if d["sorte"] == 1 else -1


def ecoute(planche, d):
    """Ce que joue le calque réagit-il à la souris ?"""
    M = planche["machines"]
    m = next((x for i, x in enumerate(M) if (i == d["n"] if d["sorte"] == 2 else d["sorte"] == 0 and x["name"] == planche["default"])), None)
    return bool(m and m.get("mouse"))
