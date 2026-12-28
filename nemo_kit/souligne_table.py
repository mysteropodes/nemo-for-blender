"""L'effet Soulignement : un trait sous les mots, qui s'écarte des jambages. Ses réglages, rangés par groupes, ses listes et ses allures toutes prêtes.
Les mesures sont en parts de la taille du texte : un texte agrandi garde le même soulignement."""

C, F, S = "couleur", "nombre", "txt"                    # les mêmes genres que dans fx_table, qui lit cette table
KIND = "souligne"
PLEIN, POINTS, TIRETS, VAGUE = range(4)
CONTOURNE, DESSOUS, TRAVERSE = range(3)
BLEU = (.0, .23, 1, 1)

# (clé du groupe, titre, ouvert au départ, [(réglage, nom, genre, départ, mini, maxi)])
GROUPS = (
    ("smots", "Mots soulignés", True, [
        ("par", "À souligner", F, 0, 0, 2), ("lesquels", "Lesquels", S, "", None, None), ("mesure", "Largeur prise sur", F, 0, 0, 1)]),
    ("strait", "Trait du soulignement", True, [
        ("style", "Style", F, PLEIN, 0, 3), ("couleur", "Couleur", C, BLEU), ("opacite", "Opacité", F, 100, 0, 100), ("epais", "Épaisseur", F, 9, .1, 300), ("ecart", "Écart avec le texte", F, 10, -200, 200),
        ("rond", "Bouts arrondis", F, 100, 0, 100), ("debord", "Dépasse de chaque côté", F, 0, -100, 200), ("tiret", "Longueur des tirets", F, 28, 1, 500), ("vide", "Intervalle", F, 11, .5, 500),
        ("haut", "Creux des vagues", F, 14, 0, 200), ("onde", "Largeur des vagues", F, 55, 5, 500), ("plan", "Le trait passe", F, 0, 0, 1)]),
    ("sjamb", "Jambages (g, j, p, q, y)", True, [
        ("jamb", "À leur passage", F, CONTOURNE, 0, 2), ("marge", "Marge autour", F, 10, 0, 100), ("mini", "Plus petit morceau", F, 15, 0, 200)]),
    ("sanim", "Animation du soulignement", True, [
        ("fin", "Tracé jusqu'à", F, 100, 0, 100), ("debut", "Effacé jusqu'à", F, 0, 0, 100), ("suite", "Se dessinent", F, 0, 0, 2)]),
)
PARAMS = [q for _k, _t, _o, L in GROUPS for q in L]
START = {q[0]: q[3] for q in PARAMS}
LISTS = {"par": ("Du premier au dernier mot", "Chaque mot à part", "Des lettres"), "mesure": ("Le texte au repos", "Les lettres visibles"), "style": ("Plein", "Points", "Tirets", "Vague"), "plan": ("Derrière le texte", "Devant le texte"),
         "jamb": ("S'écarte des lettres", "Passe dessous", "Passe derrière"), "suite": ("Une ligne après l'autre", "Toutes les lignes ensemble", "Tous les morceaux ensemble")}

# clé : (nom, réglages). Une allure ne touche ni aux mots, ni à la couleur, ni à l'animation
LOOKS = {
    "fin": ("Mince", {"epais": 6, "ecart": 11, "marge": 8}),
    "simple": ("Plein", {}),
    "epais": ("Épais", {"epais": 16, "ecart": 18, "marge": 11, "mini": 20}),
    "points": ("Points", {"style": POINTS}),
    "tirets": ("Tirets", {"style": TIRETS}),
    "vague": ("Vague", {"style": VAGUE, "marge": 8}),
    "surligne": ("Surligné", {"epais": 96, "ecart": -74, "rond": 22, "debord": 9, "jamb": TRAVERSE}),
}
LOOK = ("style", "epais", "ecart", "rond", "debord", "tiret", "vide", "haut", "onde", "jamb", "marge", "mini", "plan")     # ce qu'une allure pose


def look(name):
    """{réglage : valeur} d'une allure"""
    return {k: float(LOOKS[name][1].get(k, START[k])) for k in LOOK}


def idle(key, g):
    """Réglage sans effet pour l'instant : caché. g(réglage) → sa valeur"""
    style = int(g("style"))
    if key == "rond":
        return style == POINTS
    if key == "tiret":
        return style != TIRETS
    if key == "vide":
        return style not in (POINTS, TIRETS)
    if key in {"haut", "onde"}:
        return style != VAGUE
    return key in {"marge", "mini"} and int(g("jamb")) != CONTOURNE
