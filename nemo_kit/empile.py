"""Poser un calque dans la compo, et tenir la profondeur de tous dans l'ordre de la timeline"""
from . import dossier, reperes
from .index import STEP
from .film_marques import FILM, SHEET


def stacked(scene):
    from .dossiers_lus import ordered
    return [o for o in ordered(scene) if reperes.en_pile(o)]


def add_layer(context, o, material=None):
    """Ajoute l'objet au-dessus de la pile, sélectionné, au centre de la compo (ou au curseur dans une scène 3D)."""
    context.collection.objects.link(o)
    if material:
        o.data.materials.append(material)
    if o.type != "EMPTY":
        o["ak_calque"] = True
    if not context.scene.get("ak_compo"):       # dans une scène 3D : au curseur, face à la caméra
        o["ak_3d"] = True
        o.location = context.scene.cursor.location
        if context.scene.camera:
            o.rotation_euler = context.scene.camera.matrix_world.to_euler()
    if hasattr(o, "ak_ordre"):
        others = [x.ak_ordre for x in context.scene.objects if x != o]
        o.ak_ordre = min(others, default=1) - 1
    tl = reperes.T()
    if tl and material:
        tl.prepare_opacity(o)
    for x in context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    context.view_layer.objects.active = o
    sync_stack(context.scene)
    return o


def piles(scene):
    """[calques empilés, du dessus au dessous] : ceux de la compo, puis ceux de chaque compo filmée, qui a sa propre pile et n'est ici qu'une feuille"""
    from . import dossiers_lus as folders
    out = []

    def walk(nodes, line):
        for n in nodes:
            k = dossier.ctl(n[1]) if n[0] == "COLL" else None
            if n[0] == "OBJ":
                if reperes.en_pile(n[1]):
                    line.append(n[1])
            elif k is not None and FILM in k:
                if k.get(SHEET):
                    line.append(k[SHEET])
                out.append([])
                walk(n[2], out[-1])
            else:
                walk(n[2], line)
        return line
    folders.ordered(scene)                              # remet les numéros d'aplomb
    return [walk(folders.tree(scene), []), *out]


def sync_stack(scene):
    """Le calque 1 devant. Passe par delta_location : la position animable reste intacte."""
    from . import index
    if index.used(scene):                               # un calque change de rang en cours de route
        index.sync(scene)
        return
    lines = [L for L in piles(scene) if L]
    if not lines or not hasattr(lines[0][0], "ak_ordre"):
        return
    objs = [o for L in lines for o in L]
    rank = {o: (len(L) - i) * STEP for L in lines for i, o in enumerate(L)}
    home = {o: n for n, L in enumerate(lines) for o in L}
    for o in objs:
        z = index.lift(o, rank.get)
        if abs(o.delta_location.z - z) > STEP * 0.1:
            o.delta_location.z = z
    for k in scene.objects:                             # une compo posée passée en 3D : le plan de son calque le plus bas
        if k is not None and index.posee_3d(k):
            z = index.lift(k, {**rank, k: index.plan(k, rank.get)}.get)
            if abs(k.delta_location.z - z) > STEP * .1:
                k.delta_location.z = z
    # l'ombre et les copies d'un dossier : juste derrière son calque le plus bas
    for c in scene.collection.children_recursive:
        k = c.get("ak_ctl")
        b = k.get("ak_fond") if k else None
        if b:
            L = [o for o in c.all_objects if o in rank]
            z = min((rank[o] for o in L if home[o] == min(map(home.get, L))), default=STEP) - STEP / 2 - index.plan(k, rank.get)
            if abs(b.delta_location.z - z) > STEP * .1:
                b.delta_location.z = z
