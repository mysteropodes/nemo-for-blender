"""Les ombres de Blender coûtent la moitié du calcul d'une image, même sans rien pour en porter : une compo sans lampe s'en passe, à l'image près."""
import bpy
from . import decor_marques


def instances(scene):
    """Les objets des collections que la compo pose par référence, à toute profondeur"""
    seen, todo = set(), [o.instance_collection for o in scene.objects if o.instance_collection]
    while todo:
        c = todo.pop()
        if c not in seen:
            seen.add(c)
            yield from c.all_objects
            todo += [o.instance_collection for o in c.all_objects if o.instance_collection]


def _uni(w):
    """Le fond uni du kit : une image ou un ciel branchés dessus peuvent, eux, contenir un soleil. Le nœud d'eclairage.py, qui l'empêche d'éclairer, ne compte pas"""
    return w is None or bool(w.get("ak_fond")) and not any(q.from_node.type != "LIGHT_PATH" for n in w.node_tree.nodes if n.type == "BACKGROUND" for i in n.inputs for q in i.links)


def inutiles(scene):
    """Aucune lampe, ni soleil dans le fond : personne ne porte d'ombre. Au moindre doute, les ombres restent"""
    if scene.background_set or decor_marques.MARQUE in scene or not _uni(scene.world):
        return False
    L = {o for o in bpy.data.objects if o.type == "LIGHT"}
    return not L or not any(o in L for o in scene.objects) and not any(o in L for o in instances(scene))


def coupe(scene):
    """Avant un rendu, sur une scène de passage ou dont les réglages sont gardés"""
    if scene.eevee.use_shadows and inutiles(scene):
        scene.eevee.use_shadows = False


class sans:
    # le temps d'un dessin. vue : la copie de travail de Blender, rien ne passe dans le projet
    def __init__(self, scene, vue):
        self.e = vue.eevee if vue.eevee.use_shadows and inutiles(scene) else None

    def __enter__(self):
        if self.e:
            self.e.use_shadows = False

    def __exit__(self, *_a):
        if self.e:
            self.e.use_shadows = True
