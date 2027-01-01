"""Chercher le point ou le bord le plus proche, sans le défaut de Blender 5.3 : il garde d'une image à l'autre un repérage du maillage, qui vise une mémoire rendue dès qu'un script a lu ce maillage.
La distance devenait n'importe quoi (une lueur bien trop forte, par moments), ou Blender s'arrêtait. Un maillage à soi, aux mêmes places, fait refaire ce repérage à chaque calcul."""
import bpy

SOI = "ak_a_soi"


def _vise(n):
    """Ce nœud passe-t-il par ce repérage ? Les faces n'y sont pas sujettes : Blender recopie leurs points"""
    return n.bl_idname == "GeometryNodeSampleNearest" or n.bl_idname == "GeometryNodeProximity" and n.target_element != "FACES"


def sain(n):
    """Devant ce nœud, le même maillage avec ses propres points → l'a-t-on ajouté ?"""
    if not _vise(n) or not n.inputs[0].is_linked:
        return False
    nt, de = n.id_data, n.inputs[0].links[0].from_socket
    if de.node.name.startswith(SOI):
        return False
    ici, plus, pose = (nt.nodes.new(k) for k in ("GeometryNodeInputPosition", "ShaderNodeVectorMath", "GeometryNodeSetPosition"))
    for k, q in enumerate((ici, plus, pose)):
        q.location = n.location.x - 480 + 160 * k, n.location.y - 180
    pose.name, plus.operation = SOI, "ADD"              # la place, plus zéro : sans calcul, Blender laisserait le maillage tel quel
    plus.inputs[1].default_value = 0, 0, 0
    for a, b in ((ici.outputs[0], plus.inputs[0]), (plus.outputs[0], pose.inputs["Position"]), (de, pose.inputs[0]), (pose.outputs[0], n.inputs[0])):
        nt.links.new(a, b)
    return True


def _a_nous(g):
    return g.bl_idname == "GeometryNodeTree" and g.library is None and g.name.startswith(("Nemo Kit", "AK "))


@bpy.app.handlers.persistent
def repare(*_a):
    """Les groupes du kit déjà dans le projet : même image, sans le défaut"""
    return sum(sain(n) for g in bpy.data.node_groups if _a_nous(g) for n in list(g.nodes))


def register():
    bpy.app.handlers.load_post.append(repare)


def unregister():
    if repare in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(repare)
