"""Le dossier que dessine le calque d'un modèle 3D (modele3d.py) : le trouver, en donner une copie à un calque dont l'animation part à un autre moment, et jeter ceux qui ne servent plus."""
import bpy
from .decor_marques import MODELE, modele

NOM = "NK Modèle 3D"                                    # le modificateur et ses nœuds. Sans « AK » : fx_geo refait tous ceux qui commencent ainsi
NUMERO = "ak_modele3d_no"                               # sur le dossier : d'où il vient. Ses copies gardent le même


def noeuds(o):
    m = o.modifiers.get(NOM)
    return m.node_group if m else None


def dossier(o):
    """Le dossier que dessine vraiment ce calque : une copie du calque peut avoir reçu le sien"""
    g = noeuds(o)
    n = next((n for n in g.nodes if n.type == "COLLECTION_INFO"), None) if g else None
    return n.inputs["Collection"].default_value if n else None


def branche(o, c):
    next(n for n in noeuds(o).nodes if n.type == "COLLECTION_INFO").inputs["Collection"].default_value = c
    o[MODELE] = c


def jette(L):
    D = [o.data for o in L if o.data is not None]
    for o in L:
        bpy.data.objects.remove(o)
    bpy.data.batch_remove({d for d in D if not d.users})


def seul(o):
    """Ce calque a son animation à lui : une copie du dossier, si un autre calque le montre aussi"""
    c = dossier(o)
    if c is None or not any(q != o and modele(q) and dossier(q) == c for q in bpy.data.objects):
        return c
    neuf = bpy.data.collections.new(c.name)
    neuf[MODELE], neuf[NUMERO] = 1, c.get(NUMERO, c.name)
    P = {q: q.copy() for q in c.objects}
    for q, n in P.items():
        neuf.objects.link(n)
        if q.data is not None and (q.data.animation_data or getattr(q.data, "shape_keys", None)):
            n.data = q.data.copy()                      # ses formes ont leur propre temps
    for q, n in P.items():
        n.parent = P.get(q.parent, q.parent)
        n.matrix_parent_inverse = q.matrix_parent_inverse
        for x in (*n.modifiers, *n.constraints):
            for p in ("object", "target"):
                if getattr(x, p, None) in P:
                    setattr(x, p, P[getattr(x, p)])
        for b in n.pose.bones if n.pose else ():
            for x in b.constraints:
                if getattr(x, "target", None) in P:
                    x.target = P[x.target]
    o.modifiers[NOM].node_group = noeuds(o).copy()
    branche(o, neuf)
    return neuf


def inutiles():
    """Les dossiers de modèle que plus aucun calque ne montre"""
    vus = {dossier(o) for o in bpy.data.objects if modele(o)}
    return [c for c in bpy.data.collections if MODELE in c and c not in vus and c.library is None]


def menage():
    for g in [g for g in bpy.data.node_groups if g.name.startswith(NOM) and not g.users]:
        bpy.data.node_groups.remove(g)
    for c in inutiles():
        L = [o for o in c.objects if not o.users_scene and o.users_collection == (c,)]
        bpy.data.collections.remove(c)
        jette(L)
