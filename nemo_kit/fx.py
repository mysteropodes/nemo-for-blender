"""Effets à la manière d'After : une pile par calque, réglages animables rangés dans le calque lui-même.
Chaque réglage est une propriété « fx<numéro>_<réglage> » de l'objet ; matières, géométrie et composite la lisent."""
import json
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from . import curves, multiparent
from .langue import other
from .units import T

C, F, L = "couleur", "nombre", "calque"
W, K = (1, 1, 1, 1), (0, 0, 0, 1)
# sur : F = forme ou texte, I = image, vidéo ou solide, A = calque d'effets (toute la compo)
FX = {
    "blur": ("Flou", "Flou et netteté", "FIA", [("rayon", "Rayon", F, 20, 0, 500)]),
    "glow": ("Lueur", "Style", "FIA", [("rayon", "Rayon", F, 60, 1, 500), ("force", "Intensité", F, 100, 0, 1000), ("seuil", "Seuil", F, 60, 0, 100), ("couleur", "Couleur", C, W)]),
    "shadow": ("Ombre", "Perspective", "FI", [("couleur", "Couleur", C, K), ("opacite", "Opacité", F, 50, 0, 100), ("direction", "Direction", F, 135, None, None),
                                                       ("distance", "Distance", F, 15, 0, None), ("lissage", "Lissage", F, 20, 0, 500)]),
    "stroke": ("Contour", "Génération", "FI", [("couleur", "Couleur", C, W), ("largeur", "Largeur", F, 8, 0, 500), ("debut", "Début", F, 0, 0, 100), ("fin", "Fin", F, 100, 0, 100), ("fond", "Garder le fond", F, 100, 0, 100),
                                                ("tiret", "Tirets", F, 0, 0, None), ("vide", "Intervalle", F, 0, 0, None), ("tdecal", "Décalage des tirets", F, 0, None, None), ("effd", "Effilé au début", F, 0, 0, 100), ("efff", "Effilé à la fin", F, 0, 0, 100), ("bout", "Extrémités", F, 0, 0, 2), ("joint", "Angles", F, 0, 0, 2),
               ("place", "Placement", F, 0, 0, 2), ("grad", "Dégradé", F, 0, 0, 2), ("couleur2", "Deuxième couleur", C, (.24, .42, 1, 1)), ("gangle", "Angle du dégradé", F, 90, None, None),
               ("onde", "Onde d'épaisseur", F, 0, 0, 100), ("ondel", "Longueur d'onde", F, 100, 2, None), ("ondep", "Phase de l'onde", F, 0, None, None),
               ("trem", "Tremblé", F, 0, 0, None), ("tremt", "Taille du tremblé", F, 60, 2, None), ("treme", "Évolution du tremblé", F, 0, None, None)]),
    "trim": ("Tracé partiel", "Formes", "F", [("debut", "Début", F, 0, 0, 100), ("fin", "Fin", F, 100, 0, 100), ("decal", "Décalage", F, 0, None, None), ("suite", "Plusieurs tracés", F, 0, 0, 1)]),
    "boole": ("Formes combinées", "Formes", "F", [("mode", "Opération", F, 0, 0, 3), ("avec", "Avec le calque", L, None)]),
    "corner": ("Coins arrondis", "Formes", "F", [("rayon", "Rayon", F, 20, 0, None)]),
    "offset": ("Élargir le tracé", "Formes", "F", [("quantite", "Quantité", F, 10, None, None)]),
    "pucker": ("Pincer, gonfler", "Formes", "F", [("quantite", "Quantité", F, 30, -200, 200)]),
    "zigzag": ("Dents de scie", "Formes", "F", [("taille", "Taille", F, 10, None, None), ("cretes", "Crêtes par segment", F, 5, 0, 200), ("lisse", "Points lisses", F, 0, 0, 100)]),
    "follow": ("Suivre un tracé", "Formes", "FIAD", [("trace", "Tracé", L, None), ("ou", "Attaché", F, 1, 0, 2), ("pos", "Position", F, 50, 0, 100), ("ecart", "Écart", F, 0, None, None), ("orient", "Orienter", F, 1, 0, 1)]),
    "fill": ("Couleur unie", "Génération", "FI", [("couleur", "Couleur", C, (1, .1, .05, 1)), ("opacite", "Opacité", F, 100, 0, 100)]),
    "ramp": ("Dégradé", "Génération", "FI", [("a", "Couleur de début", C, (.05, .1, 1, 1)), ("b", "Couleur de fin", C, (1, .1, .4, 1)), ("angle", "Angle", F, 0, None, None), ("melange", "Mélange d'origine", F, 0, 0, 100)]),
    "hue": ("Teinte, saturation, lumière", "Correction colorimétrique", "FIA", [("teinte", "Teinte", F, 0, None, None), ("sat", "Saturation", F, 0, -100, 100), ("lum", "Luminosité", F, 0, -100, 100)]),
    "bright": ("Lumière et contraste", "Correction colorimétrique", "FIA", [("lum", "Luminosité", F, 0, -150, 150), ("con", "Contraste", F, 0, -100, 100)]),
    "tint": ("Deux tons", "Correction colorimétrique", "FIA", [("noir", "Faire correspondre les noirs", C, K), ("blanc", "Faire correspondre les blancs", C, W), ("total", "Niveau de teinte", F, 100, 0, 100)]),
    "invert": ("Négatif", "Canal", "FIA", [("total", "Niveau", F, 100, 0, 100)]),
    "turb": ("Turbulence", "Déformation", "FI", [("quantite", "Quantité", F, 40, None, None), ("taille", "Taille", F, 120, 2, None), ("evolution", "Évolution", F, 0, None, None)]),
    "wave": ("Vague", "Déformation", "FI", [("hauteur", "Hauteur", F, 15, None, None), ("largeur", "Largeur", F, 200, 2, None), ("vitesse", "Vitesse", F, 1, None, None), ("phase", "Phase", F, 0, None, None)]),
    "twirl": ("Spirale", "Déformation", "FI", [("angle", "Angle", F, 90, None, None), ("rayon", "Rayon", F, 300, 1, None), ("x", "Centre X", F, 0, None, None), ("y", "Centre Y", F, 0, None, None)]),
    "bulge": ("Gonflement", "Déformation", "FI", [("hauteur", "Hauteur", F, 60, -100, 300), ("rayon", "Rayon", F, 300, 1, None), ("x", "Centre X", F, 0, None, None), ("y", "Centre Y", F, 0, None, None)]),
    "vignette": ("Vignettage", "Style", "A", [("quantite", "Quantité", F, 60, 0, 100), ("taille", "Taille", F, 80, 5, 200), ("douceur", "Douceur", F, 60, 0, 100)]),
    "aberration": ("Aberration chromatique", "Déformation", "A", [("quantite", "Quantité", F, 20, 0, 100)]),
    "levels": ("Niveaux", "Correction colorimétrique", "FIA", [("ib", "Noir d'entrée", F, 0, 0, 255), ("iw", "Blanc d'entrée", F, 255, 0, 255), ("gamma", "Gamma", F, 1, .05, 10), ("ob", "Noir de sortie", F, 0, 0, 255), ("ow", "Blanc de sortie", F, 255, 0, 255)]),
    "curves": ("Courbes", "Correction colorimétrique", "FIA", [("total", "Quantité", F, 100, 0, 100)]),
    "fractal": ("Nuages", "Bruit et grain", "FI", [("con", "Contraste", F, 100, 0, None), ("lum", "Luminosité", F, 0, -200, 200), ("taille", "Échelle", F, 100, 1, None), ("detail", "Complexité", F, 6, 1, 15), ("evolution", "Évolution", F, 0, None, None), ("opacite", "Opacité", F, 100, 0, 100)]),
    "wipe": ("Volet droit", "Transition", "FI", [("fin", "Achèvement de la transition", F, 0, 0, 100), ("angle", "Angle de balayage", F, 90, None, None), ("doux", "Contour progressif", F, 0, 0, 100)]),
    "radial": ("Volet en éventail", "Transition", "FI", [("fin", "Achèvement de la transition", F, 0, 0, 100), ("angle", "Angle de départ", F, 0, None, None), ("doux", "Contour progressif", F, 0, 0, 100)]),
    "key": ("Effacer une couleur", "Incrustation", "I", [("couleur", "Couleur du fond", C, (.05, .6, .08, 1)), ("tol", "Tolérance", F, 25, 0, 100), ("doux", "Douceur", F, 15, 0, 100), ("bord", "Supprimer le débord", F, 100, 0, 100)]),
    "mosaic": ("Pixelliser", "Style", "IA", [("h", "Blocs horizontaux", F, 40, 1, 4000), ("v", "Blocs verticaux", F, 22, 1, 4000)]),
    "dblur": ("Flou filé", "Flou et netteté", "IA", [("angle", "Direction", F, 0, None, None), ("rayon", "Longueur du flou", F, 40, 0, 1000)]),
    "rblur": ("Flou zoom et rotation", "Flou et netteté", "IA", [("zoom", "Zoom", F, 20, 0, 200), ("rot", "Rotation", F, 0, -180, 180), ("x", "Centre X", F, 0, None, None), ("y", "Centre Y", F, 0, None, None)]),
    "sharp": ("Netteté", "Flou et netteté", "A", [("total", "Gain", F, 50, 0, 100)]),
    "expo": ("Exposition", "Correction colorimétrique", "FIA", [("expo", "Exposition", F, 0, -10, 10), ("decal", "Décalage", F, 0, -1, 1), ("gamma", "Correction gamma", F, 1, .1, 10)]),
    "rough": ("Bords rugueux", "Style", "FI", [("genre", "Type de bord", F, 0, 0, 3), ("bord", "Bordure", F, 8, 0, 500), ("net", "Netteté du bord", F, 1, .01, 10), ("taille", "Échelle", F, 100, 5, None),
                                                      ("detail", "Complexité", F, 2, 1, 10), ("evolution", "Évolution", F, 0, None, None), ("graine", "Graine", F, 0, 0, None)]),
    "seuil": ("Seuil", "Style", "FIA", [("niveau", "Niveau", F, 128, 0, 255)]),
    "postcol": ("Aplats de couleur", "Style", "FIA", [("niveaux", "Niveaux", F, 6, 2, 255)]),
    "tri": ("Trois couleurs", "Correction colorimétrique", "FIA", [("clair", "Tons clairs", C, W), ("moyen", "Tons moyens", C, (.5, .2, .05, 1)), ("fonce", "Tons foncés", C, K), ("melange", "Mélange d'origine", F, 0, 0, 100)]),
    "quatre": ("Dégradé aux quatre coins", "Génération", "FI", [("a", "Haut gauche", C, (1, .8, .05, 1)), ("b", "Haut droite", C, (.05, .7, .3, 1)), ("c", "Bas gauche", C, (.9, .05, .5, 1)), ("d", "Bas droite", C, (.05, .15, 1, 1)), ("opacite", "Opacité", F, 100, 0, 100)]),
    "grille": ("Grille", "Génération", "FI", [("couleur", "Couleur", C, W), ("largeur", "Largeur de case", F, 80, 2, None), ("hauteur", "Hauteur de case", F, 80, 2, None), ("bord", "Épaisseur du trait", F, 4, 0, None), ("x", "Décalage X", F, 0, None, None), ("y", "Décalage Y", F, 0, None, None), ("opacite", "Opacité", F, 100, 0, 100)]),
    "damier": ("Damier", "Génération", "FI", [("couleur", "Couleur", C, W), ("largeur", "Largeur de case", F, 80, 2, None), ("hauteur", "Hauteur de case", F, 80, 2, None), ("x", "Décalage X", F, 0, None, None), ("y", "Décalage Y", F, 0, None, None), ("opacite", "Opacité", F, 100, 0, 100)]),
    "stores": ("Lamelles", "Transition", "FI", [("fin", "Achèvement de la transition", F, 0, 0, 100), ("angle", "Direction", F, 0, None, None), ("largeur", "Largeur", F, 60, 2, None), ("doux", "Contour progressif", F, 0, 0, 100)]),
    "pin": ("Perspective par les coins", "Déformation", "FI", [("hgx", "Haut gauche X", F, 0, None, None), ("hgy", "Haut gauche Y", F, 0, None, None), ("hdx", "Haut droite X", F, 0, None, None), ("hdy", "Haut droite Y", F, 0, None, None),
                                                  ("bgx", "Bas gauche X", F, 0, None, None), ("bgy", "Bas gauche Y", F, 0, None, None), ("bdx", "Bas droite X", F, 0, None, None), ("bdy", "Bas droite Y", F, 0, None, None)]),
    "tile": ("Carrelage", "Style", "FI", [("x", "Centre X", F, 0, None, None), ("y", "Centre Y", F, 0, None, None), ("l", "Largeur de la mosaïque", F, 100, 1, 1000), ("h", "Hauteur de la mosaïque", F, 100, 1, 1000),
                                                            ("sl", "Largeur de sortie", F, 300, 1, 3000), ("sh", "Hauteur de sortie", F, 100, 1, 3000), ("miroir", "Bords miroir", F, 0, 0, 100), ("phase", "Phase", F, 0, None, None)]),
    "disp": ("Déformer par une image", "Déformation", "FI", [("carte", "Calque de la carte", L, None), ("x", "Déplacement horizontal", F, 40, None, None), ("y", "Déplacement vertical", F, 40, None, None)]),
    "echo": ("Traînée", "Temps", "FI", [("n", "Nombre d'échos", F, 5, 1, 200), ("delai", "Écart en images", F, 3, None, None), ("depart", "Intensité de départ", F, 100, 0, 100), ("decl", "Affaiblissement", F, 70, 0, 100)]),
    "poster": ("Cadence réduite", "Temps", "FIA", [("ips", "Images par seconde", F, 12, .1, 120)]),
    "turn": ("Dessin au curseur", "Temps", "F", [("pos", "Position", F, 0, None, None), ("a", "Première image", F, 0, None, None), ("b", "Dernière image", F, 0, None, None), ("boucle", "Au-delà de 100 %", F, 0, 0, 1)]),
    "repeat": ("Duplicateur", "Génération", "FI", [("n", "Copies", F, 3, 1, 500), ("x", "Position X", F, 100, None, None), ("y", "Position Y", F, 0, None, None), ("rot", "Rotation", F, 0, None, None), ("ech", "Échelle", F, 100, 0, None),
                                                 ("rangs", "Rangées", F, 1, 1, 200), ("pas_y", "Écart des rangées", F, 100, None, None)]),
    "effector": ("Effecteur de copies", "Génération", "FI", [("zone", "Zone", L, None), ("genre", "Forme de la zone", F, 0, 0, 1), ("rayon", "Rayon", F, 250, 1, None), ("bord", "Bord doux", F, 100, 0, 100), ("ech", "Échelle", F, 170, 0, None), ("rot", "Rotation", F, 0, None, None),
                                                             ("x", "Position X", F, 0, None, None), ("y", "Position Y", F, 0, None, None), ("couleur", "Couleur", C, (1, .25, .04, 1)), ("dose", "Quantité de couleur", F, 100, 0, 100), ("opacite", "Opacité", F, 100, 0, 100), ("agit", "Agit", F, 0, 0, 1)]),
    "tube": ("Tube, corde, ressort", "Génération", "F", [("genre", "Aspect", F, 1, 0, 3), ("couleur", "Couleur", C, (1, .3, .05, 1)), ("ombre", "Couleur de l'ombre", C, (.25, .02, .06, 1)), ("largeur", "Largeur", F, 40, 0, 1000), ("tour", "Longueur d'un tour", F, 110, 4, None), ("brins", "Brins", F, 3, 1, 8),
                                                        ("fil", "Épaisseur du fil", F, 9, .5, None), ("rot", "Rotation", F, 0, None, None), ("lumiere", "Direction de la lumière", F, -40, None, None), ("reflet", "Reflet", F, 35, 0, 100), ("rendu", "Ombrage", F, 0, 0, 1), ("fond", "Garder le fond", F, 0, 0, 100)]),
    "rope": ("Gravité sur un trait", "Simulation", "F", [("fixe", "Accroché", F, 2, 0, 4), ("depart", "Au départ", F, 0, 0, 1), ("gravite", "Gravité", F, 100, -1000, 1000), ("mou", "Longueur", F, 120, 5, 1000), ("raideur", "Raideur", F, 15, 0, 100), ("amorti", "Amortissement", F, 35, 0, 100),
                                                         ("vent", "Vent", F, 0, -1000, 1000), ("rafales", "Rafales", F, 50, 0, 200), ("reaction", "Réaction au mouvement", F, 100, 0, 200), ("lache", "Lâcher la fin", F, 0, 0, 100)]),
    "extrude": ("Extrusion et biseau", "Perspective", "F", [("profondeur", "Profondeur", F, 60, 0, 5000), ("direction", "Direction", F, 135, None, None), ("biseau", "Biseau", F, 0, 0, 500), ("couleur", "Côtés éclairés", C, (.8, .15, .03, 1)), ("ombre", "Côtés à l'ombre", C, (.25, .02, .06, 1)), ("lumiere", "Direction de la lumière", F, -45, None, None)]),
    "mask": ("Masque", "Canal", "F", [("doux", "Contour progressif", F, 0, 0, 500), ("ext", "Extension", F, 0, -1000, 1000), ("opacite", "Opacité du masque", F, 100, 0, 100), ("inverse", "Inverser", F, 0, 0, 100)]),
    "texte": ("Animation par lettre", "Texte", "F", [("t_debut", "Début", F, 0, 0, 100), ("t_fin", "Fin", F, 100, 0, 100), ("t_decalage", "Décalage", F, 0, -100, 100), ("t_quantite", "Quantité", F, 100, -100, 100), ("t_haut", "Lissage haut", F, 0, -100, 100),
                                                   ("t_bas", "Lissage bas", F, 0, -100, 100), ("t_vitesse", "Tremblements par seconde", F, 2, 0, None), ("t_correl", "Corrélation", F, 50, 0, 100), ("t_x", "Position X", F, 0, None, None),
                                                   ("t_y", "Position Y", F, 0, None, None), ("t_ech", "Échelle", F, 100, 0, None), ("t_rot", "Rotation", F, 0, None, None), ("t_opacite", "Opacité", F, 100, 0, 100), ("t_approche", "Approche", F, 0, None, None), ("t_couleur", "Couleur", C, (1, .35, .05, 1))]),
    "chemin": ("Texte sur un tracé", "Texte", "F", [("c_trace", "Tracé", L, None), ("c_debut", "Première marge", F, 0, None, None), ("c_fin", "Dernière marge", F, 0, None, None), ("c_inverse", "Inverser le tracé", F, 0, 0, 1),
                                                  ("c_perp", "Perpendiculaire au tracé", F, 1, 0, 1), ("c_force", "Forcer l'alignement", F, 0, 0, 1)]),
    "slider": ("Curseur", "Contrôles", "FIAD", [("curseur", "Curseur", F, 0, None, None)]),
    "angle": ("Angle", "Contrôles", "FIAD", [("degres", "Angle", F, 0, None, None)]),
    "color": ("Couleur", "Contrôles", "FIAD", [("teinte_c", "Couleur", C, (1, 0, 0, 1))]),
    "check": ("Case à cocher", "Contrôles", "FIAD", [("case", "Case à cocher", F, 0, 0, 1)]),
    "point": ("Point", "Contrôles", "FIAD", [("px", "Point X", F, 960, None, None), ("py", "Point Y", F, 540, None, None)]),
    "layer": ("Calque", "Contrôles", "FIAD", [("calque", "Calque", L, None)]),
    "grain": ("Grain", "Bruit et grain", "FIA", [("quantite", "Quantité", F, 15, 0, 100)]),
}
CATS = ("Flou et netteté", "Correction colorimétrique", "Canal", "Génération", "Style", "Perspective", "Déformation", "Bruit et grain", "Simulation", "Temps", "Transition", "Incrustation", "Texte", "Formes", "Contrôles")
CONTROL = {"slider", "angle", "color", "check", "point", "layer"}      # ne changent rien à l'image : des réglages pour les expressions
# noms anglais d'After, pour effect("Slider Control")("Slider")
TITLES = {"slider": ("Slider Control", "Paramètre glissière", "ADBE Slider Control"), "angle": ("Angle Control", "Paramètre angle", "ADBE Angle Control"), "color": ("Color Control", "Paramètre couleur", "ADBE Color Control"),
          "check": ("Checkbox Control", "Paramètre case à cocher", "ADBE Checkbox Control"), "point": ("Point Control", "Paramètre point", "ADBE Point Control"), "layer": ("Layer Control", "Paramètre calque", "ADBE Layer Control"),
          "blur": ("Gaussian Blur", "ADBE Gaussian Blur 2", "Fast Box Blur"), "glow": ("Glow", "ADBE Glo2"), "shadow": ("Drop Shadow", "ADBE Drop Shadow"), "fill": ("Fill", "ADBE Fill"), "turb": ("Turbulent Displace", "ADBE Turbulent Displace"),
          "fractal": ("Fractal Noise", "ADBE Fractal Noise"), "wipe": ("Linear Wipe", "ADBE Linear Wipe"), "radial": ("Radial Wipe", "ADBE Radial Wipe"), "hue": ("Hue/Saturation", "ADBE HUE SATURATION"), "tint": ("Tint", "ADBE Tint"),
          "rblur": ("Radial Blur", "CC Radial Blur", "ADBE Radial Blur"), "sharp": ("Sharpen", "ADBE Sharpen"), "expo": ("Exposure", "ADBE Exposure2"), "seuil": ("Threshold", "ADBE Threshold2"), "postcol": ("Posterize", "ADBE Posterize"),
          "tri": ("Tritone", "CC Toner", "ADBE Tritone"), "quatre": ("4-Color Gradient", "ADBE 4ColorGradient"), "grille": ("Grid", "ADBE Grid"), "damier": ("Checkerboard", "ADBE Checkerboard"), "stores": ("Venetian Blinds", "ADBE Venetian Blinds"),
          "pin": ("Corner Pin", "ADBE Corner Pin"), "tile": ("Motion Tile", "Offset", "ADBE Tile"), "disp": ("Displacement Map", "ADBE Displacement Map"), "echo": ("Echo", "ADBE Echo"), "poster": ("Posterize Time", "ADBE Posterize Time"),
          "trim": ("Trim Paths", "ADBE Vector Filter - Trim"), "boole": ("Merge Paths", "ADBE Vector Filter - Merge"), "corner": ("Round Corners", "ADBE Vector Filter - RC"), "offset": ("Offset Paths", "ADBE Vector Filter - Offset"),
          "pucker": ("Pucker & Bloat", "ADBE Vector Filter - PB"), "zigzag": ("Zig Zag", "ADBE Vector Filter - Zigzag"), "stroke": ("Stroke", "ADBE Vector Graphic - Stroke"), "follow": ("Follow Path",), "turn": ("Drawing Slider",), "rope": ("Rope", "Line Gravity"), "effector": ("Effector", "Plain Effector"), "tube": ("Tube", "Rope and Spring"), "extrude": ("Extrude", "Bevel Alpha", "ADBE Bevel Alpha"), "repeat": ("Repeater", "ADBE Vector Filter - Repeater"), "rough": ("Roughen Edges", "ADBE Roughen Edges")}
