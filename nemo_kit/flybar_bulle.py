"""L'infobulle de la barre flottante : une phrase au-dessus de la barre. Celle de Blender s'ouvre sous la souris, par-dessus les réglages qu'on vient d'ouvrir."""
from .gfx import width
from .rulers import rgb
from .style import FAINT, PANEL2, TEXT

HAUT, JEU = 20, 4                                       # hauteur de la bulle et son écart avec la barre, en points
DIT = {"brush": "La brosse, sa taille et son opacité", "shadow": "Trace la limite d'une ombre : le pot s'y arrête, le rendu ne la montre pas", "sym": "Le trait se répète de l'autre côté de l'axe",
       "persp": "Les traits se redressent vers les points de fuite", "curve": "Le trait suit une ligne, une ellipse ou une courbe", "predict": "Une ligne, une ellipse ou un rectangle tracés à la main deviennent nets",
       "multi": "Le trait se pose aussi sur les autres dessins", "grid": "Une grille sur la compo, absente du rendu", "look": "Voir en gris ou en contraste, sans changer le rendu", "flip": "Rester appuyé : les dessins voisins défilent",
       "mirror": "Retourne la vue pour contrôler le dessin", "pot": "Les réglages du remplissage", "marks": "Montrer ou cacher les traits d'ombre", "trim": "Entourer un bout de trait : il s'arrête aux croisements",
       "box": "Glisser un rectangle sur les traits", "lasso": "Entourer les traits", "cadre": "Une feuille plus grande que l'image, et le trajet de la caméra dessus", "plan": "Où se pose le dessin dans l'espace", "pose": "Cliquer sur un objet, un volume ou un trait : le plan s'y pose",
       "forms": "Des volumes simples sur lesquels dessiner", "orbit": "Alt + glisser pour tourner ; un clic ici revient à la caméra"}


def phrase(hot, fold):
    """Ce que dit la bulle pour ce qu'il y a sous la souris, ou rien"""
    if not hot:
        return ""
    return DIT.get(hot[1], "") if hot[0] == "tile" else {"grip": "Glisser pour déplacer la barre", "fold": "Déplier la barre" if fold else "Replier la barre"}.get(hot[0], "")


def place(w, x, top, view, u):
    """(x0, y0, x1, y1) d'une bulle large de w, centrée en x au-dessus de top, sans sortir de la vue sur les côtés"""
    a = round(max(view[0] + u(4), min(view[2] - u(4) - w, x - w / 2)))
    return a, round(top + u(JEU)), round(a + w), round(top + u(JEU + HAUT))


def dessine(p, words, hot, fold, x, top, view, u):
    """Ajoute la bulle au dessin de la barre. top : le haut de tout ce qui est ouvert → sa place, ou None"""
    s = phrase(hot, fold)
    if not s:
        return None
    z = place(width(s, u(10)) + u(16), x, top, view, u)
    p.rect(*z, rgb(PANEL2)[:3] + (.98,), u(5), rgb(FAINT), 1)
    words.append((z[0] + u(8), z[1] + u(6.5), s, TEXT))
    return z
