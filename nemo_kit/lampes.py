"""Les lampes d'une compo : les ajouter bien réglées, les tourner vers un calque, et dire quels calques elles éclairent (la matière est dans eclairage.py)"""
import math
import bpy
from . import decor_marques, dossier
from .comp import deepen, size_units
from .eclairage import AMB, FORCE, SUR, est, tient

LAMPE, CIEL, AMBIANCE = "ak_lampe", "AK_ciel", 25.0
GENRES = [("SPOT", "Projecteur", "Un cône de lumière, qu'on oriente"), ("POINT", "Ampoule", "Éclaire tout autour d'elle"), ("SUN", "Soleil", "La même lumière partout ; seule compte sa direction")]
NOMS = {k: n for k, n, _d in GENRES}


def lampes(scene):
    return [o for o in scene.objects if o.type == "LIGHT" and LAMPE in o]


def possible(o):
    """Un calque dont la matière est à nous. Un dessin au crayon et une compo posée ont la leur"""
    return bool(o.get("ak_calque")) and o.type in {"MESH", "CURVE", "FONT"} and not o.get("ak_adjust") and not dossier.is_ctl(o) and not decor_marques.est(o) and "ak_cp_de" not in o and not decor_marques.modele(o)      # un modèle 3D reçoit déjà la lumière


def eclaire(L, on):
    """Ces calques reçoivent la lumière, ou reprennent leur couleur unie"""
    from .fx import rebuild
    for o in L:
        if est(o) == on:
            continue
        if on:
            o[SUR] = 1.0
            if AMB not in o:
                o[AMB] = AMBIANCE
                o.id_properties_ui(AMB).update(min=0.0, max=100.0, description="Ce qui reste visible sans lumière, et au fond des ombres")
        else:
            del o[SUR]                                  # l'ambiance choisie reste, pour quand on le rallume
        rebuild(o)


# ---------------------------------------------------------------- les lampes
def fond(scene):
    """La couleur de fond d'une compo se voit, mais n'éclaire pas : sans cela un fond rouge teinterait tous les calques"""
    w = scene.world
    if w is None or not w.get("ak_fond") or decor_marques.MARQUE in scene:
        return
    b = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
    if b and not b.inputs["Strength"].is_linked:
        n = w.node_tree.nodes.new("ShaderNodeLightPath")
        n.name, n.location = CIEL, (b.location.x - 220, b.location.y - 120)
        w.node_tree.links.new(n.outputs["Is Camera Ray"], b.inputs["Strength"])


def regle(o, loin):
    """100 % : la pleine couleur d'un calque à cette distance, de face"""
    d = o.data
    tient(o, FORCE, o.get(FORCE, 100.0), d, "energy", 1, "100 % : la pleine couleur d'un calque en face de la lumière", min=0.0, soft_max=400.0)
    d.exposure = math.log2(math.pi / 100) if d.type == "SUN" else math.log2(4 * math.pi ** 2 * loin * loin / 100)


def change(o, genre):
    """Une autre sorte de lampe, aussi forte là où elle regarde"""
    if o.type != "LIGHT":
        return
    big = max(size_units(bpy.context.scene))
    o.data.type = genre
    regle(o, max(1.0, o.matrix_world.translation.length))
    _forme(o.data, genre, big)


def _forme(d, genre, big):
    if genre == "SUN":
        d.angle = math.radians(4)
    else:
        d.shadow_soft_size, d.use_soft_falloff = big * .015, False
    if genre == "SPOT":
        d.spot_size, d.spot_blend = math.radians(75), .5


def ajoute(scene, genre, L=()):
    """Une lampe en haut à gauche, qui vise le milieu de la compo. L : les calques à éclairer, sinon tous ceux en 3D → (la lampe, la compo vient-elle de passer en 3D)"""
    neuve = deepen(scene)
    w, h = size_units(scene)
    big = max(w, h)
    d = bpy.data.lights.new(NOMS[genre], genre)
    o = bpy.data.objects.new(NOMS[genre], d)
    o[LAMPE] = 1
    scene.collection.objects.link(o)
    o.location = -.22 * w, .3 * h, .62 * big
    o.rotation_euler = (-o.location).to_track_quat("-Z", "Y").to_euler()
    regle(o, o.location.length)
    _forme(d, genre, big)
    scene.eevee.use_shadows = True
    fond(scene)
    eclaire([x for x in L or [x for x in scene.objects if x.get("ak_3d")] if possible(x)], True)
    return o, neuve


def vise(lampe, o):
    """Tourne la lampe vers ce calque, ou vers le milieu de la compo"""
    here = lampe.matrix_world.translation
    at = (o.matrix_world.translation if o else here * 0) - here
    if at.length > 1e-6:
        q = at.to_track_quat("-Z", "Y")
        if lampe.parent:
            q = (lampe.parent.matrix_world @ lampe.matrix_parent_inverse).to_quaternion().inverted() @ q
        lampe.rotation_mode = "XYZ"
        lampe.rotation_euler = q.to_euler("XYZ")