# nos noms d'avant la 0.7.0 : les expressions, les scripts et la recherche les comprennent toujours
OLD = {"blur": "Flou gaussien", "glow": "Lueur diffuse", "shadow": "Ombre portée", "trim": "Réduire les tracés", "boole": "Fusionner les tracés", "corner": "Arrondir les angles", "offset": "Décaler les tracés", "pucker": "Contraction et dilatation", "zigzag": "Zigzag",
       "fill": "Remplir", "ramp": "Dégradé de couleurs", "hue": "Teinte/Saturation", "bright": "Luminosité et contraste", "tint": "Teinte", "tri": "Trois tons", "invert": "Inverser", "turb": "Déplacement turbulent", "wave": "Onde",
       "twirl": "Tourbillon", "bulge": "Renflement", "fractal": "Bruit fractal", "wipe": "Balayage linéaire", "radial": "Balayage radial", "key": "Incrustation couleur", "mosaic": "Mosaïque", "dblur": "Flou directionnel", "rblur": "Flou radial",
       "rough": "Contours bruts", "postcol": "Postérisation", "quatre": "Dégradé à 4 couleurs", "stores": "Stores", "pin": "Quatre coins", "tile": "Mosaïque de mouvement", "disp": "Déplacement par carte", "echo": "Écho", "poster": "Postérisation temporelle",
       "repeat": "Répétition", "chemin": "Options de tracé", "texte": "Animateur de texte"}
