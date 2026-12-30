"""Les onglets des volets à gauche du volet plutôt qu'à droite, au choix, comme dans l'éditeur Propriétés de Blender.
Blender dessine les onglets du côté où la région est accrochée. Nos volets remplissent leur zone : retourner la région ne déplace que ses onglets."""
import bpy
from . import etapes, onglets_icones, panes, units
from .fichiers import Choix

choix = Choix("onglets.json", {"gauche": False})         # le même pour tous les projets et toutes les dispositions


def actif():
    return choix.all()["gauche"]


def bande(r):
    """(début, fin) de la bande d'onglets dans cette région, en pixels. C'est la région qui dit son côté, pas le choix : elle ne suit qu'au tour d'après"""
    n = onglets_icones.bande() * bpy.context.preferences.system.ui_scale
    return (0, n) if r.alignment == "LEFT" else (r.width - n, r.width)


def pose():
    """Chaque groupe de volets a ses onglets du côté choisi, fenêtres détachées comprises. Un projet enregistré avec l'autre côté suit aussi"""
    cote = "LEFT" if actif() else "RIGHT"
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            r = next((r for r in a.regions if r.type == "UI"), None) if panes.side_of(a) else None
            if r and r.alignment != cote:
                with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r):
                    bpy.ops.screen.region_flip()


def _veille():
    if not etapes.occupe() and not units.gesture("NEMO_KIT_OT_") and not bpy.app.driver_namespace.get("ak_chantier"):      # personne n'est en train de découper l'écran
        pose()


class AK_OT_tabs_left(bpy.types.Operator):
    "Montrer les onglets à gauche des volets, comme dans l'éditeur Propriétés de Blender, ou à droite. Vaut pour tous les projets, en texte comme en icônes"
    bl_idname = "nemo_kit.tabs_left"
    bl_label = "Onglets à gauche"

    def execute(self, context):
        choix.put("gauche", not actif())
        pose()
        return {"FINISHED"}


FIND = [("Onglets à gauche", "Onglets, icônes, volets, panneaux, côté, gauche, droite, tabs left, tabs right, sidebar", "nemo_kit.tabs_left", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_tabs_left)
    panes.veille.append(_veille)


def unregister():
    panes.veille.remove(_veille)
    bpy.utils.unregister_class(AK_OT_tabs_left)
