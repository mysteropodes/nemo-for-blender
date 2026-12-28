"""L'effet Écriture : un texte s'écrit tout seul, trait après trait, dans l'ordre où la main fait chaque lettre. Ses réglages et ses listes"""
F = "nombre"                                            # le même genre que dans fx_table, qui lit cette table
KIND = "ecrire"
LETTRES, MOTS, LIGNES, ENSEMBLE = range(4)
SANS, VUE, RENDU = range(3)

GROUPS = (("ecrit", "Écriture", True, [
    ("fin", "Écrit jusqu'à", F, 100, 0, 100), ("ordre", "S'écrivent", F, LETTRES, 0, 3), ("suite", "Chevauchement des lettres", F, 0, 0, 95), ("pause", "Temps entre deux traits", F, 12, 0, 300), ("doux", "Douceur de l'encre", F, 5, 0, 100),
    ("reperes", "Numéros et flèches", F, SANS, 0, 2)]),)
PARAMS = GROUPS[0][3]
START = {q[0]: q[3] for q in PARAMS}
LISTS = {"ordre": ("Une lettre après l'autre", "Tous les mots ensemble", "Toutes les lignes ensemble", "Toutes les lettres ensemble"), "reperes": ("Cachés", "Dans la vue seulement", "Dans la vue et au rendu")}
FIXED = ("ordre", "suite", "pause", "reperes")          # sans clé : ils changent la partition, pas une image