WORDS = {("trim", "debut"): ("Start", "ADBE Vector Trim Start"), ("trim", "fin"): ("End", "ADBE Vector Trim End"), ("trim", "decal"): ("Offset", "ADBE Vector Trim Offset"), ("stroke", "largeur"): ("Stroke Width", "Brush Size"), ("stroke", "debut"): ("Start",), ("stroke", "fin"): ("End",),
         ("slider", "curseur"): ("Slider", "ADBE Slider Control-0001"), ("angle", "degres"): ("ADBE Angle Control-0001",), ("color", "teinte_c"): ("Color", "ADBE Color Control-0001"), ("check", "case"): ("Checkbox", "ADBE Checkbox Control-0001"),
         ("point", "px"): ("Point X",), ("point", "py"): ("Point Y",), ("layer", "calque"): ("Layer", "ADBE Layer Control-0001"), ("blur", "rayon"): ("Blurriness", "Blur Radius"), ("glow", "rayon"): ("Glow Radius",), ("glow", "force"): ("Glow Intensity",),
         ("glow", "seuil"): ("Glow Threshold",), ("shadow", "opacite"): ("Opacity",), ("shadow", "direction"): ("Direction",), ("shadow", "distance"): ("Distance",), ("shadow", "lissage"): ("Softness",), ("shadow", "couleur"): ("Shadow Color",),
         ("fill", "couleur"): ("Color",), ("fill", "opacite"): ("Opacity",), ("turb", "quantite"): ("Amount",), ("turb", "taille"): ("Size",), ("turb", "evolution"): ("Evolution",), ("fractal", "con"): ("Contrast",), ("fractal", "lum"): ("Brightness",),
         ("fractal", "evolution"): ("Evolution",), ("wipe", "fin"): ("Transition Completion",), ("wipe", "angle"): ("Wipe Angle",), ("wipe", "doux"): ("Feather",), ("radial", "fin"): ("Transition Completion",),
         ("rough", "genre"): ("Edge Type",), ("rough", "bord"): ("Border",), ("rough", "net"): ("Edge Sharpness",), ("rough", "taille"): ("Scale",), ("rough", "detail"): ("Complexity",), ("rough", "evolution"): ("Evolution",), ("rough", "graine"): ("Random Seed",)}
