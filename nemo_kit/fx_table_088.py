"""La table des effets arrivés avec la 0.8.8, à la suite de fx_table_085.py : mêmes colonnes. Leur calcul est dans fx_noir.py et curseur_frappe.py."""
F, C = "nombre", "couleur"
FX = {
    "sansnoir": ("Enlever le noir", "Masquage par transparence", "FI", [("total", "Force", F, 100, 0, 100), ("noir", "Noir retiré", F, 0, 0, 60)]),
    "frappe": ("Curseur de frappe", "Texte", "F", [("forme", "Forme du curseur", F, 0, 0, 2), ("epais", "Épaisseur", F, 7, 0, 100), ("haut", "Hauteur", F, 100, 0, 300), ("ecart", "Écart avec le texte", F, 4, None, None), ("rythme", "Clignotements par seconde", F, 1, 0, 12),
                                                    ("opacite", "Opacité", F, 100, 0, 100), ("part", "Part de sa couleur", F, 0, 0, 100), ("couleur", "Couleur", C, (1, .35, .05, 1))]),
}
TITLES = {"sansnoir": ("Unmult", "UnMult", "Remove Black")}
CHOICE = {("frappe", "forme"): ("Barre", "Trait du dessous", "Bloc")}
WORDS = {("sansnoir", "total"): ("Amount",), ("sansnoir", "noir"): ("Black Point", "Threshold")}
FIND = {"sansnoir": "Unmult, Remove Black, fond noir, feu, fumée, étincelles, explosion, reflet, transparence, alpha",
        "frappe": "Typewriter cursor, caret, curseur clignotant, machine à écrire, barre de saisie, terminal, invite, saisie, taper un texte"}
