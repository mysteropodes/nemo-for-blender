"""La table des effets arrivés avec la 0.8.5, à la suite de fx_table_plus.py : mêmes colonnes. Leur calcul est dans fx_palette.py, fx_trames.py, fx_motifs.py, fx_remue.py et fx_cassette.py."""
C, F = "couleur", "nombre"
W, K = (1, 1, 1, 1), (0, 0, 0, 1)
CENTRE = [("x", "Centre X", F, 0, None, None), ("y", "Centre Y", F, 0, None, None)]
VIE = [("vitesse", "Vitesse", F, 100, None, None), ("evolution", "Évolution", F, 0, None, None)]
OPACITE = ("opacite", "Opacité", F, 100, 0, 100)
ORIGINE = ("melange", "Mélange d'origine", F, 0, 0, 100)


def part(key, name, v):
    """Ce qu'une couche prend à une autre, en %"""
    return (key, name, F, v, -200, 200)


FX = {
    # couleur
    "mixer": ("Mélangeur de couches", "Canal", "FIA", [part("rr", "Rouge : part du rouge", 100), part("rv", "Rouge : part du vert", 0), part("rb", "Rouge : part du bleu", 0), part("vr", "Vert : part du rouge", 0), part("vv", "Vert : part du vert", 100), part("vb", "Vert : part du bleu", 0),
                                                       part("br", "Bleu : part du rouge", 0), part("bv", "Bleu : part du vert", 0), part("bb", "Bleu : part du bleu", 100)]),
    "palette": ("Couleurs en cycle", "Correction colorimétrique", "FIA", [("c1", "Couleur 1", C, (.02, .01, .12, 1)), ("c2", "Couleur 2", C, (.35, .02, .4, 1)), ("c3", "Couleur 3", C, (1, .12, .12, 1)), ("c4", "Couleur 4", C, (1, .55, .08, 1)), ("c5", "Couleur 5", C, (1, .95, .7, 1)),
                                                                          ("tours", "Répétitions", F, 1, .1, 20), ("phase", "Décalage du cycle", F, 0, None, None), ("net", "Fondu entre les couleurs", F, 100, 0, 100), ORIGINE]),
    # trames et écrans
    "trame": ("Trame d'impression", "Style", "FIA", [("encres", "Encres", F, 0, 0, 2), ("forme", "Forme des points", F, 0, 0, 2), ("taille", "Taille", F, 12, 2, None), ("angle", "Angle", F, 45, None, None), ("contraste", "Contraste", F, 0, -100, 100),
                                                     ("encre", "Couleur de l'encre", C, (.01, .01, .02, 1)), ("papier", "Couleur du papier", C, (1, .95, .86, 1)), ORIGINE]),
    "tramage": ("Pixels tramés", "Style", "FIA", [("encres", "Couleurs", F, 0, 0, 1), ("taille", "Taille des pixels", F, 5, 1, None), ("niveaux", "Niveaux", F, 2, 2, 16), ("lum", "Luminosité", F, 0, -100, 100), ("clair", "Couleur claire", C, (.75, .95, .35, 1)), ("sombre", "Couleur sombre", C, (.01, .06, .03, 1)), ORIGINE]),
    "ascii": ("Image en caractères", "Style", "FIA", [("jeu", "Caractères", F, 0, 0, 1), ("encres", "Couleurs", F, 0, 0, 1), ("taille", "Hauteur des caractères", F, 24, 8, None), ("couleur", "Couleur", C, (.1, 1, .25, 1)), ("fond", "Couleur du fond", C, K), ("inverse", "Où sont les pleins", F, 0, 0, 1), ORIGINE]),
    "crt": ("Écran cathodique", "Style", "FIA", [("ligne", "Écart des lignes", F, 6, 2, None), ("force", "Force des lignes", F, 60, 0, 100), ("masque", "Points de couleur", F, 40, 0, 100), ("bande", "Bande qui défile", F, 25, 0, 100), ("scintille", "Scintillement", F, 10, 0, 100), ("gain", "Lumière", F, 170, 0, 400), *VIE]),
    "vhs": ("Cassette vidéo", "Style", "A", [("bave", "Bavure des couleurs", F, 14, 0, 200), ("ondule", "Lignes qui ondulent", F, 3, 0, 200), ("bandes", "Bandes de neige", F, 60, 0, 100), ("bas", "Bas de l'image arraché", F, 60, 0, 100), ("neige", "Grain", F, 25, 0, 100), ("delave", "Couleurs passées", F, 30, 0, 100), *VIE]),
    # l'image bouge
    "glitch": ("Image brouillée", "Déformation", "FIA", [("quantite", "Quantité", F, 60, 0, None), ("taille", "Hauteur des bandes", F, 40, 2, None), ("chance", "Bandes touchées", F, 45, 0, 100), ("cadence", "Changements par seconde", F, 10, 0, 60), ("graine", "Hasard des bandes", F, 1, 0, None)]),
    "rvb": ("Couleurs décalées", "Canal", "IA", [("quantite", "Quantité", F, 12, None, None), ("angle", "Direction", F, 90, None, None), ("tremble", "Tremblement", F, 0, 0, 100), ("cadence", "Changements par seconde", F, 10, 0, 60)]),
    "ripple": ("Ronds dans l'eau", "Déformation", "FIA", [*CENTRE, ("hauteur", "Hauteur", F, 12, None, None), ("ecart", "Écart des ondes", F, 80, 4, None), ("portee", "Portée", F, 600, 1, None), *VIE]),
    "boil": ("Dessin qui tremble", "Déformation", "FIA", [("quantite", "Quantité", F, 5, 0, None), ("taille", "Taille", F, 60, 4, None), ("cadence", "Dessins par seconde", F, 8, 0, 60), ("n", "Dessins différents", F, 3, 1, 60), ("graine", "Hasard du trait", F, 1, 0, None)]),
    "etire": ("Pixels étirés", "Déformation", "IA", [*CENTRE, ("angle", "Direction", F, 90, None, None), ("longueur", "Longueur", F, 300, 0, None)]),
    "cannele": ("Verre cannelé", "Style", "IA", [("largeur", "Largeur des cannelures", F, 60, 2, None), ("angle", "Angle", F, 0, None, None), ("force", "Déformation", F, 60, 0, 400), ("relief", "Ombre et reflet", F, 35, 0, 100), ("decal", "Décalage", F, 0, None, None)]),
    # une image faite de rien
    "cells": ("Cellules", "Génération", "FIA", [("look", "Aspect", F, 0, 0, 2), ("a", "Couleur des cellules", C, (.05, .45, .9, 1)), ("b", "Couleur des bords", C, (.01, .02, .12, 1)), ("taille", "Taille", F, 90, 4, None), ("hasard", "Désordre", F, 100, 0, 100), ("bord", "Épaisseur des bords", F, 5, 0, None), *VIE, OPACITE]),
    "speed": ("Lignes de vitesse", "Génération", "FIA", [("couleur", "Couleur", C, K), *CENTRE, ("n", "Nombre de lignes", F, 90, 3, 400), ("dedans", "Rayon intérieur", F, 260, 0, None), ("largeur", "Épaisseur", F, 45, 0, 100), ("hasard", "Désordre", F, 60, 0, 100), ("cadence", "Dessins par seconde", F, 12, 0, 60), OPACITE]),
    "stars": ("Champ d'étoiles", "Génération", "FIA", [("couleur", "Couleur", C, (.8, .9, 1, 1)), *CENTRE, ("ecart", "Écart des étoiles", F, 90, 8, None), ("taille", "Taille des étoiles", F, 8, .2, None), ("force", "Intensité", F, 200, 0, 1000), *VIE]),
    "fluide": ("Dégradé fluide", "Génération", "FIA", [("a", "Couleur 1", C, (.9, .03, .25, 1)), ("b", "Couleur 2", C, (1, .45, .05, 1)), ("c", "Couleur 3", C, (.12, .05, .75, 1)), ("d", "Couleur 4", C, (.02, .55, .75, 1)), *CENTRE, ("taille", "Taille", F, 500, 10, None), ("remous", "Remous", F, 60, 0, 200), *VIE, OPACITE]),
    # il disparaît
    "brule": ("Papier brûlé", "Transition", "FI", [("fin", "Achèvement de la transition", F, 0, 0, 100), ("taille", "Taille des taches", F, 180, 4, None), ("bord", "Largeur de la brûlure", F, 25, 1, 100), ("feu", "Couleur du feu", C, (1, .25, .02, 1)), ("force", "Intensité du feu", F, 150, 0, 1000),
                                                   ("charbon", "Couleur du charbon", C, (.01, .005, .003, 1)), ("evolution", "Évolution", F, 0, None, None)]),
}
TITLES = {"mixer": ("Channel Mixer", "Shift Channels", "Mélangeur de canaux", "ADBE CHANNEL MIXER"), "palette": ("Colorama", "APC Colorama", "Gradient Map"), "trame": ("Color Halftone", "Halftone", "CC Ball Action"), "tramage": ("Dither",), "ascii": ("ASCII",), "crt": ("CRT", "Scanlines"), "vhs": ("VHS",),
          "glitch": ("Glitch",), "rvb": ("RGB Split",), "ripple": ("Ripple", "CC Ripple Pulse", "Ondulation"), "boil": ("Boil", "Wiggle Paths", "ADBE Vector Filter - Wiggler"), "etire": ("Pixel Stretch",), "cannele": ("Fluted Glass", "Reeded Glass"),
          "cells": ("Cell Pattern", "Motif cellulaire", "ADBE Cell Pattern"), "speed": ("Speed Lines",), "stars": ("Star Burst", "CC Star Burst", "Starfield"), "fluide": ("Mesh Gradient",), "brule": ("Burn Film", "CC Burn Film", "Burn")}
