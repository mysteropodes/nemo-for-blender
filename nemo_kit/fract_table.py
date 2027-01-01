"""La table des effets de la famille « Fractales » : mêmes colonnes que fx_table.py, rangées par groupes à replier. Un même bloc de réglages (la vue, les couleurs) sert à tous.
Leur calcul est dans fract_ensembles.py, fract_figures.py, fract_cercles.py, fract_3d.py et fract_bruit.py ; les outils communs dans fract_noeuds.py."""
C, F = "couleur", "nombre"                              # les mêmes genres que dans fx_table, qui lit cette table
FAMILLE = "Fractales"
PALETTES = ("Mes couleurs", "Bleu et or", "Braise", "Océan", "Aurore", "Arc-en-ciel", "Or", "Pastel", "Glace", "Noir et blanc")
NON_OUI = ("Non", "Oui")
RELIEF = ("À plat", "En relief", "Un fil au bord")


def pct(key, name, v, top=100, low=0):
    return (key, name, F, v, low, top)


def vue(g, *visee, zoom=0, ouvert=True):
    """La fenêtre sur la fractale. Zoom : chaque cran double la taille, pour qu'un zoom animé avance à vitesse égale"""
    return (g, "Vue", ouvert, [("zoom", "Zoom (×2)", F, zoom, -10, 30), *visee, ("rot", "Rotation", F, 0, None, None), ("x", "Centre X", F, 0, None, None), ("y", "Centre Y", F, 0, None, None)])


def teintes(g, palette, *plus, densite=100, libre=((.02, .03, .16, 1), (.05, .45, .9, 1), (1, .95, .8, 1), (1, .3, .05, 1))):
    return (g, "Couleurs", True, [("palette", "Palette", F, palette, 0, len(PALETTES) - 1), *((k, f"Couleur {n}", C, c) for n, (k, c) in enumerate(zip("abcd", libre), 1)), pct("densite", "Cycles", densite, None),
                                  ("evolution", "Décalage", F, 0, None, None), ("vitesse", "Vitesse", F, 0, None, None), *plus])


def rendu(g, *plus, opacite=True):
    return (g, "Lumière et trait", True, [("relief", "Aspect", F, 0, 0, 2), pct("bosse", "Force du relief", 100, 400), ("lumiere", "Direction de la lumière", F, -45, None, None), ("epais", "Largeur du fil", F, 2, .1, 200), ("fil", "Couleur du fil", C, (1, 1, 1, 1)), *plus,
                                          *([pct("opacite", "Opacité", 100)] if opacite else [])])


POINT = (("re", "Point visé X", F, -.6, None, None), ("im", "Point visé Y", F, 0, None, None))
LIEUX = (("La fractale entière", None), ("Choisir le point", None), ("Hippocampes", (-.743643887, .131825904)), ("Éléphants", (.2753368772, .0067597214)), ("Double spirale", (-.775683768, .1364673683)), ("Petite copie", (-1.768778833, .001738996)), ("Foudre", (-.1750287274, 1.0543257927)), ("Étoile", (-.1010963638, .9562865108)))
# ce qui met chaque formule au milieu de la vue
MILIEUX = ((-.6, 0), (-.4, -.45), (-.25, 0), (-.4, 0), (-.3, -.3), (-.5, 0), (-.3, 0), (1, 0), (0, 0), (1.2, 0))
GRAINES = (("Choisir la constante", None), ("Galaxie", (-.8, .156)), ("Lapin", (-.1226, .7449)), ("Dendrite", (0, 1)), ("Dragon", (-.7269, .1889)), ("Spirales", (.285, .01)), ("Coraux", (-.4, .6)), ("Îles", (.355, .355)))
SUITES = ("AB", "AAB", "ABB", "AABB", "AABAB", "BBBBBBAAAAAA")
FIGURES = ("Triangle de Sierpinski", "Pentagones", "Flocon d'hexagones", "Croix", "Poussière de Cantor", "Tapis de Sierpinski", "Flocon de Koch", "Arbre", "Polygones au choix")
SOLIDES = ("Bulbe de Mandelbrot", "Boîte de Mandelbrot", "Éponge de Menger", "Pyramide de Sierpinski", "Julia en volume", "Temple")
BRUITS = ("Doux", "Turbulent", "Crêtes", "Billes", "Nuages", "Marbre", "Fils", "Roche", "Terrasses", "Cellules")
MELANGES = ("Remplacer", "Ajouter", "Multiplier", "Écran", "Incrustation", "Lumière douce", "Transparence du calque")

