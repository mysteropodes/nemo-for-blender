"""Les caches d'un calque, les siens et ceux de ses dossiers"""
import json
import bpy


# ---------------------------------------------------------------- lecture
def target(q):
    return q.coll or q.obj


def groups(o):
    """Ses caches, puis ceux de chaque dossier où il est rangé"""
    out = [o]
    try:
        out += [bpy.data.objects.get(n) for n in json.loads(o.get("ak_fxs", "") or "[0, []]")[1]]
    except (TypeError, ValueError, IndexError):
        pass
    return [g for g in ([q for q in x.ak_mattes if target(q)] for x in out if x) if g]


def live(o):
    return [q for g in groups(o) for q in g]
