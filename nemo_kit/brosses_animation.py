"""Les brosses de l'animation dessinée : les crayons du rough et du clean, les plumes et les feutres de l'encrage. Des réglages seulement ; le calcul du trait est dans brosse_trait.py, le grain dans brosse_mines.py.
Leur choix et leur comportement suivent des jeux de brosses libres : Aotz, fait pour le dessin animé, et ceux de MyPaint (THIRD_PARTY.md). Les réglages sont écrits pour ici."""

CRAYONS = {  # nom : ce qui change par rapport à la base
    "Crayon d'animation": {"image": "mine", "pression": 45, "voile": 60, "reponse": 15, "debut": 4, "fin": 8, "taille_var": 10, "opacite_var": 12, "grain": 25},
    "Crayon de rough": {"image": "mine_tendre", "pression": 35, "voile": 72, "reponse": 5, "debut": 3, "fin": 6, "taille_var": 16, "opacite_var": 25, "ecart": 4, "grain": 35},
    "Crayon de clean": {"image": "mine", "image_force": 70, "pression": 70, "voile": 25, "reponse": 25, "debut": 8, "fin": 14, "taille_var": 5, "grain": 50},
    "Crayon de construction": {"image": "mine_dure", "pression": 20, "voile": 80, "reponse": -10, "debut": 3, "fin": 5, "taille_var": 8, "opacite_var": 40, "grain": 60},
    "Esquisse à plusieurs traits": {"sorte": "HAIRS", "poils": 3, "seche": 8, "image": "mine", "ecart": 60, "grain": 90, "taille_var": 45, "opacite_var": 55, "pression": 30, "voile": 55, "debut": 5, "fin": 10},
    "Porte-mine": {"image": "mine", "image_force": 55, "pression": 8, "voile": 50, "reponse": 20, "debut": 1, "fin": 2, "taille_var": 6, "opacite_var": 10, "grain": 20},
    "Mine 6B": {"image": "mine_tendre", "pression": 75, "voile": 45, "reponse": 20, "debut": 4, "fin": 9, "taille_var": 18, "opacite_var": 10, "grain": 20},
    "Mine 4H": {"image": "mine_dure", "pression": 40, "voile": 85, "reponse": -25, "debut": 5, "fin": 10, "taille_var": 6, "opacite_var": 18, "grain": 30},
    "Crayon couché": {"image": "mine_couchee", "pression": 15, "voile": 85, "debut": 1, "fin": 2, "taille_var": 10, "opacite_var": 25, "grain": 40},
    "Crayon de couleur": {"image": "cire", "pression": 35, "voile": 50, "reponse": 10, "debut": 3, "fin": 5, "taille_var": 14, "opacite_var": 15, "grain": 22, "valeur": 6},
    "Crayon gras": {"image": "cire", "image_force": 92, "pression": 55, "voile": 12, "debut": 3, "fin": 4, "taille_var": 24, "ecart": 4, "grain": 16},
    "Fusain en bâton": {"image": "baton", "pression": 30, "voile": 60, "debut": 1, "fin": 3, "taille_var": 22, "opacite_var": 25, "grain": 40}}
ENCRES = {
    "Plume G": {"pression": 100, "reponse": -35, "debut": 14, "fin": 26, "vitesse": 25, "taille_var": 4, "grain": 40},
    "Plume ronde": {"pression": 70, "reponse": 5, "debut": 10, "fin": 22, "vitesse": 12},
    "Plume sur papier à grain": {"image": "accroche", "pression": 90, "reponse": -15, "debut": 10, "fin": 22, "vitesse": 20, "taille_var": 12, "grain": 18},
    "Pinceau-feutre": {"image": "encre_seche", "pression": 95, "reponse": -10, "debut": 8, "fin": 30, "vitesse": 30, "taille_var": 8, "grain": 60},
    "Feutre fin": {"image": "accroche", "image_force": 40, "pression": 6, "debut": 1, "fin": 1, "taille_var": 5, "grain": 30}}
MODELES = {**CRAYONS, **ENCRES}
FAMILLES = {"Crayons d'animation": tuple(CRAYONS), "Encrage": tuple(ENCRES)}
