"""Le dégradé d'un objet 3D : sa matière glisse de sa couleur vers une deuxième, le long de l'objet ou vers ses bords.
Ses nœuds ne sont ajoutés à la matière que si l'objet s'en sert : une matière d'avant garde les siens, au nœud près."""
from . import fx_pile
from .fx_noeuds import attr
from .matiere3d_noeuds import pour_cent

BORDS = 3                                               # « Sens » : 0, en hauteur ; 1, en largeur ; 2, en profondeur ; 3, du milieu vers les bords
CLE = "degrade"


def sens(p, i):
    return int(p.get(fx_pile.prop(i, "sens"), 0))


def teinte(net, i, sens, c, face):
    """c : la couleur de l'objet ; face : 0 là où la surface nous regarde, 1 là où elle se détourne"""
    if sens == BORDS:
        t = face
    else:
        p = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeTexCoord").outputs["Generated"]}).outputs       # de 0 à 1 sur chaque axe de l'objet, qui emporte donc son dégradé quand il tourne
        t = net.math("SUBTRACT", 1.0, p[2]) if sens == 0 else p[sens - 1]
    milieu, demi = pour_cent(net, f"fx{i}_milieu"), net.math("ADD", net.math("MULTIPLY", pour_cent(net, f"fx{i}_etendue"), .5), .0005)
    k = net("ShaderNodeMapRange", {0: t, 1: net.math("SUBTRACT", milieu, demi), 2: net.math("ADD", milieu, demi)}).outputs[0]
    return net.mix(net.math("MULTIPLY", k, pour_cent(net, f"fx{i}_{CLE}")), c, attr(net, f"fx{i}_couleur2", True))
