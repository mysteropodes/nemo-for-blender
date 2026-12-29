"""Ce que le lasso tient en ce moment, et tout ce qu'on peut en faire : bouger, copier, coller, effacer, ranger, recolorer. Sans souris : la même chose sert au geste, aux touches, au menu et au pilotage."""
import math
import bpy
import numpy as np
from . import anim2d, couleur, couleurs_dessin, espace, lasso_traits, paint
from .comp import PX
from .lasso_coupe import autour, va
from .reperes import T, in_comp
from .traits_pose import plane

DO = (("BOUGER", "Bouger, tourner, agrandir", ""), ("DUPLIQUER", "Dupliquer", ""), ("COPIER", "Copier", ""), ("COUPER", "Couper", ""), ("COLLER", "Coller", ""), ("EFFACER", "Effacer", ""),
      ("MIROIR_H", "Retourner de gauche à droite", ""), ("MIROIR_V", "Retourner de haut en bas", ""), ("DEVANT", "Mettre devant", ""), ("DERRIERE", "Mettre derrière", ""),
      ("CALQUE", "Envoyer sur un nouveau calque", ""), ("FOND", "Donner la couleur de Fond", ""), ("CONTOUR", "Donner la couleur de Contour", ""), ("LACHER", "Ne rien choisir", ""))
ici = {"prise": None, "geste": False, "colis": None}    # ce qui est pris ; un geste est en cours ; ce qui est copié
_vues = {}                                              # {signature: prise} : une annulation retrouve ce qui était pris
MEMOIRE = 40


# ---------------------------------------------------------------- ce qui est pris
def dessinable(o):
    return anim2d.drawn(o) and not o.hide_select and espace.MARK not in o and o.visible_get()


def cible(context):
    """Le calque où travaille le lasso : le dessin choisi, ou le trait dont on a choisi la couleur"""
    o = context.object
    o = couleur.line_of(o) or o if anim2d.drawn(o) else None
    return o if dessinable(o) else None


def objets(o):
    return {x.name: x for x in lasso_traits.calques(o)}


def tenue(context):
    """La prise, si le dessin affiché est bien le sien"""
    p, o = ici["prise"], cible(context)
    return p if p and o and p.o == o.name and p.cle == lasso_traits.cle(o, context.scene.frame_current) else None


def garde(p):
    ici["prise"] = p
    if p:
        _vues.pop(p.signe(), None)
        _vues[p.signe()] = p
        while len(_vues) > MEMOIRE:
            _vues.pop(next(iter(_vues)))
    return p


def vraie(p):
    """Le dessin est-il resté comme la prise l'a laissé ?"""
    o = bpy.data.objects.get(p.o)
    if not anim2d.drawn(o):
        return False
    O = objets(o)
    return all(q.o in O and (dr := q.dessin(O, p.cle)) is not None and lasso_traits.empreinte(dr) == q.crc for q in p.feuilles)


def entoure(context, zones, plus=False):
    """Prend ce que ces zones, dans le plan du calque, entourent"""
    o, wm = cible(context), context.window_manager
    avant = tenue(context) if plus else None
    return garde(lasso_traits.prend(o, context.scene.frame_current, zones, wm.ak_lasso_quoi, avant, 1 / PX / lasso_traits.taille(o)) or avant)


# ---------------------------------------------------------------- agir
def vers_compo(o, scene):
    """Du plan du calque aux pixels de la compo"""
    P = plane(o, scene)[0](np.array([(0, 0), (1, 0), (0, 1)], float))
    return np.array([[P[1][0] - P[0][0], P[2][0] - P[0][0], P[0][0]], [P[1][1] - P[0][1], P[2][1] - P[0][1], P[0][1]], [0, 0, 1]])


def de_compo(context, o, p, x=0.0, y=0.0, angle=0.0, scale=(1, 1)):
    """Un déplacement en pixels de la compo, un angle dans le sens des aiguilles, une échelle autour du milieu → le même, dans le plan du calque"""
    B = vers_compo(o, context.scene)
    s, k = math.sin(angle), math.cos(angle)
    M = autour(np.array([[k, -s], [s, k]]) @ np.diag(np.array(scale, float)), va(B, p.cadre).mean(0))
    M[:2, 2] += x, y
    return np.linalg.inv(B) @ M @ B


def bouge(context, o, p, M):
    f, O = context.scene.frame_current, objets(o)
    if lasso_traits.pose(p, O, f):
        lasso_traits.Tire(p, O, f, context.window_manager.ak_lasso_epais).fini(context, M)
        return garde(p)
    return garde(None)


