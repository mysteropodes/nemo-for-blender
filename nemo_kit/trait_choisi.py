"""Un trait rempli se prend d'un seul tenant : avec l'outil « Choisir des traits », choisir le contour choisit aussi son remplissage, et les traits fins d'un même crayon.
Quand on bouge les points un par un, le remplissage suit pendant le geste."""
import bpy
import numpy as np
from . import anim2d, bucket, trait_rempli

SEL = ".selection"
_entiers = {}                                           # {dessin : les numéros des traits remplis choisis en entier la dernière fois}


def choisis(dr):
    """Un oui ou un non par trait. Sans rien de noté, Blender les tient tous pour choisis"""
    a = dr.attributes.get(SEL)
    if a is None or a.domain != "CURVE" or len(a.data) != len(dr.strokes):
        return np.ones(len(dr.strokes), bool)
    v = np.empty(len(a.data), anim2d.FIELD[a.data_type][2])
    a.data.foreach_get("value", v)
    return v > 0


def complete(S, groupes, avant):
    """Ce qui doit être choisi : chaque groupe en entier, ou pas du tout. avant : les groupes qui l'étaient déjà en entier → (choix, groupes entiers)"""
    S, tout = S.copy(), set()
    for n, rows in groupes.items():
        k = int(S[rows].sum())
        if n in avant and k == len(rows) - 1 and (k > 1 or S.sum() > k):      # Maj + clic vient d'en retirer un : les autres partent avec lui
            S[rows] = False
        elif k:
            S[rows] = True
            tout.add(n)
    return S, tout


def tient(dr, cle, entier):
    """Un dessin en cours de retouche → vrai s'il a changé. entier : on choisit des traits, pas des points"""
    P = trait_rempli.paires(dr)
    if not P:
        return False
    if not entier:
        return trait_rempli.suit(dr)
    S = choisis(dr)
    num = trait_rempli.numeros(dr, [i for i, _L in P])
    T, _entiers[cle] = complete(S, {num[i]: [i, *L] for i, L in P}, _entiers.get(cle, ()))
    if (S == T).all():
        trait_rempli.recale(dr, [p for p in P if S[p[0]]])                         # tout a bougé d'un bloc : c'est leur nouvelle place
        return False
    a = dr.attributes.get(SEL)
    a.data.foreach_set("value", T.astype(anim2d.FIELD[a.data_type][2]))
    return True


@bpy.app.handlers.persistent
def _watch(scene, deps=None):
    o = bpy.context.view_layer.objects.active if bpy.context.view_layer else None
    if o is None or o.mode != "EDIT" or o.type != "GREASEPENCIL":
        _entiers.clear()
        return
    if deps is not None and not any(u.is_updated_geometry for u in deps.updates):
        return
    entier, done = scene.tool_settings.gpencil_selectmode_edit == "STROKE", False
    for lay in o.data.layers:
        dr = None if lay.hide or lay.lock else bucket.shown(lay, scene.frame_current)
        if dr is not None:
            done |= tient(dr, (o.name, lay.name), entier)
    if done:
        anim2d.touch(o)


def register():
    bpy.app.handlers.depsgraph_update_post.append(_watch)


def unregister():
    if _watch in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_watch)
