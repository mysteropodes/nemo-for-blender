"""Ce que l'essai ne sait pas dessiner. Tout ce qui n'est pas reconnu est refusé, avec sa raison : jamais une image fausse."""
import importlib
import bpy


class Refus(Exception):
    """La compo demande quelque chose que l'essai ne sait pas faire"""


NOM = "bl_ext.user_default.nemo_kit"
SANS_FORME = {"CAMERA", "LIGHT", "ARMATURE", "LATTICE", "SPEAKER", "LIGHT_PROBE"}
PLATS = {"MESH", "CURVE", "FONT"}
# les seules propriétés animées que l'essai relit d'une image à l'autre
SUIVIES = {"location", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale", "delta_location", "delta_rotation_euler", "delta_scale", "hide_render", "hide_viewport",
           '["ak_opacite"]', '["ak_trans"]', '["ak_visible"]'}
# les réglages d'une matière unie : tout autre éclat changerait la couleur
ETEINTS = ("Metallic", "Subsurface Weight", "Transmission Weight", "Coat Weight", "Sheen Weight", "Specular IOR Level", "Thin Film Thickness")
EPAISSEUR = 1e-4                                        # au-delà, la forme n'est pas à plat


def kit(nom):
    """Un module de Nemo Kit, où qu'il soit installé"""
    base = next((k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit"), NOM)
    return importlib.import_module(f"{base}.{nom}")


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
def compo(s):
    r, v, cam = s.render, s.view_settings, s.camera
    if not s.get("ak_compo"):
        non("ce n'est pas une compo de Nemo Kit")
    if r.engine != "BLENDER_EEVEE":
        non("un autre moteur de rendu est choisi")
    if cam is None or cam.type != "CAMERA":
        non("la compo n'a pas de caméra")
    c = cam.data
    decor = kit("decor_marques").du(s)                  # une scène 3D : la compo se voit par sa caméra, toujours bien en face
    if c.type != "ORTHO" and decor is None or kit("fusion_ordre").straight(cam.matrix_world) != 1:
        non("la compo est en 3D : sa caméra ne la regarde pas à plat et bien en face")
    if decor is not None:
        if c.dof.use_dof:
            non("la caméra de la scène 3D a un flou de profondeur, qui toucherait aussi les calques")
        if r.use_motion_blur:
            non("la scène 3D a un flou de mouvement")
    elif c.sensor_fit != "AUTO" or c.shift_x or c.shift_y or r.pixel_aspect_x != r.pixel_aspect_y or r.use_border or r.resolution_percentage != 100:
        non("cadrage particulier (décalage, pixels non carrés, zone de rendu ou taille réduite)")
    elif courbes(c):
        non("les réglages de la caméra sont animés")
    if v.view_transform != "Standard" or v.look not in {"None", ""} or v.exposure or v.gamma != 1 or v.use_curve_mapping or s.display_settings.display_device != "sRGB":
        non("réglages de couleur autres que ceux d'une compo")
    if s.compositing_node_group is not None and r.use_compositing:
        non("un effet s'applique à toute la compo")
    if decor is None and not kit("fusion_ordre").plain(s):
        non("le fond n'est pas une couleur unie")
    if decor is None and s.world is not None and (courbes(s.world) or courbes(s.world.node_tree)):
        non("la couleur du fond est animée")
    if r.use_freestyle:
        non("un tracé Freestyle est allumé")
    if kit("index").moving(s):
        non("l'ordre des calques change en route")


def pile(s, objets):
    """Le programme du kit : rien d'autre que des calques posés un par un"""
    for op in kit("fusion_ordre").program(s, objets):
        if op == "(" or len(op) < 3:
            non("un dossier est composé d'un bloc ou a son propre mode de fusion")
        if op[0] == "fx":
            non("calque d'effets", op[1])
        if isinstance(op[2], tuple):
            non("une compo posée est filmée par sa propre caméra")
        if op[2] and op[2].endswith("+"):
            non(f"mode {op[2][:-1]} qui garde la transparence du dessous")


# ---------------------------------------------------------------- un calque
def calque(s, o):
    d = o.data
    if o.type not in PLATS:
        non(f"calque de sorte {o.type}", o)
    if o.library or o.override_library:
        non("calque lié à un autre projet", o)
    if o.get("ak_3d") or o.get("ak_volume"):
        non("calque 3D", o)
    faits = [k for _i, k, actif, *_ in kit("fx_pile").full(o) if actif]
    if faits:
        non(f"effet {', '.join(map(str, faits))}", o)
    if kit("caches").live(o):
        non("masque ou cache", o)
    if s.render.use_motion_blur and o.ak_flou:
        non("flou de mouvement", o)
    if any(m.show_render or m.show_viewport for m in o.modifiers) or o.particle_systems:
        non(f"modificateur {', '.join(m.name for m in o.modifiers)}", o)
    if o.instance_type != "NONE" or not o.visible_camera or o.is_holdout:
        non("copies, ou calque invisible pour la caméra", o)
    autres = courbes(o) - SUIVIES
    if autres:
        non(f"animation que l'essai ne suit pas ({', '.join(sorted(autres))})", o)
    if courbes(d) or getattr(d, "shape_keys", None):
        non("sa forme est animée", o)
    if o.type == "FONT" and kit("source_text").body(o, s.frame_current) is not None:
        non("son texte change dans le temps", o)
    if o.type != "MESH" and (d.extrude or d.bevel_depth or d.bevel_object):
        non("forme en relief", o)
    if any(c.hide_render or c.hide_viewport for c in o.users_collection):
        non("rangé dans une collection masquée par Blender", o)


# ---------------------------------------------------------------- sa matière
def matiere(o, m):
    """Une couleur unie et une opacité → (la prise de couleur, la prise d'opacité ou un nombre)"""
    if m is None or m.node_tree is None:
        non("sans matière", o)
    if m.surface_render_method != "BLENDED":
        non("matière qui n'est pas en fondu", o)
    if "ak_mode" in courbes(m):
        non("mode de fusion animé", o)
    s = next((n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    lien = s.inputs["Surface"].links if s else ()
    b = lien[0].from_node if lien else None
    if b is None or b.type != "BSDF_PRINCIPLED" or s.inputs["Displacement"].is_linked or s.inputs["Volume"].is_linked:
        non("matière particulière", o)
    for n in (*ETEINTS, "Base Color", "Emission Strength", "Normal"):
        e = b.inputs.get(n)
        if e is None:
            continue
        v = tuple(e.default_value)[:3] if n == "Base Color" else e.default_value if n != "Normal" else None
        juste = {"Base Color": (0, 0, 0), "Emission Strength": 1.0, "Normal": None}.get(n, 0.0)
        if e.is_linked or v != juste:
            non(f"matière particulière ({n})", o)
    e = b.inputs["Emission Color"]
    if e.is_linked and e.links[0].from_node.type != "RGB":
        non(f"sa couleur n'est pas unie (dégradé, image ou effet : {e.links[0].from_node.name})", o)
    return (e.links[0].from_socket if e.is_linked else e), b.inputs["Alpha"]


CALCULS = {"MULTIPLY": lambda a, b: a * b, "SUBTRACT": lambda a, b: a - b, "ADD": lambda a, b: a + b, "DIVIDE": lambda a, b: a / b if b else 0.0}


def opacite(o, prise):
    """Une fonction qui relit l'opacité de ce calque, en suivant les nœuds que le kit pose dans la matière"""
    if not prise.is_linked:
        return lambda: prise.default_value
    n = prise.links[0].from_node
    if n.type == "ATTRIBUTE" and n.attribute_type == "OBJECT" and n.attribute_name in o:
        k = n.attribute_name
        return lambda: float(o[k])
    if n.type == "MATH" and n.operation in CALCULS:
        f, a, b = CALCULS[n.operation], opacite(o, n.inputs[0]), opacite(o, n.inputs[1])
        return (lambda: min(1.0, max(0.0, f(a(), b())))) if n.use_clamp else lambda: f(a(), b())
    return non(f"opacité faite par un nœud inconnu ({n.name})", o)
