"""Ranger le projet : dossiers, étiquettes, et le rangement automatique"""
import os
import uuid
import bpy
from . import langue, projet_lu as P
from .tl_data import LABELS, tint

NAMES = {"COMP": "Compos", "PRE": "Précompos", "SCENE": "Scènes 3D", "IMAGE": "Images", "SEQUENCE": "Séquences", "MOVIE": "Vidéos", "SOUND": "Sons", "DATA": "Données"}
ORDER = list(NAMES)
AUTO = "ak_auto"                                        # sur STORE : ce qui arrive se range tout seul


# ---------------------------------------------------------------- dossiers
def new(name, home="", label=None):
    L, n, i = P.folders(), name, 2
    while any(d["nom"] == n and d["dans"] == home for d in L):
        n, i = f"{name} {i}", i + 1
    d = {"id": uuid.uuid4().hex[:8], "nom": n, "dans": home, "etiq": label, "ouvert": True}
    P.write([*L, d])
    return d["id"]


def change(uid, **k):
    L = P.folders()
    for d in L:
        if d["id"] == uid:
            d.update(k)
    P.write(L)


def drop(uid):
    """Enlève un dossier. Ce qu'il contenait remonte d'un cran"""
    L = P.folders()
    up = next((d["dans"] for d in L if d["id"] == uid), "")
    for x in P.everything():
        if x.home == uid and x.kind != "FOLDER":
            put(x, up)
    P.write([{**d, "dans": up if d["dans"] == uid else d["dans"]} for d in L if d["id"] != uid])


def put(x, home):
    """Range un élément. Un dossier ne se range pas dans lui-même"""
    if x.kind == "FOLDER":
        me = x.key[2:]
        if home == me or any(q.key[2:] == home for q in P.content(me) if q.kind == "FOLDER"):
            return False
        change(me, dans=home)
        return True
    for i in x.ids:
        if i.library is None:
            i[P.RANG] = home
            if home and isinstance(i, (bpy.types.Image, bpy.types.Sound)):
                i.use_fake_user = True                  # rangé à la main : on le garde, même si aucun calque ne s'en sert encore
    return any(i.library is None for i in x.ids)


def tag(x, n):
    """Étiquette de couleur ; None rend celle de son genre"""
    if x.kind == "FOLDER":
        change(x.key[2:], etiq=n)
        return
    for i in x.ids:
        if i.library is None:
            if n is None:
                i.pop(P.ETIQ, None)
            else:
                i[P.ETIQ] = n


def tint_layer(x, o):
    """Un calque posé depuis le projet prend l'étiquette qu'on a donnée à son élément"""
    if x.chosen_label:
        o.ak_teinte, o.ak_teinte_choisie = tint(x.label), True


# ---------------------------------------------------------------- rangement automatique
def shelf(x, how, uses):
    """Le nom du dossier où va cet élément"""
    if how == "DISK" and x.kind in P.MEDIA:
        return os.path.basename(os.path.dirname(x.path)) or NAMES[x.kind]
    if how == "LABEL":
        return LABELS[x.label]
    if x.kind == "COMP" and uses.get(x.key):
        return NAMES["PRE"]
    return NAMES[x.kind]


def plan(how="KIND", loose=True, numbers=False, unused=False):
    """[(dossier, [éléments])] : ce que donnerait le rangement, sans rien toucher"""
    uses, _lost = P.known(True)
    out = {}
    for x in P.everything():
        if x.kind == "FOLDER" or loose and x.home:
            continue
        name = "Inutilisés" if unused and P.idle(x) else shelf(x, how, uses)
        out.setdefault(name, []).append(x)
    rank = lambda n: next((i for i, k in enumerate(ORDER) if NAMES[k] == n), len(ORDER))
    names = sorted(out, key=lambda n: (n == "Inutilisés", rank(n), P.natural(n)))
    return [(f"{i:02} {n}" if numbers else n, out[n]) for i, n in enumerate(names, 1)]


def bare(name):
    """« 02 Images » et « Images » sont le même dossier"""
    return name.lstrip("0123456789").strip(" _-.").casefold() or name.casefold()


def same(name):
    """Le dossier de ce nom, déjà là. Rangé un jour où le kit parlait une autre langue, « Footage » est « Vidéos »"""
    B = {bare(name), *map(bare, langue.ailleurs(name.lstrip("0123456789 ")))}
    return next((d["id"] for d in P.folders() if not d["dans"] and bare(d["nom"]) in B), None)


def tidy(how="KIND", loose=True, numbers=False, unused=False, clean=True):
    """Range → (éléments rangés, dossiers créés). Un dossier du même nom, déjà là, sert"""
    done, made = 0, 0
    for name, L in plan(how, loose, numbers, unused):
        uid = same(name)
        if uid is None:
            uid, made = new(name), made + 1
        elif numbers:
            change(uid, nom=name)
        for x in L:
            if x.home != uid:
                done += put(x, uid)
    if clean:
        empty()
    return done, made


def empty():
    """Enlève les dossiers vides"""
    while True:
        full = {x.home for x in P.everything()}
        L = P.folders()
        left = [d for d in L if d["id"] in full]
        if len(left) == len(L):
            return
        P.write(left)


# ---------------------------------------------------------------- ce qui arrive
_met = {"file": None, "keys": set()}


def arrivals(chosen):
    """Range ce qui vient d'arriver : dans le dossier choisi, sinon tout seul si c'est demandé. chosen : le dossier choisi, ou "" """
    L = P.everything()
    keys = {x.key for x in L if x.kind != "FOLDER"}
    if _met["file"] != bpy.data.filepath or not _met["keys"]:       # projet qu'on vient d'ouvrir : rien n'arrive
        _met.update(file=bpy.data.filepath, keys=keys)
        return 0
    fresh, _met["keys"] = keys - _met["keys"], keys
    t, n = P.store(), 0
    L = [x for x in L if x.key in fresh and not any(P.RANG in i for i in x.ids)]
    if chosen and any(d["id"] == chosen for d in P.folders()):
        return sum(put(x, chosen) for x in L)
    if t is not None and t.get(AUTO):
        uses, _lost = P.known(True)
        for x in L:
            name = shelf(x, "KIND", uses)
            uid = same(name) or new(name)
            n += put(x, uid)
    return n


def forget(*_a):
    _met.update(file=None, keys=set())
