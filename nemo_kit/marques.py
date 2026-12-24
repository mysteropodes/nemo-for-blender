"""Couleur et nom des marqueurs. Blender ne laisse rien ranger dans un marqueur : la couleur va dans la compo, sous le nom du marqueur, qui ne sert donc qu'à un seul."""
import re

KEY = "ak_marques"
held = []                                               # copiés : (écart au premier, nom, couleur)


def tint(scene, m):
    """La couleur choisie pour ce marqueur, ou None"""
    c = scene[KEY].get(m.name) if KEY in scene else None
    return tuple(c) if c is not None else None


def give(scene, m, c):
    if c is not None and any(q.name == m.name and q != m for q in scene.timeline_markers):
        m.name = named(scene, m.name, but=m)            # deux marqueurs du même nom auraient la même couleur
    D = dict(scene.get(KEY, {}))
    D.pop(m.name, None)
    if c is not None:
        D[m.name] = [float(v) for v in c]
    if D:
        scene[KEY] = D
    elif KEY in scene:
        del scene[KEY]


def named(scene, name, f=None, but=None):
    """Un nom libre. Un nom d'usine suit l'image du marqueur ; un nom déjà pris reçoit un numéro"""
    if f is not None and re.fullmatch(r"F_-?\d+", name):
        name = f"F_{f:02d}"
    took, n, root = {m.name for m in scene.timeline_markers if m != but}, 2, name
    while name in took:
        name, n = f"{root} {n}", n + 1
    return name


def new(scene, name, f):
    """Pose un marqueur, ou rend celui qui est déjà à cette image"""
    M = scene.timeline_markers
    m = next((m for m in M if m.frame == f), None)
    if m is None:
        sweep(scene)
        m = M.new(named(scene, name, f), frame=f)
    return m


def sweep(scene):
    """Oublie la couleur des marqueurs supprimés : un nouveau du même nom n'en hérite pas"""
    names = {m.name for m in scene.timeline_markers}
    if any(k not in names for k in scene.get(KEY, {}).keys()):
        D = {k: list(c) for k, c in scene[KEY].items() if k in names}
        del scene[KEY]
        if D:
            scene[KEY] = D


def rename(scene, m, name):
    c = tint(scene, m)
    give(scene, m, None)
    m.name = named(scene, name, but=m)
    give(scene, m, c)


def picked(scene):
    return sorted((m for m in scene.timeline_markers if m.select), key=lambda m: m.frame)


def copy(scene):
    L = picked(scene)
    if L:
        held[:] = [(m.frame - L[0].frame, m.name, tint(scene, m)) for m in L]
    return len(L)


def paste(scene, f0):
    """Pose les marqueurs copiés à partir de l'image f0. Celui qui est déjà là garde son nom et prend la couleur"""
    for m in scene.timeline_markers:
        m.select = False
    for d, name, c in held:
        m = new(scene, name, f0 + d)
        m.select = True
        give(scene, m, c)
    return len(held)
