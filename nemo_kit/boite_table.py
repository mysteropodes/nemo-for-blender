"""L'effet Boîte : une boîte derrière un texte, ses lignes, ses mots ou ses lettres. Ses réglages, rangés par groupes, et ses listes. Les modèles sont dans boite_modeles.py"""

C, F, S = "couleur", "nombre", "txt"                    # les mêmes genres que dans fx_table, qui lit cette table
KIND = "boite"
OUI = ("Non", "Oui")

# (clé du groupe, titre, ouvert au départ, [(réglage, nom, genre, départ, mini, maxi)])
GROUPS = (
    ("bpar", "Découpage", True, [
        ("par", "Une boîte", F, 0, 0, 3), ("lesquels", "Lesquels", S, "", None, None), ("reunir", "Réunir les voisins", F, 0, 0, 1)]),
    ("btaille", "Taille et place", True, [
        ("mx", "Marge X", F, 28, None, None), ("my", "Marge Y", F, 16, None, None), ("dx", "Décalage X", F, 0, None, None), ("dy", "Décalage Y", F, 0, None, None),
        ("haut", "Hauteur prise sur", F, 0, 0, 3), ("mesure", "Largeur prise sur", F, 0, 0, 2), ("couvre", "Hauteur couverte", F, 100, 0, 200), ("cale", "Couvrir depuis", F, 0, 0, 2),
        ("lmin", "Largeur minimale", F, 0, 0, None), ("egal", "Toutes de même largeur", F, 0, 0, 1)]),
    ("bforme", "Forme de la boîte", True, [
        ("forme", "Forme", F, 0, 0, 12), ("rond", "Arrondi", F, 0, 0, None), ("coins", "Coins concernés", F, 0, 0, 5),
        ("pointe", "Taille de la pointe", F, 24, 0, None), ("cote", "Côté de la pointe", F, 1, 0, 3), ("place", "Place de la pointe", F, 25, 0, 100),
        ("incline", "Inclinaison", F, 0, -80, 80), ("rot", "Rotation", F, 0, None, None), ("hrot", "Rotation au hasard", F, 0, 0, 180), ("hpos", "Place au hasard", F, 0, 0, None)]),
    ("bfond", "Fond", True, [
        ("couleur", "Couleur du fond", C, (.9, .12, .12, 1)), ("opacite", "Opacité du fond", F, 100, 0, 100), ("grad", "Deux couleurs", F, 0, 0, 4), ("couleur2", "Deuxième couleur", C, (1, .55, .1, 1)), ("gangle", "Angle du dégradé", F, 90, None, None)]),
    ("btrait", "Trait", False, [
        ("trait", "Épaisseur du trait", F, 0, 0, 500), ("tcouleur", "Couleur du trait", C, (1, 1, 1, 1)), ("topa", "Opacité du trait", F, 100, 0, 100), ("tou", "Où le tracer", F, 0, 0, 7), ("tlong", "Longueur des bouts", F, 30, 0, None),
        ("tecart", "Écart avec la boîte", F, 0, None, None), ("tdeb", "Début du trait", F, 0, 0, 100), ("tfin", "Fin du trait", F, 100, 0, 100), ("tbout", "Bouts et angles", F, 0, 0, 1),
        ("tiret", "Tirets", F, 0, 0, None), ("vide", "Intervalle", F, 0, 0, None), ("tdecal", "Décalage des tirets", F, 0, None, None)]),
    ("bombre", "Ombre de la boîte", False, [
        ("oopa", "Opacité de l'ombre", F, 0, 0, 100), ("ocouleur", "Couleur de l'ombre", C, (0, 0, 0, 1)), ("ox", "Ombre X", F, 10, None, None), ("oy", "Ombre Y", F, 10, None, None), ("oflou", "Flou de l'ombre", F, 0, 0, 500)]),
    ("bmain", "Fait main", False, [
        ("main", "Dessinée à la main", F, 0, 0, 1), ("tremb", "Tremblé", F, 6, 0, None), ("trembt", "Taille du tremblé", F, 60, 2, None), ("trembi", "Dessins par seconde", F, 8, 0, 60)]),
    ("banim", "Animation de la boîte", True, [
        ("ouvre", "Ouverture", F, 100, 0, 100), ("entree", "Façon d'arriver", F, 0, 0, 10), ("ferme", "Fermeture", F, 0, 0, 100), ("sortie", "Façon de partir", F, 0, 0, 10),
        ("casc", "L'une après l'autre", F, 0, 0, 100), ("ordre", "Ordre", F, 0, 0, 4), ("doux", "Douceur", F, 0, 0, 100), ("depasse", "Dépassement", F, 0, 0, 200)]),
    ("bcache", "Texte et boîte", False, [
        ("cache", "Le texte", F, 0, 0, 4), ("lcouleur", "Couleur dans la boîte", C, (1, 1, 1, 1)), ("plan", "La boîte passe", F, 0, 0, 1), ("graine", "Hasard", F, 1, 0, None)]),
)
PARAMS = [q for _k, _t, _o, L in GROUPS for q in L]
START = {q[0]: q[3] for q in PARAMS}

