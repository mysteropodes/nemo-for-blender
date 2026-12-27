"""Dossiers de calques (Cmd+G). Un dossier est une collection de Blender :
il suit donc le projet partout, même sans Nemo Kit. L'ordre de la liste reste celui de l'empilement à l'image."""
import bpy
from bpy.props import BoolProperty
from . import decor_marques, maille_calque
from .dossiers_lus import branch, chosen, commit, content, flat, inner, marked, ordered, ordered_layers, parents, picked, span, tree
from .reperes import T


# ---------------------------------------------------------------- écriture
def _relink(scene, n, dest):
    to, here = dest or scene.collection, [scene.collection, *scene.collection.children_recursive]
    kind = "objects" if n[0] == "OBJ" else "children"
    if n[1].name not in getattr(to, kind):
        getattr(to, kind).link(n[1])
    for c in here:
        if c != to and n[1].name in getattr(c, kind):
            getattr(c, kind).unlink(n[1])


def _take(nodes, items):
    out = []
    for n in list(nodes):
        if n[1] in items:
            nodes.remove(n)
            out.append(n)
        elif n[0] == "COLL":
            out += _take(n[2], items)
    return out


def put(scene, items, dest=None, anchor=None, after=False):
    """Range des calques ou des dossiers dans `dest` (la racine pour None), avant ou après `anchor` (à la fin pour None)"""
    from .comp_lu import refused
    if refused(scene, items, dest):                     # une compo ne se range pas dans elle-même
        return
    items = maille_calque.along(items if dest is None else decor_marques.sans(None, items))       # une scène 3D reste à la racine : un dossier qui bouge la décalerait de sa caméra
    nodes = tree(scene)
    line = branch(nodes, dest)
    i = next((k + after for k, n in enumerate(line) if n[1] == anchor), len(line))
    stay = next((n for n in line[i:] if n[1] not in items), None)
    moved = _take(nodes, items)
    i = line.index(stay) if stay else len(line)
    line[i:i] = moved
    for n in moved:
        _relink(scene, n, dest)
    commit(scene, nodes)
    locks(scene)
    settle(scene)


def settle(scene):
    from . import mattes, precomp
    precomp.settle(scene)
    mattes.settle(scene)


def locks(scene):
    """Un dossier verrouillé verrouille ses calques ; en l'ouvrant, ceux qui l'étaient déjà le restent"""
    shut = marked(scene, "ak_lock")
    for o in scene.objects:
        if o in shut and not o.hide_select:
            o.select_set(False)
            o.hide_select = True
            o["ak_verrou"] = 1
        elif o not in shut and "ak_verrou" in o:
            o.hide_select = False
            del o["ak_verrou"]


def focus(context, c, extend=False):
    """Choisit le dossier : ses propriétés et ses effets sont alors ceux de tout son contenu"""
    from .precomp import make
    k = make(context.scene, c)
    k.hide_select = c.ak_lock
    T().pick(context, [] if c.ak_lock else [k], extend=extend)


def new(context, objs, name="Dossier"):
    """Nouveau dossier autour de ces calques ou dossiers"""
    from .precomp import make
    scene, i = context.scene, 1
    while f"{name} {i}" in bpy.data.collections:
        i += 1
    c = bpy.data.collections.new(f"{name} {i}")
    c["ak_dossier"] = 1
    scene.collection.children.link(c)
    nodes = tree(scene)
    up = parents(nodes)
    homes = {up.get(o) for o in objs}
    dest = homes.pop() if len(homes) == 1 else None     # tous du même dossier : le nouveau s'y range
    line = [n for n in branch(nodes, dest) if n[1] != c]
    first = next((n[1] for n in line if n[1] in objs or n[0] == "COLL" and any(o in objs for o in flat(n[2]))), line[0][1] if line else None)
    put(scene, [c], dest, first)
    put(scene, objs, c)
    make(scene, c)
    settle(scene)
    return c


def _seen(self, context):
    if T() and context.scene:
        T().refresh_visibility(context.scene)


def _locked(self, context):
    if context.scene:
        locks(context.scene)


def register():
    C = bpy.types.Collection
    C.ak_hide = BoolProperty(name="Masquer le dossier", update=_seen)
    C.ak_solo = BoolProperty(name="Isoler le dossier", update=_seen)
    C.ak_lock = BoolProperty(name="Verrouiller le dossier", update=_locked)


def unregister():
    for k in ("ak_hide", "ak_solo", "ak_lock"):
        delattr(bpy.types.Collection, k)