TOUT = {
    "fractale": ("Mandelbrot et Julia", [
        ("fracforme", "Forme", True, [("formule", "Formule", F, 0, 0, 9), ("julia", "Dessin", F, 0, 0, 1), ("graines", "Forme de Julia", F, 1, 0, len(GRAINES) - 1), ("cr", "Constante X", F, -.8, None, None), ("ci", "Constante Y", F, .156, None, None), pct("danse", "Balade", 0, 400), ("dvite", "Vitesse balade", F, 100, None, None),
                                      ("degre", "Puissance", F, 0, 0, 6), ("expo", "Puissance libre", F, 2.5, 1.1, 12), pct("memoire", "Mémoire", -50, 200, -200), ("finesse", "Détail au bord", F, 1, 0, 3)]),
        vue("fracvue", ("lieu", "Lieu", F, 0, 0, len(LIEUX) - 1), *POINT),
        teintes("fracteinte", 1, ("couleurs", "Coloriage", F, 0, 0, 5), ("dedans", "Intérieur", C, (0, 0, 0, 1)), pct("motif", "Motif intérieur", 0, 200), pct("trou", "Intérieur vide", 0)),
        rendu("fraclum")]),
    "newton": ("Fractale de Newton", [
        ("newforme", "Forme", True, [("degre", "Nombre de racines", F, 3, 2, 12), pct("pas", "Longueur des pas", 100, 190, 10), ("nx", "Dérive X", F, 0, None, None), ("ny", "Dérive Y", F, 0, None, None), ("finesse", "Détail au bord", F, 1, 0, 2)]),
        vue("newvue", ("re", "Point visé X", F, 0, None, None), ("im", "Point visé Y", F, 0, None, None)),
        teintes("newteinte", 4, pct("ombre", "Ombre des bords", 70, 200)),
        rendu("newlum")]),
    "lyapunov": ("Fractale de Lyapounov", [
        ("lyaforme", "Forme", True, [("suite", "Motif A-B", F, 5, 0, len(SUITES) - 1), pct("depart", "Valeur de départ", 50), ("finesse", "Détail au bord", F, 1, 0, 2)]),
        vue("lyavue", ("re", "Point visé X", F, 2.95, None, None), ("im", "Point visé Y", F, 3.7, None, None)),
        teintes("lyateinte", 6, ("chaos", "Couleur du chaos", C, (.004, .012, .07, 1)), pct("trou", "Chaos transparent", 0)),
        rendu("lyalum")]),
    "fracgeo": ("Fractale géométrique", [
        ("geoforme", "Forme", True, [("figure", "Figure", F, 0, 0, len(FIGURES) - 1), ("etapes", "Étapes", F, 5, 0, 10), ("branches", "Côtés", F, 5, 3, 12), ("echelle", "Réduction", F, 2.6, 1.2, 6), ("coeur", "Copie au milieu", F, 0, 0, 1), ("angle", "Angle par étape", F, 0, None, None),
                                     ("ouvre", "Écartement", F, 32, 0, 180), pct("rameau", "Branches", 72, 95, 20), pct("balance", "Balancement", 0, 200), ("bvite", "Rythme", F, 100, None, None)]),
        ("geovue", "Vue", True, [("taille", "Taille", F, 400, 1, None), ("zoom", "Zoom (×2)", F, 0, -10, 12), ("rot", "Rotation", F, 0, None, None), ("x", "Centre X", F, 0, None, None), ("y", "Centre Y", F, 0, None, None)]),
        teintes("geoteinte", 4, ("papier", "Teinte du fond", C, (.006, .008, .025, 1)), pct("fond", "Présence du fond", 100)),
        ("geolum", "Lumière et trait", True, [("trait", "Dessin", F, 0, 0, 2), ("epais", "Épaisseur du trait", F, 3, .1, 200), pct("halo", "Halo", 0, 400), pct("opacite", "Opacité", 100)])]),
    "apollon": ("Fractale de cercles", [
        ("apoforme", "Forme", True, [("figure", "Figure", F, 0, 0, 2), ("force", "Serrage", F, 1.55, .3, 2), ("coupe", "Coupe", F, 20, None, None), ("cvite", "Vitesse coupe", F, 0, None, None), ("kx", "Pli X", F, .8, 0, 2), ("ky", "Pli Y", F, .6, 0, 2), ("finesse", "Détail au bord", F, 1, 0, 2)]),
        vue("apovue", ("re", "Point visé X", F, 0, None, None), ("im", "Point visé Y", F, 0, None, None)),
        teintes("apoteinte", 1, ("papier", "Teinte du fond", C, (.004, .006, .02, 1)), pct("fond", "Présence du fond", 100)),
        ("apolum", "Lumière et trait", True, [("epais", "Épaisseur du trait", F, 1.5, 0, 200), ("fil", "Couleur du trait", C, (.01, .01, .03, 1)), pct("eclat", "Brillance", 100, 400), pct("opacite", "Opacité", 100)])]),
    "frac3d": ("Fractale en volume", [
        ("volforme", "Forme", True, [("figure", "Figure", F, 0, 0, len(SOLIDES) - 1), ("expo", "Puissance", F, 8, 2, 16), ("echelle", "Échelle du pli", F, 2.2, 1.1, 4), ("etapes", "Étapes", F, 5, 0, 8), ("pli", "Torsion du pli", F, 0, None, None), ("coupe", "Coupe", F, 0, None, None), ("cvite", "Métamorphose", F, 0, None, None), ("finesse", "Finesse", F, 1, 0, 2)]),
        ("volvue", "Vue", True, [("taille", "Taille", F, 420, 1, None), ("zoom", "Zoom (×2)", F, 0, -6, 12), ("tourne", "Tourner autour", F, 35, None, None), ("incline", "Vue de dessus", F, 25, None, None), ("rot", "Pencher", F, 0, None, None), ("tvite", "Tours par minute", F, 0, None, None), pct("perspective", "Perspective", 60, 150), ("x", "Centre X", F, 0, None, None), ("y", "Centre Y", F, 0, None, None)]),
        teintes("volteinte", 4, ("papier", "Teinte du fond", C, (.006, .008, .02, 1)), pct("fond", "Présence du fond", 100), densite=100),
        ("vollum", "Lumière", True, [("lumiere", "Direction de la lumière", F, -40, None, None), ("haut", "Hauteur de la lumière", F, 45, -90, 90), pct("force", "Intensité", 100, 400), pct("creux", "Ombre des creux", 80, 200), pct("reflet", "Reflets", 40, 300), pct("halo", "Halo", 30, 400), ("chalo", "Couleur du halo", C, (.3, .5, 1, 1)), pct("opacite", "Opacité", 100)])]),
    "bruit": ("Bruit fractal complet", [
        ("bruforme", "Forme", True, [("genre", "Type", F, 4, 0, len(BRUITS) - 1), ("blocs", "Grain", F, 0, 0, 1), pct("con", "Contraste", 100, None), pct("lum", "Luminosité", 0, 200, -200), ("inverse", "Inverser", F, 0, 0, 1), ("sortie", "Ce qui dépasse", F, 0, 0, 2), pct("force", "Force du type", 100, 400)]),
        ("bruvue", "Vue", True, [("taille", "Taille", F, 300, 1, None), pct("l", "Étirer X", 100, None, 1), pct("h", "Étirer Y", 100, None, 1), ("rot", "Rotation", F, 0, None, None), ("x", "Décalage X", F, 0, None, None), ("y", "Décalage Y", F, 0, None, None), ("defile", "Défilement X", F, 0, None, None), ("monte", "Défilement Y", F, 0, None, None)]),
        ("brusous", "Sous-détails", False, [("etapes", "Complexité", F, 6, 1, 10), pct("sforce", "Influence", 55, 100), pct("staille", "Taille / niveau", 50, 100, 10), ("srot", "Angle / niveau", F, 30, None, None), ("sx", "Glisse X", F, 0, None, None), ("sy", "Glisse Y", F, 0, None, None)]),
        ("bruvie", "Évolution", True, [("evolution", "Évolution", F, 0, None, None), ("vitesse", "Vitesse", F, 0, None, None), ("boucle", "Boucle (secondes)", F, 0, 0, None), ("graine", "Hasard du dessin", F, 0, 0, None)]),
        ("bruteinte", "Couleurs", True, [("palette", "Palette", F, 9, 0, len(PALETTES) - 1), *((k, f"Couleur {n}", C, c) for n, (k, c) in enumerate(zip("abcd", ((.01, .015, .08, 1), (.05, .3, .75, 1), (.9, .5, .45, 1), (1, .95, .8, 1))), 1)), ("melange", "Mélange", F, 0, 0, len(MELANGES) - 1), pct("opacite", "Opacité", 100)])]),
}
FX = {k: (nom, FAMILLE, "FI", [q for g in G for q in g[3]]) for k, (nom, G) in TOUT.items()}
GROUPS = {k: G for k, (_n, G) in TOUT.items()}
KINDS = frozenset(FX)
FINESSES = {"fractale": (64, 128, 256, 512), "newton": (16, 32, 64), "lyapunov": (60, 120, 240), "apollon": (6, 10, 16), "frac3d": (40, 72, 120)}
LISTES = {
    "fractale": {"formule": ("Mandelbrot", "Bateau en feu", "Tricorne", "Celtique", "Buffle", "Perpendiculaire", "Phénix", "Lambda", "Sinus", "Aimant"), "julia": ("La carte entière", "Une forme de Julia"), "graines": tuple(n for n, _c in GRAINES), "lieu": tuple(n for n, _c in LIEUX), "degre": ("2", "3", "4", "5", "6", "8", "Libre"),
                 "finesse": ("Rapide", "Normal", "Précis", "Très fin"), "couleurs": ("Bandes douces", "Soie", "Croix", "Anneaux", "Perles", "L'image du calque"), "relief": RELIEF},
    "newton": {"finesse": ("Rapide", "Normal", "Précis"), "relief": RELIEF},
    "lyapunov": {"suite": SUITES, "finesse": ("Rapide", "Normal", "Précis"), "relief": RELIEF},
    "fracgeo": {"figure": FIGURES, "coeur": NON_OUI, "trait": ("Plein", "Trait", "Plein et trait")},
    "apollon": {"figure": ("Bulles d'Apollonius", "Dentelle", "Nébuleuse"), "finesse": ("Rapide", "Normal", "Précis")},
    "frac3d": {"figure": SOLIDES, "finesse": ("Rapide", "Normale", "Fine")},
    "bruit": {"genre": BRUITS, "blocs": ("Doux", "En carrés"), "inverse": NON_OUI, "sortie": ("Couper", "En miroir", "En boucle"), "melange": MELANGES},
}
for k_ in KINDS:
    LISTES[k_]["palette"] = PALETTES
