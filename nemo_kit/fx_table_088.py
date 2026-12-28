"""La table des effets arrivés avec la 0.8.8, à la suite de fx_table_085.py : mêmes colonnes. Leur calcul est dans fx_noir.py."""
F = "nombre"
FX = {
    "sansnoir": ("Enlever le noir", "Masquage par transparence", "FI", [("total", "Force", F, 100, 0, 100), ("noir", "Noir retiré", F, 0, 0, 60)]),
}
TITLES = {"sansnoir": ("Unmult", "UnMult", "Remove Black")}
WORDS = {("sansnoir", "total"): ("Amount",), ("sansnoir", "noir"): ("Black Point", "Threshold")}
FIND = {"sansnoir": "Unmult, Remove Black, fond noir, feu, fumée, étincelles, explosion, reflet, transparence, alpha"}
