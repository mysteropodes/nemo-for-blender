"""La bibliothèque de sons : ceux du kit, « Mes sons » (de vrais dossiers, dans celui du kit), et les dossiers de l'utilisateur, lus là où ils sont. La même dans tous les projets."""
import json
import os
import re
import shutil
import threading
import time
import unicodedata
from . import footage, rangement
from .sons_fournis import NOMS, RAYONS

KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sons")
REGLAGES, MAX = "sons.json", 30000                      # au plus, par dossier lié
DEPART = {"dossiers": [], "etoiles": [], "recents": [], "place": None, "force": .8, "survol": False}
_etat, _vu = {}, {"L": [], "n": 0, "fil": None, "refaire": False}


def etat():
    if not _etat:
        try:
            with open(os.path.join(rangement.dossier(), REGLAGES), encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        _etat.update({k: d.get(k, list(v) if isinstance(v, list) else v) for k, v in DEPART.items()})
    return _etat


def garde():
    p = os.path.join(rangement.dossier(), REGLAGES)
    try:
        with open(p + ".neuf", "w", encoding="utf-8") as f:
            json.dump(etat(), f, ensure_ascii=False)
        os.replace(p + ".neuf", p)
    except OSError as e:
        print("Nemo Kit, réglages des sons :", e)


def a_moi():
    return rangement.dossier("sons")


def sources():
    """[(numéro, nom affiché, dossier)]. Un dossier lié a son chemin pour numéro"""
    return [("kit", "Fournis", KIT), ("moi", "Mes sons", a_moi()), *((d, os.path.basename(d.rstrip("/\\")) or d, d) for d in etat()["dossiers"])]


def simple(s):
    """Sans accent ni majuscule, les signes en espaces"""
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", s.replace("œ", "oe"))


# ---------------------------------------------------------------- le regard au disque, à part : une bibliothèque peut tenir des milliers de fichiers
def _lit(S):
    out = []
    for i, _nom, racine in S:
        n = 0
        for ici, dirs, files in os.walk(racine):
            dirs[:] = sorted((d for d in dirs if not d.startswith(".")), key=str.casefold)
            d = os.path.relpath(ici, racine).replace(os.sep, "/")
            d = "" if d == "." else d
            for f in sorted(files, key=str.casefold):
                nom, fin = os.path.splitext(f)
                if f.startswith(".") or not fin.lower().endswith(tuple(footage.SND)):
                    continue
                q = NOMS.get(f"{d}/{nom}") if i == "kit" else None
                rayon = d.split("/")[0]
                mots = (q[0], q[1], RAYONS[rayon]) if q else (nom, d)
                out.append({"chemin": os.path.join(ici, f), "nom": q[0] if q else nom, "source": i, "rayon": rayon, "cle": simple(" ".join(mots))})
                n += 1
            if n >= MAX:
                break
    return out


def _fil(S):
    try:
        L = _lit(S)
    except Exception as e:                              # un disque débranché en route
        print("Nemo Kit, bibliothèque de sons :", e)
        L = _vu["L"]
    _vu.update(L=L, n=_vu["n"] + 1)
    if _vu["refaire"]:
        _vu["refaire"] = False
        _fil(_vu["S"])


def relire(attends=False):
    """Regarde les dossiers de nouveau"""
    S, f = sources(), _vu["fil"]
    _vu["S"] = S
    if f and f.is_alive():
        _vu["refaire"] = True
    else:
        f = _vu["fil"] = threading.Thread(target=_fil, args=(S,), daemon=True)
        f.start()
    if attends:
        f.join()


def lit():
    """Le regard au disque est-il en cours ?"""
    return bool(_vu["fil"] and _vu["fil"].is_alive())


def version():
    return _vu["n"]


def rayons(source):
    """Les dossiers d'une source, dans l'ordre"""
    if source == "kit":
        return list(RAYONS.items())
    L = {q["rayon"] for q in _vu["L"] if q["source"] == source and q["rayon"]}
    return [(r, r) for r in sorted(L, key=str.casefold)]


def fiche(chemin):
    return next((q for q in _vu["L"] if q["chemin"] == chemin), None)


def numero(q):
    """Ce qui le nomme dans les favoris : un son du kit garde le sien quand le kit change de place"""
    return "kit:" + os.path.relpath(q["chemin"], KIT).replace(os.sep, "/") if q["source"] == "kit" else q["chemin"]


def cherche(mots="", ou=("", "")):
    """Les sons où tous ces mots se trouvent. ou : (source, rayon), « * » pour les favoris, « r » pour les récents"""
    M, (s, r) = simple(mots).split(), ou
    L = _vu["L"]
    if s == "*":
        E = set(etat()["etoiles"])
        L = [q for q in L if numero(q) in E]
    elif s == "r":
        D = {numero(q): q for q in L}
        L = [D[k] for k in etat()["recents"] if k in D]
    elif s:
        L = [q for q in L if q["source"] == s and (not r or q["rayon"] == r)]
    L = [q for q in L if all(m in q["cle"] for m in M)]
    if M:                                               # ceux dont le nom commence ainsi d'abord
        L.sort(key=lambda q: not simple(q["nom"]).startswith(M[0]))
    return L


# ---------------------------------------------------------------- ranger
def etoile(q):
    E, k = etat()["etoiles"], numero(q)
    E.remove(k) if k in E else E.append(k)
    garde()


def servi(q):
    """Il vient d'être posé : il passe en tête des récents"""
    R, k = etat()["recents"], numero(q)
    if k in R:
        R.remove(k)
    R.insert(0, k)
    del R[40:]
    garde()


def lie(dossier):
    """Ajoute un dossier de l'utilisateur, sans rien y toucher"""
    d = os.path.normpath(dossier)
    if not os.path.isdir(d) or d in etat()["dossiers"]:
        return False
    etat()["dossiers"].append(d)
    garde()
    relire()
    return True


def delie(dossier):
    """Le dossier quitte la bibliothèque ; ses fichiers restent où ils sont"""
    if dossier in etat()["dossiers"]:
        etat()["dossiers"].remove(dossier)
        garde()
        relire()


def ajoute(chemins, rayon=""):
    """Copie ces fichiers dans « Mes sons » → combien"""
    d, n = os.path.join(a_moi(), *(q for q in rayon.split("/") if q not in {"", ".."})), 0
    os.makedirs(d, exist_ok=True)
    for p in chemins:
        if not p.lower().endswith(tuple(footage.SND)) or not os.path.isfile(p):
            continue
        nom, fin = os.path.splitext(os.path.basename(p))
        v, k = os.path.join(d, nom + fin), 2
        while os.path.exists(v) and not os.path.samefile(v, p) and os.path.getsize(v) != os.path.getsize(p):
            v, k = os.path.join(d, f"{nom} {k}{fin}"), k + 1
        if not os.path.exists(v):
            shutil.copyfile(p, v)
        n += 1
    if n:
        relire()
    return n


def ouvre(q):
    """Le son dans le projet. Ceux du kit et de « Mes sons » y sont rangés : le projet se lit sans eux"""
    import bpy
    x = bpy.data.sounds.load(q["chemin"], check_existing=True)
    if x.name.lower().startswith(os.path.basename(q["chemin"]).lower()):
        x.name = q["nom"]
    if q["source"] in {"kit", "moi"} and not x.packed_file:
        x.pack()
    return x