CHOICE = {("stroke", "bout"): ("Rondes", "Plates", "Carrées"), ("stroke", "joint"): ("Arrondis", "Vifs", "Biseautés"), ("stroke", "place"): ("Au centre", "À l'intérieur", "À l'extérieur"), ("stroke", "grad"): ("Aucun", "Droit", "Le long du trait"), ("trim", "suite"): ("Tous ensemble", "L'un après l'autre"), ("boole", "mode"): ("Ajouter", "Soustraire", "Intersection", "Exclure l'intersection"),
          ("turn", "boucle"): ("Tient le dernier dessin", "Recommence"), ("follow", "ou"): ("Au début", "À la fin", "À une position"), ("follow", "orient"): ("Non", "Le long du tracé"),
          ("rope", "fixe"): ("Au début", "À la fin", "Aux deux bouts", "À chaque point", "Nulle part"), ("rope", "depart"): ("Tombe du dessin", "Pend déjà"), ("effector", "genre"): ("Cercle", "Bande"), ("effector", "agit"): ("Dans la zone", "En dehors"),
          **{("chemin", k): ("Non", "Oui") for k in ("c_inverse", "c_perp", "c_force")},
          ("tube", "genre"): ("Tube", "Corde", "Tresse", "Ressort"), ("tube", "rendu"): ("Doux", "Aplats"), ("rough", "genre"): ("Rugueux", "Couper", "Pointes", "Rouille")}      # réglages à choisir dans une liste, sans clé
