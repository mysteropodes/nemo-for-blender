"""Le trait qui tremble : un dessin tenu reste vivant, sans rien redessiner. Tout est natif, le projet tremble aussi sans Nemo Kit.
Le tremblé dépend de l'endroit, pas du trait : au même endroit, le trait et son aplat bougent pareil, même sur deux calques. La couleur ne se décolle pas."""
import bpy
from . import anim2d, fx_geo, paint, tl_data
from .comp import PX

NAME, GROUP = "Trait qui tremble", "Trait qui tremble"  # sans « AK » : fx_geo refait tous ceux qui commencent ainsi
# réglage → (nom, valeur, mini, maxi, ce qu'il fait)
TABLE = {"force": ("Force", 3.0, 0.0, 40.0, "De combien le trait s'écarte du dessin, en pixels"),
         "taille": ("Largeur des vagues", 60.0, 4.0, 600.0, "Petite : le trait frémit. Grande : tout le dessin ondule doucement"),
         "cadence": ("Change toutes les", 2, 1, 24, "Nombre d'images entre deux tremblés"),
         "dessins": ("Dessins différents", 3, 0, 24, "Au bout de ce nombre, le tremblé reprend au premier. 0 : il ne se répète jamais"),
         "epais": ("Épaisseur", 10.0, 0.0, 100.0, "De combien l'épaisseur du trait varie, en %")}
KEY = "ak_tremble_"
path = lambda k: f'["{KEY}{k}"]'
tl_data.PROP_NAMES.update({path(k): n for k, n in (("force", "Tremblé : force"), ("taille", "Tremblé : largeur des vagues"), ("cadence", "Tremblé : change toutes les"), ("dessins", "Tremblé : dessins différents"), ("epais", "Tremblé : épaisseur"))})


def body(net, geo, I):
    here = fx_geo.position(net)
    turn = net.math("FLOOR", net.math("DIVIDE", net("GeometryNodeInputSceneTime").outputs["Frame"], net.math("MAXIMUM", I["cadence"], 1.0)))
    loop = net.math("FLOORED_MODULO", turn, net.math("MAXIMUM", I["dessins"], 1.0))
    turn = net("GeometryNodeSwitch", {0: net.math("GREATER_THAN", I["dessins"], .5), 1: turn, 2: loop}, input_type="FLOAT").outputs[0]
    wide = net.math("MAXIMUM", net.math("DIVIDE", I["taille"], PX), .01)

    def noise(shift):
        return net("ShaderNodeTexNoise", {"Vector": net.vec("DIVIDE", here, net.xyz(wide, wide, wide)), "W": net.math("ADD", net.math("MULTIPLY", turn, 7.31), shift), "Scale": 1.0, "Detail": 1.0}, noise_dimensions="4D").outputs
    # un trait droit n'a que deux points : on en ajoute, sans arrondir ses angles
    after = net("GeometryNodeOffsetPointInCurve", {"Offset": 1}).outputs["Point Index"]
    there = net("GeometryNodeFieldAtIndex", {"Index": after, "Value": here}, data_type="FLOAT_VECTOR", domain="POINT").outputs[0]
    cuts = net.math("MINIMUM", net.math("FLOOR", net.math("DIVIDE", net.vec("DISTANCE", here, there), net.math("MULTIPLY", wide, .25))), 60.0)
    geo = net("GeometryNodeSubdivideCurve", {0: geo, "Cuts": cuts}).outputs[0]
    # l'épaisseur se lit avant de bouger, comme la place
    rad = net("GeometryNodeInputNamedAttribute", {"Name": "radius"}, data_type="FLOAT").outputs["Attribute"]
    thick = net.math("ADD", 1.0, net.math("MULTIPLY", net.math("SUBTRACT", noise(31.7)[0], .5), net.math("MULTIPLY", I["epais"], .04)))
    geo = net("GeometryNodeSetCurveRadius", {0: geo, 2: net.math("MULTIPLY", rad, net.math("MAXIMUM", thick, 0.0))}).outputs[0]
    far = net.math("DIVIDE", net.math("MULTIPLY", I["force"], 4.0), PX)
    push = net.vec("MULTIPLY", net.vec("SUBTRACT", noise(0.0)[1], (.5, .5, .5)), net.xyz(far, far, 0.0))
    return net("GeometryNodeSetPosition", {0: geo, "Offset": push}).outputs[0]


# ---------------------------------------------------------------- le poser
def on(o):
    return o is not None and KEY + "force" in o


def with_color(o):
    """Le calque et ses calques de couleur : ils tremblent ensemble"""
    return [o, *(c for c in o.children if "ak_couleur" in c and anim2d.drawn(c))]


def mount(o, line):
    """Pose le tremblé sur o, réglé par le calque de trait"""
    m = o.modifiers.get(NAME)
    if m is None:
        m = o.modifiers.new(NAME, "NODES")
        m.show_expanded = False
    at = next((i for i, x in enumerate(o.modifiers) if x.name == paint.MOD), len(o.modifiers) - 1)
    if o.modifiers.find(NAME) > at:                     # avant l'encre : elle change les traits en surfaces
        o.modifiers.move(o.modifiers.find(NAME), at)
    m.node_group = fx_geo.group(GROUP, list(TABLE), body)
    for it in m.node_group.interface.items_tree:
        if it.in_out == "INPUT" and it.name in TABLE:
            p = f'modifiers["{NAME}"].properties.inputs.{it.identifier}.value'
            o.driver_remove(p)
            d = o.driver_add(p).driver
            d.type = "SUM"
            v = d.variables.new()
            v.targets[0].id, v.targets[0].data_path = line, path(it.name)
    o.update_tag()


def unmount(o):
    m = o.modifiers.get(NAME)
    if m:
        for c in [c for c in o.animation_data.drivers if c.data_path.startswith(f'modifiers["{NAME}"]')] if o.animation_data else ():
            o.animation_data.drivers.remove(c)
        o.modifiers.remove(m)


def put(o):
    for k, (_n, v, low, high, tip) in TABLE.items():
        if KEY + k not in o:
            o[KEY + k] = v
        o.id_properties_ui(KEY + k).update(min=low, max=high, soft_min=low, soft_max=high, default=v, description=tip)
    for c in with_color(o):
        mount(c, o)


def drop(o):
    for c in with_color(o):
        unmount(c)
    for k in TABLE:
        o.pop(KEY + k, None)


def view(o, show):
    """Pendant qu'on dessine, le trait reste là où on le pose"""
    m = o.modifiers.get(NAME)
    if m and m.show_viewport != show:
        m.show_viewport = show
