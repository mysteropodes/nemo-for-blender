"""Ancien animateur de texte (jusqu'à la 0.4) : ce qu'il faut pour montrer les réglages des projets qui l'utilisent. Le nouveau est dans text_range.py."""

GROUP = "Nemo Kit – Animateur de texte"


def modifier_of(o):
    return next((m for m in o.modifiers if m.type == "NODES" and m.node_group and m.node_group.name.startswith(GROUP)), None) if o else None


def inputs_of(m):
    """[(nom, réglage)] : depuis Blender 5.2, les réglages sont dans m.properties.inputs"""
    return [(it.name, getattr(m.properties.inputs, it.identifier)) for it in m.node_group.interface.items_tree
            if it.item_type == "SOCKET" and it.in_out == "INPUT"]


def register():
    pass


def unregister():
    pass
