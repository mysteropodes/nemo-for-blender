"""Les outils du kit entrent dans la barre de Blender une fois toutes leurs commandes inscrites.
Une touche d'outil dont la commande n'existe pas encore est gardée sans ses réglages : elle part à vide, et rien ne le dit"""
import bpy
from . import lasso, pen, pen_plume, points_souris, reshape, rig_tool, tools

_la = []


def tous():
    return [reshape.AK_T_points, lasso.AK_T_lasso, points_souris.AK_T_trace, rig_tool.AK_T_shapper, *pen.TOOLS, pen_plume.AK_T_feather, *tools.OUTILS]


def register():
    if bpy.app.background:
        return
    for t in tous():
        bpy.utils.register_tool(t)
        _la.append(t)


def unregister():
    while _la:
        bpy.utils.unregister_tool(_la.pop())
