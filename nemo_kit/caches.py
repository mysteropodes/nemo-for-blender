"""Les caches d'un calque, les siens et ceux de ses dossiers. Un masque dessiné sur un calque est un cache comme les autres, dont la forme n'appartient qu'à lui"""
import json
import bpy

DRAWN = "ak_masque"                                     # posé sur la forme d'un masque dessiné


# ---------------------------------------------------------------- lecture
def target(q):
    return q.coll or q.obj


def on(q):
    """Ce cache agit-il ? Un masque dont l'œil est fermé, ou réglé sur Aucun, garde son tracé et ne découpe rien"""
    return target(q) is not None and q.vu and q.op != "NONE"


def homes(o):
    """Le calque, puis chaque dossier où il est rangé"""
    out = [o]
    try:
        out += [bpy.data.objects.get(n) for n in json.loads(o.get("ak_fxs", "") or "[0, []]")[1]]
    except (TypeError, ValueError, IndexError):
        pass
    return [x for x in out if x]


def groups(o):
    """Ses masques dessinés, ses caches, puis ceux de chaque dossier où il est rangé. Chaque groupe se calcule seul, et ne montre que ce que les autres montrent aussi"""
    out = []
    for x in homes(o):
        L = [q for q in x.ak_mattes if on(q)]
        out += [[q for q in L if q.dessin], [q for q in L if not q.dessin]]
    return [g for g in out if g]


def live(o):
    return [q for g in groups(o) for q in g]


def every(o):
    """Tous ses caches, même ceux qui n'agissent pas en ce moment"""
    return [q for x in homes(o) for q in x.ak_mattes if target(q)]


# ---------------------------------------------------------------- les masques dessinés, et les autres
def plain(o):
    """[(numéro, cache)] des calques et dossiers qui lui servent de cache"""
    return [(i, q) for i, q in enumerate(o.ak_mattes) if not q.dessin]


def drawn(o):
    """[(numéro, masque)] de ses masques dessinés, dans l'ordre où ils se calculent"""
    return [(i, q) for i, q in enumerate(o.ak_mattes) if q.dessin and q.obj]


def forms(o):
    return [q.obj for _i, q in drawn(o)]


def face(o):
    """La forme du masque choisi sur ce calque ; pour une forme de masque, elle-même"""
    x = getattr(o, "ak_masque_choisi", None)
    return o if DRAWN in o else x if x is not None and x in forms(o) else None


def family(objs):
    """Ces calques, chacun suivi des formes de ses masques : ce qui est animé chez l'un l'est souvent chez les autres"""
    return [x for o in objs for x in (o, *forms(o))]


def owner(o):
    """Le calque dont cette forme est un masque ; sinon la forme elle-même"""
    k = o.parent if o is not None and DRAWN in o else None
    return k if k is not None and o in forms(k) else o
