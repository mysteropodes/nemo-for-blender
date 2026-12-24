"""Demander à Kease d'appliquer sa courbe"""
import sys
import bpy

TREE = "KeaseNodeTree"
_quiet = [False]


def there():
    """Kease est installé et activé. Son éditeur le prouve : effacé à la main ou en panne au chargement, il reste coché dans les préférences, et ouvrir sa zone échouerait"""
    return bpy.types.NodeTree.bl_rna_get_subclass_py(TREE) is not None


def press():
    """Applique la courbe affichée dans Kease, comme son bouton. Rend ce qui l'empêche, ou rien"""
    M = {n.rsplit(".kease.", 1)[-1]: m for n, m in sys.modules.items() if ".kease." in n and m}
    try:
        p, run = M["ui.panel"].get(), M["backend"].run
        curve, prefs = p.curve, p.prefs
    except (KeyError, AttributeError):
        return "Ouvrir d'abord le volet Kease"
    _quiet[0] = True
    try:
        run("apply_curve", prefs, curve=curve, section=None)
    except Exception as e:                              # il explique lui-même son refus
        return str(e)
    finally:
        _quiet[0] = False
