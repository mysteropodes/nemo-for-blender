"""Le projet : ses compos, ses médias, ses dossiers, et à quoi chacun sert.
Un média est un fichier, pas une donnée de Blender : la même vidéo lue à deux moments ne fait qu'une ligne.
La place et l'étiquette d'un élément sont écrites sur lui ; la liste des dossiers, sur une donnée à part (STORE)."""
import json
import os
import re
import time
import bpy
from . import comp_lu, decor_marques, donnees, legeres, reperes
from .temps_video import FABRIQUE

STORE, RANG, ETIQ = ".ak_projet", "ak_rang", "ak_etiq"
KINDS = ("FOLDER", "COMP", "SCENE", "IMAGE", "MOVIE", "SEQUENCE", "SOUND", "DATA")
TINTS = {"FOLDER": 1, "COMP": 14, "SCENE": 5, "IMAGE": 4, "MOVIE": 2, "SEQUENCE": 2, "SOUND": 6, "DATA": 3}      # étiquette de départ, comme dans After
MEDIA = KINDS[3:]
SOURCE = {"FILE": "IMAGE", "MOVIE": "MOVIE", "SEQUENCE": "SEQUENCE"}


class Item:
    """Une ligne du panneau Projet"""
    __slots__ = ("kind", "key", "name", "ids", "path", "home", "label", "chosen_label", "open", "depth")

    def __init__(self, kind, key, name, ids=(), path=""):
        self.kind, self.key, self.name, self.ids, self.path = kind, key, name, list(ids), path
        self.home, self.label, self.chosen_label, self.open, self.depth = "", TINTS[kind], False, False, 0

    def read(self):
        for x in self.ids:
            if RANG in x:
                self.home = x[RANG]
                break
        n = next((x[ETIQ] for x in self.ids if ETIQ in x), None)
        if n is not None:
            self.label, self.chosen_label = n, True
        return self


# ---------------------------------------------------------------- dossiers
def store(make=False):
    t = bpy.data.node_groups.get(STORE)
    if t is None and make:
        t = bpy.data.node_groups.new(STORE, "ShaderNodeTree")
        t.use_fake_user = True
    return t


def folders():
    """[{id, nom, dans, etiq, ouvert}]"""
    t = store()
    try:
        return json.loads(t["ak_dossiers"]) if t and "ak_dossiers" in t else []
    except ValueError:
        return []


def write(L):
    store(True)["ak_dossiers"] = json.dumps(L, ensure_ascii=False)


# ---------------------------------------------------------------- éléments
def full(path, library=None):
    return os.path.normpath(bpy.path.abspath(path, library=library))


def comps():
    return [Item("COMP" if s.get("ak_compo") else "SCENE", "C:" + s.name, s.name, [s]).read() for s in bpy.data.scenes if not reperes.backstage(s)]


def media(tout=False):
    """Un élément par fichier. Les images et les sons d'un ralenti sont l'affaire du kit : ils ne se montrent que si leur fichier manque, ou avec tout"""
    out = {}

    def add(kind, p, x):
        if p not in out:
            out[p] = Item(kind, "M:" + p, os.path.basename(p), path=p)
        out[p].ids.append(x)
    for i in bpy.data.images:
        if i.source in SOURCE and i.filepath:
            add(SOURCE[i.source], full(legeres.chemin(i), i.library), i)
    for s in bpy.data.sounds:
        if s.filepath:
            add("SOUND", full(s.filepath, s.library), s)           # le son d'une vidéo va avec elle
    for o in bpy.data.objects:                          # un son introuvable n'a plus que son calque
        p = o.get("ak_son")
        if p and full(p) not in out:
            add("SOUND", full(p), o)
    for t in donnees.tous():
        add("DATA", donnees.chemin(t), t)
    return [x.read() for x in out.values() if tout or not fabrique(x) or not present(x) and any(i.users for i in x.ids)]


def fabrique(x):
    """Un fichier que le kit a fait pour lui-même, comme les images d'un ralenti"""
    return x.kind in MEDIA and all(FABRIQUE in i for i in x.ids)


def folder_items():
    out = []
    for d in folders():
        x = Item("FOLDER", "D:" + d["id"], d["nom"])
        x.home, x.open = d.get("dans", ""), d.get("ouvert", True)
        if d.get("etiq") is not None:
            x.label, x.chosen_label = d["etiq"], True
        out.append(x)
    known = {x.key[2:] for x in out}
    for x in out:
        if x.home not in known:
            x.home = ""
    return out


def montrable(x):
    """La visionneuse sait-elle le montrer ?"""
    return x.kind in {"IMAGE", "MOVIE", "SEQUENCE"} and x.key not in known()[1]


def everything():
    """Tous les éléments. Celui dont le dossier a disparu revient à la racine"""
    F = folder_items()
    known, L = {x.key[2:] for x in F}, comps() + media()
    for x in L:
        if x.home not in known:
            x.home = ""
    return F + L


def find(key, L=None):
    return next((x for x in (everything() if L is None else L) if x.key == key), None)


# ---------------------------------------------------------------- à quoi ils servent
_seen = {"dirty": True, "at": 0.0, "uses": {}, "lost": set()}


def climb(x, up, out):
    """Remonte d'une image jusqu'aux calques qui la montrent"""
    seen, todo = {x}, [x]
    while todo:
        for u in up.get(todo.pop(), ()):
            if u in seen:
                continue
            seen.add(u)
            if isinstance(u, bpy.types.Object):
                if "ak_cp_de" not in u:                 # le reflet d'un calque dans une compo posée : c'est l'original qui compte
                    out |= {(s.name, u.name) for s in reperes.scenes(u)}
            elif isinstance(u, bpy.types.Scene):
                if not reperes.backstage(u):
                    out.add((u.name, ""))
            elif not (isinstance(u, bpy.types.NodeTree) and u.name.startswith(".ak_")):
                todo.append(u)


