"""Recalculer une compo sans déranger celle qu'on regarde. Blender range la place calculée d'un calque dans le calque lui-même, une seule pour toutes les compos :
faire la vignette d'une autre compo y laissait la sienne, et le cadre de sélection, ses poignées et les outils se posaient à côté du calque."""
import bpy
from .units import in_comp


def _ouvertes():
    return [(w.scene, w.view_layer) for w in bpy.context.window_manager.windows if not w.screen.is_temporary and in_comp(w.scene)]


def avant(scene):
    """La compo ouverte finit d'abord ce qu'elle avait à refaire : ensuite, un écart ne peut venir que de l'autre"""
    L = [(s, vl) for s, vl in _ouvertes() if s != scene]
    for _s, vl in L:
        vl.update()
    return L


def apres(L):
    """Chaque calque de la compo ouverte reprend sa place"""
    for s, vl in L:
        dg = vl.depsgraph
        faux = [o for o in s.objects if o and o.evaluated_get(dg).matrix_world != o.matrix_world]
        for o in faux:
            o.update_tag(refresh={"OBJECT"})
        if faux:
            vl.update()
