"""La matière unie d'un calque : la faire, lire sa couleur"""
import bpy
from .media_noeuds import image


def flat_material(name, color=(1, 1, 1)):
    """Couleur plate, insensible à la lumière. Principled pour que l'opacité (T) s'y branche."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    b.inputs["Roughness"].default_value = 1.0
    b.inputs["Specular IOR Level"].default_value = 0.0
    c = nt.nodes.new("ShaderNodeRGB")
    c.name = c.label = "Couleur"
    c.location = (b.location.x - 300, b.location.y + 200)
    c.outputs[0].default_value = (*color, 1)
    nt.links.new(c.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.0
    m.surface_render_method = "BLENDED"
    m.diffuse_color = (*color, 1)
    return m


def color_source(o):
    """Le nœud qui donne sa couleur au calque : couleur unie, dégradé, image… ou None"""
    for s in o.material_slots:
        if s.material and s.material.node_tree:
            b = next((n for n in s.material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b and b.inputs["Emission Color"].is_linked:
                from .fx_noeuds import base
                s = base(b.inputs["Emission Color"].links[0].from_socket)
                return image(s.node) if s else None
    return None


def flat_color(o, default=(0.8, 0.8, 0.8)):
    n = color_source(o)
    return tuple(n.outputs[0].default_value)[:3] if n and n.type == "RGB" else default
