"""Un dossier et son contrôle : lire lequel va avec lequel"""
import bpy

EDGE = "ak_cadre"                                       # le repère d'une compo posée (comp_layer.py)


# ---------------------------------------------------------------- lecture
def is_ctl(o):
    return o is not None and KEY in o and not isinstance(o, bpy.types.Collection)


def inner(o):
    """Objet de travail d'un dossier : jamais montré dans la liste des calques"""
    return KEY in o or LOW in o or EDGE in o


def ctl(c):
    o = c.get(KEY) if c else None
    return o if isinstance(o, bpy.types.Object) else None


def folder(o, scene=None):
    """Le dossier que ce contrôle commande"""
    return next((c for c in (scene or bpy.context.scene).collection.children_recursive if c.get(KEY) == o), None) if is_ctl(o) else None


def folder_any(o):
    """Le même, dans n'importe quelle compo"""
    return next((c for c in bpy.data.collections if c.get(KEY) == o), None)


def homes(scene):
    """{calque, contrôle ou dossier: [dossiers qui le contiennent, du plus proche au plus lointain]}"""
    out = {}

    def walk(c, chain):
        for o in c.objects:
            out[o] = chain
        for k in c.children:
            out[k] = chain
            walk(k, [k] + chain)
    walk(scene.collection, [])
    return out


def items(objs, scene=None):
    """Calques et contrôles choisis → calques et dossiers"""
    return [folder(o, scene) or o for o in objs]


# ---------------------------------------------------------------- ouvrir un dossier seul
def inside(scene):
    """Le dossier ouvert seul, comme une précomp qu'on double-clique"""
    return next((c for c in scene.collection.children_recursive if c.name == scene.ak_dans), None) if scene.ak_dans else None


KEY, BACK, LOW = "ak_ctl", "ak_fond", "ak_dessous"      # sur le contrôle : lui-même, son objet du dessous ; sur l'objet du dessous : sa marque
