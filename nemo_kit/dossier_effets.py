"""Les effets et l'opacité qu'un dossier transmet à son contenu : lesquels"""


# effets que chaque calque du dossier reçoit, calculés dans l'espace du dossier
SPREAD = ("fill", "ramp", "hue", "bright", "tint", "invert", "levels", "curves", "fractal", "wipe", "radial", "blur", "turb", "wave", "twirl", "bulge",
          "expo", "seuil", "postcol", "tri", "quatre", "grille", "damier", "stores", "grain", "pin", "rough",
          "warp", "bend", "transfo", "gwipe", "iris", "blocks", "luma", "hatch", "bw", "vib", "swap", "rramp", "sweep", "flare", "bolt", "bezier", "sansnoir")
# effets posés une fois, sous le dossier, d'après la silhouette de tout son contenu
UNDER = ("shadow", "glow", "stroke", "repeat")
BLOC, BACK_BLOC = "ak_bloc", "ak_rendu"                 # sur le contrôle : composé d'un bloc (fusion.py) ; sur un calque : la part d'opacité retirée que l'image entière reprend à son compte


def held(net, t):
    """t : l'opacité que retirent les dossiers. Pendant qu'une tranche se dessine, celle d'un bloc attend l'image entière"""
    on = net("ShaderNodeAttribute", attribute_type="VIEW_LAYER", attribute_name="ak_exact").outputs["Fac"]
    back = net("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name=BACK_BLOC).outputs["Fac"]
    q = net.math("SUBTRACT", t, net.math("MULTIPLY", on, back))
    for l in (on.node, back.node, q.node.inputs[1].links[0].from_node):
        l.name = "AK_bloc_lu"
    return q
