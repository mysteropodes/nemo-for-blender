"""Les effets d'un objet 3D qui changent sa surface : sa couleur, un contour lumineux, une dissolution, un volet. Tout se passe dans la matière jumelle (matiere3d.py)."""
from .fx_color import color_step
from .fx_noeuds import attr
from .fx_table_3d import COULEURS
from .matiere3d_noeuds import doux, plus, pour_cent


def teinte(net, pile, src):
    """La couleur de l'objet, passée par les effets de couleur de la pile"""
    L = [(i, k) for i, k in pile if k in COULEURS]
    if not L:
        return src
    if isinstance(src, tuple):
        src = net.mix(0.0, src, src)
    for i, k in L:
        src = color_step(net, k, i, src)
    return src


def _dans(net):
    """Où l'on est dans l'objet, de 0 à 1 sur chaque axe"""
    return net("ShaderNodeTexCoord").outputs["Generated"]


def lisere(net, i, sh, normale):
    larg = pour_cent(net, f"fx{i}_largeur")
    face = net("ShaderNodeLayerWeight", {0: .5, **({1: normale} if normale else {})}).outputs["Facing"]
    k = doux(net, face, net.math("SUBTRACT", .98, net.math("MULTIPLY", larg, 1.6)), 1.05)
    return plus(net, sh, net("ShaderNodeEmission", {0: attr(net, f"fx{i}_couleur", True), 1: net.math("MULTIPLY", net.math("MULTIPLY", k, k), net.math("MULTIPLY", pour_cent(net, f"fx{i}_force"), 1.6))}).outputs[0])


def dissout(net, i, sh):
    """→ (la surface, ce qui en reste). Des taches la mangent, et leur bord brille"""
    fin, bord = pour_cent(net, f"fx{i}_fin"), net.math("MULTIPLY", pour_cent(net, f"fx{i}_bord"), .4)
    t = net("ShaderNodeTexNoise", {0: _dans(net), 2: net.math("DIVIDE", 120.0, attr(net, f"fx{i}_taille")), 3: 3.0}).outputs[0]
    v = net("ShaderNodeMapRange", {0: t, 1: .24, 2: .76}).outputs[0]
    seuil = net.math("SUBTRACT", net.math("MULTIPLY", fin, net.math("ADD", 1.02, bord)), bord)       # à 0, rien n'est entamé ; à 100, il ne reste rien
    brule = net.math("MULTIPLY", net.math("LESS_THAN", v, net.math("ADD", seuil, bord)), net.math("GREATER_THAN", bord, 0.0))
    sh = net("ShaderNodeMixShader", {0: brule, 1: sh, 2: net("ShaderNodeEmission", {0: attr(net, f"fx{i}_couleur", True), 1: 1.5}).outputs[0]}).outputs[0]
    return sh, net.math("GREATER_THAN", v, seuil)


def volet(net, i):
    """Ce que laisse voir un volet droit : il traverse l'objet, vu de face, de gauche à droite à 90 degrés"""
    p = net("ShaderNodeSeparateXYZ", {0: net.vec("SUBTRACT", _dans(net), (.5, .5, .5))}).outputs
    a = net.math("RADIANS", attr(net, f"fx{i}_angle"))
    s, c = net.math("SINE", a), net.math("COSINE", a)
    large = net.math("ADD", net.math("ABSOLUTE", s), net.math("ABSOLUTE", c))
    d = net.math("ADD", net.math("DIVIDE", net.math("ADD", net.math("MULTIPLY", p[0], s), net.math("MULTIPLY", p[2], c)), large), .5)
    flou = net.math("ADD", pour_cent(net, f"fx{i}_doux"), .001)
    bas = net.math("SUBTRACT", net.math("MULTIPLY", pour_cent(net, f"fx{i}_fin"), net.math("ADD", 1.002, flou)), flou)
    return net("ShaderNodeMapRange", {0: d, 1: bas, 2: net.math("ADD", bas, flou)}).outputs[0]


def passe(net, pile, sh, normale):
    """Les effets de surface, dans l'ordre de la pile → (la surface, les masques à multiplier)"""
    M = []
    for i, k in pile:
        if k == "lisere":
            sh = lisere(net, i, sh, normale)
        elif k == "dissout":
            sh, m = dissout(net, i, sh)
            M.append(m)
        elif k == "wipe":
            M.append(volet(net, i))
    return sh, M
