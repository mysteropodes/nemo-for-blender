"""Les copies d'une compo, vues comme les lignes d'un tableau : une colonne par réglage exposé. Lire une case écrite en texte, poser les copies qui manquent, les ranger dans le temps ou dans l'image."""
import os
from math import radians
import bpy
from . import comp_layer, comp_lu, expose, expose_habit as habit, footage, liste_collee as liste, sysfonts, tl_durees
from .comp import size_units
from .couleurs import linear

PLACES = [("SUITE", "L'une après l'autre", "Chaque copie commence quand la précédente finit"), ("RANGS", "Rangées dans l'image", "Côte à côte puis l'une sous l'autre, sans se toucher"), ("DESSUS", "Au même endroit", "Toutes à la même place et au même moment")]


def colonnes(s):
    """Les réglages exposés, dans l'ordre où le volet les montre"""
    return [e for _n, L in expose.groups(s) for e in L]


def copies(s, scene=None):
    """[(compo, exemplaire)] : les copies de s, celles de la compo ouverte d'abord, dans l'ordre du temps puis de haut en bas"""
    out = []
    for c in sorted((c for c in bpy.data.scenes if c.get("ak_compo")), key=lambda c: (c != scene, c.name)):
        K = [k for k in comp_lu.uses(c) if comp_lu.comp_of(k) == s]
        out += [(c, k) for k in sorted(K, key=lambda k: (tl_durees.span_of(k, c)[0], -round(k.location.y, 3), round(k.location.x, 3), k.name))]
    return out


def police(nom):
    """Une police déjà là, ou de la machine, d'après son nom ou son fichier → None si on ne la trouve pas"""
    f = next((f for f in bpy.data.fonts if liste.clef(nom) in (liste.clef(f.name), liste.clef(os.path.basename(f.filepath)))), None)
    q = None if f or os.path.isfile(nom) else sysfonts.find(nom)
    p = nom if os.path.isfile(nom) else q[0] if q and q[2] else None
    try:
        return f or (bpy.data.fonts.load(p, check_existing=True) if p else None)
    except RuntimeError:
        return None


def image(t, base=""):
    p = os.path.normpath(os.path.join(base, os.path.expanduser(t.strip().strip('"'))))
    if not os.path.isfile(p) or not p.lower().endswith(footage.IMG + footage.MOV):
        return None
    try:
        return footage.load(p)[0]
    except RuntimeError:
        return None


def lit(s, e, t, base=""):
    """La valeur qu'une case de texte donne à ce réglage, None si elle ne veut rien dire pour lui"""
    if e.genre == "TXT":
        return t
    if e.genre == "NUM":
        v = liste.nombre(t)
    elif e.genre == "VEC":
        v = liste.nombres(t, len(expose.value(s, e) or ()))
    elif e.genre == "COL":
        c = liste.couleur(t)
        return [*map(linear, c), 1.0] if c else None
    elif e.genre == "CASE":
        return liste.case(t)
    elif e.genre == "MENU":
        L = expose.choices(s, e)
        return next((i for i, n in L if liste.clef(n) == liste.clef(t) or str(i) == t), None)
    else:
        return police(t) if e.genre == "POL" else image(t, base)
    if v is None:
        return None
    L = [max(e.bas, min(e.haut, x)) if e.borne else x for x in (v if isinstance(v, list) else [v])]
    L = [radians(x) if e.unite == "a" else x for x in L]
    return L if isinstance(v, list) else L[0]


def range_(L, noms):
    """(lignes sans leur titre, {colonne: rang du réglage}) d'une liste collée"""
    T = liste.titres(L, noms)
    if T is not None:
        return L[1:], {c: i for c, i in enumerate(T) if i is not None}
    return L, {c: c for c in range(min(len(L[0]), len(noms)))} if L else {}


def habille(s, k, E, ligne, ou, base=""):
    """Donne à une copie les valeurs d'une ligne. Une case vide garde l'original → [cases qu'on n'a pas comprises]"""
    bad = []
    for c, i in ou.items():
        e, t = E[i], ligne[c]
        if not t:
            continue
        v = lit(s, e, t, base)
        if v is None:
            bad.append(f"{e.nom} : {t}")
        else:
            habit.give(k, e, v)
    return bad


def conseil(scene, s):
    """Le rangement à proposer : une compo qui remplit l'image se suit dans le temps, une petite se range à côté des autres"""
    (w, h), (W, H) = size_units(s), size_units(scene)
    return "SUITE" if w > W * .6 and h > H * .6 else "RANGS"


def _rangs(scene, s, n):
    """n places en rangs centrés, de haut en bas : [(x, y)]"""
    (w, h), (W, _H) = size_units(s), size_units(scene)
    cols = max(1, min(n, int(W / w + 1e-6)))
    rows = -(-n // cols)
    return [((i % cols - (cols - 1) / 2) * w, ((rows - 1) / 2 - i // cols) * h) for i in range(n)]


def _places(scene, s, n, old):
    """n places en rangs, sans toucher aux copies déjà posées ni passer dessus : on agrandit les rangs jusqu'à en avoir assez de libres"""
    w, h = (v * .999 for v in size_units(s))
    m, P = n + len(old), []
    while len(P) < n:
        P = [(x, y) for x, y in _rangs(scene, s, m) if not any(abs(k.location.x - x) < w and abs(k.location.y - y) < h for k in old)]
        m += 1
    return P[:n]


def pose(context, s, n, place):
    """Pose n copies de plus → elles, ou None si les compos tourneraient en rond"""
    scene, out = context.scene, []
    old = [k for c, k in copies(s, scene) if c == scene]
    P = _places(scene, s, n, old) if place == "RANGS" else [None] * n
    f = max((tl_durees.span_of(k, scene)[1] + 1 for k in old), default=scene.frame_start) if place == "SUITE" else None
    for at in P:
        k = comp_layer.place(context, s, frame=f, at=at)
        if k is None:
            return None
        if f is not None:
            f = tl_durees.span_of(k, scene)[1] + 1
        out.append(k)
    return out


def remplit(context, s, L, place, deja=False, base=""):
    """Une copie par ligne. deja : les copies déjà posées prennent les premières → ([copies], [cases pas comprises]), ou (None, []) si ça tourne en rond"""
    E = colonnes(s)
    rows, ou = range_(L, [e.nom for e in E])
    K = [k for c, k in copies(s, context.scene) if c == context.scene][:len(rows)] if deja else []
    new = pose(context, s, len(rows) - len(K), place) if len(rows) > len(K) else []
    if new is None:
        return None, []
    K, bad = K + new, []
    for k, q in zip(K, rows):
        bad += habille(s, k, E, q, ou, base)
    comp_layer.settle(context.scene)
    return K, bad
