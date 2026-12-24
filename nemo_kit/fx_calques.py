"""Les calques d'effets d'une compo : lesquels, et le composite est-il le nôtre"""


NAME, CUT = "Nemo Kit – compo", "ak_coupe"


def adjusts(scene):
    """Du bas de la pile vers le haut"""
    from .film_marques import shots
    away = shots(scene)                                 # ceux d'une compo filmée n'agissent que chez elle
    objs = [o for o in scene.objects if o.get("ak_adjust") and o not in away]
    return sorted(objs, key=lambda o: getattr(o, "ak_ordre", 0), reverse=True)


def ours(scene):
    g = scene.compositing_node_group
    return g is not None and g.name.startswith(NAME)
