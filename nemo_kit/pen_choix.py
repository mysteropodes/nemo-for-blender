"""Ce que la plume et les outils de forme dessinent quand un calque est choisi : un masque sur ce calque, ou une forme sur le sien. Le choix de l'utilisateur tient jusqu'à ce qu'il en change, les images d'un côté, les autres calques de l'autre.
Sans choix : un masque sur une image, une forme ailleurs ; et la plume continue par un masque à côté d'un masque choisi."""
from . import masques
from .caches import DRAWN, owner
from .fx_noeuds import image_node
from .outil_actif import current
from .outils_familles import SHAPES
from .reperes import in_comp

FORME, MASQUE = "FORME", "MASQUE"
OUTILS = ("PEN", "ROTO", *SHAPES)
_dit = {}                                               # « image » ou « autre » : le choix fait à la main, oublié à la fermeture de Blender


def _sorte(k):
    return "image" if image_node(k) is not None else "autre"


def cible(context):
    """Le calque qui recevrait le masque : le seul choisi. Pendant qu'un masque se dessine, celui qu'il découpera"""
    o = context.object
    if o is None or not o.select_get() or len(context.selected_objects) != 1:
        return None
    k = context.scene.objects.get(o["ak_roto"]) if "ak_roto" in o else owner(o)
    return k if masques.able(k) and not k.hide_select else None


def fait(context):
    """FORME ou MASQUE : ce que donnera le prochain clic dans le vide"""
    if current(context) == "ROTO":                      # cet outil-là ne fait que des masques
        return MASQUE
    o, k = context.object, cible(context)
    if k is None:
        return FORME
    if "ak_roto" in o:
        return MASQUE
    if _sorte(k) in _dit:
        return _dit[_sorte(k)]
    if o.type == "CURVE" and DRAWN not in o:            # une forme choisie : la plume continue son tracé
        return FORME
    return MASQUE if image_node(k) is not None or current(context) == "PEN" and masques.chosen(k)[1] is not None else FORME


def decoupe(context):
    """Le calque que la prochaine forme découpera, ou None si elle a son propre calque"""
    return cible(context) if fait(context) == MASQUE else None


def pose(context, quoi):
    k = cible(context)
    if k is not None:
        _dit[_sorte(k)] = quoi


def neuve():
    """Une forme vient de naître sur son calque : le geste suivant ne la découpe pas"""
    if _dit.get("autre") == MASQUE:
        del _dit["autre"]


def montre(context):
    """Faut-il proposer le choix ? La plume ou un outil de forme en main, et un calque qui peut recevoir un masque"""
    return context.mode == "OBJECT" and in_comp(context.scene) and current(context) in OUTILS and cible(context) is not None
