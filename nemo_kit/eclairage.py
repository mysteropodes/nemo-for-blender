"""Des lumières qui éclairent les calques, et des calques qui se font de l'ombre. Un calque du kit porte sa propre couleur, sans lumière. « Éclairé », il la partage en deux :
son ambiance, une part qu'aucune ombre n'assombrit, et le reste, que seules les lampes révèlent. Une lampe à 100 % en face de lui redonne sa couleur exacte.
Tout tient dans la matière et dans des lampes de Blender : un projet enregistré se rend sans le kit."""
from .fx_noeuds import attr
from .net import Net

SUR, AMB, TAG = "ak_eclaire", "ak_ambiance", "AK_lumiere"
FORCE, NETTE = "ak_intensite", "ak_nette"               # sur une lampe, en % ; sur la caméra, en pixels. Un pilote les porte dans les réglages de Blender
TOUR = "ak_ambiance_tour"                               # sur le calque d'ambiance (ambiance.py) : de combien tourne son image, en degrés
NOMS = {f'["{FORCE}"]': "Intensité", f'["{AMB}"]': "Ambiance", f'["{NETTE}"]': "Distance nette", f'["{TOUR}"]': "Rotation"}


def montres(o):
    """Ceux de ces réglages que la timeline montre sur ce calque"""
    return [p for p in NOMS if p[2:-2] in o and (p[2:-2] != AMB or est(o))]


def tient(o, nom, valeur, bloc, chemin, par, aide, **bornes):
    """Un réglage du calque, qui se voit et s'anime dans la timeline, et que suit un réglage de Blender"""
    o[nom] = float(valeur)
    o.id_properties_ui(nom).update(description=aide, **bornes)
    bloc.driver_remove(chemin)
    d = bloc.driver_add(chemin).driver
    v = d.variables.new()
    v.name = "v"
    v.targets[0].id, v.targets[0].data_path = o, f'["{nom}"]'
    d.type, d.expression = "SCRIPTED", f"v*{par}" if par != 1 else "v"


def est(o):
    return bool(o.get(SUR))


# ---------------------------------------------------------------- la matière
def parts(net):
    """(ce que le calque montre sans lampe, ce que les lampes révèlent), de 0 à 1"""
    k = net.math("MULTIPLY", attr(net, SUR), net.math("SUBTRACT", 1.0, net.math("MULTIPLY", attr(net, AMB), .01)))
    return net.math("SUBTRACT", 1.0, k), k


def nuance(net, color, voile):
    """La sortie d'un contour ou d'un volume éclairé, qui n'a pas de matière de calque"""
    amb, k = parts(net)
    mat = net("ShaderNodeBsdfDiffuse", {0: net.vec("MULTIPLY", color, net.xyz(k, k, k))}).outputs[0]
    return net("ShaderNodeMixShader", {0: voile[0], 1: voile[1], 2: net("ShaderNodeAddShader", {0: net("ShaderNodeEmission", {0: color, 1: amb}).outputs[0], 1: mat}).outputs[0]}).outputs[0]


def branche(o):
    """Après les effets de couleur : la couleur qui sort d'eux est celle que les lampes éclairent"""
    for m in {s.material for s in getattr(o, "material_slots", ()) if s.material and s.material.node_tree}:
        nt = m.node_tree
        b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b is None:
            continue
        old = [n for n in nt.nodes if n.name.startswith(TAG)]
        for n in old:
            nt.nodes.remove(n)
        if not est(o) or b.inputs["Emission Strength"].is_linked:
            continue
        net, e = Net(nt, TAG, (b.location.x - 900, b.location.y - 700)), b.inputs["Emission Color"]
        amb, k = parts(net)
        net.put(b.inputs["Emission Strength"], amb)
        net.put(b.inputs["Base Color"], net.mix(1.0, e.links[0].from_socket if e.is_linked else tuple(e.default_value), net.xyz(k, k, k), "MULTIPLY"))