def look():
    """Relit qui utilise quoi, et quels fichiers manquent"""
    up, M, uses = bpy.data.user_map(), media(True), {}
    heard = {}
    for o in bpy.data.objects:
        if o.get("ak_son") and "ak_cp_de" not in o:
            heard.setdefault(full(o["ak_son"]), set()).update((s.name, o.name) for s in reperes.scenes(o))
    for x in M:
        out = set(heard.get(x.path, ()))
        for i in x.ids:
            if isinstance(i, bpy.types.Image):
                climb(i, up, out)
        if x.kind == "DATA":
            out = {(s.name, o.name) for o in donnees.citent(x.name) if "ak_cp_de" not in o for s in reperes.scenes(o)}
        uses[x.key] = sorted(out)
    for c in comps():
        for k in comp_lu.uses(c.ids[0]):
            s = comp_lu.comp_of(k)
            if s is not None:
                uses.setdefault("C:" + s.name, []).append((c.name, k.name))
        s, k = c.ids[0].get(decor_marques.MARQUE), decor_marques.du(c.ids[0])
        if isinstance(s, bpy.types.Scene) and k is not None:
            uses.setdefault("C:" + s.name, []).append((c.name, k.name))
    _seen.update(dirty=False, at=time.monotonic(), uses=uses, lost={x.key for x in M if not present(x)})


def present(x):
    return bool(os.path.exists(x.path) or x.kind == "DATA" or any(getattr(i, "packed_file", None) for i in x.ids))


def stale(*_a):
    _seen["dirty"] = True


def known(now=False):
    """(utilisations, introuvables). Le dessin du panneau s'en sert à chaque fois : on ne relit que si quelque chose a bougé, et pas plus de deux fois par seconde"""
    if _seen["dirty"] and (now or time.monotonic() - _seen["at"] > .5):
        look()
    return _seen["uses"], _seen["lost"]


def waiting():
    return _seen["dirty"]


def idle(x):
    """Un média qu'aucun calque ne montre"""
    return x.kind in MEDIA and not known()[0].get(x.key)


# ---------------------------------------------------------------- la liste affichée
def natural(t):
    """Plan 2 avant Plan 10"""
    return [int(q) if q.isdigit() else q for q in re.split(r"(\d+)", t.casefold())]


SORTS = {"NAME": lambda x: (natural(x.name),), "KIND": lambda x: (KINDS.index(x.kind), natural(x.name)), "LABEL": lambda x: (x.label, natural(x.name)),
         "USE": lambda x: (-len({s for s, _o in known()[0].get(x.key, ())}), natural(x.name))}
WORDS = {"idle": {"inutilisé", "inutilisés", "unused", "Inutilisés".casefold()}, "lost": {"introuvable", "introuvables", "missing", "Introuvables".casefold()},
         "used": {"utilisé", "utilisés", "used", "Utilisé".casefold()}}     # en français, en anglais, et dans la langue de Blender
SHOWN = {"ALL": None, "COMP": {"COMP", "SCENE"}, "IMAGE": {"IMAGE", "SEQUENCE"}, "MOVIE": {"MOVIE", "SEQUENCE"}, "SOUND": {"SOUND"}}


def here(x, name=None):
    """L'élément est-il dans la compo ouverte, ou dans une compo posée dedans ?"""
    uses, seen, todo = known()[0], set(), [x.key]
    name = name or bpy.context.scene.name
    while todo:
        for s, _o in uses.get(todo.pop(), ()):
            if s == name:
                return True
            if s not in seen:
                seen.add(s)
                todo.append("C:" + s)
    return False


def fits(x, words, show):
    uses, lost = known()
    if show in {"IDLE", "LOST", "HERE"}:
        if x.kind == "FOLDER" or not (idle(x) if show == "IDLE" else x.key in lost if show == "LOST" else here(x)):
            return False
    elif SHOWN.get(show) and x.kind not in SHOWN[show]:
        return False
    for w in words:
        if w in WORDS["idle"]:
            good = idle(x)
        elif w in WORDS["lost"]:
            good = x.key in lost
        elif w in WORDS["used"]:
            good = bool(uses.get(x.key))
        else:
            good = w in x.name.casefold()
        if not good:
            return False
    return True


def rows(text="", show="ALL", sort="NAME", L=None, home=None):
    """home : seulement ce que contient ce dossier. Les lignes à montrer, de haut en bas. En cherchant, les dossiers s'effacent : on voit ce qu'on cherche, où que ce soit"""
    L, words = everything() if L is None else L, text.casefold().split()
    order = lambda x: (x.kind != "FOLDER", *SORTS[sort](x))
    if words or show != "ALL":
        return sorted((x for x in L if fits(x, words, show)), key=order)
    if home is not None:
        return sorted((x for x in L if x.home == home), key=order)
    inside = {}
    for x in L:
        inside.setdefault(x.home, []).append(x)
    out = []

    def walk(home, depth):
        for x in sorted(inside.pop(home, ()), key=order):
            x.depth = depth
            out.append(x)
            if x.kind == "FOLDER" and x.open:
                walk(x.key[2:], depth + 1)
    walk("", 0)
    return out


def folder_rows():
    """Tous les dossiers, chacun à son étage"""
    L = folder_items()
    for x in L:
        x.open = True
    return rows(L=L)


def content(home, L=None):
    """Tout ce que contient un dossier, à tous les étages"""
    L, out, todo = everything() if L is None else L, [], [home]
    while todo:
        h = todo.pop()
        for x in L:
            if x.home == h and x not in out:
                out.append(x)
                if x.kind == "FOLDER":
                    todo.append(x.key[2:])
    return out
