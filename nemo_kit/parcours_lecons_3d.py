"""Les leçons des parcours guidés, suite : animer un objet de la scène 3D depuis la compo"""
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from . import decor, decor_liste, decor_marques, decor_objets as objets, decor_vise, parcours_lieux as at
from .parcours_etat import CHILD
from .parcours_gestes import LOC, S, Course, Step, bigger, every, head, keys, pose, take, yes
from .parcours_lieux import obj, words
from .reperes import T

BOAT, SEA = "Bateau", "La mer"


# ---------------------------------------------------------------- la scène 3D de l'exemple
def solid(s, name, verts, faces, color, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    m = bpy.data.materials.new(name)
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*color, 1)
    me.materials.append(m)
    return thing(s, name, me, parent)


def thing(s, name, data, parent=None):
    o = bpy.data.objects.new(name, data)
    o.parent = parent
    s.collection.objects.link(o)
    return o


def harbour(c):
    """Un bateau sur l'eau, dans sa scène 3D, et un titre derrière lui"""
    s = bpy.data.scenes.new(SEA)
    s[CHILD] = True
    s.render.resolution_x, s.render.resolution_y = c.render.resolution_x, c.render.resolution_y
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new(SEA)
    next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.35, .6, .85, 1)
    solid(s, "Eau", [(x, y, 0) for x, y in ((-60, -20), (60, -20), (60, 90), (-60, 90))], [(0, 1, 2, 3)], (.02, .16, .3))
    b = thing(s, BOAT, None)
    hull = [(-1, -.5, .15), (1, -.5, .15), (1, .5, .15), (-1, .5, .15), (-1.5, -.8, .9), (1.9, -.8, .9), (1.9, .8, .9), (-1.5, .8, .9)]
    solid(s, "Coque", hull, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], (.8, .12, .05), b)
    solid(s, "Voile", [(-1.3, 0, .9), (1.4, 0, .9), (0, 0, 4)], [(0, 1, 2)], (.95, .9, .8), b)
    sun = thing(s, "Lumière", bpy.data.lights.new("Lumière", "SUN"))
    sun.data.energy, sun.rotation_euler = 3, (.7, .2, 0)
    s.camera = thing(s, "Caméra", bpy.data.cameras.new("Caméra"))
    s.camera.location, s.camera.rotation_euler = (0, -13, 2.6), (1.53, 0, 0)
    decor.poser(c, s)[decor_marques.PROF] = 17.0        # le titre se tient derrière le bateau
    words("OCÉAN", 260, (640, 250))


# ---------------------------------------------------------------- mesures et remise en place
def is_open():
    return objets.ouvert(S())


def chosen():
    return [o.name for o in objets.pris(S())]


def folded():
    """La scène 3D repliée, rien de choisi"""
    take("SELECT")
    if not is_open():
        return False
    objets.lache(S())
    objets.ouvre(decor_marques.du(S()), False)
    return True


def ready(pick=False, prop=False):
    """La scène 3D dépliée ; pick : le bateau est choisi, sinon rien ne l'est ; prop : sa position se voit dans la timeline"""
    take("SELECT")
    b, k, done = obj(BOAT), decor_marques.du(S()), False
    if b is None or k is None:
        return False
    if not is_open():
        objets.ouvre(k, True)
        done = True
    if pick != (objets.pris(S()) == [b]) or not pick and T().picked_layers(bpy.context):
        T().pick(bpy.context, [])
        decor_liste.choisir(bpy.context, b) if pick else objets.lache(S())
        done = True
    if prop and LOC not in T().shown(b):
        objets.montre(b, [LOC])
        done = True
    return done


def started():
    """Sa première clé, si elle manque"""
    b = obj(BOAT)
    if b is None or keys(BOAT, LOC):
        return False
    return b.keyframe_insert(LOC, frame=0)


def boat():
    """Le bateau, dans la compo"""
    w, a, r = at.view()
    c = at.view_of(w, a, r)
    P = [location_3d_to_region_2d(r, a.spaces.active.region_3d, p) for p in decor_vise.coins(c, at.need(BOAT))]
    if not P or None in P:
        raise at.Away("Ce calque est hors de la vue.", "Tout voir", at.fit)
    X, Y = [p.x for p in P], [p.y for p in P]
    if max(X) < 4 or max(Y) < 4 or min(X) > r.width - 4 or min(Y) > r.height - 4:
        raise at.Away("Ce calque est hors de la vue.", "Tout voir", at.fit)
    return at.place(w, r, min(X) - 12, min(Y) - 12, max(X) + 12, max(Y) + 12)


objects3d = Course("objets3d", "Animer un objet 3D", harbour, [
    Step("Déplie la scène 3D", "Ce calque montre une scène 3D. Clique sur son triangle : ses objets apparaissent dessous.",
         lambda: at.spot(SEA, "TWIRL"), is_open, yes, folded),
    Step("Choisis le bateau", "Clique dessus, dans l'image. Un groupe se prend d'un seul clic.",
         boat, chosen, lambda was, now: len(now) == 1 and now != was, ready),
    Step("Déplace-le", "Tire-le. Avec ‹Maj›, il reste à la même hauteur, posé sur l'eau.",
         boat, lambda: pose(BOAT), None, lambda: ready(True)),
    Step("Lance le chronomètre", "Clique sur celui de sa Position : une clé se pose, comme pour un calque.",
         lambda: at.spot(BOAT, "WATCH", LOC), lambda: len(keys(BOAT, LOC)), bigger, lambda: ready(True, True)),
    Step("Plus loin dans le temps", "La tête de lecture a avancé de 2 secondes. Tire encore le bateau : la deuxième clé se pose.",
         boat, lambda: len(keys(BOAT, LOC)), bigger, lambda: every(ready(True, True), started(), head(50))),
], end="Double-clique sur un groupe pour en prendre une partie. Les flèches de couleur suivent un seul axe.", tip="Déplacer et animer un objet de ta scène 3D, sans quitter la compo")
