"""Dossiers de calques (Cmd+G). Un dossier est une collection de Blender :
il suit donc le projet partout, même sans Nemo Kit. L'ordre de la liste reste celui de l'empilement à l'image."""
import bpy
from bpy.props import BoolProperty
from .units import T

inner = lambda o: "ak_ctl" in o or "ak_dessous" in o or "ak_cadre" in o       # objets de travail d'un dossier (voir precomp.py), jamais dans la liste


# ---------------------------------------------------------------- lecture
def tree(scene):
    """Arbre des calques, du dessus au dessous : ["OBJ", calque] ou ["COLL", dossier, [contenu]]. Un dossier se place là où est son premier calque."""
    objs = sorted((o for o in scene.objects if o is not None and not inner(o)), key=lambda o: (getattr(o, "ak_ordre", 0), o.name))
    rank, seen = {o: (getattr(o, "ak_ordre", 0), i) for i, o in enumerate(objs)}, set()

    def walk(c):
        out = []
        for ch in c.children:
            kids, r = walk(ch)
            if r is None:
                if not ch.get("ak_dossier"):           # collection vide venue d'ailleurs : rien à montrer
                    continue
                r = ch.get("ak_rang", -1e6), -1
            out.append((r, ["COLL", ch, kids]))
        for o in c.objects:
            if o in rank and o not in seen:
                seen.add(o)
                out.append((rank[o], ["OBJ", o]))
        out.sort(key=lambda q: q[0])
        return [n for _r, n in out], out[0][0] if out else None
    return walk(scene.collection)[0]


def flat(nodes):
    return [o for n in nodes for o in ([n[1]] if n[0] == "OBJ" else flat(n[2]))]


def commit(scene, nodes):
    """Écrit les numéros d'ordre d'après l'arbre"""
    i = 0

    def walk(ns):
        nonlocal i
        for n in ns:
            if n[0] == "COLL":
                if n[1].get("ak_dossier"):
                    n[1]["ak_rang"] = i - .5
                walk(n[2])
            else:
                if n[1].ak_ordre != i:
                    n[1].ak_ordre = i
                i += 1
    walk(nodes)


def ordered(scene):
    """Les calques dans l'ordre de la liste ; remet les numéros d'aplomb si un calque s'est glissé au milieu d'un dossier"""
    nodes = tree(scene)
    out = flat(nodes)
    q = [getattr(o, "ak_ordre", 0) for o in out]
    if any(b < a for a, b in zip(q, q[1:])):
        commit(scene, nodes)
    return out


def ordered_layers(context):
    here = set(T().scene_layers(context))
    return [o for o in flat(tree(context.scene)) if o in here]


def parents(nodes, up=None, out=None):
    """{calque ou dossier: dossier qui le contient, ou None}"""
    out = {} if out is None else out
    for n in nodes:
        out[n[1]] = up
        if n[0] == "COLL":
            parents(n[2], n[1], out)
    return out


def branch(nodes, c):
    """Contenu du dossier c dans l'arbre ; la racine pour None"""
    if c is None:
        return nodes
    for n in nodes:
        if n[0] == "COLL":
            r = n[2] if n[1] == c else branch(n[2], c)
            if r is not None:
                return r
    return None


def marked(scene, prop):
    """Calques rangés dans un dossier masqué, isolé ou verrouillé"""
    out = set()
    for c in scene.collection.children_recursive:
        if getattr(c, prop):
            out.update(c.all_objects)
    return out


def content(context, c):
    return T().folder_layers(context, c)


def span(c, scene):
    """Entrée et sortie d'un dossier : celles de ses calques"""
    k = c.get("ak_ctl")
    if k and k.ak_duree:
        return k.ak_entree, k.ak_sortie
    r = [T().span_of(o, scene) for o in c.all_objects if o.name in scene.objects and not o.get("ak_camera") and not inner(o)]
    return (min(a for a, _ in r), max(b for _, b in r)) if r else None


def chosen(context):
    """Le dossier sélectionné, s'il est seul"""
    from .precomp import folder
    L = context.selected_objects
    return folder(L[0], context.scene) if len(L) == 1 else None


def picked(context):
    """Tous les dossiers sélectionnés"""
    from .precomp import folder
    return [c for c in (folder(o, context.scene) for o in context.selected_objects) if c]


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
    from .comp_lien import refused
    if refused(scene, items, dest):                     # une compo ne se range pas dans elle-même
        return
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


def ungroup(scene, c):
    from .precomp import ctl, drop_ctl
    if "ak_cp" in (ctl(c) or ()):                       # une compo posée devient d'abord un dossier ordinaire
        from .comp_layer import free
        free(scene, ctl(c))
    drop_ctl(scene, c)
    nodes = tree(scene)
    up = parents(nodes).get(c)
    put(scene, [n[1] for n in branch(nodes, c)], up, c)
    bpy.data.collections.remove(c)
    locks(scene)
    settle(scene)
    T().refresh_visibility(scene)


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
