"""Un fichier modifié dans un autre logiciel se recharge tout seul : images, suites d'images, vidéos, sons, documents à calques et tableaux de données.
Un fil à part regarde les dates, pour qu'un disque lent ne retienne jamais Blender. On ne recharge que ce qui a changé depuis l'ouverture, une fois le fichier entier."""
import os
import threading
import time
import traceback
import bpy
from bpy.props import BoolProperty
from . import documents, donnees, exprs, legeres, preferences, projet_lu, projet_vignettes
from .footage import refresh
from .pixels import relit
from .reperes import T, gesture, scenes

PAS, SUITE = 1.0, 5000                                  # secondes entre deux regards ; images d'une suite au-delà desquelles on n'en regarde plus que le nombre
_su, _doute = {}, {}                                    # fichier → sa marque quand on l'a lu, et une nouvelle marque pas encore sûre
_fil = {"t": None, "vu": None, "tour": 0}


def voulu():
    a = bpy.context.preferences.addons.get(__package__)
    return a is None or a.preferences.recharge


# ---------------------------------------------------------------- quels fichiers
def liste():
    """{fichier: [(sorte, élément)]}"""
    out = {}

    def add(p, k, x):
        out.setdefault(os.path.normpath(p), []).append((k, x))
    for i in bpy.data.images:
        if i.source in projet_lu.SOURCE and i.filepath and i.packed_file is None and not i.is_dirty and projet_lu.FABRIQUE not in i:
            add(legeres.entier(i), i.source, i)
    for s in bpy.data.sounds:
        if s.filepath and s.packed_file is None:
            add(bpy.path.abspath(s.filepath, library=s.library), "SOUND", s)
    for o in bpy.data.objects:
        if o.get("ak_source") and "ak_date" in o and o.library is None and "ak_cp_de" not in o:      # le reflet d'une compo posée suit l'original
            add(bpy.path.abspath(o["ak_source"]), "DOC", o)
    for t in donnees.tous():
        add(donnees.chemin(t), "DATA", t)
    return out


def marque(p, suite=False):
    """Ce qui change quand le fichier change ; None s'il manque"""
    try:
        if not suite:
            s = os.stat(p)
            return s.st_mtime_ns, s.st_size
        d, base = os.path.split(p)
        stem, ext = os.path.splitext(base)
        stem, n, last = stem.rstrip("0123456789"), 0, 0
        with os.scandir(d) as L:
            for e in L:
                if e.name.startswith(stem) and e.name.endswith(ext):
                    n += 1
                    if n < SUITE:
                        last = max(last, e.stat().st_mtime_ns)
        return last, n
    except OSError:
        return None


def _regarde(L):
    _fil["vu"] = {p: marque(p, suite) for p, suite in L}


def changes(vu, avant=None):
    """Les fichiers changés, à la deuxième marque pareille : un fichier qu'on est encore en train d'écrire attend"""
    out = []
    for p, m in vu.items():
        if m is None:                                   # effacé, ou en train d'être remplacé
            continue
        if p not in _su:
            _su[p] = (avant or {}).get(p, m)
        if m == _su[p]:
            _doute.pop(p, None)
        elif _doute.get(p) == m:
            _su[p] = m
            del _doute[p]
            out.append(p)
        else:
            _doute[p] = m
    for p in [p for p in _su if p not in vu]:           # plus dans le projet
        del _su[p]
        _doute.pop(p, None)
    return out


# ---------------------------------------------------------------- recharger
def recharge(L):
    """L : [(sorte, élément)] → combien se sont rechargés"""
    n, neuf = 0, False
    for k, x in L:
        try:
            if k == "DOC":
                s = next(iter(scenes(x)), bpy.context.scene)
                with bpy.context.temp_override(scene=s, view_layer=s.view_layers[0]):
                    bad, _said = documents.swap(bpy.context, x, x["ak_source"], x.get("ak_page", 0))
                n += not bad
            elif k == "DATA":
                if donnees.relit(x):
                    n, neuf = n + 1, True
            elif k == "SOUND":
                x.filepath = x.filepath                 # Blender n'a pas d'autre façon de relire un son
                for o in [o for o in bpy.data.objects if o.get("ak_son") and projet_lu.full(o["ak_son"]) == projet_lu.full(x.filepath, x.library)]:
                    refresh(o)
                n += 1
            else:
                if k == "MOVIE":                        # sa version légère montre l'ancienne vidéo
                    legeres.rend(x)
                relit(x)
                n += bool(x.size[0])                    # la lire tout de suite : elle pourrait repartir avant que la vue la demande
        except (ReferenceError, RuntimeError, ValueError, OSError) as e:
            print("Rechargement :", e)
    if neuf:
        for s in {bpy.context.scene, *(w.scene for w in bpy.context.window_manager.windows)}:
            exprs.chez(s)
    return n


def passe(vu, L=None):
    """Recharge ce qui a changé d'après ces marques → [fichiers rechargés]"""
    L = liste() if L is None else L
    date = {p: (round(x[donnees.DATE] * 1e9), m[1]) for p, q in L.items() for k, x in q if k == "DATA" and (m := vu.get(p)) and abs(m[0] / 1e9 - x[donnees.DATE]) > 1e-3}
    P = [p for p in changes({p: m for p, m in vu.items() if p in L}, date) if recharge(L[p])]
    if P:
        for p in P:
            projet_vignettes.forget("M:" + p)
        legeres.accorde()
        projet_lu.stale()
        if T():
            T().redraw()
        for a in (a for w in bpy.context.window_manager.windows for a in w.screen.areas):
            a.tag_redraw()
        if not bpy.app.background:
            bpy.ops.ed.undo_push(message="Fichier rechargé")      # un changement sans étape à lui ferait tomber Blender à l'annulation
    return P


def libre():
    c = bpy.context
    return (c.window is not None and c.mode == "OBJECT" and not gesture() and not bpy.app.is_job_running("RENDER")
            and not any(w.screen.is_animation_playing for w in c.window_manager.windows))


def _tour():
    try:
        if not voulu():
            oublie()
            return 2 * PAS
        t = _fil["t"]
        if t is not None and t.is_alive():
            return PAS
        if not libre():
            return PAS
        vu, _fil["vu"], L = _fil["vu"], None, liste()
        if vu:
            passe(vu, L)
        _fil["t"] = threading.Thread(target=_regarde, args=([(p, any(k == "SEQUENCE" for k, _x in q)) for p, q in L.items()],), daemon=True)
        _fil["t"].start()
    except Exception:                                   # une panne ne doit pas revenir chaque seconde
        traceback.print_exc()
        return 30.0
    return PAS


@bpy.app.handlers.persistent
def oublie(*_a):
    """Autre projet : ses fichiers sont comme on les trouve"""
    _su.clear()
    _doute.clear()
    _fil["vu"] = None


def reglage(l):
    l.prop(bpy.context.preferences.addons[__package__].preferences, "recharge")


preferences.AK_Preferences.__annotations__["recharge"] = BoolProperty(
    name="Recharger les fichiers modifiés", default=True,
    description="Une image, une vidéo, un son, un document ou un tableau de données enregistré dans un autre logiciel se met à jour ici tout seul")


def register():
    bpy.app.handlers.load_post.append(oublie)
    preferences.LIGNES.append(reglage)
    if not bpy.app.background:
        bpy.app.timers.register(_tour, first_interval=PAS, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tour):
        bpy.app.timers.unregister(_tour)
    preferences.LIGNES.remove(reglage)
    bpy.app.handlers.load_post.remove(oublie)
