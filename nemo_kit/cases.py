"""Les cases choisies dans la grille des dessins, et les images qu'elles visent"""
from . import anim2d

span = None                                            # cases choisies : (noms des calques, première image, dernière image)


def range_of(context):
    """Les images visées par une commande : les cases choisies, sinon l'image courante"""
    f = context.scene.frame_current
    if span and span[1] <= f <= span[2] and any(o.name in span[0] for o in anim2d.targets(context)):
        return span[1], span[2]
    return f, f