CHOICE = {(k, q): v for k, L in LISTES.items() for q, v in L.items()}
# familles des réglages dont le nom ne suffit pas (fx_unites.py)
UNITES = {(k, q): f for f, rows in {
    "q": "fractale.danse fractale.dvite fractale.densite fractale.vitesse fractale.motif fractale.bosse newton.pas newton.densite newton.vitesse newton.ombre newton.bosse lyapunov.densite lyapunov.vitesse lyapunov.bosse fracgeo.densite fracgeo.vitesse fracgeo.balance fracgeo.bvite fracgeo.halo apollon.cvite apollon.densite apollon.vitesse apollon.eclat "
         "frac3d.cvite frac3d.densite frac3d.vitesse frac3d.force frac3d.creux frac3d.reflet frac3d.halo frac3d.perspective bruit.con bruit.force bruit.l bruit.h bruit.vitesse",
    "d": "fractale.memoire bruit.lum",
    "a": "fracgeo.ouvre apollon.coupe frac3d.pli frac3d.coupe frac3d.incline frac3d.haut bruit.srot",
    "x": "bruit.sx bruit.sy bruit.defile bruit.monte",
    "": "fractale.zoom fracgeo.etapes lyapunov.suite"}.items() for k, q in (r.split(".") for r in rows.split())}
