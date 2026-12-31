"""Poser un dosage sur un effet, l'enlever, choisir sa zone. Ce qu'il fait à l'image est dans fx_dosage.py"""
from . import caches, fx, fx_dosage_lu as lu, fx_table
from .comp import PX
from .dossier_effets import SPREAD, UNDER
from .fx_pile import prop, stack, where
from .reperes import scenes

# ceux qui ne se dosent pas : ils refont le tracé, sèment des copies, changent l'heure ou remplacent la forme. Il n'y a pas d'image « avant » à laquelle les mêler
TRACES = fx_table.PATHS | {"mask", "tube", "rope", "shatter", "tile", "echo", "poster", "turn", "repeat", "effector", "cloneur", "follow", "shift", "texte", "chemin", "vertical", "boite", "souligne", "ecrire", "frappe"}
FORME = {"rough", "choke", "mirror", "kaleido"}         # sur une image, oui ; sur une forme, ils refont son bord ou la recopient
BORD_FAIT = {"turb", "wave", "twirl", "bulge", "pin", "disp", "warp", "bezier", "maille", "bend", "polar", "lens", "haze", "transfo", "glitch", "ripple", "boil", "secousse"}       # déforment la géométrie : pas de zone au tracé libre, qui la déchirerait

SANS, ZONE = "Le dosage ne va pas sur ce calque", "Le masque de la zone est resté sur l'autre calque"


def peut(o, kind):
    """Cet effet peut-il être dosé sur ce calque ?"""
    w = where(o)
    if kind in fx_table.CONTROL or w in ("", "3"):
        return False
    if w == "A":
        return kind != "poster"
    if w == "D":
        return "ak_filme" in o or bool(o.get("ak_bloc")) and kind in fx_table.GROUPED or kind in {*SPREAD, *UNDER} - {"rough", "repeat"}
    return kind not in TRACES and not (w == "F" and kind in FORME)


def masques(o, kind=""):
    """Les masques dessinés du calque qui peuvent servir de zone à cet effet"""
    return [q for _n, q in caches.drawn(o)] if where(o) in ("F", "I") and not (kind in BORD_FAIT and not image_seule(o, kind)) else []


def image_seule(o, kind):
    """Sur une image, certains effets lisent l'image ailleurs au lieu de bouger la géométrie"""
    from .fx_noeuds import image_node
    from .fx_plus import UV
    return kind in UV and image_node(o) is not None


def milieu(o):
    """→ (centre x, centre y, largeur, hauteur) de ce que montre le calque, en pixels, y vers le bas"""
    from .fx_cadre import frame
    if where(o) in ("A", "D"):
        s = next(iter(scenes(o)), None)
        return (0.0, 0.0, float(s.render.resolution_x), float(s.render.resolution_y)) if s else (0.0, 0.0, 1920.0, 1080.0)
    x0, y0, x1, y1 = (v * PX for v in frame(o))
    return (x0 + x1) / 2, -(y0 + y1) / 2, x1 - x0, y1 - y0


def pose(o, i, kind):
    """Le dosage au départ : l'effet entier, sans zone. Rend faux s'il n'est pas possible"""
    if not peut(o, kind):
        return False
    if lu.on(o, i):
        return True
    if kind in fx_table.FINE and prop(i, "qualite") in o:      # le flou d'un projet d'avant ne sait pas se mêler à la forme nette
        o[prop(i, "qualite")] = 1.0
    x, y, w, h = milieu(o)
    depart = {"z_x": x, "z_y": y, "z_l": max(20, w * .6), "z_h": max(20, h * .6), "z_doux": min(40, max(4, min(w, h) * .1))}
    for q in lu.REGLAGES:
        fx.declare(o, i, q)
        o[prop(i, q[0])] = round(float(depart.get(q[0], q[3])), 1)
    fx.save(o, stack(o))
    return True


def retire(o, i):
    fx.forget(o, i, lu.TOUT)
    fx.save(o, stack(o))


def numero(o, masque):
    """Le numéro de ce masque sur son calque ; il en reçoit un la première fois"""
    pris = [q.obj.get(lu.NUMERO, 0) for q in masques(o) if q != masque]
    n = masque.obj.get(lu.NUMERO, 0)
    if not n or n in pris:
        n = masque.obj[lu.NUMERO] = max(pris, default=0) + 1
    return n


def zone(o, i, genre, masque=None):
    """genre : l'un de ceux de fx_dosage_lu ; masque : le masque dessiné du calque. Il cesse de découper le calque, son œil le rend"""
    o[prop(i, lu.GENRE)] = int(genre)
    if genre == lu.DESSINEE:
        o[prop(i, lu.MASQUE)] = numero(o, masque)
        masque.vu = False
    else:
        o.pop(prop(i, lu.MASQUE), None)
    fx.save(o, stack(o))


def retourne(o, i):
    o[prop(i, lu.ENVERS)] = int(not o.get(prop(i, lu.ENVERS), 0))
    fx.save(o, stack(o))


def recopie(o, i, kind, v, ailleurs=False):
    """Repose un dosage copié ; v : {réglage : valeur}, les siens s'y trouvent parmi d'autres. ailleurs : il vient d'un autre calque, dont les masques ne sont pas ici.
    → ce qui n'a pas pu suivre, ou rien"""
    if lu.FORCE not in v:
        return ""
    if not pose(o, i, kind):
        return SANS
    for k in lu.TOUT:
        if k in v:
            o[prop(i, k)] = float(v[k]) if k in lu.CLES else int(v[k])
    if ailleurs and o[prop(i, lu.GENRE)] == lu.DESSINEE:
        o[prop(i, lu.GENRE)] = lu.AUCUNE
        o.pop(prop(i, lu.MASQUE), None)
        return ZONE
    return ""
