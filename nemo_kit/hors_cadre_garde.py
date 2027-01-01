"""Voir autour de la compo pendant la lecture de l'aperçu : le pourtour de chaque image, gardé lui aussi. Il se calcule au repos, une fois le cadre prêt partout, à la taille de la fenêtre ;
trop d'images pour la mémoire, il se garde plus petit. Le cadre, lui, garde son image à part : rien n'y change, qu'elle vienne de Blender ou du moteur 2D."""
import bpy
import gpu
from . import apercu_cles, apercu_garde, apercu_image, hors_cadre
from .apercu_memoire import Reserve, ordre

PART = 4                                                # un quart de la mémoire de l'aperçu
RESERVE = Reserve(0)
_toile = {}                                             # la toile de dessin : elle ressert à chaque image
_la = {"vue": None}                                     # ce que montrait la vue quand le pourtour a été pris : (cadrage, (cadre, rotation), (largeur, hauteur) de la zone)


def _reduction(n, taille):
    """De combien réduire pour que n images tiennent"""
    return next((k for k in (1, 2, 3) if n * 4 * (taille[0] // k) * (taille[1] // k) <= RESERVE.limite), 4)


def _regard(scene, at):
    return apercu_image.cadrage(scene, at), at[3].shading.type


def _prepare(scene, at, q):
    """La vue a changé depuis : ce qui est gardé ne se pose plus au bon endroit"""
    vue = _regard(scene, at)
    if _la["vue"] is None or _la["vue"][0] != vue:
        vide()
        _la["vue"] = vue, q, (at[2].width, at[2].height)


def voulue(scene):
    return hors_cadre.montre(scene)


def une_de_plus(scene, p):
    """Au repos : le pourtour d'une image de plus. Faux : il n'y a rien à faire"""
    at, cles, a, b = p
    q = hors_cadre.a_peindre(scene, at[2], at[3])
    if q is None or not apercu_image.possible():
        return False
    _prepare(scene, at, q)
    RESERVE.limite = apercu_garde.total() // PART
    uniques, rangs = set(cles.values()), RESERVE.rangs(cles, ordre(scene.frame_current, a, b))
    k = _reduction(len(uniques), _la["vue"][2])
    taille = tuple(max(8, v // k) for v in _la["vue"][2])
    RESERVE.allege(rangs, 4 * taille[0] * taille[1])
    apercu_image.rends(RESERVE.partis)
    f = next((f for f in ordre(scene.frame_current, a, b)[:RESERVE.tient(4 * taille[0] * taille[1])] if cles[f] not in RESERVE), None)
    if f is None:
        return False
    with apercu_image.ailleurs(scene, at, False):
        if scene.frame_current != f:
            scene.frame_set(f)
        apercu_image.filme(scene, at, 4)
        at[3].region_3d.update()
        RESERVE.pose(cles[f], prend(scene, at, taille), 4 * taille[0] * taille[1], 1)
    return True


def prend(scene, at, taille):
    off = _toile.get("off")
    if off is None or (off.width, off.height) != taille:
        off = _toile["off"] = gpu.types.GPUOffScreen(*taille, format="RGBA8")
    hors_cadre.dessine(scene, at[0].view_layer, at[3], at[2], off, min(4, scene.eevee.taa_samples or 16))
    return apercu_image.double(off.texture_color, taille)


def montre(scene, at, f, lit):
    """Pendant la lecture, ou en tirant la tête : le pourtour de l'image f. Tant qu'il en manque, on n'en montre aucun : il clignoterait"""
    q = hors_cadre.a_peindre(scene, at[2], at[3])
    if q is None:
        return
    cles, vue = apercu_cles.derniere(scene) or {}, _la["vue"]
    tex = RESERVE.prend(cles.get(f)) if vue and (not lit or all(k in RESERVE for k in cles.values())) else None
    hors_cadre.entoure(tex, *(vue[1] if vue else q), *q, at[2], vue[2] if vue else None)


def vide():
    RESERVE.vide()
    apercu_image.rends(RESERVE.partis)
    _la["vue"] = None


@bpy.app.handlers.persistent
def _oublie(*_a):
    vide()
    _toile.clear()


def register():
    if not bpy.app.background:
        apercu_garde.A_COTE.append((voulue, une_de_plus))
        bpy.app.handlers.load_pre.append(_oublie)
        bpy.app.handlers.exit_pre.insert(0, _oublie)


def unregister():
    apercu_garde.A_COTE.clear()
    for h in (bpy.app.handlers.load_pre, bpy.app.handlers.exit_pre):
        if _oublie in h:
            h.remove(_oublie)
    _oublie()
