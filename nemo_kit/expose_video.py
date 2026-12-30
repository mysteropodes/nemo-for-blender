"""Une vidéo échangée sur un exemplaire d'une compo (expose_habit.py) : le reflet lit l'autre fichier, à sa cadence et sur sa longueur, au moment où commence celle du modèle.
Le calque garde son entrée, sa sortie, ses clés et son temps remappé : une vidéo plus courte tient sur sa dernière image, une plus longue s'arrête avec le calque.
Ce que le reflet avait avant est noté sur lui : il le reprend tel quel, et le projet se lit sans le kit."""
import os
import bpy
from . import formats, legeres, temps_video as tv, video_branche
from .comp_lu import A_LUI, SON_TEMPS
from .fx_noeuds import image_node

LU = ("ak_first", "ak_n", "ak_fps", tv.DU_FICHIER, tv.BAS, tv.HAUT, "ak_son")       # ce qui vient du fichier
POSE = ("ak_start", "ak_stretch", "ak_db")              # ce qui vient du calque : on ne le touche que s'il n'en avait pas, et ce qu'on y change ici remonte au modèle
POUR = "ak_cp_pour"                                     # sur une image : faite pour un seul reflet
MOBILE = {"MOVIE", "SEQUENCE"}
_cadences = {}


def bouge(img):
    return img is not None and img.source in MOBILE


def pareil(a, b):
    """Le même média, ouvert une ou plusieurs fois"""
    return a == b or a is not None and b is not None and a.source == b.source and bool(a.filepath) and not a.packed_file and not b.packed_file and legeres.entier(a) == legeres.entier(b)


def inchangee(img, nom):
    """L'image que porte le reflet est-elle encore celle qu'on lui avait donnée ? La sienne est une copie : elle a un autre nom"""
    return img.name == nom or bouge(img) and pareil(img, bpy.data.images.get(nom or ""))


def taille(img):
    """La taille d'un média. Blender ne connaît celle d'une suite d'images qu'après en avoir montré une"""
    t = legeres.taille(img)
    if t[0] or img.source != "SEQUENCE" or not os.path.isfile(legeres.entier(img)):
        return t
    une = bpy.data.images.load(legeres.entier(img), check_existing=False)
    t = tuple(une.size)
    bpy.data.images.remove(une)
    return t


def _mesure(img, scene):
    """→ (première image, combien, cadence)"""
    p = legeres.entier(img)
    if img.source == "SEQUENCE":
        try:
            n = formats.numbers(p)
        except OSError:
            n = []
        return (n[0], n[-1] - n[0] + 1, scene.render.fps / scene.render.fps_base) if n else (1, 1, scene.render.fps / scene.render.fps_base)
    try:
        c = p, os.path.getmtime(p)
    except OSError:
        c = p, 0
    if c not in _cadences:
        _cadences[c] = tv._clip_fps(img)
    return 1, max(1, img.frame_duration), float(_cadences[c] or scene.render.fps / scene.render.fps_base)


def _scene(m):
    return next(iter(m.users_scene), None) or bpy.context.scene


def _montre(n, img):
    """Met cette image dans la matière, et partout où un effet du calque la relit"""
    old = n.image
    for q in n.id_data.nodes:
        if q.type == "TEX_IMAGE" and q.image == old:
            q.image = img


def _regle(m, img, scene):
    """Le temps du calque suit ce média"""
    m["ak_first"], m["ak_n"], m["ak_fps"] = _mesure(img, scene)
    for k in (tv.DU_FICHIER, tv.BAS, tv.HAUT):
        if k in m:
            del m[k]
    if "ak_start" not in m:
        m["ak_start"] = float(m.ak_entree if m.ak_duree else scene.frame_start)
    if "ak_stretch" not in m:
        m["ak_stretch"] = 100.0


def _son(m, img, avait):
    """Le son suit l'image, si le modèle faisait entendre le sien"""
    p = legeres.entier(img) if img.source == "MOVIE" else ""
    if avait and p and formats.readable(p):
        m["ak_son"] = p
    elif "ak_son" in m:
        del m["ak_son"]


def concerne(x, img):
    """Faut-il s'occuper du temps ? Pas pour une image fixe à la place d'une autre"""
    n = image_node(x)
    return bouge(img) or n is not None and bouge(n.image)


def autre(m, x):
    """Ce reflet porte-t-il un autre média que son modèle ?"""
    a, b = image_node(m), image_node(x)
    return A_LUI in m or a is not None and b is not None and concerne(x, a.image) and not pareil(a.image, b.image)


def habille(m, x, img):
    """Le reflet m du calque x montre ce média"""
    scene, n = _scene(m), image_node(m)
    m[A_LUI], m[SON_TEMPS] = n.image, {k: m[k] for k in LU + POSE if k in m}
    if bouge(img):
        mien = img.copy()                               # chaque calque lit son moment : il lui faut son image à lui
        mien[POUR] = 1
        _montre(n, mien)
        _regle(m, img, scene)
        video_branche.bind(m, scene)
    else:
        _montre(n, img)
    _son(m, img, "ak_son" in x)


def rend(m, x, now=False):
    """Le reflet reprend le média du modèle et son temps. now : ceux que le modèle a maintenant"""
    n, avant = image_node(m), m.get(SON_TEMPS)
    if n is None:
        return False
    parti, img, v = n.image, m.get(A_LUI), avant.to_dict() if hasattr(avant, "to_dict") else None
    if v is None or now:
        v = {k: x[k] for k in LU + POSE if k in x}
    if img is None:                                     # remplacée sur place : la copie qu'il avait traîne encore, sans calque
        img = next((i for i in bpy.data.images if not i.users and pareil(i, image_node(x).image)), None)
    if img is None or now and not pareil(img, image_node(x).image):
        img = image_node(x).image
    _montre(n, img)
    for k in LU + POSE:
        if k in v and (k in LU or k not in m):
            m[k] = v[k]
        elif k not in v and k in m:
            del m[k]
    if "ak_remap" in x and "ak_remap" not in m:         # remplacée sur place : son temps remappé était parti avec
        m["ak_remap"] = x["ak_remap"]
    for k in (A_LUI, SON_TEMPS):
        if k in m:
            del m[k]
    if bouge(img):
        video_branche.bind(m, _scene(m))
    else:
        n.image_user.driver_remove("frame_offset")
    if parti != img and POUR in parti and not parti.users:
        bpy.data.images.remove(parti)
    return True


def envoie(x, img):
    """Le média de l'exemplaire devient celui du modèle"""
    scene, son = _scene(x), "ak_son" in x
    n = image_node(x)
    if bouge(img):
        _montre(n, img.copy())
        _regle(x, img, scene)
        video_branche.bind(x, scene)
    else:
        _montre(n, img)
    _son(x, img, son)
