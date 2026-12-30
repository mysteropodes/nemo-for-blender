"""La table de la pluie sur la vitre, à la suite de fx_table_088.py : mêmes colonnes. Son calcul est dans fx_pluie.py et fx_pluie_eau.py."""
F, C = "nombre", "couleur"

FX = {
    "pluie": ("Pluie sur la vitre", "Style", "IA", [
        ("quantite", "Quantité de gouttes", F, 60, 0, 100), ("taille", "Taille des gouttes", F, 26, 2, None), ("coulures", "Coulures", F, 45, 0, 100), ("nappe", "Eau étalée", F, 30, 0, 400), ("refraction", "Déformation de l'image", F, 100, 0, 400), ("reflets", "Ombre et reflet des gouttes", F, 60, 0, 200),
        ("incline", "Inclinaison de la vitre", F, 90, 0, 90), ("vent", "Vent de côté", F, 0, -300, 300), ("face", "Vent de face", F, 0, 0, 300), ("biais", "Vitre vue de biais", F, 0, -70, 70),
        ("buee", "Buée", F, 35, 0, 100), ("couleur", "Couleur de la buée", C, (.8, .87, .92, 1)), ("traces", "Traces d'essuyage", F, 50, 0, 100), ("flou", "Flou derrière la vitre", F, 8, 0, 200),
        ("essuie", "Passages d'essuie-glace par minute", F, 0, 0, 60), ("vitesse", "Vitesse", F, 100, None, None), ("evolution", "Évolution", F, 0, None, None), ("graine", "Hasard des gouttes", F, 1, 0, None)]),
}
TITLES = {"pluie": ("Rain on Glass", "Rainy Window")}
WORDS = {("pluie", "evolution"): ("Evolution",), ("pluie", "taille"): ("Size",)}
FIND = {"pluie": "Rain on glass, rainy window, windshield, windscreen, wiper, fog, condensation, pare-brise, fenêtre, voiture, gouttes, buée, ruissellement, averse, orage, essuie-glace"}
