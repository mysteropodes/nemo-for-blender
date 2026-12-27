"""L'arbre des dossiers, dans l'ordre de la timeline : le lire, y retrouver un calque"""
from .reperes import T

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
    i = j = 0                                           # j : des dossiers vides qui se suivent gardent leur ordre entre eux

    def walk(ns):
        nonlocal i, j
        for n in ns:
            if n[0] == "COLL":
                if n[1].get("ak_dossier"):
                    n[1]["ak_rang"], j = i - .5 + min(j, 400) / 1000, j + 1
                walk(n[2])
            else:
                if n[1].ak_ordre != i:
                    n[1].ak_ordre = i
                i, j = i + 1, 0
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
    from .dossier import folder
    L = context.selected_objects
    return folder(L[0], context.scene) if len(L) == 1 else None


def picked(context):
    """Tous les dossiers sélectionnés"""
    from .dossier import folder
    return [c for c in (folder(o, context.scene) for o in context.selected_objects) if c]
