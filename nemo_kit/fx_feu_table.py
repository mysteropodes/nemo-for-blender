"""L'effet Feu : un vrai fluide, calculé une fois puis rejoué. Ses réglages, rangés par groupes, et ses listes.
Le calcul est dans fx_feu_fluide.py, ce qui brûle dans fx_feu_foyer.py, le dessin dans fx_feu.py, le relevé des réglages dans fx_feu_releve.py."""

C, F = "couleur", "nombre"                              # les mêmes genres que dans fx_table, qui lit cette table
KIND = "feu"
FOYER, CONTOUR, SURFACE = range(3)
DEVANT, DERRIERE, SEUL = range(3)
FINESSES = (384, 640, 960)                              # cases dans la hauteur de la compo

# (clé du groupe, titre, ouvert au départ, [(réglage, nom, genre, départ, mini, maxi)])
GROUPS = (
    ("fdepart", "Départ du feu", True, [
        ("source", "Ce qui brûle", F, FOYER, 0, 2), ("taille", "Taille du foyer", F, 100, 20, 500), ("x", "Foyer X", F, 0, None, None), ("y", "Foyer Y", F, 0, None, None), ("couche", "Le feu passe", F, DEVANT, 0, 2)]),
    ("fflamme", "Flammes", True, [
        ("intensite", "Intensité du feu", F, 100, 0, 200), ("vie", "Hauteur des flammes", F, 100, 15, 300), ("turbulence", "Remous", F, 100, 0, 300), ("vent", "Vent", F, 0, -400, 400)]),
    ("faspect", "Couleurs du feu", True, [
        ("couleur", "Bord de la flamme", C, (.6, .075, .016, 1)), ("couleur2", "Flamme", C, (1, .235, .03, 1)), ("couleur3", "Cœur de la flamme", C, (1, .4, .08, 1)), ("couleur4", "Cœur le plus chaud", C, (1, .717, .359, 1)),
        ("eclat", "Éclat des flammes", F, 100, 0, 400), ("halo", "Halo autour du feu", F, 100, 0, 400), ("opacite", "Opacité", F, 100, 0, 100)]),
    ("fbraise", "Fumée et braises", True, [
        ("fumee", "Fumée", F, 100, 0, 200), ("cfumee", "Couleur de la fumée", C, (.085, .048, .027, 1)), ("braises", "Braises", F, 60, 0, 100), ("btaille", "Taille des braises", F, 100, 10, 500), ("cbraise", "Couleur des braises", C, (1, .5, .176, 1))]),
    ("fcalcul", "Calcul du feu", False, [
        ("finesse", "Finesse du calcul", F, 1, 0, 2), ("avance", "Feu déjà pris depuis (secondes)", F, 2, 0, 10), ("graine", "Hasard du feu", F, 1, 0, 9999)]),
)
PARAMS = [q for _k, _t, _o, L in GROUPS for q in L]
START = {q[0]: q[3] for q in PARAMS}
LISTS = {"source": ("Un foyer", "Le contour du calque", "Toute la surface"), "couche": ("Devant le calque", "Derrière le calque", "À la place du calque"), "finesse": ("Rapide", "Normale", "Fine")}
BOUGE = ("intensite", "vie", "turbulence", "vent", "x", "y")     # relus à chaque image pendant le calcul : leurs clés comptent
FIXED = ("source", "taille", "finesse", "avance", "graine", "couche")   # sans clé : ils changent tout le calcul, ou le montage du calque

FX = {KIND: ("Feu", "Simulation", "FI", PARAMS)}
CHOICE = {(KIND, k): v for k, v in LISTS.items()}
STILL = {(KIND, k) for k in FIXED}
UNITES = {(KIND, k): f for f, L in (("q", "taille intensite vie turbulence eclat halo fumee btaille"), ("d", "vent"), ("p", "opacite braises"), ("x", "x y")) for k in L.split()}
COURTS = {(KIND, k): v for k, v in (("taille", "Taille"), ("eclat", "Éclat, flammes"), ("intensite", "Intensité"), ("vie", "Hauteur"), ("couleur", "Bord"), ("couleur2", "Milieu"), ("couleur3", "Cœur"), ("couleur4", "Plus chaud"), ("halo", "Halo"), ("cfumee", "Couleur, fumée"),
                                          ("btaille", "Taille, braises"), ("cbraise", "Couleur, braises"), ("finesse", "Finesse"), ("avance", "Déjà pris (s)"), ("graine", "Hasard"))}
TITLES = {KIND: ("Fire", "Fluid Fire")}
FIND = {KIND: "Fire, flame, burn, torch, smoke, embers, feu, flamme, brûler, incendie, torche, bougie, fumée, braises, fluide, simulation, texte en feu, logo en feu"}


def idle(key, g):
    """Réglage sans effet pour l'instant : caché. g(réglage) → sa valeur"""
    return key in {"x", "y"} and int(g("source")) != FOYER