WORDS = {("palette", "phase"): ("Phase Shift",), ("cells", "taille"): ("Size",), ("cells", "evolution"): ("Evolution",), ("ripple", "evolution"): ("Evolution",), ("brule", "fin"): ("Transition Completion", "Burn"), ("speed", "n"): ("Count",), ("stars", "evolution"): ("Evolution",)}
FIND = {"mixer": "Channel Mixer, Shift Channels, mélangeur de canaux, échanger le rouge et le bleu, infrarouge", "palette": "Colorama, Gradient Map, carte de dégradé, thermique, caméra infrarouge, psychédélique, cinq couleurs", "trame": "Halftone, demi-teinte, bande dessinée, comics, journal, sérigraphie, risographie, points, CMJN",
        "tramage": "Dither, Bayer, rétro, pixel art, console, jeu vidéo, 1 bit", "ascii": "ASCII, texte, lettres, chiffres, terminal, code, matrice, hacker", "crt": "CRT, scanlines, lignes de balayage, vieille télé, moniteur, rétro, arcade", "vhs": "VHS, cassette, magnétoscope, années 80, bande, tracking, analogique",
        "glitch": "Glitch, bug, interférence, panne, numérique, bandes décalées", "rvb": "RGB Split, aberration, décalage rouge vert bleu, anaglyphe, 3D, glitch", "ripple": "Ripple, ondulation, goutte, onde de choc, impact, eau, cercles", "boil": "Boil, line boil, animation traditionnelle, trait vivant, papier, frémissement, Wiggle Paths",
        "etire": "Pixel Stretch, traînée, étirement, coulure, slit scan", "cannele": "Fluted Glass, Reeded Glass, vitre, verre strié, lamelles, salle de bain, réfraction", "cells": "Cell Pattern, Voronoi, cellules, peau, écailles, mosaïque, vitrail, bulles, cristaux",
        "speed": "Speed Lines, manga, bande dessinée, action, concentration, impact, zoom", "stars": "Starfield, espace, hyperespace, voyage, étoiles, galaxie, neige", "fluide": "Mesh Gradient, dégradé animé, fond, aurore, flou de couleurs, lave", "brule": "Burn, feu, flamme, brûler, pellicule, cendre, dissoudre"}
CHOICE = {("trame", "encres"): ("Une encre sur du papier", "Couleurs de l'image", "Quatre encres (CMJN)"), ("trame", "forme"): ("Ronds", "Lignes", "Carrés"), ("tramage", "encres"): ("Deux couleurs", "Couleurs de l'image"), ("ascii", "jeu"): ("Signes", "Chiffres"),
          ("ascii", "encres"): ("Couleurs de l'image", "Une seule couleur"), ("ascii", "inverse"): ("Dans le clair", "Dans le sombre"), ("cells", "look"): ("Bulles", "Plaques", "Bords seuls")}
AIMED = {"mixer", "palette", "trame", "tramage", "ascii", "crt", "glitch", "ripple", "boil", "cells", "speed", "stars", "fluide"}                  # peuvent viser le fond ou le contour
