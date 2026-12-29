"""La table des effets d'un objet 3D : sa matière et ce qui le change, à la suite de fx_table_085.py, avec les mêmes colonnes. Leur calcul est dans matiere3d_noeuds.py ; ils se posent par matiere3d.py.
Les aspects tout prêts ne sont que des valeurs de la matière : on passe de l'un à l'autre avec des clés"""
C, F = "couleur", "nombre"
FAMILLE = "Objets 3D"
SUR = "3"                                               # le genre de calque qui les reçoit : un objet de la scène 3D

FX = {
    "matiere": ("Matière", FAMILLE, SUR, [("rendu", "Rendu", F, 0, 0, 1), ("couleur", "Couleur", C, (.8, .1, .05, 1)), ("colore", "Colorer", F, 0., 0., 100.), ("brillance", "Brillance", F, 50., 0., 100.), ("metal", "Métal", F, 0., 0., 100.),
                                          ("verre", "Transparence", F, 0., 0., 100.), ("lueur", "Lumière propre", F, 0., 0., 100.), ("studio", "Reflets de studio", F, 60., 0., 100.), ("irise", "Irisation", F, 0., 0., 100.),
                                          ("degrade", "Dégradé", F, 0., 0., 100.), ("couleur2", "Deuxième couleur", C, (.15, .1, .9, 1)), ("sens", "Sens du dégradé", F, 0, 0, 3), ("milieu", "Milieu du dégradé", F, 50., 0., 100.), ("etendue", "Étendue du dégradé", F, 100., 0., 100.)]),
    "lisere": ("Contour lumineux", FAMILLE, SUR, [("couleur", "Couleur", C, (.35, .7, 1, 1)), ("force", "Force", F, 100., 0., 400.), ("largeur", "Largeur", F, 35., 0., 100.)]),
    "dissout": ("Dissolution", FAMILLE, SUR, [("fin", "Achèvement", F, 40., 0., 100.), ("taille", "Taille des taches", F, 30., 1., 200.), ("bord", "Largeur du bord", F, 25., 0., 100.), ("couleur", "Couleur du bord", C, (1, .35, .05, 1))]),
    "torsion": ("Torsion", FAMILLE, SUR, [("axe", "Axe", F, 2, 0, 2), ("angle", "Angle", F, 90., None, None)]),
    "remous": ("Remous", FAMILLE, SUR, [("quantite", "Quantité", F, 20., None, None), ("taille", "Taille", F, 60., 1., None), ("evolution", "Évolution", F, 0., None, None)]),
    "eclat": ("Éclatement", FAMILLE, SUR, [("quantite", "Quantité", F, 60., None, None), ("tourne", "Rotation", F, 120., None, None), ("reduit", "Réduction", F, 0., 0., 100.), ("hasard", "Hasard", F, 60., 0., 100.)]),
}
COULEURS = "fill", "hue", "bright", "tint", "tri", "invert", "expo", "postcol", "seuil", "bw", "vib", "photo", "balance"       # des effets de calque, qui agissent ici sur la couleur de l'objet, avant la lumière
FORMES = "torsion", "remous", "eclat"                   # ceux qui déplacent ses points
FIND = {"matiere": "Material, dégradé, gradient, matière, matériau, shader, métal, verre, or, chrome, néon, plastique, dessin animé, objet 3D", "lisere": "Rim Light, fresnel, liseré, contre-jour, aura, objet 3D",
        "dissout": "Dissolve, dissolution, brûler, disparaître, désintégrer, objet 3D", "torsion": "Twist, tordre, torsion, vriller, objet 3D", "remous": "Displace, bruit, déformer, turbulence, onde, objet 3D", "eclat": "Explode, éclater, exploser, morceaux, facettes, objet 3D"}
TITLES = {"remous": ("Swirl", "漩涡", "Remous")}         # son nom anglais et chinois jusqu'à la 0.8.7 : une expression peut encore l'appeler ainsi
CHOICE = {("torsion", "axe"): ("X", "Y", "Z"), ("matiere", "rendu"): ("En volume", "Cartoon"), ("matiere", "sens"): ("De haut en bas", "De gauche à droite", "D'avant en arrière", "Vers les bords")}
GLISSE = {"couleur2", "sens", "milieu", "etendue"}         # ne servent qu'avec un dégradé
GRIS = (.62, .65, .7, 1)
OR = (1, .56, .14, 1)
# clé → (nom, ce qu'il change). Sans couleur, l'objet garde la sienne
ASPECTS = {
    "mat": ("Mat", dict(brillance=5, studio=30)),
    "satin": ("Satiné", dict(brillance=50, studio=60)),
    "plastique": ("Plastique", dict(brillance=90, studio=70)),
    "metal": ("Métal", dict(brillance=55, metal=100, studio=70)),
    "chrome": ("Chrome", dict(brillance=98, metal=100, studio=70, couleur=(.85, .87, .9, 1))),
    "or": ("Or", dict(brillance=82, metal=100, studio=70, couleur=OR)),
    "verre": ("Verre", dict(brillance=98, verre=100, studio=70)),
    "givre": ("Verre dépoli", dict(brillance=40, verre=70, studio=60)),
    "neon": ("Néon", dict(brillance=50, lueur=100, studio=0)),
    "irise": ("Irisé", dict(brillance=92, metal=100, irise=100, studio=70, couleur=GRIS)),
    "aplat": ("Aplat", dict(brillance=0, lueur=50, studio=0)),
    "dessin": ("Cartoon", dict(rendu=1, brillance=60, studio=80)),
}
NEUTRE = dict(rendu=0, metal=0, verre=0, lueur=0, irise=0)
IMPOSEES = [q[1]["couleur"] for q in ASPECTS.values() if "couleur" in q[1]]
