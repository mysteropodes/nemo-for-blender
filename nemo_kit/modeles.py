"""Mes modèles : des compos gardées hors de tout projet, dans le dossier du kit, à reposer dans n'importe lequel. Un modèle, c'est trois fichiers du même nom : la compo (.blend), sa fiche (.json) et son image (.png)."""
import json
import os
import re
import time
import uuid
import bpy
from . import autre_projet, comp_layer, comp_lu, expose, rangement
from .reperes import backstage, in_comp

ID = "ak_modele_id"                                     # sur la compo : le modèle dont elle vient, pour ne pas l'apporter deux fois dans le même projet


def dossier():
    return rangement.dossier("modeles")


def fichier(i, fin):
    return os.path.join(dossier(), i + fin)


def tous():
    """Les fiches des modèles, par ordre alphabétique. Une fiche abîmée, ou sans sa compo, ne se montre pas"""
    out = []
    for f in os.listdir(dossier()):
        i, fin = os.path.splitext(f)
        if fin != ".json" or not os.path.isfile(fichier(i, ".blend")):
            continue
        try:
            with open(fichier(i, fin), encoding="utf-8") as q:
                d = json.load(q)
            out.append({"id": i, "nom": str(d["nom"]), "compo": str(d["compo"]), "taille": list(d["taille"]), "duree": float(d["duree"]), "reglages": int(d["reglages"]), "fait": float(d.get("fait", 0))})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(out, key=lambda d: d["nom"].casefold())


def fiche(i):
    return next((d for d in tous() if d["id"] == i), None)


def _ecrit(i, d):
    p = fichier(i, ".json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in d.items() if k != "id"}, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def nommer(i, nom):
    d = fiche(i)
    if d and nom.strip():
        _ecrit(i, {**d, "nom": nom.strip()})


def meme(nom):
    """Le modèle qui porte déjà ce nom, ou None"""
    return next((d for d in tous() if d["nom"].casefold() == nom.strip().casefold()), None)


def garde(s, nom):
    """Range une compo, avec celles qu'elle contient. Un modèle du même nom est remplacé → son numéro"""
    old = meme(nom)
    i = old["id"] if old else (re.sub(r"[^a-z0-9]+", "-", nom.casefold()).strip("-")[:40] or "modele") + "-" + uuid.uuid4().hex[:6]
    was = s.get(ID)
    s[ID] = i
    try:
        bpy.data.libraries.write(fichier(i, ".tmp"), {s}, path_remap="ABSOLUTE", fake_user=True, compress=True)
        os.replace(fichier(i, ".tmp"), fichier(i, ".blend"))
    except (OSError, RuntimeError):
        if was is None:
            del s[ID]
        else:
            s[ID] = was
        raise
    for q in bpy.data.scenes:                           # l'ancienne version, encore dans ce projet, n'est plus ce modèle
        if q != s and q.get(ID) == i:
            del q[ID]
    r = s.render
    _ecrit(i, {"nom": nom.strip(), "compo": s.name, "taille": [r.resolution_x, r.resolution_y], "duree": (s.frame_end - s.frame_start + 1) / (r.fps / r.fps_base), "reglages": len(expose.listed(s)), "fait": time.time()})
    return i


def ote(i):
    for fin in (".json", ".png", ".blend"):
        if os.path.isfile(fichier(i, fin)):
            os.remove(fichier(i, fin))


def ici(i):
    """La compo de ce projet qui vient de ce modèle, ou None"""
    return next((s for s in bpy.data.scenes if s.get(ID) == i and in_comp(s) and not backstage(s)), None)


def apporte(context, i):
    """La compo du modèle dans ce projet : celle qui y est déjà, sinon on la copie depuis son fichier"""
    s = ici(i)
    if s is None:
        s = autre_projet.whole(context, fichier(i, ".blend"), fiche(i)["compo"], show=False)
        s[ID] = i
        s.use_fake_user = False
    return s


def pose(context, i):
    """Pose une copie du modèle dans la compo ouverte, à l'image où l'on est → elle, ou None si la compo tournerait en rond"""
    scene, s = context.scene, apporte(context, i)
    if s == scene or comp_lu.loops(scene, s):
        return None
    return comp_layer.place(context, s, frame=scene.frame_current)