PATHS = {"trim", "boole", "corner", "offset", "pucker", "zigzag"}      # opérations sur les tracés d'une forme ou d'un texte
STILL = {("poster", "ips")}                              # réglages sans clé : ils changent le montage des courbes, pas une image
GEO = ("rope", "tile", "boole", "corner", "pucker", "zigzag", "offset", "mask", "twirl", "bulge", "turb", "wave", "disp", "pin", "trim", "tube", "stroke", "extrude", "glow", "shadow", "rough")      # dans cet ordre, quel que soit celui de la pile
FOLDER = ()                                             # effets possibles sur un dossier entier, donnés par precomp.py
SLOTS, FIELDS = 12, 24                                  # effets par calque, réglages par effet


def stack(o):
    """[[numéro, sorte, actif], …] dans l'ordre d'application"""
    try:
        return json.loads(o.get("ak_fx", "[]"))
    except (TypeError, ValueError):
        return []


def full(o):
    """[(numéro, sorte, actif, dossier d'où vient l'effet ou None), …] : les effets du calque, puis ceux de ses dossiers"""
    out = [(*s, None) for s in stack(o)]
    try:
        out += [(i, k, on, bpy.data.objects.get(name)) for i, k, on, name in json.loads(o.get("ak_fxs", "") or "[[]]")[0]]
    except (TypeError, ValueError):
        pass
    return out


def params(kind, o=None, i=0):
    """Le seuil de lueur ne sert que sur toute la compo, sa couleur que sur un calque."""
    if kind == "texte" and o is not None:
        from .text_range import shown
        return shown(o, i)
    hide = {"seuil"} if o is None or not o.get("ak_adjust") else {"couleur"}
    if kind == "mosaic" and hide == {"couleur"}:        # sur toute la compo, les blocs restent carrés
        return FX[kind][3][:1]
    return [p for p in FX[kind][3] if kind != "glow" or p[0] not in hide]


AIM = ("Fond et contour", "Fond seul", "Contour seul")
AIMED = PATHS - {"boole"} | {"turb", "wave", "twirl", "bulge", "disp", "pin", "wipe", "radial", "stores", "grain", "fill", "invert", "tint", "hue", "bright", "ramp", "curves", "levels", "fractal", "expo", "postcol", "seuil", "tri", "quatre", "grille", "damier", "rough"}


def aimed(o, i, kind):
    """Cet effet peut-il viser le fond ou le contour ? Il faut un contour sur le calque"""
    return kind in AIMED and o.type in {"CURVE", "FONT"} and any(k == "stroke" and on for _n, k, on in stack(o))


def aim(o, i, kind):
    """0 : fond et contour, 1 : fond seul, 2 : contour seul"""
    return int(o.get(f"fx{i}_vise", 0)) if aimed(o, i, kind) else 0


def title(o, i, kind):
    """Nom affiché de l'effet : celui qu'on lui a donné, sinon le sien"""
    return o.get("ak_fxn", {}).get(str(i)) or FX[kind][0]


def spoken(kind):
    """Les autres noms d'un effet : l'autre langue, son ancien nom, ceux des scripts d'After"""
    w = OLD.get(kind)
    return [other(FX[kind][0]), *((w, other(w)) if w else ()), *TITLES.get(kind, ())]


def names(o, i, kind):
    n = title(o, i, kind)
    return [n] if n != FX[kind][0] else [n, *spoken(kind), kind]


def rename(o, i, name):
    kind = next(k for n, k, _on in stack(o) if n == i)
    d = dict(o.get("ak_fxn", {}))
    d.pop(str(i), None)
    if name.strip() and name.strip() != FX[kind][0]:
        d[str(i)] = name.strip()
    o["ak_fxn"] = d
    o.update_tag()


