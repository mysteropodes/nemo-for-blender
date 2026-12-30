"""Un texte animé lettre par lettre qui sert de cache : il montre à la mesure de l'opacité de chaque lettre, de son flou et de ce qui reste de sa traînée.
Seulement pour les caches exacts (posés depuis la 0.8.9) : un cache d'avant garde son image"""
from .fx_geo import join, position
from .lettres_etirees import RESTE
from .mattes_lettres import on
from .text_noeuds import A, COL

FLOU, TRAINEE = "AK Flou des lettres", "AK Traînées"    # les modificateurs que posent lettres_flou.py et lettres_etirees.py
ECART, DESSUS = 1e-3, 8.0                               # entre deux lettres rangées en étages ; d'où part le regard, au-dessus de toutes
FOND = 4                                                # lettres empilées au même endroit que l'on compte, au plus
FINS = (16, 5), (60, 4), (300, 3)                      # tant de triangles au plus : coupés tant de fois


def _a_part(net):
    """Est-ce une boîte, un soulignement, une ombre ? Ils ne sont pas des lettres et comptent en entier"""
    return net("GeometryNodeInputNamedAttribute", {"Name": "ak_halo"}, data_type="BOOLEAN").outputs["Attribute"]


def _porte(net, name, kind="FLOAT", sans=1.0):
    """Ce que porte une lettre ; sans : si elle ne le porte pas, et pour ce qui n'est pas une lettre"""
    a = net("GeometryNodeInputNamedAttribute", {"Name": name}, data_type=kind).outputs
    la = net("FunctionNodeBooleanMath", {0: a["Exists"], 1: _a_part(net)}, operation="NIMPLY").outputs[0]
    return net("GeometryNodeSwitch", {0: la, 1: sans, 2: a["Attribute"]}, input_type="RGBA" if kind == "FLOAT_COLOR" else kind).outputs[0]


def _borne(net, v):
    return net("ShaderNodeClamp", {0: v}).outputs[0]


def _sien(net, x):
    """L'opacité d'une lettre, avec la cloche de son flou. Sans flou, l'animateur se sert de ce nom-là pour ses angles"""
    return net.math("MULTIPLY", _porte(net, A), _porte(net, "ak_a")) if FLOU in x.modifiers else _porte(net, A)


def vues(net, mesh):
    """Les lettres que l'on voit : une lettre tout à fait transparente ne doit pas en cacher une autre"""
    vide = net.math("LESS_THAN", net.math("MULTIPLY", _porte(net, A), _borne(net, _porte(net, RESTE))), 5e-4)
    return net("GeometryNodeDeleteGeometry", {0: mesh, 1: vide}, domain="FACE").outputs[0]


def _etages(net, mesh):
    """Chaque lettre à sa hauteur, dans l'ordre du texte ; dessous, ce qui n'en est pas une"""
    rang, p = net("GeometryNodeInputNamedAttribute", {"Name": "ak_l0"}, data_type="INT").outputs["Attribute"], net("ShaderNodeSeparateXYZ", {0: position(net)}).outputs
    haut = net("GeometryNodeSwitch", {0: _a_part(net), 1: net.math("MULTIPLY", net.math("MODULO", rang, 4000.0), ECART), 2: -ECART}, input_type="FLOAT").outputs[0]
    return net("GeometryNodeSetPosition", {0: mesh, "Position": net.xyz(p[0], p[1], haut)}).outputs[0]


