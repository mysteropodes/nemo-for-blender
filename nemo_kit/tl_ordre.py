"""Monter et descendre dans l'ordre des calques, sans quitter son dossier."""
from . import dossier, dossiers_lus, folders, folders_ops
from .reperes import T


def _moved(line, chosen, way):
    """La même rangée, les choisis déplacés : d'un cran, ou tout au bout. Ils gardent leur ordre entre eux"""
    mine, rest = [n for n in line if n[1] in chosen], [n for n in line if n[1] not in chosen]
    if way in {"TOP", "BOTTOM"}:
        return mine + rest if way == "TOP" else rest + mine
    L = line[:] if way == "UP" else line[::-1]          # descendre, c'est monter dans la rangée retournée
    if L[0][1] in chosen:                               # au bord : toute la sélection s'arrête
        return line
    out = []
    for n in L:
        if n[1] in chosen:                              # passe devant le voisin qui le précède
            at = len(out) - 1
            while at > 0 and out[at][1] in chosen:
                at -= 1
            out.insert(at if len(out) and out[-1][1] not in chosen else len(out), n)
        else:
            out.append(n)
    return out if way == "UP" else out[::-1]


def step(self, context):
    scene, t = context.scene, T()
    chosen = set(dossier.items(t.picked_layers(context), scene))
    if not chosen:
        self.report({"INFO"}, "Choisir d'abord un calque")
        return {"CANCELLED"}
    nodes = dossiers_lus.tree(scene)
    up = dossiers_lus.parents(nodes)
    chosen = {x for x in chosen if not any(a in chosen for a in folders_ops._ups(x, up))}     # un dossier emporte déjà son contenu
    was = [id(n[1]) for n in _all(nodes)]
    for home in {up.get(x) for x in chosen}:
        line = dossiers_lus.branch(nodes, home)
        line[:] = _moved(line, chosen, self.direction)
    if [id(n[1]) for n in _all(nodes)] == was:
        return {"CANCELLED"}
    dossiers_lus.commit(scene, nodes)
    folders.settle(scene)
    from .empile import sync_stack
    sync_stack(scene)
    t.redraw()
    return {"FINISHED"}


def _all(nodes):
    for n in nodes:
        yield n
        if n[0] == "COLL":
            yield from _all(n[2])