TITLES = {"fractale": ("Mandelbrot and Julia", "Fractal", "ADBE Fractal", "Mandelbrot", "Julia"), "newton": ("Newton Fractal",), "lyapunov": ("Lyapunov Fractal",), "fracgeo": ("Geometric Fractal", "Sierpinski"), "apollon": ("Circle Fractal", "Apollonian Gasket"), "frac3d": ("3D Fractal", "Mandelbulb"),
          "bruit": ("Full Fractal Noise", "Turbulent Noise", "ADBE Turbulent Noise")}
WORDS = {("bruit", "con"): ("Contrast",), ("bruit", "lum"): ("Brightness",), ("bruit", "evolution"): ("Evolution",), ("bruit", "etapes"): ("Complexity",), ("bruit", "opacite"): ("Opacity",), ("fractale", "zoom"): ("Magnification",)}
FIND = {"fractale": "Fractal, Mandelbrot, Julia, Burning Ship, Tricorn, Celtic, Phoenix, Multibrot, zoom infini, mathématiques, psychédélique, spirale, hippocampe, fond", "newton": "Newton, racines, bassins, mathématiques, fractale, fractal, dentelle", "lyapunov": "Lyapunov, zircon, chaos, mathématiques, fractale, fractal, métal",
        "fracgeo": "Sierpinski, Koch, flocon, Vicsek, Cantor, Pythagore, arbre, triangle, tapis, snowflake, tree, carpet, fractale, fractal, neige, motif", "apollon": "Apollonius, Apollonian, Kali, bulles, cercles, inversion, nébuleuse, nebula, espace, dentelle, fractale, fractal",
        "frac3d": "Mandelbulb, Mandelbox, Menger, Julia 3D, quaternion, raymarching, 3D, volume, éponge, sponge, science-fiction, temple, fractale, fractal", "bruit": "Fractal Noise, Turbulent Noise, bruit, nuage, fumée, brouillard, marbre, turbulence, texture, grunge, cloud, smoke, fractale"}


