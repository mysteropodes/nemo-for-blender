"""Ce que l'essai ne sait pas dessiner. Tout ce qui n'est pas reconnu est refusé, avec sa raison : jamais une image fausse."""
import importlib
import bpy
from . import couleurs_vue, decor_marques
from .noeuds_fils import fils


class Refus(Exception):
    """La compo demande quelque chose que l'essai ne sait pas faire"""


class Ailleurs(Refus):
    """Une compo posée qui n'était pas lue vient de se montrer : ouvrir de nouveau (lit_posees.py)"""


SANS_FORME = {"CAMERA", "LIGHT", "ARMATURE", "LATTICE", "SPEAKER", "LIGHT_PROBE"}
PLATS = {"MESH", "CURVE", "FONT"}
# les seules propriétés animées que l'essai relit d'une image à l'autre
PLACES = {"location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale", "delta_location", "delta_rotation_euler", "delta_scale", "hide_render", "hide_viewport"}       # lues d'un coup pour tous les calques
SUIVIES = {*PLACES,
           '["ak_opacite"]', '["ak_ambiance"]', '["ak_trans"]', '["ak_rendu"]', '["ak_visible"]'}
# les réglages d'une matière unie : tout autre éclat changerait la couleur
ETEINTS = ("Metallic", "Subsurface Weight", "Transmission Weight", "Coat Weight", "Sheen Weight", "Specular IOR Level", "Thin Film Thickness")
EPAISSEUR = 1e-4                                        # au-delà, la forme n'est pas à plat


def kit(nom):
    """Un module de Nemo Kit"""
    return importlib.import_module("." + nom, __package__)


def non(quoi, qui=None):
    raise Refus(f"« {qui.name} » : {quoi}" if qui is not None else quoi)


def courbes(x):
    """Les chemins animés d'un bloc de données : clés et pilotes"""
    ad = x.animation_data if x is not None else None
    if ad is None:
        return set()
    out = {d.data_path for d in ad.drivers}
    if ad.action is not None:
        out |= {c.data_path for l in ad.action.layers for s in l.strips for b in s.channelbags for c in b.fcurves}
    if any(not t.mute for t in ad.nla_tracks):
        out.add("nla_tracks")
    return out


# ---------------------------------------------------------------- la compo
def reste(s):
    """Ce que le moteur sait dessiner, mais pas encore tout à fait comme Blender : ces compos-là lui restent. → la raison, ou None"""
    c = s.camera
    if decor_marques.du(s) is not None or c is not None and c.type == "CAMERA" and c.data.dof.use_dof:
        return "une scène 3D, ou un flou de profondeur"
    return "un réglage de sortie particulier" if s.display_settings.display_device != "sRGB" else None


