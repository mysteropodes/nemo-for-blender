"""La matière d'un objet 3D, en nœuds : quelques réglages simples, lus sur l'objet lui-même. Le même dessin sert à tous les aspects : on passe de l'un à l'autre en changeant des valeurs, donc avec des clés.
Rien n'y dépend de l'extension : le fichier se rend sans elle."""
from .fx_noeuds import attr

DESSIN = 1                                              # « Rendu » : 0, comme en vrai ; 1, dessin animé


def pour_cent(net, nom):
    return net.math("MULTIPLY", attr(net, nom), .01)


def entre(net, k, a, b):
    """De a à b quand k va de 0 à 1"""
    return net("ShaderNodeMix", {0: k, 2: a, 3: b}, data_type="FLOAT").outputs[0]


def doux(net, v, a, b):
    return net("ShaderNodeMapRange", {0: v, 1: a, 2: b}, interpolation_type="SMOOTHSTEP").outputs[0]


def plus(net, *S):
    out = S[0]
    for s in S[1:]:
        out = net("ShaderNodeAddShader", {0: out, 1: s}).outputs[0]
    return out


def renvoi(net, normale):
    """Vers où l'œil est renvoyé par la surface, dans le repère de la caméra : -1 à gauche et en bas de l'image, 1 à droite et en haut"""
    n = net("ShaderNodeVectorTransform", {0: normale}, vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA").outputs[0]
    o = net("ShaderNodeVectorTransform", {0: net("ShaderNodeNewGeometry").outputs["Incoming"]}, vector_type="VECTOR", convert_from="WORLD", convert_to="CAMERA").outputs[0]
    r = net("ShaderNodeSeparateXYZ", {0: net.vec("NORMALIZE", net.vec("REFLECT", o, n))}).outputs
    return net.math("MULTIPLY", r[0], -1.0), net.math("MULTIPLY", r[1], -1.0)


def studio(net, mat, normale):
    """Ce que refléterait l'objet dans un studio photo : une grande lampe au-dessus, une bande à gauche, un sol sombre. Il suit la caméra, et se voit donc pareil dans la scène 3D et dans la compo"""
    x, y = renvoi(net, normale)
    flou = entre(net, mat, .04, .6)                     # un objet mat étale ses reflets
    bord = lambda v, c, s=1.0: net("ShaderNodeMapRange", {0: v, 1: net.math("SUBTRACT", c, net.math("MULTIPLY", flou, s)), 2: net.math("ADD", c, net.math("MULTIPLY", flou, s))}, interpolation_type="SMOOTHSTEP").outputs[0]
    haut = net.math("MULTIPLY", bord(y, .42), net.math("SUBTRACT", 1.0, bord(y, .93)))
    bande = net.math("MULTIPLY", net.math("MULTIPLY", bord(x, -.86), net.math("SUBTRACT", 1.0, bord(x, -.62))), bord(y, -.5))
    droite = net.math("MULTIPLY", bord(x, .8), .55)
    ciel = net.math("MULTIPLY", bord(y, .02, .5), .3)
    return net.math("ADD", net.math("ADD", net.math("ADD", haut, net.math("MULTIPLY", bande, .9)), droite), net.math("ADD", ciel, .05))


def arc(net, face, k):
    """Les couleurs d'une bulle de savon : la teinte tourne quand la surface se détourne"""
    t = net.math("ADD", net.math("MULTIPLY", face, 1.6), .55)
    return net("ShaderNodeCombineColor", {0: net.math("FRACT", t), 1: net.math("MULTIPLY", k, .75), 2: 1.0}, mode="HSV").outputs[0]


def surface(net, i, sienne, normale, dessin=False, degrade=None, dessus=None):
    """→ la surface. sienne : la couleur, ou l'image, que l'objet avait avant ; degrade : ce qui la fait glisser vers une autre (matiere3d_degrade.py) ; dessus : là où une compo la couvre"""
    lit = lambda k: pour_cent(net, f"fx{i}_{k}")
    brille, metal, verre, lueur, reflets, irise = (lit(k) for k in ("brillance", "metal", "verre", "lueur", "studio", "irise"))
    c = net.mix(lit("colore"), sienne, attr(net, f"fx{i}_couleur", True))
    if normale is None:
        normale = net("ShaderNodeNewGeometry").outputs["Normal"]
    face = net("ShaderNodeLayerWeight", {0: .5, 1: normale}).outputs["Facing"]
    colore = lit("colore")
    if degrade is not None:
        c, colore = degrade(c, face), net.math("MAXIMUM", colore, lit("degrade"))
    if dessus is not None:
        c = net.mix(dessus, c, sienne)
    if dessin:
        lum = net("ShaderNodeShaderToRGB", {0: net("ShaderNodeBsdfDiffuse", {0: (1, 1, 1, 1), 2: normale}).outputs[0]}).outputs[0]
        v = net("ShaderNodeRGBToBW", {0: lum}).outputs[0]
        ton = net.math("ADD", net.math("MULTIPLY", doux(net, v, .2, .23), .45), .55)
        ombre = net("ShaderNodeMix", {0: ton, 6: (.10, .06, .22, 1), 7: (1, 1, 1, 1)}, data_type="RGBA").outputs[2]
        c2 = net.mix(1.0, c, ombre, "MULTIPLY")
        cam = net("ShaderNodeVectorTransform", {0: normale}, vector_type="NORMAL", convert_from="WORLD", convert_to="CAMERA").outputs[0]
        vers = net.vec("DOT_PRODUCT", net.vec("NORMALIZE", cam), (-.42, .55, -.72))      # l'éclat reste en haut à gauche de l'image, quelle que soit la force des lampes
        eclat = net.math("MULTIPLY", doux(net, vers, .945, .955), net.math("MULTIPLY", brille, .9))
        c2 = net.mix(eclat, c2, (1, 1, 1, 1))
        encre = doux(net, face, .74, .78)               # le trait : là où la surface se détourne
        return net("ShaderNodeEmission", {0: net.mix(net.math("MULTIPLY", encre, reflets), c2, (.02, .015, .04, 1)), 1: net.math("ADD", 1.0, net.math("MULTIPLY", lueur, 3.0))}).outputs[0]
    mat = net.math("SUBTRACT", 1.0, brille)
    rude = net.math("ADD", net.math("MULTIPLY", net.math("POWER", mat, 1.4), .92), .03)
    c = net.mix(irise, c, net.mix(.75, c, arc(net, face, irise)))
    eteint = net.math("SUBTRACT", 1.0, net.math("MINIMUM", net.math("MULTIPLY", lueur, 2.0), 1.0))       # à la moitié, l'objet est d'une couleur franche, sans ombre ; au-delà, il rayonne
    p = net("ShaderNodeBsdfPrincipled", {"Base Color": net.mix(eteint, (0, 0, 0, 1), c), "Metallic": metal, "Roughness": rude, "IOR": 1.45,
                                         "Specular IOR Level": net.math("MULTIPLY", entre(net, brille, .1, .6), eteint), "Coat Weight": net.math("MULTIPLY", doux(net, brille, .6, .9), net.math("SUBTRACT", 1.0, metal)), "Coat Roughness": .04})
    net.put(p.inputs["Normal"], normale)
    bords = net.math("ADD", net.math("ADD", .05, net.math("MULTIPLY", verre, .25)), net.math("MULTIPLY", net.math("POWER", face, 4.0), .9))     # de biais, tout reflète
    force = net("ShaderNodeMix", {0: metal, 2: net.math("MULTIPLY", bords, brille), 3: net.math("ADD", .35, net.math("MULTIPLY", brille, .5))}, data_type="FLOAT").outputs[0]
    eclaire = net.math("MULTIPLY", net.math("MULTIPLY", studio(net, mat, normale), force), net.math("MULTIPLY", reflets, eteint))
    reflet = net("ShaderNodeEmission", {0: net.mix(metal, (1, 1, 1, 1), c), 1: net.math("MULTIPLY", eclaire, 1.9)}).outputs[0]
    chaud = net.math("MULTIPLY", doux(net, lueur, .5, 1.0), net.math("MULTIPLY", net.math("POWER", net.math("SUBTRACT", 1.0, face), 2.5), .28))      # le cœur d'un néon tire vers le blanc
    propre = net("ShaderNodeEmission", {0: net.mix(chaud, c, (1, 1, 1, 1)), 1: net.math("ADD", net.math("MINIMUM", net.math("MULTIPLY", lueur, 2.0), 1.0), net.math("MULTIPLY", doux(net, lueur, .5, 1.0), 1.2))}).outputs[0]
    # Un vrai verre dévie la lumière, mais il cacherait alors les calques de la compo placés derrière lui : le nôtre se laisse voir au travers, teinté, et garde ses reflets
    teinte = net("ShaderNodeBsdfTransparent", {0: net.mix(colore, (1, 1, 1, 1), c)}).outputs[0]
    voit = net.math("MULTIPLY", verre, net.math("SUBTRACT", 1.0, net.math("MULTIPLY", net.math("POWER", face, 3.0), .6)))
    clair = net.math("MULTIPLY", voit, net.math("SUBTRACT", 1.0, net.math("MINIMUM", eclaire, .95)))      # là où il reflète, on voit moins au travers
    corps = net("ShaderNodeMixShader", {0: clair, 1: p.outputs[0], 2: teinte}).outputs[0]
    return plus(net, corps, reflet, propre)
