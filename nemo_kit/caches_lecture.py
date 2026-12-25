"""Qui sert de cache à qui, prêt à montrer"""
from . import caches, comp_lien, dossier, mattes_image, precomp
from .units import T

MODES = {"ALPHA": "Alpha", "LUMA": "Luminance"}
JOINED = {"ADD": "ajouté", "SUB": "soustrait", "DIFF": "différence", "NONE": "aucun"}      # sinon, croisé avec celui du dessus


def users(context, x):
    """[(calque, le cache qu'il prend)] de ceux qui se servent de x, calque ou dossier, dans l'ordre de la liste"""
    return [(o, q) for o in T().layers(context) for _i, q in caches.plain(o) if mattes_image.target(q) == x]


def own(o):
    """[(calque ou dossier, réglage)] de ses caches"""
    return [(mattes_image.target(q), q) for _i, q in caches.plain(o) if mattes_image.target(q)]


def title(o):
    """Le nom qu'on lit dans la liste : celui du dossier si o est son contrôle"""
    return comp_lien.title(precomp.is_ctl(o) and dossier.folder_any(o) or o)


def words(q, joined=False):
    """(alpha ou luminance, le reste). joined : dire comment ce cache se combine avec celui du dessus"""
    return MODES.get(q.mode, ""), " · ".join((["inversé"] if q.invert else []) + ([JOINED.get(q.op, "croisé")] if joined else []))
