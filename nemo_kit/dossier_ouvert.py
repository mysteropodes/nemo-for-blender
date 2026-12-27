"""Ouvrir un dossier : on n'y voit que lui, et il reçoit les calques créés pendant ce temps"""
from . import dossiers_lus, folders
from .dossier import ctl, inner, inside
from .precomp import make
from .reperes import T

_known = {}                                             # numéro de la compo dans cette session → noms de ses calques : un autre projet a d'autres numéros


def adopt(scene):
    """Un dossier ouvert seul reçoit les calques créés pendant ce temps, quel que soit l'outil"""
    now, was, dans = {o.name for o in scene.objects if o}, _known.get(scene.session_uid), inside(scene)
    _known[scene.session_uid] = now
    if dans is None or was is None:
        return False
    fresh = [o for o in scene.collection.objects if o.name not in was and not inner(o) and o.type not in {"CAMERA", "LIGHT"}]
    if fresh:
        folders.put(scene, fresh, dans, next((n[1] for n in dossiers_lus.branch(dossiers_lus.tree(scene), dans) or []), None))
    return bool(fresh)


def enter(context, c):
    scene = context.scene
    if c and "ak_cp" in (ctl(c) or ()):                 # une compo posée s'ouvre dans son propre onglet
        from .comp_layer import open_up
        open_up(context, ctl(c))
        return
    if c:
        make(scene, c)
        c.ak_ouvert = True
    from . import folder_time
    adopt(scene)
    scene.ak_dans = c.name if c else ""
    folder_time.sync(scene)                             # un dossier remappé montre son propre temps quand on y entre
    T().pick(context, [])
    scene.ak_defile = 0
    T().refresh_visibility(scene)
    T().redraw()