def compo(s, modeles=False):
    """modeles : des modèles 3D importés s'y dessinent à part (modele3d_moteur.py) ; l'image d'ambiance qui les éclaire ne se voit pas derrière les calques"""
    r, cam = s.render, s.camera
    if not s.get("ak_compo"):
        non("ce n'est pas une compo de Nemo Kit")
    if r.engine != "BLENDER_EEVEE":
        non("un autre moteur de rendu est choisi")
    if cam is None or cam.type != "CAMERA":
        non("la compo n'a pas de caméra")
    c = cam.data
    decor = kit("decor_marques").du(s)                  # une scène 3D : la compo se voit par sa caméra, toujours bien en face
    if decor is not None and kit("fusion_ordre").straight(cam.matrix_world) != 1:
        non("la caméra d'une compo qui montre une scène 3D ne la regarde pas bien en face")
    if c.type not in {"ORTHO", "PERSP"} or c.dof.use_dof and c.type != "PERSP":
        non("la caméra déforme l'image, ou a un flou de profondeur sans perspective")
    if decor is None and (c.sensor_fit != "AUTO" or c.shift_x or c.shift_y or r.pixel_aspect_x != r.pixel_aspect_y or r.use_border or r.resolution_percentage != 100):
        non("cadrage particulier (décalage, pixels non carrés, zone de rendu ou taille réduite)")
    if decor is None and courbes(c) - ({"lens", "sensor_width"} if c.type == "PERSP" else set()):
        non("les réglages de la caméra sont animés")
    if s.display_settings.display_device != "sRGB":
        non("un autre écran que sRGB est choisi")
    if not couleurs_vue.simple(s) and (decor is None or c.dof.use_dof or r.use_motion_blur):
        non("réglages de couleur autres que ceux d'une compo, sans scène 3D ou avec des flous de caméra")
    if s.compositing_node_group is not None and r.use_compositing and not kit("fx_calques").ours(s):
        non("un effet s'applique à toute la compo")
    if decor is None and not kit("fusion_ordre").plain(s):
        non("le fond n'est pas une couleur unie")
    fond = courbes(s.world.node_tree) if s.world is not None else set()
    if modeles:
        fond = {c for c in fond if not c.startswith('nodes["AK_ambiance')}
    if decor is None and s.world is not None and (courbes(s.world) or fond):
        non("la couleur du fond est animée")
    if r.use_freestyle:
        non("un tracé Freestyle est allumé")
    if kit("index").moving(s):
        non("l'ordre des calques change en route")


# ---------------------------------------------------------------- un calque
def mode(nom):
    """Le numéro, dans le moteur, d'un mode du kit ; suivi d'un « + », il garde la transparence du dessous"""
    return kit("fusion_modes").ORDER.index((nom or "NORMAL").removesuffix("+")) + 56 * (nom or "").endswith("+")


def suivie(chemin):
    """Cette propriété animée est-elle relue d'une image à l'autre ? Les réglages d'effets le sont, ou changent la forme que Blender recalcule"""
    return chemin in SUIVIES or chemin.startswith(('["fx', 'modifiers["AK '))


def ranges():
    """Les objets rangés dans une collection masquée. Demander les siennes à chaque objet ferait relire tout le projet à chaque fois"""
    return {o for c in bpy.data.collections if c.hide_render or c.hide_viewport for o in c.objects}


def calque(s, o, masques, lus=()):
    """lus : ce que l'essai relit en plus sur ce calque-ci"""
    if kit("fx_dosage_lu").dessinees(o):                # le moteur éteint la découpe des caches, qui range aussi ces zones-là
        non("effet limité à un masque dessiné", o)
    d = o.data
    if o.type not in PLATS:
        non(f"calque de sorte {o.type}", o)
    if o.library or o.override_library:
        non("calque lié à un autre projet", o)
    if o.get("ak_volume") or o.get("ak_3d") and s.get(kit("decor_marques").MARQUE):
        non("calque en volume, ou placé parmi les objets d'une scène 3D", o)
    if any(actif and k in kit("fx_plus").SURFACES for _i, k, actif, _chez in kit("fx_pile").full(o)):
        non("effet qui redessine le calque en lisant ses voisins (hachures, craie, lueur riche, verre, flou d'objectif…)", o)
    if any(not m.name.startswith("AK ") for m in o.modifiers) or o.particle_systems:
        non(f"modificateur {', '.join(m.name for m in o.modifiers)}", o)
    if o.instance_type != "NONE" or not o.visible_camera or o.is_holdout:
        non("copies, ou calque invisible pour la caméra", o)
    autres = {c for c in courbes(o) if not suivie(c) and c not in lus}
    if autres:
        non(f"animation que l'essai ne suit pas ({', '.join(sorted(autres))})", o)
    if o.type == "FONT" and kit("source_text").body(o, kit("lit_posees").case(o)) is not None:
        non("son texte change dans le temps", o)
    if o.type != "MESH" and (d.extrude or d.bevel_depth or d.bevel_object):
        non("forme en relief", o)
    if o in masques:
        non("rangé dans une collection masquée par Blender", o)