def lues(net, x, mesh, at, couleur=False):
    """Ce que montre ce texte en ce point, ses lettres superposées comme à l'image → (la part visible, la couleur des lettres : rouge, vert, bleu et part, ou None)"""
    m, etages = net.math, _etages(net, mesh)
    xyz = net("ShaderNodeSeparateXYZ", {0: at}).outputs
    z, reste, touche, teinte = DESSUS, 1.0, 0.0, None

    def tir(v, kind="FLOAT"):
        return net("GeometryNodeRaycast", {"Target Geometry": etages, "Attribute": v, "Source Position": net.xyz(xyz[0], xyz[1], z), "Ray Direction": (0.0, 0.0, -1.0), "Ray Length": DESSUS * 2}, data_type=kind).outputs
    for _n in range(FOND):
        r = tir(_sien(net, x))
        vu = m("MULTIPLY", r["Is Hit"], r["Attribute"])
        if TRAINEE in x.modifiers:                      # ramené entre 0 et 1 une fois lu : entre deux points éloignés, la traînée s'arrête où il faut
            vu = m("MULTIPLY", vu, _borne(net, tir(_porte(net, RESTE))["Attribute"]))
        if couleur:
            c = net("FunctionNodeSeparateColor", {0: tir(_porte(net, COL, "FLOAT_COLOR", (0.0, 0.0, 0.0, 0.0)), "FLOAT_COLOR")["Attribute"]}).outputs
            ici = m("MULTIPLY", reste, vu)
            teinte = [m("ADD", t, m("MULTIPLY", ici, c[k])) for t, k in zip(teinte or (0.0,) * 4, ("Red", "Green", "Blue", "Alpha"))]
        reste, touche = m("MULTIPLY", reste, m("SUBTRACT", 1.0, vu)), m("MAXIMUM", touche, r["Is Hit"])
        z = m("SUBTRACT", net("ShaderNodeSeparateXYZ", {0: r["Hit Position"]}).outputs[2], ECART / 2)
    pres = lambda v: net("GeometryNodeSampleNearestSurface", {"Mesh": mesh, "Value": v, "Sample Position": at}, data_type="FLOAT").outputs[0]
    seule = m("MULTIPLY", pres(_sien(net, x)), _borne(net, pres(_porte(net, RESTE))))
    part = net("GeometryNodeSwitch", {0: touche, 1: seule, 2: m("SUBTRACT", 1.0, reste)}, input_type="FLOAT").outputs[0]      # entre deux facettes très fines, un rayon passe parfois à travers
    return part, teinte and [m("DIVIDE", t, m("MAXIMUM", m("SUBTRACT", 1.0, reste), 1e-6)) for t in teinte]


def dedans(net):
    """Chaque coin d'une facette, un rien vers son milieu : au bord d'une lettre, il ne lit pas la voisine"""
    sur = lambda domain: net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain=domain).outputs[0]
    return net.vec("ADD", net.vec("MULTIPLY", sur("CORNER"), (.98,) * 3), net.vec("MULTIPLY", sur("FACE"), (.02,) * 3))


def change(x):
    """L'opacité de ce texte change-t-elle à l'intérieur même d'une lettre ?"""
    return on(x) and (FLOU in x.modifiers or TRAINEE in x.modifiers)


def fines(net, geo, meshes, inside):
    """→ (les facettes posées sur une lettre floue ou étirée, coupées assez fin pour la suivre d'un point à l'autre ; les autres)"""
    coins = net("GeometryNodeInputMeshFaceNeighbors").outputs["Vertex Count"]       # la grille d'une lettre floue est faite de carrés, une lettre nette de triangles
    grille = net.math("COMPARE", coins, 4.0, .5)
    tire = net.math("GREATER_THAN", net.math("ABSOLUTE", net.math("SUBTRACT", net("GeometryNodeFieldOnDomain", {0: _porte(net, RESTE)}, data_type="FLOAT", domain="FACE").outputs[0], 1.0)), 1e-5)
    ici = net("GeometryNodeSeparateGeometry", {0: join(net, *meshes), 1: net.math("MAXIMUM", grille, tire)}, domain="FACE").outputs[0]
    ici = net("GeometryNodeSetPosition", {0: ici, "Position": net.vec("MULTIPLY", position(net), (1.0, 1.0, 0.0))}).outputs[0]
    mid = net("GeometryNodeFieldOnDomain", {0: position(net)}, data_type="FLOAT_VECTOR", domain="FACE").outputs[0]
    fin, reste = net("GeometryNodeSeparateGeometry", {0: geo, 1: inside(net, ici, mid)}, domain="FACE").outputs[:2]
    fin = net("GeometryNodeTriangulate", {0: fin}).outputs[0]
    combien = net("GeometryNodeAttributeDomainSize", {0: fin}, component="MESH").outputs["Face Count"]
    fois = 2
    for n, k in reversed(FINS):
        fois = net("GeometryNodeSwitch", {0: net("FunctionNodeCompare", {0: combien, 1: n}, data_type="INT", operation="LESS_EQUAL").outputs[0], 1: fois, 2: k}, input_type="INT").outputs[0]
    return net("GeometryNodeSubdivideMesh", {0: fin, 1: fois}).outputs[0], reste
