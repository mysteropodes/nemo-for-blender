"""L'aperçu : ce qui passe de la mémoire au disque, et retour. Une image déjà calculée, même hier, se relit au lieu de se refaire"""
import platform
import numpy as np
import bpy
from . import apercu_cadre, apercu_cles, apercu_disque, apercu_durable, apercu_image, apercu_place, machine

SUIVANTES = 8                                           # images demandées d'avance au disque
BROUILLON = .5                                           # finesse d'une image relue à une autre taille : elle se refera au repos
_vie = {"disque": None, "carte": None, "noms": {}, "reserve": None, "memoire": 0, "relues": 0, "rangees": set()}      # rangees : une image que le ménage a fait partir ne revient pas dans la même séance, sinon il n'en finirait pas


def reglages():
    p = bpy.context.preferences.addons.get(__package__)
    return p.preferences if p else None


def memoire():
    """Octets que l'aperçu prend quand on le laisse choisir"""
    if not _vie["memoire"]:
        _vie["memoire"] = apercu_place.part_memoire(apercu_place.memoire(), machine.IPAD or machine.MAC and platform.machine() == "arm64")
    return _vie["memoire"]


# ---------------------------------------------------------------- le disque
def lieu():
    r = reglages()
    return apercu_place.dossier(bpy.path.abspath(r.apercu_dossier) if r and r.apercu_dossier else "")


def place():
    """Octets que les images peuvent occuper sur le disque"""
    r = reglages()
    return r.apercu_disque_go * apercu_place.GO if r and r.apercu_disque_go else apercu_place.part_disque(apercu_place.disque(lieu()))


def disque():
    """Le rangement ouvert, ou None s'il est éteint"""
    r, d = reglages(), _vie["disque"]
    if not (r and r.apercu and r.apercu_disque):
        ferme()
    elif d is None:
        d = _vie["disque"] = apercu_disque.Disque(lieu(), place())
    return _vie["disque"]


def ferme():
    d, _vie["disque"] = _vie["disque"], None
    if d is not None:
        d.ferme()


def regle():
    """Un réglage a changé : autre dossier, ou autre limite"""
    d = _vie["disque"]
    if d is not None and d.dossier != lieu():
        ferme()
    elif d is not None:
        d.regle(place())


def ferme_projet():
    _vie.update(carte=None, noms={})
    apercu_durable.neuf()


# ---------------------------------------------------------------- les noms durables
def noms(scene):
    """{clé en mémoire: nom sur le disque}, pour la dernière carte connue"""
    q = apercu_cles.connue()
    if q is None or q[0][0] != scene.session_uid:
        return {}
    if _vie["carte"] is not q[1]:
        _u, vl, a, b, vue, _version = q[0]
        d = apercu_durable.cles(scene, scene.view_layers[vl], a, b, vue)
        _vie.update(carte=q[1], noms={q[1][f]: n for f, n in d.items()})
    return _vie["noms"]


# ---------------------------------------------------------------- relire, ranger
def relit(RESERVE, scene, at, f, cle):
    """Reprend sur le disque l'image f. Faux : elle n'y est pas"""
    d = disque()
    if d is None or cle in RESERVE:                     # déjà là, en brouillon : c'est la vraie qu'on veut
        return False
    N, q = noms(scene), apercu_cadre.mesure(scene, at)
    if cle not in N or q is None or not d.demande(N[cle], q[2]) or not apercu_image.possible():
        return False
    carte = _vie["carte"]
    for g in range(f + 1, f + SUIVANTES):
        k = carte.get(g)
        if k in N and k not in RESERVE:
            d.demande(N[k], q[2])
    x = d.prend(N[cle], q[2])
    if x is None:
        return False
    RESERVE.pose(cle, apercu_image.depuis(x[0]), q[2][0] * q[2][1] * 4, scene.eevee.taa_samples or 16 if x[1] else BROUILLON)
    apercu_image.rends(RESERVE.partis)
    _vie["relues"] += 1
    return True


def une_de_plus(RESERVE, scene, p):
    """Range sur le disque une image finie qui n'y est pas encore. Faux : tout y est"""
    d = disque()
    if d is None or not d.libre() or not d.debut.done():
        return d is not None and not d.plein
    N, fin = noms(scene), scene.eevee.taa_samples or 16
    for cle in p[1].values():
        if cle in N and RESERVE.finesse(cle) >= fin:
            tex = RESERVE.images[cle][0]
            taille = tex.width, tex.height
            if not d.a(N[cle], taille) and (N[cle], taille) not in _vie["rangees"]:
                if not apercu_image.possible():
                    return False
                _vie["rangees"].add((N[cle], taille))
                d.range(N[cle], taille, np.array(tex.read(), copy=False))
                return True
    return False


def jette():
    """Oublie, sur le disque aussi, les images de la compo ouverte"""
    d = disque()
    if d is not None and bpy.context.scene:
        d.jette_noms(set(noms(bpy.context.scene).values()))
        _vie["rangees"].clear()
