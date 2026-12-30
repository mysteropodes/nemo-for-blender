"""Doser un effet, ou le limiter à une zone : sa force de 0 à 100 %, et une ellipse, un rectangle ou un masque dessiné du calque hors duquel il n'agit pas.
Ces réglages n'existent que sur les effets où on les a demandés : un projet d'avant garde ses nœuds tels quels. Ici, les lire ; le calcul est dans fx_dosage.py."""
import json
from . import caches
from .fx_table import F, FX

FORCE, GENRE, ENVERS, MASQUE = "effet", "z_genre", "z_envers", "z_masque"
NUMERO = "ak_zone"      # sur la forme d'un masque : le numéro que l'effet retient ; il suit les copies du calque, et un nom changé ne le perd pas
# comme dans fx_table : réglage, nom, genre, départ, mini, maxi
REGLAGES = ((FORCE, "Force de l'effet", F, 100, 0, 100), ("z_x", "Zone, centre X", F, 0, None, None), ("z_y", "Zone, centre Y", F, 0, None, None), ("z_l", "Zone, largeur", F, 400, 0, None),
            ("z_h", "Zone, hauteur", F, 400, 0, None), ("z_angle", "Zone, angle", F, 0, None, None), ("z_doux", "Zone, bord doux", F, 40, 0, None))
CLES = tuple(q[0] for q in REGLAGES)
TOUT = (*CLES, GENRE, ENVERS, MASQUE)
AUCUNE, ELLIPSE, RECTANGLE, DESSINEE = range(4)
SPEC = {q[0]: q for q in REGLAGES}


# ---------------------------------------------------------------- lire
def cle(i, k):
    return f"fx{i}_{k}"


def on(o, i):
    """Cet effet est-il dosé ?"""
    return cle(i, FORCE) in o


def masque(o, i):
    """Le masque dessiné qui sert de zone, s'il est encore sur le calque"""
    n = o.get(cle(i, MASQUE), 0)
    return next((q for _n, q in caches.drawn(o) if q.obj.get(NUMERO) == n), None) if n else None


def genre(o, i):
    g = int(o.get(cle(i, GENRE), 0))
    return AUCUNE if g == DESSINEE and masque(o, i) is None else g


def envers(o, i):
    """La zone est-elle retournée ? Un masque inversé l'est déjà une fois"""
    r = int(o.get(cle(i, ENVERS), 0))
    return int(bool(r) != bool(masque(o, i).invert)) if genre(o, i) == DESSINEE else r


def siens(o, i):
    """Les réglages de dosage qui servent sur cet effet"""
    if not on(o, i):
        return []
    return list(REGLAGES) if genre(o, i) in (ELLIPSE, RECTANGLE) else [REGLAGES[0]]


def sorte(o, i):
    return genre(o, i), envers(o, i)


def valeurs(o, i):
    """Ce qui ne s'anime pas : la sorte de zone, son sens et son masque. Vide si l'effet n'est pas dosé"""
    return {k: int(o.get(cle(i, k), 0)) for k in (GENRE, ENVERS, MASQUE)} if on(o, i) else {}


def tous(sorte, o, i):
    """Les réglages de cette sorte d'effet, et ceux de son dosage s'il en a un"""
    return [*FX[sorte][3], *(REGLAGES if on(o, i) else ())]


def marque(o, i):
    """Ce que le nom d'une matière ou d'un groupe doit dire du dosage ; vide si l'effet n'en a pas"""
    return frozenset({"dosé {}{}".format(*sorte(o, i))}) if on(o, i) else frozenset()


def lue(extra):
    """marque() → (genre, envers), ou None"""
    m = next((e for e in extra if e.startswith("dosé ")), None)
    return (int(m[5]), int(m[6])) if m else None


def dessinees(o):
    """[(numéro d'effet, masque)] des zones à calculer dans la géométrie du calque"""
    try:
        pile = json.loads(o.get("ak_fx", "[]"))
    except (TypeError, ValueError):
        pile = []
    return [(i, q) for i, _k, act in pile if act and on(o, i) and genre(o, i) == DESSINEE for q in [masque(o, i)]]
