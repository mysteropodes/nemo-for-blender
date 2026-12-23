"""Les courbes d'animation d'un objet, vues sans rien d'autre du kit"""


def _drop(o, path, i=None):
    act = o.animation_data.action
    for layer in getattr(act, "layers", ()):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", ()):
                if bag.slot == o.animation_data.action_slot:
                    for fc in [f for f in bag.fcurves if f.data_path == path and i in (None, f.array_index)]:
                        bag.fcurves.remove(fc)
