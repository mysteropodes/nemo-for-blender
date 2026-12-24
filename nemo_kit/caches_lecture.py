"""Qui sert de cache à qui, prêt à montrer"""
from . import comp_lien, dossier, mattes_image, precomp
from .units import T

MODES = {"ALPHA": "Alpha", "LUMA": "Luminance"}


def users(context, x):
    """[(calque, le cache qu'il prend)] de ceux qui se servent de x, calque ou dossier, dans l'ordre de la liste"""
    return [(o, q) for o in T().layers(context) for q in o.ak_mattes if mattes_image.target(q) == x]


def own(o):
    """[(calque ou dossier, réglage)] de ses caches"""
    return [(mattes_image.target(q), q) for q in o.ak_mattes if mattes_image.target(q)]


def title(o):
    """Le nom qu'on lit dans la liste : celui du dossier si o est son contrôle"""
    return comp_lien.title(precomp.is_ctl(o) and dossier.folder_any(o) or o)


def words(q, joined=False):
    """(alpha ou luminance, le reste). joined : ce cache s'ajoute à celui du dessus, ou le croise"""
    return MODES.get(q.mode, ""), " · ".join((["inversé"] if q.invert else []) + (["ajouté" if q.op == "ADD" else "croisé"] if joined else []))