def _calque(context, o, p):
    """Ce qui est pris part sur un calque neuf, juste au-dessus, le temps de ce dessin"""
    s, f, k = context.scene, context.scene.frame_current, p.cle
    colis, end = lasso_traits.copie(s, p, objets(o), f), anim2d.after(anim2d.keys(o), f)
    lasso_traits.efface(p, objets(o), f)
    b = paint.new_layer(context, o.name + " 2")
    b.matrix_world = o.matrix_world.copy()
    context.view_layer.update()
    for lay in b.data.layers:
        for q in [q.frame_number for q in lay.frames]:
            lay.frames.remove(q)
    anim2d.blank(b, k)
    if end is not None:
        anim2d.blank(b, end)
    if T():
        T().pick(context, [b])
    context.view_layer.objects.active = b
    return garde(lasso_traits.colle(s, b, f, colis))


def fais(context, do, **k):
    """→ un mot à dire si rien n'a pu se faire"""
    s, f, o, p = context.scene, context.scene.frame_current, cible(context), tenue(context)
    if o is None:
        return "Choisir d'abord un calque de dessin"
    if do == "COLLER":
        if not ici["colis"]:
            return "Rien à coller : entourer un bout de dessin, puis le copier"
        garde(lasso_traits.colle(s, o, f, ici["colis"]))
        return ""
    if p is None:
        return "Entourer d'abord un bout de dessin avec le lasso"
    if do == "LACHER":
        garde(None)
        return ""
    p, O = p.copie(), objets(o)
    if do in {"COPIER", "COUPER"}:
        ici["colis"] = lasso_traits.copie(s, p, O, f)
        if do == "COPIER":
            return ""
    elif do in {"BOUGER", "MIROIR_H", "MIROIR_V"}:
        scale = (-1, 1) if do == "MIROIR_H" else (1, -1) if do == "MIROIR_V" else k.pop("scale", (1, 1))
        return "" if bouge(context, o, p, de_compo(context, o, p, **k, scale=scale)) else "Le dessin a changé : l'entourer de nouveau"
    elif do == "DUPLIQUER":
        p = lasso_traits.colle(s, o, f, lasso_traits.copie(s, p, O, f))
        bouge(context, o, p, de_compo(context, o, p, k.get("x") or 12, k.get("y") or 12))
        return ""
    if not lasso_traits.pose(p, O, f):
        garde(None)
        return "Le dessin a changé : l'entourer de nouveau"
    if do in {"EFFACER", "COUPER"}:
        lasso_traits.efface(p, O, f)
        garde(None)
    elif do in {"DEVANT", "DERRIERE"}:
        lasso_traits.range_(p, O, f, do == "DEVANT")
        garde(p)
    elif do in {"FOND", "CONTOUR"}:
        c = couleurs_dessin.read(context, couleurs_dessin.FILL if do == "FOND" else couleurs_dessin.LINE)
        lasso_traits.teinte(p, O, f, c if do == "CONTOUR" else None, c if do == "FOND" else None)
        garde(p)
    elif do == "CALQUE":
        _calque(context, o, p)
    return ""


def choisis(context):
    """En passant à un outil qui travaille sur les traits choisis : les morceaux pris y arrivent coupés et choisis"""
    p, o = tenue(context), cible(context)
    if p and lasso_traits.pose(p := p.copie(), objets(o), context.scene.frame_current):
        lasso_traits.touche(p, objets(o))
        garde(p)


# ---------------------------------------------------------------- annuler, rouvrir
@bpy.app.handlers.persistent
def _annule(*_a):
    """Le dessin est revenu en arrière : ce qui était pris à ce moment-là l'est de nouveau"""
    if ici["prise"] is None and not _vues or ici["geste"]:
        return
    ici["prise"] = next((p for p in reversed(list(_vues.values())) if vraie(p)), None)


@bpy.app.handlers.persistent
def _change(scene, dg):
    p = ici["prise"]
    if p is None or ici["geste"] or not in_comp(scene):
        return
    o = bpy.data.objects.get(p.o)
    if o is None or any(u.is_updated_geometry and u.id.original.name in {q.o for q in p.feuilles} for u in dg.updates if isinstance(u.id, bpy.types.Object)) and lasso_traits.cle(o, scene.frame_current) == p.cle and not vraie(p):
        ici["prise"] = None


@bpy.app.handlers.persistent
def _ouvre(*_a):
    ici["prise"] = None
    _vues.clear()


HOOKS = (("undo_post", _annule), ("redo_post", _annule), ("depsgraph_update_post", _change), ("load_post", _ouvre))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        if f in getattr(bpy.app.handlers, h):
            getattr(bpy.app.handlers, h).remove(f)
    _ouvre()