def _sans(kind, g):
    """Les réglages qui ne servent à rien pour l'instant. g(réglage) → sa valeur"""
    n = lambda k: int(g(k))
    out = set("abcd") if n("palette") else set()
    if "relief" in LISTES[kind]:
        out |= {0: {"bosse", "lumiere", "epais", "fil"}, 1: {"epais", "fil"}, 2: {"bosse", "lumiere"}}[n("relief")]
    if kind == "fractale":
        f, j = n("formule"), n("julia")
        out |= (set() if n("lieu") == 1 else {"re", "im"}) | (set() if j else {"graines", "danse", "dvite", "cr", "ci"})
        out |= ({"cr", "ci"} if not f and n("graines") else set()) | ({"graines"} if f else set()) | ({"dvite"} if not g("danse") else set())
        out |= (set() if f == 6 else {"memoire"}) | ({"degre", "expo"} if f > 6 else set()) | (set() if n("degre") == 6 else {"expo"})
    if kind == "fracgeo":
        f = n("figure")
        out |= (set() if f == 8 else {"branches", "echelle", "coeur"}) | (set() if f == 7 else {"ouvre", "rameau", "balance", "bvite"}) | ({"angle"} if f == 7 else set()) | ({"bvite"} if not g("balance") else set()) | (set() if n("trait") else {"epais"})
    if kind == "apollon":
        out |= {"kx", "ky"} if not n("figure") else {"force", "epais", "fil"}
    if kind == "frac3d":
        f = n("figure")
        out |= (set() if f == 0 else {"expo"}) | (set() if f in (1, 5) else {"echelle"})
    if kind == "bruit":
        out |= {"force"} if n("genre") in (0, 3) else set()
    return out


class Table:
    """Ce que fx_groupes.py et fx_pile.py attendent d'un effet rangé par groupes"""

    def __init__(self, kind):
        self.KIND, self.GROUPS, self.PARAMS = kind, GROUPS[kind], FX[kind][3]

    def idle(self, key, g):
        return key in _sans(self.KIND, g)


TABLES = tuple(Table(k_) for k_ in FX)