# ---------------------------------------------------------------- sa matière
def matiere(o, m):
    """La matière d'un calque → (la prise de couleur, la prise d'opacité)"""
    if m is None or m.node_tree is None:
        non("sans matière", o)
    if m.surface_render_method != "BLENDED":
        non("matière qui n'est pas en fondu", o)
    if "ak_mode" in courbes(m):
        non("mode de fusion animé", o)
    s = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    lien = fils(s.inputs["Surface"]) if s else ()
    b = lien[0].from_node if lien else None
    if b is None or b.type != "BSDF_PRINCIPLED" or s.inputs["Displacement"].is_linked or s.inputs["Volume"].is_linked:
        non("matière particulière", o)
    allume = eclairee(o, b)
    for n in (*ETEINTS, "Base Color", "Emission Strength", "Normal"):
        if allume and n in {"Base Color", "Emission Strength"}:
            continue
        e = b.inputs.get(n)
        if e is None:
            continue
        v = tuple(e.default_value)[:3] if n == "Base Color" else e.default_value if n != "Normal" else None
        juste = {"Base Color": (0, 0, 0), "Emission Strength": 1.0, "Normal": None}.get(n, 0.0)
        if e.is_linked or v != juste:
            non(f"matière particulière ({n})", o)
    e = b.inputs["Emission Color"]
    return e, b.inputs["Alpha"]


def eclairee(o, b):
    """Cette matière partage-t-elle sa couleur entre l'ambiance et les lampes, comme le fait eclairage.branche ?"""
    k = kit("eclairage")
    L = [fils(b.inputs[n])[0].from_node if b.inputs[n].is_linked else None for n in ("Base Color", "Emission Strength")]
    if all(n is not None and n.name.startswith(k.TAG) for n in L) == k.est(o):
        return k.est(o)
    return non("éclairé d'une façon particulière", o)


CALCULS = {"MULTIPLY": lambda a, b: a * b, "SUBTRACT": lambda a, b: a - b, "ADD": lambda a, b: a + b, "DIVIDE": lambda a, b: a / b if b else 0.0}


def opacite(o, prise, lecture):
    """Une fonction qui relit cette valeur : au plus court pour les nœuds d'opacité que pose le kit, sinon nœud par nœud (noeuds.py)"""
    f = _courte(o, prise, lecture)
    if f is None:
        return lambda: lecture.nombre(prise)
    return f if callable(f) else lambda: f


def _courte(o, prise, lecture):
    """Un nombre si cette valeur ne peut pas changer, une fonction si l'on sait la relire vite, sinon None"""
    if not prise.is_linked:
        if prise.type != "VALUE":
            return None
        return float(prise.default_value) if not courbes(prise.id_data) else lambda: prise.default_value
    n = fils(prise)[0].from_node
    if n.type == "ATTRIBUTE":
        k = n.attribute_name
        if n.attribute_type == "GEOMETRY" or n.attribute_type == "VIEW_LAYER" or k not in o and k not in (o.data or ()):
            return float(lecture.nombre(prise))
        return (lambda: float(o[k])) if k in o and not hasattr(o[k], "__len__") else None
    if n.type in {"MATH", "CLAMP", "MIX"}:
        L = [_courte(o, s, lecture) for s in n.inputs if s.enabled]
        if all(x is not None and not callable(x) for x in L):
            return float(lecture.nombre(prise))
    if n.type == "MATH" and n.operation in CALCULS:
        f, a, b = CALCULS[n.operation], _courte(o, n.inputs[0], lecture), _courte(o, n.inputs[1], lecture)
        if a is None or b is None:
            return None
        a, b = (x if callable(x) else (lambda x=x: x) for x in (a, b))
        return (lambda: min(1.0, max(0.0, f(a(), b())))) if n.use_clamp else lambda: f(a(), b())
    return None
