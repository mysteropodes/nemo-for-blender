"""Le masque qu'on vient de choisir : Suppr et Cmd+D sont pour lui. Un calque se souvient toujours de son dernier masque ; celui-ci ne vaut que jusqu'au clic suivant"""
from . import masques, mattes
from .reperes import T

_ici = []                                               # [calque, forme du masque], par leurs noms : après une annulation, l'objet n'est plus le même


def note(o, i):
    _ici[:] = [o.name, o.ak_mattes[i].obj.name] if 0 <= i < len(o.ak_mattes) and o.ak_mattes[i].obj else []


def encore():
    return bool(_ici)


def oublie():
    _ici.clear()


def vif(context):
    """(calque, numéro) du masque choisi à l'instant, ou None. Un autre choix de calques l'a fait oublier"""
    o = context.scene.objects.get(_ici[0]) if _ici else None
    if o is None or not o.select_get() or len(T().picked_layers(context)) != 1:
        return None
    i, q = masques.chosen(o)
    return (o, i) if q is not None and q.obj.name == _ici[1] else None


def _pose(context, o):
    mattes.settle(context.scene)
    T().refresh_visibility(context.scene)
    T().redraw()
    note(o, masques.chosen(o)[0])


def enleve(context):
    """Suppr → vrai si un masque est parti"""
    q = vif(context)
    if q:
        masques.drop(*q)
        _pose(context, q[0])
    return bool(q)


def double(context):
    """Cmd+D → vrai si un masque a son double, juste après lui"""
    q = vif(context)
    if q:
        masques.copy(*q)
        _pose(context, q[0])
    return bool(q)