def unique(o, i, kind):
    """« Curseur 2 » quand il y en a déjà un, pour que les expressions les distinguent"""
    have, n = {title(o, k, q) for k, q, _on in stack(o) if k != i}, 1
    while (w := FX[kind][0] + (f" {n}" if n > 1 else "")) in have:
        n += 1
    if n > 1:
        rename(o, i, w)


def prop(i, key):
    return f"fx{i}_{key}"


def path(i, key):
    return f'["fx{i}_{key}"]'


def spec(o, p):
    """'["fx3_rayon"]' → (numéro, sorte, réglage) ou None"""
    if not p.startswith('["fx'):
        return None
    n, _, key = p[4:-2].partition("_")
    for i, kind, _on in stack(o):
        if str(i) == n:
            return next(((i, kind, q) for q in FX[kind][3] if q[0] == key), None)
    return None


def label(o, p, ci=None):
    """Nom d'une propriété sur ce calque : deux effets peuvent nommer différemment le même réglage"""
    q = spec(o, p) if o else None
    return q[2][1] if q else T().name_of(p, ci)


def paths(o):
    return [path(i, q[0]) for i, kind, _on in stack(o) for q in params(kind, o, i) if q[2] != L and (kind, q[0]) not in STILL and (kind, q[0]) not in CHOICE]


def where(o):
    if o.get("ak_adjust"):
        return "A"
    if "ak_ctl" in o:
        return "D"
    if not o.get("ak_calque"):
        return ""
    return "F" if o.type in {"CURVE", "FONT", "GREASEPENCIL"} else "I"


def fits(o, kind):
    """Cet effet va-t-il sur ce calque ou ce dossier ?"""
    w = where(o)
    if kind in {"texte", "chemin"} and o.type != "FONT":
        return False
    if kind == "rope":
        return o.type == "CURVE" and w == "F"
    if kind in PATHS | {"tube", "extrude"} and o.type not in {"CURVE", "FONT"}:
        return False
    if kind == "turn":
        return o.type == "GREASEPENCIL"
    if kind == "follow":
        return o.type in {"EMPTY", "CAMERA", "LIGHT", "MESH", "CURVE", "FONT", "GREASEPENCIL", "ARMATURE"} and w != "A"
    if kind in CONTROL:
        return bool(w) or o.type in {"EMPTY", "CAMERA", "LIGHT", "MESH", "ARMATURE"}
    return kind in FOLDER if w == "D" else bool(w) and w in FX[kind][2]


def clamp(q, v):
    lo, hi = q[4], q[5]
    return max(lo if lo is not None else v, min(hi if hi is not None else v, v))


def set_param(o, i, q, v):
    from . import exprs
    if q[2] == L:
        if v is None:
            o.pop(prop(i, q[0]), None)
        else:
            o[prop(i, q[0])] = v
        o.update_tag()
        if q[0] != "calque":                            # une carte se branche dans la matière ou la géométrie
            rebuild(o)
        return
    v = clamp(q, float(v)) if q[2] == F else tuple(v)
    p = path(i, q[0])
    if exprs.on(o, p):
        v = exprs.nudge(o, p, None, v) if q[2] == F else [exprs.nudge(o, p, k, w) for k, w in enumerate(v)]
    if q[0] == "genre" and (3 in (v, o.get(prop(i, q[0])))) and any(n == i and k == "tube" for n, k, _on in stack(o)):      # un ressort est plus serré qu'une corde : sa longueur de tour suit, si elle n'a pas été touchée
        a, b = (110.0, 45.0) if v == 3 else (45.0, 110.0)
        if o.get(prop(i, "tour")) == a:
            o[prop(i, "tour")] = b
    o[prop(i, q[0])] = v
    o.update_tag()
    if any((k, q[0]) in CHOICE for n, k, _on in stack(o) if n == i):
        rebuild(o)


def needs(o):
    """Les calques dont celui-ci a besoin pour se dessiner ou se placer"""
    return [x for i, k, _on in stack(o) if k not in CONTROL for q in FX[k][3] if q[2] == L for x in [o.get(prop(i, q[0]))] if isinstance(x, bpy.types.Object)] + multiparent.ups(o)


def able(o, kind, x):
    """Ce calque peut-il être choisi dans cet effet ? Jamais en rond : A qui dépend de B qui dépend de A"""
    if x == o or kind in {"follow", "chemin"} and x.type != "CURVE" or kind == "boole" and x.type not in {"CURVE", "FONT"}:
        return False
    if kind in CONTROL:
        return True
    seen, todo = set(), [x]
    while todo:
        y = todo.pop()
        if y == o:
            return False
        if y not in seen:
            seen.add(y)
            todo += needs(y)
    return True


def complete(o):
    """Un effet posé par une version d'avant reçoit les réglages arrivés depuis"""
    for i, kind, _on in stack(o):
        for q in FX[kind][3]:
            if q[2] != L and prop(i, q[0]) not in o:
                declare(o, i, q)


def save(o, st):
    o["ak_fx"] = json.dumps(st)
    rebuild(o)


def rebuild(o):
    """Reconstruit tout ce que la pile du calque demande : matière, géométrie, ou composite de la compo."""
    from . import follow, fx_color, fx_comp, fx_geo, fx_turn, precomp
    complete(o)
    follow.build(o)
    fx_turn.build(o)
    if precomp.is_ctl(o):
        precomp.rebuild(o)
        return
    if o.get("ak_adjust"):
        o.update_tag()                                  # sinon les réglages tout neufs se lisent à zéro
        for s in o.users_scene:
            fx_comp.build(s)
        return
    fx_geo.build(o)
    fx_color.build(o)
    o.update_tag()


def declare(o, i, q):
    name = prop(i, q[0])
    o[name] = float(q[3]) if q[2] == F else tuple(float(c) for c in q[3])
    ui = o.id_properties_ui(name)
    if q[2] == C:
        ui.update(subtype="COLOR", min=0.0, max=1.0, description=q[1])
    else:
        ui.update(description=q[1], **{k: float(v) for k, v in (("min", q[4]), ("max", q[5])) if v is not None})


def add(context, o, kind):
    st = stack(o)
    i = next((n for n in range(1, SLOTS + 1) if n not in {s[0] for s in st}), None)
    if i is None:
        return None
    for q in FX[kind][3]:
        if q[2] != L:
            declare(o, i, q)
    if kind == "curves":
        curves.tree(o, i)
    if kind == "texte":
        from .text_range import start
        start(o, i)
    if kind == "turn":
        from .fx_turn import start
        start(o, i)
    if kind == "rough":
        from .fx_rough import start
        start(o, i)
    if kind in {"tube", "extrude"}:
        tones(o, i, kind)
    save(o, st + [[i, kind, True]])
    if kind in CONTROL:
        unique(o, i, kind)
    return i


