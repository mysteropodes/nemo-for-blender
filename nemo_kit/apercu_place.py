"""Combien l'aperçu peut prendre à cette machine, en mémoire et sur le disque, et où il range ses images. Ne connaît pas Blender"""
import os
import shutil
from .machine import APPLE, IPAD, WIN
from .natif import C as ctypes

GO = 1 << 30
SOUS = "nemo-kit-apercu"                                # notre dossier, même dans celui que l'utilisateur a choisi


def memoire():
    """Mémoire de la machine, en octets"""
    try:
        if WIN:
            class Etat(ctypes.Structure):
                _fields_ = [("taille", ctypes.c_ulong), ("charge", ctypes.c_ulong), *((n, ctypes.c_ulonglong) for n in ("total", "libre", "a", "b", "c", "d", "e"))]
            q = Etat()
            q.taille = ctypes.sizeof(q)
            return q.total if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(q)) else 8 * GO
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (OSError, ValueError, AttributeError):
        return 8 * GO


def part_memoire(total, partagee):
    """Octets pour les images gardées. partagee : la carte graphique se sert dans la mémoire de la machine (puces Apple) ; ailleurs elle a la sienne, qu'on ne connaît pas : on reste prudent"""
    return max(GO, min(total // (8 if IPAD else 4), 16 * GO) if partagee else min(total // 8, 2 * GO))


def part_disque(total):
    """Octets pour les images sur le disque : un dixième, jamais plus de 50 Go"""
    return max(GO, min(total // 10, 50 * GO))


def disque(dossier):
    """Taille du disque où se trouve ce dossier, même s'il n'existe pas encore"""
    d = os.path.abspath(dossier)
    while not os.path.isdir(d) and os.path.dirname(d) != d:
        d = os.path.dirname(d)
    try:
        return shutil.disk_usage(d).total
    except OSError:
        return 0


def dossier(choisi=""):
    """Le dossier choisi, ou celui du système pour ce qui peut se refaire : il n'entre pas dans les sauvegardes"""
    if choisi:
        return os.path.join(choisi, SOUS)
    if APPLE:
        d = os.path.expanduser("~/Library/Caches")
    elif WIN:
        d = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    else:
        d = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(d, SOUS)
