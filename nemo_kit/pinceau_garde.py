"""Le projet garde la taille, l'opacité et la couleur de ses pinceaux de dessin.
Un pinceau vient de la bibliothèque de Blender, pas du projet : au démarrage suivant, il en ressort avec ses réglages d'usine. On les note donc sur la compo à l'enregistrement, et on les rend à l'ouverture."""
import bpy

KEEP = "ak_pinceaux"                                    # sur la compo : {pinceau : [taille à l'écran, taille dans la compo, force, rouge, vert, bleu]}
_attente = {}                                           # ceux du projet ouvert qui n'ont pas encore repris leurs réglages
_tenus = {}                                             # ce qui était allumé juste avant une annulation


def liens():
    """Les pinceaux de dessin venus d'une bibliothèque. Un pinceau rangé dans le projet s'enregistre avec lui"""
    return [b for b in bpy.data.brushes if b.library and b.use_paint_grease_pencil]


def rend(*_):
    """Rend leurs réglages aux pinceaux arrivés depuis l'ouverture du projet : Blender ne les sort de sa bibliothèque qu'au moment de s'en servir"""
    for b in liens() if _attente else ():
        k = _attente.pop(b.name, None)
        if k:
            size, wide, force, *color = k
            b.size, b.unprojected_size, b.strength, b.color = round(size) or b.size, wide or b.unprojected_size, b.strength if force < 0 else force, color


def couleur(nom):
    """La couleur que ce pinceau reprendra quand Blender le sortira de sa bibliothèque, ou None"""
    return tuple(_attente[nom][3:]) if nom in _attente else None


def promet(nom, c):
    """Un pinceau pas encore sorti de la bibliothèque prendra cette couleur ; 0 et -1 : sa taille et sa force restent celles qu'il aura"""
    _attente[nom] = [*_attente.get(nom, (0, 0, -1))[:3], *(float(v) for v in c[:3])]


@bpy.app.handlers.persistent
def _watch(*_):
    rend()


@bpy.app.handlers.persistent
def _saving(*_):
    rend()
    L, s = liens(), bpy.context.scene
    if L:
        k = {b.name: [float(v) for v in (b.size, b.unprojected_size, b.strength, *b.color[:3])] for b in L}
        s[KEEP] = {**_attente, **k}                     # un pinceau dont on ne s'est pas servi cette fois garde ce qu'il avait


@bpy.app.handlers.persistent
def _loaded(*_):
    s = bpy.context.scene
    _attente.clear()
    if s and KEEP in s:
        _attente.update({n: list(v) for n, v in s[KEEP].to_dict().items()})
    rend()
    if _attente and not bpy.app.background:
        bpy.app.timers.register(rend, first_interval=.1)


@bpy.app.handlers.persistent
def _avant(*_):
    """Fond et contour, allumés ou non, sont des réglages de l'outil : annuler un trait n'y touche pas, comme pour la couleur et la taille"""
    _tenus.clear()
    _tenus.update({s.name: (s.ak_flot.rempli, s.ak_flot.contour) for s in bpy.data.scenes})


@bpy.app.handlers.persistent
def _apres(*_):
    for s in bpy.data.scenes:
        a, b = f = _tenus.get(s.name, (s.ak_flot.rempli, s.ak_flot.contour))
        if f != (s.ak_flot.rempli, s.ak_flot.contour):
            s.ak_flot.rempli = s.ak_flot.contour = True    # jamais les deux éteints, même un instant
            s.ak_flot.rempli, s.ak_flot.contour = a, b


HOOKS = (("undo_pre", _avant), ("redo_pre", _avant), ("undo_post", _apres), ("redo_post", _apres), ("save_pre", _saving), ("load_post", _loaded), ("depsgraph_update_post", _watch))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    if bpy.app.timers.is_registered(rend):
        bpy.app.timers.unregister(rend)
    for h, f in HOOKS:
        if f in getattr(bpy.app.handlers, h):
            getattr(bpy.app.handlers, h).remove(f)
