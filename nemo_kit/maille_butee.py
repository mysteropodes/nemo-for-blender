"""La butée d'un os posé sur une image : jusqu'où il plie. Un coude ne part plus à l'envers.
C'est une contrainte de Blender : le projet se rend pareil sans le kit."""
import math
from .reperes import T

NOM, DEPART = "NK Butée", math.radians(45)


def lue(p):
    """La butée de cet os, ou None"""
    c = p.constraints.get(NOM) if p else None
    return c if c and c.type == "LIMIT_ROTATION" else None


def bornes(p):
    """(le moins, le plus), en radians"""
    c = lue(p)
    return (min(c.min_z, c.max_z), max(c.min_z, c.max_z)) if c else (-math.inf, math.inf)


def tient(p, angle):
    """Cet angle, arrêté par la butée"""
    a, b = bornes(p)
    return max(a, min(b, angle))


def _joue(rig, p):
    """Tous les angles que prend déjà cet os : ses clés, et celui du moment"""
    chemin = p.path_from_id("rotation_euler")
    return [p.rotation_euler.z] + [k.co.y for fc in T().curves_for(rig, chemin) if fc.array_index == 2 for k in fc.keyframe_points]


def met(rig, p):
    """Une butée neuve laisse à l'os tout ce qu'il fait déjà : l'image ne change pas en l'allumant"""
    c = lue(p)
    if c is None:
        L = _joue(rig, p)
        c = p.constraints.new("LIMIT_ROTATION")
        c.name, c.owner_space, c.use_limit_z = NOM, "LOCAL", True
        c.min_z, c.max_z = max(-math.pi, min(-DEPART, *L)), min(math.pi, max(DEPART, *L))
        if max(abs(v) for v in L) > math.pi:            # il fait plus d'un tour : aucune butée ne le laisserait faire
            c.min_z, c.max_z = -math.pi, math.pi
    return c


def enleve(p):
    c = lue(p)
    if c:
        p.constraints.remove(c)
    return bool(c)
