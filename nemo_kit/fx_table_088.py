"""La table des effets arrivés avec la 0.8.8, à la suite de fx_table_085.py : mêmes colonnes. Leur calcul est dans fx_noir.py, fx_encre.py et curseur_frappe.py."""
F, C = "nombre", "couleur"
PAPIER = (.86, .85, .8, 1)
REDESSIN = [("tenue", "Images par dessin", F, 0, 0, 100), ("graine", "Hasard du dessin", F, 0, 0, None), ("melange", "Mélange d'origine", F, 0, 0, 100)]      # 0 image par dessin : il ne bouge pas


def BORD(epais):
    return [("contour", "Épaisseur du contour", F, epais, 0, 100), ("details", "Détails du contour", F, 15, 0, 100)]


FX = {
    "sansnoir": ("Enlever le noir", "Masquage par transparence", "FI", [("total", "Force", F, 100, 0, 100), ("noir", "Noir retiré", F, 0, 0, 60)]),
    "frappe": ("Curseur de frappe", "Texte", "F", [("forme", "Forme du curseur", F, 0, 0, 2), ("epais", "Épaisseur", F, 7, 0, 100), ("haut", "Hauteur", F, 100, 0, 300), ("ecart", "Écart avec le texte", F, 4, None, None), ("rythme", "Clignotements par seconde", F, 1, 0, 12),
                                                    ("opacite", "Opacité", F, 100, 0, 100), ("part", "Part de sa couleur", F, 0, 0, 100), ("couleur", "Couleur", C, (1, .35, .05, 1))]),
    "croise": ("Hachures croisées", "Style", "FIA", [("encre", "Couleur de l'encre", C, (.03, .05, .085, 1)), ("papier", "Couleur du papier", C, PAPIER), ("fond", "Opacité du papier", F, 100, 0, 100), ("taille", "Écart des traits", F, 11, 2, None), ("epais", "Épaisseur des traits", F, 100, 0, 300), ("angle", "Angle", F, -33, None, None),
                                                      ("contraste", "Contraste", F, 0, -100, 200), ("lum", "Luminosité", F, 0, -100, 100), ("ondule", "Vagues des traits", F, 100, 0, 400), ("relief", "Suivre le relief", F, 60, 0, 300), *BORD(3), *REDESSIN]),
    "craie": ("Craie", "Style", "FIA", [("encre", "Couleur de la craie", C, (.045, .075, .33, 1)), ("papier", "Couleur du papier", C, PAPIER), ("fond", "Opacité du papier", F, 100, 0, 100), ("taille", "Taille du grain", F, 3, .5, None), ("traits", "Passages de la craie", F, 100, 0, 300), ("angle", "Angle", F, 32, None, None),
                                        ("contraste", "Contraste", F, 0, -100, 200), ("lum", "Luminosité", F, 0, -100, 100), *BORD(8), *REDESSIN]),
}
TITLES = {"croise": ("Cross Hatching", "Engraving"), "craie": ("Chalk", "Chalk & Charcoal"), "sansnoir": ("Unmult", "UnMult", "Remove Black")}
CHOICE = {("frappe", "forme"): ("Barre", "Trait du dessous", "Bloc")}
WORDS = {("sansnoir", "total"): ("Amount",), ("sansnoir", "noir"): ("Black Point", "Threshold")}
FIND = {"croise": "Cross hatching, engraving, gravure, hachure, plume, encre, dessin, croquis, carnet, stylo, eau-forte, traits croisés", "craie": "Chalk, pastel, crayon gras, fusain, charcoal, tableau noir, papier, grain, enfantin, école, dessin",
        "sansnoir": "Unmult, Remove Black, fond noir, feu, fumée, étincelles, explosion, reflet, transparence, alpha",
        "frappe": "Typewriter cursor, caret, curseur clignotant, machine à écrire, barre de saisie, terminal, invite, saisie, taper un texte"}
