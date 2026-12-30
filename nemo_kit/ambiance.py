"""L'ambiance d'une compo : une image tout autour, qui éclaire les modèles 3D et se reflète dedans.
Elle est un calque de la timeline, avec son intensité et sa rotation, qui prennent des clés. Tout se passe dans le fond de la compo : sa couleur reste ce qu'on voit derrière les calques, sauf si on demande à montrer l'image.
Les calques à plat ont leur propre couleur : l'ambiance ne les change pas."""
import math
import os
import bpy
from . import comp, decor_marques, reperes
from .eclairage import FORCE, TOUR
from .empile import add_layer
from .net import Net

IMAGE, VUE = "ak_ambiance_image", "ak_ambiance_vue"     # sur le calque : son image ; se montre-t-elle derrière les calques ?
TAG = "AK_ambiance"                                     # nos nœuds dans le fond de la compo
FAITE = "ak_ambiance_de"                                # sur le fond : ce dont nos nœuds ont été faits
PRETES = [("interior", "Intérieur", "Une pièce claire, éclairée par ses fenêtres"), ("studio", "Studio", "Des projecteurs dans une pièce sombre : des reflets nets, beaucoup de contraste"), ("city", "Ville", "Des immeubles sous un ciel blanc"), ("courtyard", "Cour", "Une cour, à l'ombre d'un toit"),
          ("forest", "Forêt", "Un chemin entre les arbres"), ("sunrise", "Aube", "Un soleil bas et doré"), ("sunset", "Couchant", "Un bord de mer, le soleil tout juste couché"), ("night", "Nuit", "Un pré, la nuit, avec les lueurs d'une ville au loin")]
NOMS = {k: n for k, n, _d in PRETES}


def est(o):
    return isinstance(o, bpy.types.Object) and IMAGE in o


def du(scene):
    """L'ambiance de cette compo. Celle d'une compo posée dedans n'éclaire que sa compo"""
    return next((o for o in scene.objects if est(o) and "ak_cp_de" not in o), None)


def chemin(nom):
    """Une ambiance livrée avec Blender (dans le domaine public)"""
    d = bpy.utils.system_resource("DATAFILES", path="studiolights/world")
    f = os.path.join(d, nom + ".exr") if d else ""
    return f if os.path.isfile(f) else ""


def image(f):
    """L'image d'un fichier, gardée dans le projet : il s'ouvre partout"""
    img = bpy.data.images.load(f, check_existing=True)
    if not img.size[0]:
        bpy.data.images.remove(img)
        raise RuntimeError(f"Image illisible : {os.path.basename(f)}")
    if not img.packed_file:
        img.pack()
    return img


# ---------------------------------------------------------------- les nœuds du fond
def _tire(prise, expression, *lus):
    d = prise.driver_add("default_value").driver
    d.type, d.expression = "SCRIPTED", expression
    for nom, o, p in lus:
        v = d.variables.new()
        v.name = nom
        v.targets[0].id, v.targets[0].data_path = o, p


def signe(o, w):
    return f"{o.session_uid} {o[IMAGE].session_uid if o.get(IMAGE) else 0} {int(bool(o.get(VUE)))} {w.session_uid}"


def _vide(w):
    """Le fond reprend sa couleur unie"""
    nt = w.node_tree
    for n in [n for n in nt.nodes if n.name.startswith(TAG)]:
        for q in n.inputs:
            q.driver_remove("default_value")
        nt.nodes.remove(n)
    uni, fin = next((n for n in nt.nodes if n.type == "BACKGROUND"), None), nt.get_output_node("ALL")
    if uni and fin and not fin.inputs[0].is_linked:
        nt.links.new(uni.outputs[0], fin.inputs[0])
    w.pop(FAITE, None)
    w.pop(VUE, None)


