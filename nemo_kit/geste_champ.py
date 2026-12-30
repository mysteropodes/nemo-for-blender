"""Un nombre vient de changer dans un champ de Blender : l'a-t-on tiré à la souris, ou tapé ? Blender ne le dit pas, le système si.
Tiré, chaque calque garde son écart ; tapé, tous prennent la même valeur."""
import sys
from .natif import C

BAS, HAUT, TIRE, TOUCHE = 1, 2, 6, 10                   # évènements du Mac
ENTREE, TAB = 0x0D, 0x09                                # touches de Windows
_mac = []


def _depuis(k):
    """Secondes depuis le dernier évènement de cette sorte"""
    if not _mac:
        f = C.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices").CGEventSourceSecondsSinceLastEventType
        f.restype, f.argtypes = C.c_double, [C.c_int32, C.c_uint32]
        _mac.append(f)
    return _mac[0](0, k)


def lit(bas, haut, tire, touche):
    """D'après l'âge des derniers évènements : bouton enfoncé, relâché, souris tirée, touche"""
    if bas < haut:                                      # le bouton est enfoncé : on tire, ou on a cliqué ailleurs pour valider ce qu'on a tapé
        return tire < bas
    return haut < touche                                # relâché après la dernière touche : les petites flèches du champ


def tire():
    """Vrai si la valeur vient de la souris. Un système qui ne sait pas répondre : vrai, personne ne perd son écart"""
    try:
        if sys.platform == "darwin":
            return lit(*(_depuis(k) for k in (BAS, HAUT, TIRE, TOUCHE)))
        if sys.platform == "win32":
            on = lambda k: bool(C.windll.user32.GetAsyncKeyState(k) & 0x8000)
            return on(1) or on(2) or not (on(ENTREE) or on(TAB))
    except (OSError, AttributeError):
        pass
    return True
