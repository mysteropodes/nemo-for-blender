"""La bibliothèque de palettes : celles qu'on retrouve dans tous les projets. De vrais dossiers dans celui du kit, un fichier .ase par palette : on peut en déposer, en copier, en envoyer sans passer par Blender."""
import os
import re
import struct
import time
from . import rangement
from .palette_fichiers import propre, read_ase, write

FIN, ATTENTE = ".ase", 2.0                              # secondes entre deux regards au disque, pendant que le volet se dessine
_vu = {"quand": 0.0, "D": [], "P": []}
_lus = {}                                               # chemin complet : (date, taille, teintes)


def racine():
    return rangement.dossier("palettes")


def sain(s):
    """Un nom que tous les systèmes acceptent"""
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", s).strip(" .")[:80].strip(" .") or "Palette"
    return "_" + s if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", s) else s


def _dossier(d):
    return "/".join(sain(q) for q in propre(d).split("/") if q)


def _entier(chemin):
    return os.path.join(racine(), *chemin.split("/"))


def _teintes(p):
    """Les teintes d'un fichier, relu seulement s'il a changé ; None s'il est abîmé"""
    s = os.stat(p)
    v = _lus.get(p)
    if v is None or v[:2] != (s.st_mtime_ns, s.st_size):
        try:
            with open(p, "rb") as f:
                W = read_ase(f.read())
        except (OSError, ValueError, IndexError, LookupError, ArithmeticError, struct.error):
            W = None
        v = _lus[p] = (s.st_mtime_ns, s.st_size, W)
    return v[2]


def relire():
    _vu["quand"] = 0.0


def _regarde():
    if time.monotonic() - _vu["quand"] < ATTENTE and _vu["quand"]:
        return
    R, D, P = racine(), [], []
    for ici, dirs, files in os.walk(R):
        dirs[:] = sorted((d for d in dirs if not d.startswith(".")), key=str.casefold)
        d = os.path.relpath(ici, R).replace(os.sep, "/")
        d = "" if d == "." else d
        if d:
            D.append(d)
        for f in sorted(files, key=str.casefold):
            n, fin = os.path.splitext(f)
            if fin.lower() != FIN or f.startswith("."):
                continue
            try:
                W = _teintes(os.path.join(ici, f))
            except OSError:                             # effacé entre-temps
                continue
            if W:
                P.append({"chemin": f"{d}/{f}" if d else f, "dossier": d, "nom": n, "teintes": W})
    _vu.update(quand=time.monotonic(), D=D, P=P)


def tout():
    """Les palettes, [{chemin, dossier, nom, teintes}], dossier par dossier"""
    _regarde()
    return _vu["P"]


def dossiers():
    _regarde()
    return _vu["D"]


def fiche(chemin):
    return next((d for d in tout() if d["chemin"] == chemin), None)


def place(dossier, nom):
    """Le chemin que prendrait cette palette"""
    d = _dossier(dossier)
    return (d + "/" if d else "") + sain(nom) + FIN


def prise(dossier, nom):
    """Une palette est déjà à cette place"""
    return os.path.exists(_entier(place(dossier, nom)))


def garder(dossier, nom, W, remplace=True):
    """Range une palette → son chemin. À la place de celle qui porte ce nom, ou à côté si remplace est faux"""
    n, k = nom, 2
    while not remplace and prise(dossier, n):
        n, k = f"{nom} {k}", k + 1
    c = place(dossier, n)
    os.makedirs(os.path.dirname(_entier(c)), exist_ok=True)
    write(_entier(c), [("", n, W)])
    relire()
    return c


def deplacer(chemin, dossier, nom):
    """Change de nom, de dossier ou des deux → le nouveau chemin. Refuse une place prise"""
    if fiche(chemin) is None:
        raise ValueError("Cette palette n'est plus dans la bibliothèque")
    c = place(dossier, nom)
    a, b = _entier(chemin), _entier(c)
    if a == b:
        return chemin
    if os.path.exists(b) and not os.path.samefile(a, b):                                # la même, avec d'autres majuscules
        raise ValueError("Une palette porte déjà ce nom dans ce dossier")
    os.makedirs(os.path.dirname(b), exist_ok=True)
    os.replace(a, b)
    relire()
    return c


def enlever(chemin):
    if fiche(chemin):
        os.remove(_entier(chemin))
        relire()


def creer_dossier(d):
    d = _dossier(d)
    if d:
        os.makedirs(_entier(d), exist_ok=True)
        relire()
    return d


def renommer_dossier(d, nom):
    """Un autre nom, ou une autre place : « Clients/Affiches » → son nouveau chemin"""
    n = _dossier(nom)
    if d not in dossiers() or not n or n == d:
        return d
    a, b = _entier(d), _entier(n)
    if n.startswith(d + "/"):
        raise ValueError("Un dossier ne se range pas dans lui-même")
    if os.path.exists(b) and not os.path.samefile(a, b):
        raise ValueError("Un dossier porte déjà ce nom")
    os.makedirs(os.path.dirname(b), exist_ok=True)
    os.rename(a, b)
    relire()
    return n


def enlever_dossier(d):
    """Seulement un dossier où il ne reste rien : on n'efface jamais plusieurs palettes d'un coup"""
    if d in dossiers():
        if any(p["dossier"] == d or p["dossier"].startswith(d + "/") for p in tout()):
            raise ValueError("Ce dossier contient des palettes : les déplacer ou les supprimer d'abord")
        p = _entier(d)
        for ici, _dirs, files in os.walk(p, topdown=False):
            for f in files:
                if f in {".DS_Store", "Thumbs.db", "desktop.ini"}:
                    os.remove(os.path.join(ici, f))
            os.rmdir(ici)                               # refuse s'il reste un fichier à quelqu'un
        relire()