def _monte(w, o):
    """Les rayons de la caméra voient la couleur de fond ; tous les autres, l'image, debout : dans une compo le haut est Y, dans une image d'ambiance c'est Z"""
    nt = w.node_tree
    uni, fin = next(n for n in nt.nodes if n.type == "BACKGROUND"), nt.get_output_node("ALL")
    net = Net(nt, TAG, (uni.location.x - 1100, uni.location.y - 400))
    debout = net("ShaderNodeVectorRotate", {"Vector": net("ShaderNodeTexCoord").outputs["Generated"]}, rotation_type="X_AXIS")
    debout.inputs["Angle"].default_value = math.pi / 2
    tour = net("ShaderNodeVectorRotate", {"Vector": debout.outputs[0]}, rotation_type="Z_AXIS")
    im = net("ShaderNodeTexEnvironment", {0: tour.outputs[0]}, image=o[IMAGE])
    ciel = net("ShaderNodeBackground", {"Color": im.outputs[0]})
    _tire(tour.inputs["Angle"], "r*0.0174532925", ("r", o, f'["{TOUR}"]'))
    _tire(ciel.inputs["Strength"], "f*0.01*(1-h)", ("f", o, f'["{FORCE}"]'), ("h", o, "hide_render"))
    vu = net("ShaderNodeLightPath").outputs["Is Camera Ray"] if not o.get(VUE) else 0.0
    m = net("ShaderNodeMixShader", {0: vu, 1: ciel.outputs[0], 2: uni.outputs[0]})
    if o.get(VUE):                                      # l'œil du calque éteint : la couleur de fond revient
        _tire(m.inputs[0], "h", ("h", o, "hide_render"))
    nt.links.new(m.outputs[0], fin.inputs[0])


def accorde(scene):
    """Le fond suit le calque d'ambiance : posé, changé, effacé, ou copié avec sa compo → a-t-on changé quelque chose ?"""
    if decor_marques.MARQUE in scene or not scene.get("ak_compo"):
        return False
    o, w = du(scene), scene.world
    if o is None:
        if w is None or FAITE not in w or w.library:
            return False
        _vide(w)
        return True
    if w is None or not w.get("ak_fond"):
        comp.set_background(scene, comp.get_background(scene))
        w = scene.world
    if w.get(FAITE) == signe(o, w):
        return False
    if any(s != scene and s.world == w for s in bpy.data.scenes if not reperes.backstage(s)):
        w = scene.world = w.copy()                      # deux compos au même fond : chacune a son ambiance
    _vide(w)
    _monte(w, o)
    w[FAITE] = signe(o, w)
    if o.get(VUE):
        w[VUE] = 1
    return True


# ---------------------------------------------------------------- le calque
def pose(context, img, nom):
    """L'ambiance de la compo ouverte : la première fois, un calque ; ensuite, une autre image dans le même"""
    s = context.scene
    if decor_marques.MARQUE in s:
        raise RuntimeError("Cette compo montre une scène 3D : c'est le ciel de cette scène qui l'éclaire")
    o = du(s)
    if o is None:
        o = bpy.data.objects.new("Image d'ambiance", None)
        o.empty_display_size = .001                     # rien à montrer dans la vue
        o[IMAGE] = img
        for k, v, aide, bornes in ((FORCE, 100.0, "La force de la lumière que donne l'image", {"min": 0.0, "soft_max": 400.0}), (TOUR, 0.0, "Fait tourner l'image autour des calques, et la lumière avec elle", {"soft_min": -360.0, "soft_max": 360.0})):
            o[k] = v
            o.id_properties_ui(k).update(description=aide, **bornes)
        o[VUE] = 0
        add_layer(context, o)
        s.eevee.use_shadows = True
    o[IMAGE], o["ak_ambiance_nom"] = img, nom
    accorde(s)
    return o


def prete(context, nom):
    """Une des ambiances livrées avec Blender"""
    f = chemin(nom)
    if not f:
        raise RuntimeError("Cette ambiance n'est pas livrée avec ce Blender : choisir une image")
    return pose(context, image(f), nom)