def tones(o, i, kind):
    """Tube et extrusion partent des couleurs du calque : celle du trait, sinon celle de la forme"""
    from .layers import flat_color
    s = next((n for n, k, on in stack(o) if k == "stroke" and on), None)
    c = flat_color(o)
    if kind == "tube" and s:
        c = tuple(o.get(prop(s, "couleur"), c))[:3]
        o[prop(i, "largeur")] = max(36.0, o.get(prop(s, "largeur"), 8.0) * 1.5)
        o[prop(i, "fond")] = float(o.get(prop(s, "fond"), 0.0))
    dark = tuple(v * k + a for v, k, a in zip(c, (.24, .16, .3), (.006, 0, .02)))      # une ombre un peu violette, jamais grise
    o[prop(i, "couleur")] = (*(c if kind == "tube" else (v * .7 + .3 for v in c)), 1.0)
    o[prop(i, "ombre")] = (*dark, 1.0)


def zone(context, L, i_of):
    """La zone de l'effecteur : le nul choisi avec les calques, sinon un nouveau, posé sur eux. Un seul nul pour tous"""
    from . import bench
    from .layers import add_layer
    z = next((o for o in context.selected_objects if o.type == "EMPTY" and "ak_ctl" not in o and not o.get("ak_adjust")), None)
    if z is None:
        z = bpy.data.objects.new("Zone", None)
        z.empty_display_type, z.empty_display_size = "PLAIN_AXES", .25
        at = sum((bench.center(o) for o in L[1:]), bench.center(L[0])) / len(L)
        add_layer(context, z)
        z.location = (at.x, at.y, 0)
    for o in L:
        if o in i_of and able(o, "effector", z):
            set_param(o, i_of[o], FX["effector"][3][0], z)


def drop(o, i):
    from . import exprs
    from .mouse import _drop
    for p in [p for p in exprs.recs(o) if p.startswith(f'["fx{i}_')]:
        exprs.remove(o, p)
    if str(i) in o.get("ak_fxn", {}):
        rename(o, i, "") if any(n == i for n, _k, _on in stack(o)) else o["ak_fxn"].pop(str(i))
    for k in [k for k in o.keys() if k.startswith(f"fx{i}_")]:
        if o.animation_data and o.animation_data.action:
            _drop(o, f'["{k}"]')
        del o[k]
    curves.drop(o, i)


def kinds_enum(self, context):
    return _ENUM


_ENUM = [(k, v[0], v[1]) for k, v in sorted(FX.items(), key=lambda x: (CATS.index(x[1][1]), x[1][0]))]


def adjust_layer(context):
    """Calque d'effets : un nul invisible dont les effets touchent ce qui est dessous."""
    from .layers import add_layer
    o = bpy.data.objects.new("Calque d'effets", None)
    o.empty_display_type, o.empty_display_size = "PLAIN_AXES", .0001
    o["ak_adjust"], o["ak_vis"] = True, 1.0
    add_layer(context, o)
    if T():
        T().ensure_opacity(o)
    else:
        o["ak_opacite"] = 100.0
    return o


def show_controls(context):
    """Met « Effets » devant dans la colonne de gauche, comme le fait After à la pose d'un effet."""
    from .panes import show
    show(context, "Effets")


class AK_OT_fx_add(bpy.types.Operator):
    "Appliquer cet effet aux calques sélectionnés"
    bl_idname = "nemo_kit.fx_add"
    bl_label = "Appliquer un effet"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(items=_ENUM)

    @classmethod
    def description(cls, context, p):
        label, cat, on, _q = FX[p.kind]
        return f"{label} ({cat})" + (". Agit sur tout ce qui est dessous, par un calque d'effets" if on == "A" else "")

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and bool(context.scene.get("ak_compo"))

    def execute(self, context):
        label, _cat, on, _q = FX[self.kind]
        objs = [o for o in context.selected_objects if where(o) or self.kind in CONTROL | {"follow"}]
        if on == "A" and not any(o.get("ak_adjust") for o in objs):
            objs = [next((o for o in context.scene.objects if o.get("ak_adjust")), None) or adjust_layer(context)]
        good = [o for o in objs if fits(o, self.kind)]
        if self.kind in {"blur", "stroke"} and any(o.type == "GREASEPENCIL" for o in good):
            self.report({"WARNING"}, "Pas de flou sur un calque de peinture. Utiliser un calque d'effets" if self.kind == "blur" else "Pas de contour sur un calque de peinture : il suivrait chaque coup de pinceau")
            good = [o for o in good if o.type != "GREASEPENCIL"]
            if not good:
                return {"CANCELLED"}
        if not good:
            self.report({"WARNING"}, f"{label} ne s'applique pas à un dossier entier : le poser sur un de ses calques" if any(where(o) == "D" for o in objs) else f"{label} ne s'applique pas à ce type de calque" + (" : le poser sur un calque d'effets (Cmd+Alt+Y)" if "A" in on else "") if objs else "Sélectionner d'abord un calque")
            return {"CANCELLED"}
        made = {}
        for o in good:
            made[o] = add(context, o, self.kind)
            if made[o] is None:
                self.report({"WARNING"}, f"{o.name} a déjà {SLOTS} effets")
        if self.kind == "effector" and any(made.values()):
            zone(context, good, {o: i for o, i in made.items() if i})
            T().pick(context, good)
            context.view_layer.objects.active = good[0]
        if context.object not in good:
            context.view_layer.objects.active = good[0]
            good[0].select_set(True)
        context.window_manager["ak_fx_last"] = self.kind
        show_controls(context)
        return {"FINISHED"}


class AK_OT_fx_aim(bpy.types.Operator):
    "Sur quoi cet effet agit : toute la forme, son fond ou son contour"
    bl_idname = "nemo_kit.fx_aim"
    bl_label = "Agit sur"
    bl_options = {"UNDO"}
    i: IntProperty()
    to: EnumProperty(items=[(str(n), t, "") for n, t in enumerate(AIM)])

    def invoke(self, context, event):
        def draw(m, _c):
            for n, t in enumerate(AIM):
                q = m.layout.operator("nemo_kit.fx_aim", text=t)
                q.i, q.to = self.i, str(n)
        context.window_manager.popup_menu(draw, title="Agit sur")
        return {"INTERFACE"}

    def execute(self, context):
        o = context.object
        o[f"fx{self.i}_vise"] = int(self.to)
        rebuild(o)
        return {"FINISHED"}


