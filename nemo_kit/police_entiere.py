"""Ouvrir une police depuis un fichier, chaque lettre d'un seul tenant. Celles faites de morceaux qui se recouvrent (Outfit et bien d'autres, telles qu'on les télécharge) laissaient des trous dans les lettres
dès qu'un effet les dessine. Les polices déjà posées dans un projet ne changent pas d'elles-mêmes : le volet Texte le dit, et un bouton les refait."""
import hashlib
import os
import re
import struct
import bpy
from . import police_unie, polices_google as G, rangement
from .police_variable import Dessins, Refus

GROSSE = 30_000_000                                     # octets : au-delà, la police reste comme elle est
COURANTES = [*range(0x30, 0x3A), *range(0x41, 0x5B), *range(0x61, 0x7B)]
_faites = {}                                            # {(fichier, sa date, sa taille): le même, refait, ou None} : un document importé la demande à chaque texte
_vues = {}                                              # {police: (ses dessins ou None, {caractère: en morceaux ?})}


def _coupee(d, i, cote=64):
    """Cette lettre a-t-elle des morceaux qui se recouvrent ?"""
    try:
        A = police_unie.arcs(*police_unie._plat(d, i))
    except (police_unie.Rate, struct.error, IndexError, ValueError):
        return False
    if len(A) < 3:
        return False
    P = A[:, ::2].reshape(-1, 2)
    q = police_unie._pleins(A, P.min(0), P.max(0), cote)
    return bool(((q != 0) != (q % 2 != 0)).any())


def _dessins(b):
    """Les dessins de cette police, ou None : elle ne se lit pas ici, ou elle est variable et garde ses axes"""
    try:
        d = Dessins(b)
    except (Refus, struct.error, IndexError, ValueError, KeyError):
        return None
    return None if "gvar" in d.t else d


def refaite(b):
    """Les octets de la même police, d'un seul tenant, ou None quand il n'y a rien à refaire"""
    d = _dessins(b)
    if d is None:
        return None
    try:
        la = d.lettres()
        L = [la[c] for c in COURANTES if c in la] or d.utiles()        # un signe rare en morceaux, dans une police saine : elle reste comme elle est, et le volet Texte le dit
        if not any(_coupee(d, i) for i in L):
            return None
    except (Refus, struct.error, IndexError):
        return None
    return police_unie.police(b)


def _range(b, nom):
    """Le fichier, sur cette machine, de cette police refaite. Le dossier dit de quoi elle est faite : deux polices du même nom ne se mélangent pas"""
    nom = re.sub(r"[^\w .-]+", "_", os.path.splitext(re.split(r"[/\\]", nom)[-1])[0]) or "police"
    p = os.path.join(rangement.dossier("polices"), hashlib.sha256(b).hexdigest()[:12], G.UNIES, nom + ".ttf")
    if not os.path.isfile(p):
        u = refaite(b)
        if u is None:
            return None
        G._ecrit(p, u)
    return p


def _pose(b, nom):
    """La police refaite, rangée dans le projet, ou None"""
    try:
        return _charge(_range(b, nom) if len(b) < GROSSE else None)
    except (G.Refus, OSError):                          # pas de place, pas le droit d'écrire : la police telle quelle vaut mieux que rien
        return None


def _charge(p):
    """Une police refaite, rangée dans le projet : il s'ouvre ailleurs sans elle"""
    try:
        f = bpy.data.fonts.load(p, check_existing=True) if p else None
    except RuntimeError:
        return None
    if f is not None and not f.packed_file:
        f.pack()
    return f


def charge(chemin):
    """La police de ce fichier, prête à servir. Lève RuntimeError, comme Blender, si elle est illisible"""
    try:
        s = os.stat(bpy.path.abspath(chemin))
        k = chemin, s.st_mtime_ns, s.st_size
        if k not in _faites:
            with open(bpy.path.abspath(chemin), "rb") as q:
                f = _pose(q.read(GROSSE), chemin)
            _faites[k] = f and f.filepath
        f = _charge(_faites[k])
    except OSError:
        f = None
    return f or bpy.data.fonts.load(chemin, check_existing=True)


# ---------------------------------------------------------------- celles du projet
def _octets(f):
    if f.packed_file:
        return bytes(f.packed_file.data)
    try:
        with open(bpy.path.abspath(f.filepath, library=f.library), "rb") as q:
            return q.read(GROSSE)
    except OSError:
        return b""


def _cle(f):
    return f.session_uid, f.filepath, f.packed_file.size if f.packed_file else 0


def coupee(f, mots, voir=True):
    """Ce texte a-t-il des lettres en morceaux dans cette police ? voir : lire la police si on ne l'a pas encore fait ; sinon None tant qu'on ne sait pas"""
    if f is None or f.library is not None or f.filepath in ("", "<builtin>"):
        return False
    k, C = _cle(f), set(mots)
    if k not in _vues:
        if not voir:
            return None
        d = _dessins(_octets(f))
        _vues[k] = d, d.lettres() if d else {}, {}
    d, la, vu = _vues[k]
    if d is None:
        return False
    for c in C - vu.keys():
        if not voir:
            return None
        vu[c] = ord(c) in la and _coupee(d, la[ord(c)])
    return any(vu[c] for c in C)


def refais(f):
    """La même police d'un seul tenant, ou None"""
    return _pose(_octets(f), f.filepath)


def oublie():
    _vues.clear()