FORMES = ("Rectangle", "Pilule", "Ellipse", "Rond", "Coins coupés", "Coins creusés", "Étiquette", "Flèche", "Ruban", "Bulle", "Coup de pinceau", "Éclat", "Nuage")
RECT, PILULE, ELLIPSE, ROND, COUPE, CREUX, ETIQUETTE, FLECHE, RUBAN, BULLE, PINCEAU, ECLAT, NUAGE = range(13)
FACONS = ("De gauche à droite", "De droite à gauche", "Depuis le milieu", "De bas en haut", "De haut en bas", "En hauteur, depuis le milieu", "Grandit", "En fondu", "En dessinant le trait", "Grandit en tournant", "Glisse en montant")
LISTS = {"par": ("Pour tout le texte", "Par ligne", "Par mot", "Par lettre"), "reunir": OUI, "haut": ("Les capitales", "Les minuscules", "Toute la police", "Les lettres réelles"),
         "mesure": ("Le texte au repos", "Les lettres visibles", "Les lettres qui bougent"), "cale": ("Le bas", "Le milieu", "Le haut"), "egal": OUI,
         "forme": FORMES, "coins": ("Tous", "Ceux du haut", "Ceux du bas", "Ceux de gauche", "Ceux de droite", "Un sur deux"), "cote": ("En haut", "À droite", "En bas", "À gauche"),
         "grad": ("Non", "Dégradé dans la boîte", "D'une boîte à l'autre", "Une boîte sur deux", "Au hasard"),
         "tou": ("Tout autour", "En dessous", "Au-dessus", "Dessus et dessous", "À gauche", "À gauche et à droite", "Les quatre coins", "En crochets"), "tbout": ("Ronds", "Droits"),
         "main": OUI, "entree": FACONS, "sortie": FACONS, "ordre": ("Depuis le début", "Depuis la fin", "Depuis le milieu", "Depuis les bords", "Au hasard"),
         "cache": ("Reste entier", "Ne se voit que dans la boîte", "Troue la boîte", "Change de couleur dedans", "Se découvre au passage"), "plan": ("Derrière le texte", "Devant le texte")}
PAR = ("", "ligne", "mot", "lettre")                    # ce que comptent les boîtes


def idle(key, g):
    """Réglage sans effet pour l'instant : caché. g(réglage) → sa valeur"""
    n = lambda k: int(g(k))
    f = n("forme")
    if key in {"lesquels", "reunir"}:
        return n("par") == 0 or key == "reunir" and n("par") == 1
    if key == "mesure":
        return False
    if key == "egal":
        return n("par") == 0
    if key == "cale":
        return g("couvre") == 100
    if key in {"rond", "coins"}:
        return f in (PILULE, ELLIPSE, ROND, PINCEAU, ECLAT, NUAGE) or key == "coins" and not g("rond")
    if key in {"pointe", "cote", "place"}:
        return f not in {"pointe": (ETIQUETTE, FLECHE, RUBAN, BULLE, PINCEAU, ECLAT, NUAGE), "cote": (ETIQUETTE, BULLE), "place": (BULLE,)}[key]
    if key in {"couleur", "grad"}:
        return not g("opacite")
    if key in {"couleur2", "gangle"}:
        return not g("opacite") or n("grad") == 0 or key == "gangle" and n("grad") != 1
    if key in {"tcouleur", "topa", "tou", "tlong", "tecart", "tdeb", "tfin", "tbout", "tiret", "vide", "tdecal"}:
        return not g("trait") or key == "tlong" and n("tou") < 6 or key in {"vide", "tdecal"} and not g("tiret")
    if key in {"ocouleur", "ox", "oy", "oflou"}:
        return not g("oopa")
    if key in {"tremb", "trembt", "trembi"}:
        return not n("main")
    if key == "sortie":
        return not g("ferme")
    if key in {"casc", "ordre"}:
        return n("par") == 0 or key == "ordre" and not g("casc")
    if key == "lcouleur":
        return n("cache") != 3
    if key == "graine":
        return not (g("hrot") or g("hpos") or n("main") or n("grad") == 4 or n("ordre") == 4 and g("casc") or f in (PINCEAU,))
    return False