class AK_OT_fx_edit(bpy.types.Operator):
    "Effet du calque"
    bl_idname = "nemo_kit.fx_edit"
    bl_label = "Modifier un effet"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("TOGGLE", "Activer ou désactiver l'effet", ""), ("REMOVE", "Supprimer l'effet", ""), ("RESET", "Réinitialiser", ""),
                            ("UP", "Monter", ""), ("DOWN", "Descendre", ""), ("ALL", "Activer ou désactiver tous les effets", ""), ("CLEAR", "Supprimer tous les effets", "")])
    i: IntProperty()

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    @classmethod
    def poll(cls, context):
        return context.object is not None and bool(stack(context.object))

    def execute(self, context):
        o = context.object
        st = stack(o)
        n = next((k for k, s in enumerate(st) if s[0] == self.i), None)
        if self.do == "ALL":
            on = not any(s[2] for s in st)
            st = [[a, b, on] for a, b, _ in st]
        elif self.do == "CLEAR":
            for s in st:
                drop(o, s[0])
            st = []
        elif n is None:
            return {"CANCELLED"}
        elif self.do == "TOGGLE":
            st[n][2] = not st[n][2]
        elif self.do == "REMOVE":
            save(o, st[:n] + st[n + 1:])                # d'abord ce qui lit les réglages, puis les réglages
            drop(o, self.i)
            return {"FINISHED"}
        elif self.do == "RESET":
            for q in FX[st[n][1]][3]:
                set_param(o, self.i, q, q[3])
            if st[n][1] == "curves":
                for c in range(4):
                    curves.shape(o, self.i, [(0, 0), (1, 1)], c)
            return {"FINISHED"}
        else:
            m = n + (-1 if self.do == "UP" else 1)
            if 0 <= m < len(st):
                st[n], st[m] = st[m], st[n]
        save(o, st)
        return {"FINISHED"}


# ------------------------------------------------ champs du panneau : écrire une valeur animée pose une clé
def _find(o, i, j):
    for n, kind, _on in stack(o):
        if n == i:
            qs = FX[kind][3]
            return qs[j] if j < len(qs) else None
    return None


def _key(o, p):
    if T():
        T().key_if_animated(bpy.context, o, p, None)


def _field(i, j, color):
    def get(o):
        q = _find(o, i, j)
        if not q or (q[2] == C) != color:
            return W if color else 0.0
        v = o.get(prop(i, q[0]), q[3])
        return tuple(v) if color else v

    def put(o, v):
        q = _find(o, i, j)
        if q and (q[2] == C) == color:
            set_param(o, i, q, v)
            _key(o, path(i, q[0]))
    return dict(get=get, set=put, options={"SKIP_SAVE"})


def _check(i):
    def get(o):
        return o.get(prop(i, "case"), 0) > .5

    def put(o, v):
        q = _find(o, i, 0)
        if q:
            set_param(o, i, q, float(v))
            _key(o, path(i, "case"))
    return dict(get=get, set=put, options={"SKIP_SAVE"})


def _name(i):
    def get(o):
        return next((title(o, n, k) for n, k, _on in stack(o) if n == i), "")
    return dict(get=get, set=lambda o, v: rename(o, i, v) if any(q[0] == i for q in stack(o)) else None, options={"SKIP_SAVE"})


def _layers(self, context):
    global _kept
    me = context.object
    kind = next((k for n, k, _on in stack(me) if n == self.i), "layer") if me else "layer"
    _kept = [("", "Aucun", "")] + [(o.name, o.name, "") for o in (T().layers(context) if T() else ()) if able(me, kind, o)]
    return _kept


class AK_OT_fx_layer(bpy.types.Operator):
    "Choisir le calque visé"
    bl_idname = "nemo_kit.fx_layer"
    bl_label = "Calque"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "to"
    i: IntProperty()
    key: StringProperty()
    to: EnumProperty(items=_layers)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        kind, q = next((k, q) for n, k, _on in stack(context.object) if n == self.i for q in FX[k][3] if q[0] == self.key)
        x = bpy.data.objects.get(self.to)
        set_param(context.object, self.i, q, x)
        if kind == "boole" and x:                       # le calque fondu dans l'autre ne se voit plus seul
            from .mattes import hide
            hide(x)
            T().refresh_visibility(context.scene)
        return {"FINISHED"}


class AK_OT_fx_choice(bpy.types.Operator):
    "Choisir dans la liste"
    bl_idname = "nemo_kit.fx_choice"
    bl_label = "Choisir"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty()
    key: StringProperty()
    v: IntProperty(default=-1)

    def _q(self, context):
        return next((k, q) for n, k, _on in stack(context.object) if n == self.i for q in FX[k][3] if q[0] == self.key)

    def invoke(self, context, event):
        if self.v >= 0:
            return self.execute(context)
        kind, q = self._q(context)
        i, key = self.i, self.key

        def draw(menu, _context):
            for n, name in enumerate(CHOICE[kind, key]):
                b = menu.layout.operator("nemo_kit.fx_choice", text=name, translate=False)
                b.i, b.key, b.v = i, key, n
        context.window_manager.popup_menu(draw, title=q[1])
        return {"FINISHED"}

    def execute(self, context):
        set_param(context.object, self.i, self._q(context)[1], self.v)
        return {"FINISHED"}


classes = (AK_OT_fx_add, AK_OT_fx_aim, AK_OT_fx_edit, AK_OT_fx_layer, AK_OT_fx_choice)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for i in range(1, SLOTS + 1):
        setattr(bpy.types.Object, f"ak_b{i}", BoolProperty(name="Case", **_check(i)))
        setattr(bpy.types.Object, f"ak_n{i}", StringProperty(name="Nom de l'effet", description="Double-cliquer pour renommer. Les expressions l'appellent par ce nom", **_name(i)))
        for j in range(FIELDS):
            setattr(bpy.types.Object, f"ak_f{i}_{j}", FloatProperty(name="Réglage", precision=1, step=100, **_field(i, j, False)))
            setattr(bpy.types.Object, f"ak_c{i}_{j}", FloatVectorProperty(name="Couleur", subtype="COLOR", size=4, min=0, max=1, **_field(i, j, True)))


def unregister():
    for i in range(1, SLOTS + 1):
        delattr(bpy.types.Object, f"ak_b{i}")
        delattr(bpy.types.Object, f"ak_n{i}")
        for j in range(FIELDS):
            delattr(bpy.types.Object, f"ak_f{i}_{j}")
            delattr(bpy.types.Object, f"ak_c{i}_{j}")
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
