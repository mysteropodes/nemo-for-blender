"""La boîte et le soulignement d'un texte sous un cache exact (posé depuis la 0.8.9) : coupés net le long du cache, comme les lettres.
Sous un cache d'avant, ils ne lisent le cache qu'à leurs coins et s'éteignent peu à peu : ces projets gardent leur image"""
from .fx_geo import join
from .text_noeuds import inputs

PART = "ak_bk"                                          # le nom de boite.py. Le morceau d'une boîte : 0 pour le fond, 1 pour le trait, 2 pour l'ombre
MATIERES = "AK Boîte ", "AK Soulignement "              # le début du nom de leurs matières. Une boîte trouée par le texte ne reçoit la sienne qu'au second passage (boite_coupe.py)
PORTE = "ak_gr", PART                                   # ce que leur matière lit, en plus de ce que garde toute découpe : la place dans le dégradé, et fond, trait ou ombre
GRILLE = 400                                            # facettes : au-delà, une ombre est une grille fine, déjà douce


def matieres(o):
    """Les matières des boîtes et des soulignements de ce calque"""
    M = [inputs(m)["Matière 2"].value for m in o.modifiers if m.type == "NODES" and m.node_group and "Matière 2" in inputs(m)]
    return [m for m in dict.fromkeys(M) if m and m.name.startswith(MATIERES)]


def _habit(net, was, new):
    """Une facette redécoupée reprend ce qui la peint"""
    for name in PORTE:
        a = net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type="FLOAT").outputs["Attribute"]
        v = net("GeometryNodeSampleNearestSurface", {"Mesh": was, "Value": a, "Sample Position": net("GeometryNodeInputPosition").outputs[0]}, data_type="FLOAT").outputs[0]
        new = net("GeometryNodeStoreNamedAttribute", {0: new, "Name": name, "Value": v}, data_type="FLOAT", domain="POINT").outputs[0]
    return new


def coupe(net, o, halos, cut, marks, pose):
    """→ (les ombres et les lueurs, qui restent à lire point par point ; les boîtes et les soulignements coupés, chacun à sa hauteur)"""
    out, face = [], {"domain": "FACE"}
    for mat in matieres(o):
        sien, halos = net("GeometryNodeSeparateGeometry", {0: halos, 1: net("GeometryNodeMaterialSelection", {0: mat}).outputs[0]}, **face).outputs[:2]
        low = net("ShaderNodeSeparateXYZ", {0: net("GeometryNodeBoundBox", {0: sien}).outputs["Min"]}).outputs[2]
        L = []
        for part in (2.0, 0.0, 1.0):                    # l'ombre dessous, puis le fond, puis le trait : l'ordre dans lequel la boîte les dessine
            a = net("GeometryNodeInputNamedAttribute", {"Name": PART}, data_type="FLOAT").outputs["Attribute"]
            g = net("GeometryNodeSeparateGeometry", {0: sien, 1: net.math("COMPARE", a, part, .4)}, **face).outputs[0]
            net_ = cut(g, 0.0, _habit)
            if part == 2.0:
                douce = net("GeometryNodeSetPosition", {0: marks(g, "POINT"), "Offset": net.xyz(0.0, 0.0, net.math("MULTIPLY", low, -1.0))}).outputs[0]
                n = net("GeometryNodeAttributeDomainSize", {0: g}, component="MESH").outputs["Face Count"]
                net_ = net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: n, 1: GRILLE}, data_type="INT", operation="GREATER_THAN").outputs[0], 1: net_, 2: douce}, input_type="GEOMETRY").outputs[0]
            L.append(net_)
        out.append(pose(net, net("GeometryNodeSetMaterial", {"Geometry": join(net, *L), "Material": mat}).outputs[0], low))
    return halos, out
