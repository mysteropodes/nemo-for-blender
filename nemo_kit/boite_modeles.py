"""Les modèles de l'effet Boîte. Leurs mesures sont en parts de la taille du texte, leurs couleurs s'accordent à la sienne"""
from .boite_table import BULLE, C, COUPE, CREUX, ECLAT, ELLIPSE, ETIQUETTE, NUAGE, PARAMS, PILULE, PINCEAU, RUBAN, S

SIZED = {"mx", "my", "dx", "dy", "rond", "pointe", "hpos", "trait", "tlong", "tecart", "tiret", "vide", "ox", "oy", "oflou", "tremb", "trembt"}
KEPT = {"par", "lesquels", "ouvre", "entree", "ferme", "sortie", "casc", "ordre", "doux", "depasse", "graine"}    # ce qu'un modèle ne touche pas, sauf s'il en parle
# une couleur par son rôle : (sur un texte clair, sur un texte foncé) ; TEXTE : celle du texte
TINTS = {"VIF": ((.84, .06, .05, 1), (1, .66, .03, 1)), "AUTRE": ((.1, .16, .85, 1), (.42, .85, .55, 1)), "PLEIN": ((.02, .022, .04, 1), (1, 1, 1, 1)), "OMBRE": ((0, 0, 0, 1), (.02, .022, .04, 1))}
BARE = {"mx": .3, "my": .18}
LINE = {"opacite": 0, "tcouleur": "TEXTE"}
# clé, gardée dans le projet : (nom, réglages)
MODELS = {
    "simple": ("Simple", {}),
    "rond": ("Arrondie", {"rond": .22}),
    "pilule": ("Pilule", {"forme": PILULE, "mx": .42}),
    "degrade": ("Deux couleurs", {"rond": .22, "grad": 1}),
    "carte": ("Carte", {"couleur": "PLEIN", "rond": .2, "mx": .36, "my": .24, "oopa": 45, "ox": 0, "oy": .1, "oflou": .3}),
    "colle": ("Autocollant", {"couleur": "PLEIN", "rond": .16, "trait": .06, "tcouleur": "TEXTE", "oopa": 100, "ox": .1, "oy": .1, "ocouleur": "VIF"}),
    "contour": ("Contour", {**LINE, "trait": .06}),
    "tirets": ("Tirets", {**LINE, "trait": .06, "rond": .2, "tiret": .22, "vide": .16}),
    "souligne": ("Souligné", {"opacite": 0, "tcouleur": "VIF", "trait": .1, "tou": 1, "mx": .02, "my": .14, "par": 1}),
    "rails": ("Dessus et dessous", {**LINE, "trait": .05, "tou": 3, "mx": .1, "my": .22}),
    "barre": ("Barre à gauche", {"opacite": 0, "tcouleur": "VIF", "trait": .14, "tou": 4, "tbout": 1, "mx": .32, "my": .06}),
    "crochets": ("Crochets", {**LINE, "trait": .07, "tou": 7, "tbout": 1, "tlong": .24}),
    "viseur": ("Viseur", {**LINE, "trait": .06, "tou": 6, "tbout": 1, "tlong": .24, "mx": .36, "my": .26}),
    "surligneur": ("Surligneur", {"forme": PINCEAU, "par": 1, "mx": .14, "my": .04, "couvre": 62, "pointe": .12}),
    "pinceau": ("Coup de pinceau", {"forme": PINCEAU, "mx": .42, "my": .22, "pointe": .3}),
    "entoure": ("Entouré à la main", {"opacite": 0, "tcouleur": "VIF", "forme": ELLIPSE, "trait": .07, "main": 1, "mx": .12, "my": .1, "tremb": .06, "trembt": 1.1}),
    "bulle": ("Bulle", {"couleur": "PLEIN", "forme": BULLE, "rond": .3, "cote": 2, "mx": .36, "my": .24, "pointe": .3}),
    "nuage": ("Nuage", {"couleur": "PLEIN", "forme": NUAGE, "mx": .3, "my": .2, "pointe": .3}),
    "eclat": ("Éclat", {"forme": ECLAT, "mx": .3, "my": .24, "pointe": .24}),
    "etiquette": ("Étiquette", {"forme": ETIQUETTE, "cote": 3, "pointe": .32, "mx": .32}),
    "ruban": ("Ruban", {"forme": RUBAN, "mx": .5, "pointe": .24}),
    "ticket": ("Ticket", {"forme": CREUX, "rond": .2, "mx": .5, "my": .26, "trait": .03, "tcouleur": "TEXTE", "tecart": -.12, "tiret": .1, "vide": .1}),
    "coins": ("Coins coupés", {"forme": COUPE, "rond": .24, "coins": 5, "mx": .36}),
    "penche": ("Penchée", {"incline": 14, "mx": .4}),
    "troue": ("Texte découpé", {"cache": 2, "rond": .16, "couleur": "TEXTE"}),
    "soustitre": ("Sous-titres", {"par": 1, "couleur": "PLEIN", "opacite": 82, "mx": .24, "my": .1, "haut": 2}),
    "bandes": ("Bandes", {"par": 1, "mx": .22, "my": .13}),
    "mots": ("Un mot, une boîte", {"par": 2, "grad": 3, "mx": .1, "my": .1, "rond": .1, "couleur2": "AUTRE"}),
    "anonyme": ("Lettre anonyme", {"par": 3, "grad": 4, "mx": .07, "my": .07, "hrot": 7, "hpos": .05, "couleur": "PLEIN", "couleur2": "VIF"}),
}


def light(c):
    """Ce texte est-il clair ?"""
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2] > .2


def values(name, size, color, before=lambda k: None):
    """{réglage : valeur} du modèle pour un texte de cette taille, en pixels, et de cette couleur. before(réglage) : ce qu'il vaut déjà, pour ce que le modèle garde"""
    M, out = {**BARE, "couleur": "VIF", "couleur2": "AUTRE", "ocouleur": "OMBRE", **MODELS[name][1]}, {}
    for q in PARAMS:
        k = q[0]
        v = M.get(k)
        if v is None:
            if k in KEPT and before(k) is not None:
                continue
            v = q[3]
        elif k in SIZED:
            v = round(v * size, 1 if size * v < 10 else 0)
        elif v == "TEXTE":
            v = (*color[:3], 1.0)
        elif isinstance(v, str) and q[2] == C:
            v = TINTS[v][0 if light(color) else 1]
        out[k] = tuple(v) if q[2] == C else v if q[2] == S else float(v)
    return out
