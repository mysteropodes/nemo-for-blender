"""Pendant qu'on déplace un calque, les compos où il se montre le voient bouger tout de suite. D'ordinaire un reflet attend la fin du geste pour s'accorder
avec son calque d'origine (comp_layer.py) : ici, le temps d'un dessin, on le décale d'autant, puis on lui rend ses réglages. Rien ne reste dans le projet."""
import contextlib
from . import comp_lu, dossier, expose, temps_lecture
from .comp_lien import source
from .reperes import gesture

POSE = "location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale"


def racine(o):
    """Le calque d'où vient ce reflet, à travers toutes les compos posées l'une dans l'autre"""
    for _ in range(12):
        x = source(o)
        if x is None:
            break
        o = x
    return o


def _anime(o):
    ad = o.animation_data
    return ad is not None and bool(ad.action or ad.drivers)


def _a_l_heure(s, f, ouverte):
    """Les calques des compos posées dans s qui sont à la même image que la compo ouverte : ailleurs dans le temps, une clé donne une autre place"""
    out, heure = set(), None
    for k in comp_lu.uses(s):
        if comp_lu.comp_of(k) == ouverte and temps_lecture.on_(k):
            heure = heure or temps_lecture.clock(s, f)
            if temps_lecture.case(temps_lecture.image(k, heure(k), s)) == ouverte.frame_current:
                out.update(dossier.folder(k, s).all_objects)
    return out


def _tour(o):
    m = o.rotation_mode
    return o.rotation_quaternion.to_matrix() if m == "QUATERNION" else None if m == "AXIS_ANGLE" else o.rotation_euler.to_matrix()


def _loin(a, b):
    return any(abs(p - q) > 1e-6 for p, q in zip(a, b))


def _decale(m, e, o):
    """Amène le reflet m, qui en est à e, à la pose du calque o. Par ses décalages : une clé ne les reprend pas. Ils gardent leur part, son rang dans la pile. Vrai s'il a bougé"""
    x, y, bouge = _tour(o), _tour(e), False
    if _loin(o.location, e.location):
        m.delta_location, bouge = m.delta_location + o.location - e.location, True
    if _loin(o.scale, e.scale):
        m.delta_scale, bouge = [d * p / q if abs(q) > 1e-6 else d for d, p, q in zip(m.delta_scale, o.scale, e.scale)], True
    if x is not None and y is not None and m.rotation_mode == o.rotation_mode and any(_loin(p, q) for p, q in zip(x, y)):
        bouge = True
        if m.rotation_mode == "QUATERNION":
            m.delta_rotation_quaternion = (m.delta_rotation_quaternion.to_matrix() @ x @ y.inverted()).to_quaternion()
        else:
            m.delta_rotation_euler = (m.delta_rotation_euler.to_matrix() @ x @ y.inverted()).to_euler(m.rotation_mode, m.delta_rotation_euler)
    return bouge


@contextlib.contextmanager
def en_direct(s, f, ouverte):
    """s : la compo qu'on dessine, déjà calculée à son image f ; ouverte : celle où l'on travaille"""
    garde = []
    try:
        if s != ouverte and gesture():
            tenus = {racine(o): o for o in ouverte.view_layers[0].objects if o is not None and o.select_get(view_layer=ouverte.view_layers[0])}
            vl, heure = s.view_layers[0], None
            for m in [m for m in s.objects if m is not None] if tenus else ():
                o = tenus.get(racine(m))
                if o is None or o == m or any(c.calque == o and c.chemin in POSE for q in ouverte.ak_expose for c in q.cibles):      # un réglage exposé : chaque exemplaire a sa valeur
                    continue
                if _anime(o) and source(m) == o:
                    heure = _a_l_heure(s, f, ouverte) if heure is None else heure
                    if m not in heure:
                        continue
                avant = tuple(m.delta_location), tuple(m.delta_scale), tuple(m.delta_rotation_euler), tuple(m.delta_rotation_quaternion)
                if _decale(m, m.evaluated_get(vl.depsgraph), o):
                    garde.append((m, avant))
            if garde:
                vl.update()
        yield bool(garde)
    finally:
        for m, avant in garde:
            m.delta_location, m.delta_scale, m.delta_rotation_euler, m.delta_rotation_quaternion = avant
