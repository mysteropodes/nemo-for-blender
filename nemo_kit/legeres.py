"""Les versions légères des vidéos lourdes : une copie plus petite, dont chaque image se lit seule, prend la place de la vidéo tant qu'on travaille.
Elle ne sert qu'à la vue. À l'enregistrement et au rendu, la vraie vidéo est déjà revenue : ni le projet ni l'export n'en savent rien.
Les copies sont rangées avec les réglages du kit, sous un nom tiré du fichier d'origine : on les retrouve seules à l'ouverture, et une vidéo modifiée n'a plus la sienne."""
import hashlib
import os
import threading
import bpy
from . import rangement

VRAIE, TAILLE = "ak_vraie", "ak_vraie_taille"           # sur l'image, tant que sa version légère est montrée : son fichier, et sa taille
ATTEND = []                                             # ce qui change les chemins du projet en ce moment (projet_liens.py) : pas de version légère d'ici là
COTE, GRANDE, DEBIT = 1280, 1920, 6e6                   # plus grand côté d'une version légère ; au-delà de tant de points, ou d'octets par seconde, une vidéo est lourde


# ---------------------------------------------------------------- la vraie vidéo
def chemin(img):
    """Le fichier d'origine, que sa version légère soit montrée ou non"""
    return img.get(VRAIE) or img.filepath


def taille(img):
    """La taille d'origine : ce qui se règle en pixels se règle sur elle"""
    return tuple(img[TAILLE]) if TAILLE in img else tuple(img.size)


def entier(img):
    return os.path.normpath(bpy.path.abspath(chemin(img), library=img.library))


def videos():
    """Une image par fichier vidéo du projet"""
    return list({entier(i): i for i in bpy.data.images if _est(i)}.values())


def _est(i):
    return i.source == "MOVIE" and bool(i.filepath) and i.packed_file is None and i.library is None and i.override_library is None


def lourde(img):
    """Cette vidéo peine-t-elle à se lire ? D'après sa taille et son débit"""
    try:
        o = os.path.getsize(entier(img))
    except OSError:
        return False
    return max(taille(img)) > GRANDE or max(taille(img)) > COTE and o / max(1, img.frame_duration) * 25 > DEBIT


# ---------------------------------------------------------------- la version légère
def cible(p):
    """Où se range la version légère de ce fichier ; rien s'il manque"""
    try:
        s = os.stat(p)
    except OSError:
        return ""
    k = hashlib.sha256(f"{p}|{s.st_size}|{int(s.st_mtime)}".encode()).hexdigest()[:20]
    return os.path.join(rangement.dossier("legeres"), k + ".mov")


def prete(img):
    p = cible(entier(img))
    return p if p and os.path.isfile(p) else ""


def petite(w, h):
    """La taille de la version légère, paire dans les deux sens"""
    k = min(1, COTE / max(w, h, 1))
    return tuple(max(2, 2 * round(v * k / 2)) for v in (w, h))


# ---------------------------------------------------------------- montrer l'une ou l'autre
def _lit(img, p):
    """Change le fichier lu, sans toucher à la façon de lire les couleurs"""
    c, a = img.colorspace_settings.name, img.alpha_mode
    img.filepath = p
    if img.colorspace_settings.name != c:
        img.colorspace_settings.name = c
    if img.alpha_mode != a:
        img.alpha_mode = a


def rend(img):
    if VRAIE in img:
        _lit(img, img[VRAIE])
        del img[VRAIE], img[TAILLE]


def vraies():
    """Avant un rendu ou un enregistrement : toutes les vraies vidéos"""
    if threading.current_thread() is threading.main_thread():
        for i in bpy.data.images:
            rend(i)


def accorde():
    """Montre les versions légères qui existent, si on les veut. Sans fenêtre, jamais"""
    if ATTEND or threading.current_thread() is not threading.main_thread():
        return
    oui = voulues() and not bpy.app.background
    for i in bpy.data.images:
        if not _est(i):
            continue
        p = prete(i) if oui else ""
        if not p:
            rend(i)
        elif i.filepath != p and i.size[0]:
            q, t = chemin(i), taille(i)
            _lit(i, p)
            if i.size[0] and i.frame_duration > 0:
                i[VRAIE], i[TAILLE] = q, t
            else:                                       # copie abîmée : la vraie vidéo reste
                _lit(i, q)


def voulues():
    a = bpy.context.preferences.addons.get(__package__)
    return a is None or a.preferences.legeres


def efface(img):
    """Jette la version légère de cette vidéo"""
    p, q = prete(img), entier(img)
    for i in bpy.data.images:
        if _est(i) and entier(i) == q:
            rend(i)
    if p:
        os.remove(p)


# ---------------------------------------------------------------- brancher
@bpy.app.handlers.persistent
def _avant(*_a):
    vraies()


@bpy.app.handlers.persistent
def _apres(*_a):
    accorde()


@bpy.app.handlers.persistent
def _rendu(*_a):
    def fin():
        if bpy.app.is_job_running("RENDER"):
            return .5
        accorde()
    if not bpy.app.background:
        bpy.app.timers.register(fin, first_interval=.1)


HOOKS = (("save_pre", _avant), ("render_init", _avant), *((k, _apres) for k in ("save_post", "save_post_fail", "load_post", "undo_post", "redo_post")), ("render_complete", _rendu), ("render_cancel", _rendu))


def register():
    for k, f in HOOKS:
        getattr(bpy.app.handlers, k).append(f)


def unregister():
    for k, f in HOOKS:
        L = getattr(bpy.app.handlers, k)
        if f in L:
            L.remove(f)
    vraies()
