"""Recherche de commandes par leur nom dans After, en français ou en anglais (Ctrl+Espace, comme FX Console).
Dans une compo, elle s'ouvre dans la console (console.py) ; ailleurs, dans la liste de Blender."""
import json
import re
import bpy
from . import comp_correction, ambiance_ui, cadrage_ui, feuille_vue, modele3d_ui, guides_decor, guides_vue, media_lu, coupe_plans, texte_style, axes_ui, coloriage_ui, correction_ui, eclairage_ui, legeres_ui, roto_retouche, masque_suit, copie_image, filtre_animes, maille_butee_ui, police_entiere_ui, polices_projet_ui, fract_table, fx_feu_table, fx_pluie_table, fx_table_088, fx_table_090, fx_table_3d, calques_temps, expr_seule, garde_ui, projet_montre, polices_google_ui, texte_touches, cles_instant, cles_sortie, cles_zoom, compo_objet_ui, cles_cascade, cles_colle, cles_voisines, retourner, voir_vue, vues3d_ui, pelure_calage, pinceau_fond, ralenti_menage, ralenti_ui, son_fondu_ui, son_net_ui, son_regle_ui, prise_ui, unprecomp_ui, traits_calque, agrandit, autre_projet_ops, bouches_ui, brosses_ui, camera_vue, canvas, cells_ui, figma_ui, columns, dock_menus, ease_strip, espace_ui, expose_choisir, expose_tableau, flybar, fx_table_085, fx_table_plus, groupes_3d, index_ui, jeu_ui, kitsu_ui, langue, masques_ui, modeles_ui, partage_option, remarques_ui, multiparent, nuls_points_ui, pelure_volet, precomp_choix, reperes, roto_auto, rythme, reperes_ui, lettres_fines, snap, text_vertical_ui, tremble_ui, vecto_ops, workshop
from .cherche import CMDS
from .keylabels import COLORS
from .fx import FX, OLD
from .lignes_texte import serre
from .presets import _shelf
from .text_prets import PRESETS

SHELF = _shelf()

EN = {"boite": "Text Box, box, label, highlight, boîte de texte, cadre, fond de texte, étiquette, cartouche, surligneur, surlignage, souligné, encadrer un mot, bulle, sous-titres, bandeau, karaoké", "ecrire": "Write On, handwriting, écriture, écrire, manuscrit, dessiner les lettres, tracer un texte, stylo, plume, tableau blanc, ordre des traits, calligraphie", "souligne": "Underline, highlight, soulignement, souligner, surlignage, surligner, surligneur, trait sous un mot, pointillés, vague, jambages", "chemin": "Path Options, texte sur un tracé, text on path, courbe", "texte": "Text Animator, animateur, sélecteur de plage, Range Selector", "blur": "Gaussian Blur, flou", "glow": "Glow", "shadow": "Drop Shadow", "stroke": "Stroke, Trim Paths, réduire les tracés, trait", "fill": "Fill", "ramp": "Gradient Ramp, Ramp",
      "hue": "Hue/Saturation", "bright": "Brightness & Contrast", "tint": "Tint, noir et blanc", "invert": "Invert, négatif", "turb": "Turbulent Displace",
      "twirl": "Twirl, tourbillon, tordre", "bulge": "Bulge, renflement, loupe, gonfler", "wave": "Wave Warp", "vignette": "Vignette, CC Vignette", "aberration": "RGB split, optics", "curves": "Curves, courbe, contraste, étalonnage", "levels": "Levels, courbes, gamma, contraste", "fractal": "Fractal Noise, nuages, fumée, texture", "wipe": "Linear Wipe, volet, transition", "radial": "Radial Wipe, horloge, camembert", "key": "Keylight, Color Key, fond vert, chroma",
      "mosaic": "Mosaic, pixels, pixeliser", "dblur": "Directional Blur, flou de bougé", "repeat": "Repeater, répéter, grille, copies", "mask": "Mask Feather, Mask Expansion, contour progressif du masque, extension, opacité du masque, inverser le masque", "slider": "Slider Control, glissière, contrôle, expression", "angle": "Angle Control", "color": "Color Control, couleur", "check": "Checkbox Control, interrupteur", "point": "Point Control", "layer": "Layer Control", "point3": "3D Point Control", "menu": "Dropdown Menu Control, menu déroulant, switch, choix", "integer": "Integer, int, entier", "string": "String, chaîne, texte libre", "array": "Array, liste de valeurs", "object": "JS Object, JSON, données", "matrix": "Matrix, tableau de tableaux", "grain": "Noise, Add Grain, bruit",
      "rblur": "Radial Blur, CC Radial Blur, zoom, spin", "sharp": "Sharpen, renforcement, accentuation", "expo": "Exposure", "seuil": "Threshold, noir et blanc", "postcol": "Posterize, aplats", "tri": "Tritone, trois couleurs, CC Toner", "quatre": "4-Color Gradient",
      "rough": "Roughen Edges, bords rugueux, rongé, encre sèche, craie, papier déchiré, rouille, grunge", "grille": "Grid, quadrillage", "damier": "Checkerboard, échiquier", "stores": "Venetian Blinds, volets, bandes", "pin": "Corner Pin, perspective, incruster dans un écran", "tile": "Motion Tile, Offset, CC RepeTile, répéter, défilement en boucle",
      "trim": "Trim Paths, dessiner un trait, tracé qui se dessine", "boole": "Merge Paths, union, soustraire, booléen, pathfinder", "corner": "Round Corners, coins arrondis", "offset": "Offset Paths, épaissir", "pucker": "Pucker & Bloat", "zigzag": "Zig Zag, dents",
      "rope": "Rope, ficelle, corde qui pend, câble, guirlande, gravity, physics, simulation, chute, fil", "cloneur": "Cloner, Repeater, Mograph, duplicator, duplicateur, grille, cercle, spirale, copies, clones, stagger, décalage, vague", "effector": "Effector, Mograph, Plain Effector, zone, champ, falloff, copies, clones", "tube": "Tube, rope, spring, braid, corde, tresse, ressort, câble, 3D Stroke",
      "extrude": "Extrude, bevel, extrusion, biseau, volume, long shadow, texte 3D, relief",
      "follow": "Follow Path, attacher au trait, flèche au bout, auto-orient",
      "disp": "Displacement Map, dispersion, déformer par une image", "echo": "Echo, traînée, rémanence", "turn": "Drawing Slider, tour, turnaround, rotation dessinée, bouches, remappage des dessins, slider", "poster": "Posterize Time, saccadé, 12 images par seconde, stop motion",
      "transfo": "Transform, transformation, inclinaison, skew, échelle, tremblement de caméra", "warp": "Warp, arc, drapeau, flag, poisson, fish, arche, œil de poisson, fisheye, torsion", "mirror": "Mirror, reflet, symétrie", "bend": "CC Bend It, plier, tordre, courbure", "polar": "Polar Coordinates, coordonnées polaires, texte en cercle, petite planète, tiny planet",
      "kaleido": "CC Kaleida, kaleidoscope, mandala, symétrie", "gwipe": "Gradient Wipe, balayage dégradé, luma wipe, transition", "iris": "Iris Wipe, balayage iris, cercle qui s'ouvre, étoile, transition", "blocks": "Block Dissolve, fondu par blocs, pixels, transition", "cards": "Card Wipe, balayage de cartes, volets, flip, transition",
      "bw": "Black & White, noir et blanc, monochrome, désaturer, sépia", "vib": "Vibrance, saturation, couleurs vives", "swap": "Change to Color, Change Color, remplacer la couleur, recolorer", "luma": "Extract, extraction, luma key, incrustation par luminance", "rramp": "Gradient Ramp, Ramp, radial, dégradé circulaire",
      "sweep": "CC Light Sweep, brillance, logo, shine, éclat", "flare": "Lens Flare, halo lumineux, optical flares, soleil", "bolt": "Lightning, Advanced Lightning, foudre, électricité, orage", "hatch": "Scribble, gribouillage, hachurer, crayon, trait à la main", "edges": "Find Edges, détection des contours, croquis",
      "cartoon": "Cartoon, dessin animé, cel shading, toon, BD", "rays": "CC Light Rays, CC Light Burst, god rays, rayons, soleil, volumétrique",
      "spectrum": "Audio Spectrum, spectre audio, égaliseur, barres, musique, fréquences, visualiseur", "scope": "Audio Waveform, forme d'onde audio, onde sonore, oscilloscope, voix, podcast, visualiseur", "shift": "Time Displacement, slit scan, balayage du temps, étirement, vague",
      "shatter": "Shatter, fragmenter, exploser, briser, casser, verre, éclats, morceaux, Pixel Polly, explosion", "grains": "Particle Playground, CC Particle World, neige, pluie, confettis, étincelles, poussière, feu, fumée, feu d'artifice, bulles, traînée, émetteur, rebond, turbulence, simulation", "particles": "particules de la 0.8",
      "lut": "Apply Color LUT, cube, Lumetri, étalonnage, look, 3D LUT, ambiance, film, log", "choke": "Simple Choker, Matte Choker, cache, éroder, dilater, grossir le contour, metaball, gooey, liquide, fondre les formes", "bezier": "Bezier Warp, mesh, coins, drapeau, courber les bords, déformation de Bézier"}
# (nom After, autres mots, opérateur, réglages, à lancer dans la timeline)
CMDS[:] = [
    ("Tempo de la musique…", "tempo, BPM, beat, grille, rythme, mesure", "nemo_kit.tempo_show", {}, 0), ("Trouver le tempo d'après le son", "detect tempo, BPM, beat detection", "nemo_kit.tempo", {"do": "FIND"}, 0),
    ("Taper au rythme", "tap tempo, BPM", "nemo_kit.tempo_tap", {}, 1), ("Poser un marqueur à chaque mesure", "beat markers, BPM, tempo, marqueurs", "nemo_kit.tempo_marks", {}, 0),
    ("Copier les marqueurs", "copy markers", "nemo_kit.marker_copy", {}, 0), ("Coller les marqueurs", "paste markers", "nemo_kit.marker_paste", {}, 0), ("Couleur du marqueur", "marker label, marker color, étiquette", "nemo_kit.marker_color", {}, 0),
    ("Nouvelle composition…", "New Composition, Cmd+N", "nemo_kit.comp_new", {}, 0), ("Réglages de composition…", "Composition Settings, Cmd+K, durée, cadence, taille", "nemo_kit.comp_settings", {}, 0),
    ("Importer (SVG, AI, PSD, FLA, 3D, image, vidéo, son)…", "Import, Cmd+I, importer un fichier, vecteur, image, vidéo, son, métrage, animation, Illustrator, Photoshop, Animate, Flash, ai, psd, svg, pdf, fla", "nemo_kit.import_footage", {}, 0),
    *[(n, e, "nemo_kit.add_layer", {"kind": k}, 0) for k, n, e in (("TEXT", "Nouveau texte", "New Text, typo"), ("SOLID", "Nouveau solide", "New Solid, aplat, fond"), ("NULL", "Nouvel objet nul", "New Null Object, contrôleur"),
        ("ADJUST", "Nouveau calque d'effets", "New Adjustment Layer, calque de réglage"), ("RECT", "Nouveau rectangle", "Shape Layer, calque de forme"), ("ELLIPSE", "Nouvelle ellipse", "Shape Layer, cercle, rond"), ("GRADIENT", "Nouveau dégradé", "Gradient"))],
    *[(f"Outil {n}", e, "nemo_kit.tool", {"tool": k}, 0) for k, n, e in (("PEN", "Plume", "Pen tool, masque, tracé, forme libre"), ("FEATHER", "Plume de contour progressif", "Mask Feather tool, flou de masque, bord doux"), ("ANCHOR", "Point d'ancrage", "Anchor point, Pan Behind"), ("HAND", "Main", "Hand tool"), ("ZOOM", "Zoom", "Loupe"),
        ("ORBIT", "Orbite de la caméra", "Orbit tool, tourner la caméra"), ("PAN", "Panoramique de la caméra", "Pan camera"), ("DOLLY", "Avancer la caméra", "Dolly, travelling"), ("STAR", "Étoile", "Star tool"), ("POLYGON", "Polygone", "Polygon tool"),
        ("ROUND", "Rectangle arrondi", "Rounded rectangle"), ("CUBE", "Cube 3D", "Parametric mesh"), ("SPHERE", "Sphère 3D", "Sphere"), ("CYLINDER", "Cylindre 3D", "Cylinder"), ("CONE", "Cône 3D", "Cone"), ("BRUSH", "Pinceau", "Brush tool, peindre, dessiner"),
        ("STAMP", "Tampon de duplication", "Clone Stamp, tampon"), ("ERASER", "Gomme", "Eraser"), ("ROTO", "Roto à la main", "Roto Brush, détourer, masque"), ("PUPPET", "Coin de marionnette", "Puppet Pin, déformer"), ("POINTS", "Modifier les lignes", "points, vector sculpt, aimant, sélection directe, Direct Selection, tirer un trait, remodeler, Reshape, Liquify"), ("LASSO", "Lasso", "Lasso Tool, entourer, sélection au lasso, découper un dessin, couper un trait, polygone, L"), ("SHAPPER", "Shapper", "pins, bones, os, rig, bras, IK, ressort, vent, Rubberhose, Duik"))],
    ("Réinitialiser les transformations", "Reset Transform, position, échelle, rotation, opacité", "nemo_kit.reset_transform", {}, 0),
    ("Centrer le point d'ancrage dans le calque", "Center Anchor Point", "nemo_kit.arrange", {"action": "ANCHOR"}, 0), ("Centrer dans la vue", "Center In View", "nemo_kit.arrange", {"action": "CENTER"}, 0),
    ("Ajuster à la composition", "Fit to Comp, remplir le cadre", "nemo_kit.arrange", {"action": "FIT"}, 0), ("Ajuster à la largeur", "Fit to Comp Width", "nemo_kit.arrange", {"action": "FITW"}, 0),
    ("Ajuster à la hauteur", "Fit to Comp Height", "nemo_kit.arrange", {"action": "FITH"}, 0), ("Supprimer tous les marqueurs", "Delete All Markers", "nemo_kit.markers_clear", {}, 0),
    ("Mes boutons", "KBar, barre d'outils, raccourcis, boutons", "nemo_kit.pane_show", {"name": "Boutons"}, 0), ("Montrer la source dans le projet", "Reveal Layer Source in Project", "nemo_kit.kbar_source", {}, 0),
    ("Grouper dans un dossier", "Nouveau dossier, groupe de calques, Cmd+G, folder, group", "nemo_kit.folder", {"do": "NEW"}, 0), ("Dégrouper le dossier", "Ungroup, Cmd+Maj+G", "nemo_kit.folder", {"do": "UNGROUP"}, 0),
    ("Précomposer…", "Pre-compose, regrouper, Cmd+Maj+C", "nemo_kit.folder", {"do": "NEW", "name": "Précomp"}, 0), ("Précomposer dans une compo à part…", "Pre-compose, vraie compo, compo imbriquée, nested comp", "nemo_kit.comp", {"do": "NEW"}, 0),
    ("Convertir le dossier en compo", "Pre-compose, dossier vers compo", "nemo_kit.comp", {"do": "MAKE"}, 0), ("Convertir la compo posée en dossier", "Compo vers dossier, détacher, unlink", "nemo_kit.comp", {"do": "PLAIN"}, 0),
    ("Montrer la scène 3D dans la compo", "3D scene in comp, objets 3D, occlusion, texte derrière un personnage, décor", "nemo_kit.decor", {"do": "PLACE"}, 0), ("Retirer la scène 3D", "Remove 3D scene", "nemo_kit.decor", {"do": "OFF"}, 0),
    ("Revenir à la compo parente", "Composition Mini-Flowchart, remonter, flowchart", "nemo_kit.comp", {"do": "BACK"}, 0), ("Copier", "Copy, Cmd+C, calques, clés", "nemo_kit.press", {"do": "COPY"}, 0), ("Coller", "Paste, Cmd+V", "nemo_kit.press", {"do": "PASTE"}, 0), ("Coller à la tête de lecture", "Paste at playhead, Cmd+Alt+V", "nemo_kit.press", {"do": "PASTE_HEAD"}, 0),
    ("Remplacer le média…", "Replace Footage, remplacer l'élément, changer la vidéo", "nemo_kit.replace", {}, 0), ("Cadence et boucle…", "Interpret Footage, interpréter le métrage, conformer, images par seconde, répéter la vidéo, loop", "nemo_kit.lecture_media", {}, 0), ("Recharger le métrage", "Reload Footage, relire le fichier modifié", "nemo_kit.reload", {}, 0), ("Niveaux audio", "Audio Levels, volume, son, L", "nemo_kit.reveal_sound", {}, 0),
    ("Flou de mouvement du calque", "Motion Blur switch, obturateur, shutter", "nemo_kit.switch", {"do": "BLUR"}, 0), ("Suivi du mouvement", "Track Motion, Tracker, point de suivi, incrustation, corner pin", "nemo_kit.show_track", {}, 0), ("Stabilisation automatique", "Warp Stabilizer, stabiliser une vidéo", "nemo_kit.track_do", {"do": "AUTO"}, 0),
    ("Enregistrer un préréglage…", "Save Animation Preset, animation prédéfinie, ffx", "nemo_kit.preset_save", {}, 0), ("Convertir l'audio en images clés", "Convert Audio to Keyframes, amplitude audio, Sound Keys, graves, aigus", "nemo_kit.sound_keys", {}, 0),
    *[(f"Réagir au son : {b.lower()}", "Audio, beat, kick, amplitude, Sound Keys", "nemo_kit.sound_react", {"band": b}, 0) for b in ("Graves", "Médiums", "Aigus")],
    *[(f"{g} : {n.lower()}", "Animation Preset, préréglage, animation prédéfinie", "nemo_kit.preset_apply", {"name": n, "group": g}, 0) for g, D in SHELF.items() for n in D],
    ("Ajouter à la file de rendu", "Add to Render Queue, Ctrl+Cmd+M", "nemo_kit.queue", {"do": "ADD"}, 0), ("File d'attente de rendu", "Render Queue, Media Encoder", "nemo_kit.queue", {"do": "SHOW"}, 0),
    ("Timide", "Shy, cacher de la timeline", "nemo_kit.switch", {"do": "SHY"}, 0), ("Calque guide", "Guide Layer, visible dans la compo, pas au rendu, repère, gabarit", "nemo_kit.switch", {"do": "GUIDE"}, 0), ("Masquer les calques timides", "Hide Shy Layers", "nemo_kit.switch", {"do": "HIDE_SHY"}, 0),
    ("Orienter le long de la trajectoire", "Auto-Orient, orientation automatique", "nemo_kit.switch", {"do": "ORIENT"}, 0), ("Ouvrir le dossier seul", "Open precomp, ouvrir la précomposition", "nemo_kit.folder", {"do": "ENTER"}, 0), ("Revenir à la composition", "Fermer la précomposition", "nemo_kit.folder", {"do": "LEAVE"}, 0), ("Cache : le calque du dessus", "Track Matte, cache par alpha, cache par luminance, luma matte", "nemo_kit.track_matte", {"do": "ABOVE"}, 0), ("Pas de cache", "No Track Matte, retirer les caches", "nemo_kit.track_matte", {"do": "CLEAR"}, 0), ("Cache par la forme", "Track Matte, cache par les alphas, masque, mask, image dans le texte", "nemo_kit.matte", {}, 0),
    ("Calque 3D", "3D Layer", "nemo_kit.layer_3d", {}, 0), ("Dupliquer", "Duplicate, Cmd+D", "nemo_kit.duplicate", {}, 0), ("Scinder le calque", "Split Layer, couper, Cmd+Maj+D", "nemo_kit.layer_split", {}, 1),
    ("Renommer le calque…", "Rename, Entrée", "nemo_kit.layer_rename", {}, 1), ("Lissage de vitesse", "Easy Ease, F9", "nemo_kit.ease", {"mode": "BOTH"}, 1),
    ("Lissage à l'approche", "Easy Ease In, Maj+F9", "nemo_kit.ease", {"mode": "IN"}, 1), ("Lissage à l'éloignement", "Easy Ease Out", "nemo_kit.ease", {"mode": "OUT"}, 1),
    ("Vitesse d'image clé…", "Keyframe Velocity, influence", "nemo_kit.keys_speed", {}, 1), ("Activer/désactiver le maintien", "Toggle Hold, clé fixe", "nemo_kit.keys_kind", {"kind": "TOGGLE_HOLD"}, 1),
    ("Éditeur de graphes", "Graph Editor, courbes, Maj+F3", "nemo_kit.graph_switch", {}, 1), ("Éditeur de graphes de Blender", "Graph Editor, courbes, Blender", "nemo_kit.graph_native", {}, 1), ("Options d'effet", "Effect Controls, F3", "nemo_kit.show_effects", {}, 0),
    ("Afficher Position", "P", "nemo_kit.reveal", {"prop": "P"}, 1), ("Afficher Échelle", "Scale, S", "nemo_kit.reveal", {"prop": "S"}, 1), ("Afficher Rotation", "R", "nemo_kit.reveal", {"prop": "R"}, 1),
    ("Afficher Point d'ancrage", "Anchor Point, A", "nemo_kit.reveal_more", {"k": "A"}, 1), ("Expression sur le point d'ancrage…", "Expression anchor point", "nemo_kit.expr_text", {"path": '["ak_anc"]'}, 0),
    ("Afficher Opacité", "Opacity, T", "nemo_kit.reveal", {"prop": "T"}, 1), ("Afficher les propriétés animées", "U, keyframes", "nemo_kit.reveal", {"prop": "U"}, 1),
    ("Raccourcir la composition à la zone de travail", "Trim Comp to Work Area, rogner", "nemo_kit.work", {"do": "TRIM"}, 0), ("Prélever la zone de travail", "Lift Work Area", "nemo_kit.work", {"do": "LIFT"}, 0),
    ("Extraire la zone de travail", "Extract Work Area, refermer le trou", "nemo_kit.work", {"do": "EXTRACT"}, 0), ("Copier avec les liens de propriété", "Copy with Property Links", "nemo_kit.press", {"do": "LINK"}, 0),
    ("Début de la zone de travail", "Work Area, B", "nemo_kit.work_area", {"side": "START"}, 1), ("Fin de la zone de travail", "Work Area, N", "nemo_kit.work_area", {"side": "END"}, 1),
    ("Ajouter un marqueur", "Marker", "nemo_kit.marker", {}, 1), ("Ajouter un marqueur au calque", "Layer Marker, commentaire, durée", "nemo_kit.layer_marker", {}, 1), ("Décaler les calques en cascade", "Sequence Layers, Stagger, séquencer", "nemo_kit.cascade", {}, 1),
    ("wiggle sur la position…", "expression, tremblement", "nemo_kit.expression", {"kind": "WIGGLE", "path": "location"}, 0), ("wiggle sur la rotation…", "expression", "nemo_kit.expression", {"kind": "WIGGLE", "path": "rotation_euler"}, 0),
    ("wiggle sur l'échelle…", "expression", "nemo_kit.expression", {"kind": "WIGGLE", "path": "scale"}, 0), ('loopOut("cycle") sur la position', "expression, boucle", "nemo_kit.expression", {"kind": "CYCLE", "path": "location"}, 0),
    ('loopOut("pingpong") sur la position', "expression, boucle", "nemo_kit.expression", {"kind": "PINGPONG", "path": "location"}, 0), ('loopOut("cycle") sur la rotation', "expression, boucle", "nemo_kit.expression", {"kind": "CYCLE", "path": "rotation_euler"}, 0),
    *[(f"Texte animé : {n}", "Text Animator, animations prédéfinies", "nemo_kit.animate_text", {"style": k}, 0) for n, k in ((v[0].lower(), k) for k, v in PRESETS.items())],
    ("Animation 2D", "Frame by frame, image par image, dessin animé, Nemo", "nemo_kit.mode2d", {"on": True}, 0), ("Timeline Motion", "Timeline After, retour, quitter l'animation 2D", "nemo_kit.mode2d", {"on": False}, 0),
    ("Exporter en MP4", "Render, Media Encoder, H.264, file d'attente de rendu", "nemo_kit.export", {"kind": "MP4"}, 0), ("Exporter en ProRes avec transparence", "Render, mov, alpha", "nemo_kit.export", {"kind": "PRORES"}, 0),
    ("Exporter en H.265", "HEVC, Render", "nemo_kit.export", {"kind": "H265"}, 0), ("Exporter en WebM avec transparence", "VP9, alpha, web, Render", "nemo_kit.export", {"kind": "WEBM"}, 0), ("Exporter le son seul", "WAV, MP3, AAC, audio", "nemo_kit.export", {"kind": "SOUND"}, 0),
    ("Exporter en suite d'images", "PNG Sequence, OpenEXR, EXR, TIFF, JPEG, 16 bits, Render, suite PNG", "nemo_kit.export", {"kind": "PNG"}, 0), ("Raccourcis de la timeline", "Keyboard Shortcuts, aide", "nemo_kit.help_keys", {}, 1), ("Aide en ligne", "Help, documentation, doc, manuel, tutoriel", "nemo_kit.docs", {}, 0),
    ("Activer le remappage temporel", "Time Remapping, ralenti, accéléré, vitesse de la vidéo", "nemo_kit.time", {"do": "REMAP"}, 0), ("Inverser le calque dans le temps", "Time-Reverse Layer, à l'envers", "nemo_kit.time", {"do": "REVERSE"}, 0),
    ("Figer l'image", "Freeze Frame, arrêt sur image", "nemo_kit.time", {"do": "FREEZE"}, 0), ("Étirement temporel…", "Time Stretch, ralentir", "nemo_kit.stretch", {}, 0),
    *[(f"Couleur des clés : {n.lower()}", "Étiquette, label, image clé", "nemo_kit.key_label", {"n": i}, 1) for i, (n, _c) in enumerate(COLORS, 1)], ("Couleur des clés : retirer", "Étiquette, label, image clé", "nemo_kit.key_label", {"n": 0}, 1),
    ("Animer un texte", "Text Animator, volet Texte, sélecteur de plage", "nemo_kit.show_text", {}, 0),
    ("Règles", "Rulers, Cmd+R", "nemo_kit.rulers", {"do": "RULERS"}, 0), ("Repères", "Guides", "nemo_kit.rulers", {"do": "GUIDES"}, 0), ("Réglages de solide…", "Solid Settings", "nemo_kit.solid", {}, 0),
    ("Nouvelle caméra", "New Camera, perspective, 3D", "nemo_kit.camera", {}, 0), ("Enregistrer l'image…", "Save Frame As, capture, PNG", "nemo_kit.still", {}, 0),
    ("Un seul style dans le texte", "enlever les styles de lettres, couleur de lettres, mise en forme, characters, uniformiser", "nemo_kit.letters", {"do": "WIPE"}, 0),
    ("Dessiner la trajectoire à la souris", "Motion Sketch, dessin de trajectoire, enregistrer un geste, capture du mouvement, au rythme de la main", "nemo_kit.traj_hand", {}, 0),
    ("Suivre un tracé", "Position to path, coller le masque sur la position, trajectoire, motion path, vitesse constante", "nemo_kit.follow_path", {}, 0),
    ("Vitesse constante sur la trajectoire", "Rove Across Time, images clés itinérantes", "nemo_kit.trajectory", {"do": "ROVE"}, 0), ("Trajectoire lisse", "Auto Bezier, courber le chemin", "nemo_kit.trajectory", {"do": "SMOOTH"}, 0),
    ("Trajectoire droite", "Linear path", "nemo_kit.trajectory", {"do": "STRAIGHT"}, 0), ("Inverser le chemin", "Reverse path", "nemo_kit.trajectory", {"do": "REVERSE"}, 0),
    ("Expression sur la position…", "Expression, javascript, Alt chronomètre", "nemo_kit.expr_open", {"path": "location"}, 0), ("Expression sur l'échelle…", "Expression scale", "nemo_kit.expr_open", {"path": "scale"}, 0),
    ("Expression sur la rotation…", "Expression rotation", "nemo_kit.expr_open", {"path": "rotation_euler"}, 0), ("Expression sur l'opacité…", "Expression opacity", "nemo_kit.expr_open", {"path": '["ak_opacite"]'}, 0),
    ("Expression sur le texte source…", "Source Text, compteur, sourceText, slider", "nemo_kit.expr_open", {"path": '["ak_texte"]'}, 0), ("Afficher les expressions", "EE, Reveal Expressions", "nemo_kit.expr", {"do": "REVEAL"}, 0),
    ("Convertir toutes les expressions en images clés", "Convert Expression to Keyframes, bake", "nemo_kit.expr", {"do": "FREEZE", "path": ""}, 0),
    ("Afficher les propriétés modifiées", "UU, Reveal Modified Properties", "nemo_kit.reveal_more", {"k": "U", "twice": True}, 1), ("Afficher le contour progressif", "F, Mask Feather", "nemo_kit.reveal_more", {"k": "F"}, 1),
    ("Aller au temps…", "Go to Time, Alt+Maj+J", "nemo_kit.go_time", {}, 0), ("Appliquer le dernier effet", "Apply last effect", "nemo_kit.fx_last", {}, 0), ("Verrouiller les calques", "Lock Layer, Cmd+L", "nemo_kit.layers_do", {"do": "LOCK"}, 0),
    ("Tout déverrouiller", "Unlock All Layers", "nemo_kit.layers_do", {"do": "UNLOCK"}, 0), ("Préférences", "Preferences, réglages", "screen.userpref_show", {}, 0)]
CMDS += [("Volet Kease", "Afficher ou fermer Kease, courbes de vitesse, easing", "nemo_kit.pane", {"pane": "KEASE", "do": "SHOW"}, 0)] + camera_vue.FIND + roto_auto.FIND + ralenti_ui.FIND + media_lu.FIND + coupe_plans.FIND + texte_style.FIND + ralenti_menage.FIND + son_fondu_ui.FIND + son_net_ui.FIND + son_regle_ui.FIND + prise_ui.FIND
CMDS += [(f"Détacher : {n}", e, "nemo_kit.pane", {"pane": k, "do": "FLOAT"}, 0) for k, n, e in (("L", "Projet et effets", "fenêtre flottante, Project window"), ("R", "Propriétés", "fenêtre flottante, Properties window"),
    ("KEASE", "Kease", "fenêtre flottante, Kease window"), ("VIEW", "Composition", "deuxième visionneuse, New Viewer"), ("TIME", "Timeline", "fenêtre flottante, Timeline window"))]
CMDS += [("Exécuter un fichier de script…", "Run Script File, jsx, extension", "nemo_kit.script_open", {}, 0), ("Volet Scripts", "Scripts, ScriptUI Panels, extensions After", "nemo_kit.script_panel", {}, 0)]
CMDS += [("Paires de traits", "Corriger les intermédiaires, réapparier, lier deux traits, match strokes, inbetween, tween", "nemo_kit.pairs", {}, 0)]
CMDS += axes_ui.FIND + comp_correction.FIND + coloriage_ui.FIND + modele3d_ui.FIND + ambiance_ui.FIND + correction_ui.FIND + eclairage_ui.FIND + legeres_ui.FIND + roto_retouche.FIND + masque_suit.FIND + copie_image.FIND + filtre_animes.FIND + maille_butee_ui.FIND + police_entiere_ui.FIND + polices_projet_ui.FIND + texte_touches.FIND + expr_seule.FIND + projet_montre.FIND + garde_ui.FIND + retourner.FIND + calques_temps.FIND + cles_voisines.FIND + cles_instant.FIND + cles_sortie.FIND + cles_zoom.FIND + compo_objet_ui.FIND + cles_cascade.FIND + cles_colle.FIND + workshop.FIND + unprecomp_ui.FIND + vues3d_ui.FIND + voir_vue.FIND + figma_ui.FIND + polices_google_ui.FIND + nuls_points_ui.FIND + pinceau_fond.FIND + traits_calque.FIND + pelure_calage.FIND + index_ui.FIND + snap.FIND + reperes_ui.FIND + lettres_fines.FIND + columns.FIND + ease_strip.FIND + canvas.FIND + dock_menus.FIND + agrandit.FIND + multiparent.FIND + groupes_3d.FIND + text_vertical_ui.FIND + flybar.FIND + guides_decor.FIND + guides_vue.FIND + cadrage_ui.FIND + vecto_ops.FIND + autre_projet_ops.FIND + tremble_ui.FIND + cells_ui.FIND + feuille_vue.FIND + pelure_volet.FIND + masques_ui.FIND + precomp_choix.FIND + jeu_ui.FIND + rythme.FIND + bouches_ui.FIND + brosses_ui.FIND + espace_ui.FIND + expose_choisir.FIND + expose_tableau.FIND + modeles_ui.FIND + remarques_ui.FIND + partage_option.FIND + kitsu_ui.FIND
CMDS += [("Exporter en SVG…", "Illustrator, Figma, Inkscape, vectoriel, vector, tracés, suite d'images", "nemo_kit.svg", {"to": "FILE"}, 0), ("Copier en SVG", "Copy as SVG, Illustrator, Figma, presse-papiers, clipboard, vectoriel", "nemo_kit.svg", {"to": "CLIP"}, 0)]
EN |= fx_table_plus.FIND | fx_table_085.FIND | fx_table_088.FIND | fx_table_090.FIND | fx_pluie_table.FIND | fx_feu_table.FIND | fract_table.FIND | fx_table_3d.FIND
CMDS += [("Exporter en Rive…", "Export animé vers Rive, artboard, timeline, .riv, .rml, Rive CLI, web, vectoriel", "nemo_kit.rive", {}, 0)]
CMDS += [(f"Effet : {v[0]}", ", ".join(dict.fromkeys(filter(None, (OLD.get(k, "").replace(",", ""), *EN[k].split(", "), langue.anglais(v[0]), *langue.anglais(EN[k]).split(", "))))), "nemo_kit.fx_add", {"kind": k}, 0) for k, v in FX.items()]


def autres(c):
    """Les autres noms d'une commande. En chinois, ses noms anglais en font partie"""
    W = [w.strip() for t in (c[1], langue.anglais(c[0]), langue.anglais(c[1])) for w in re.split("[,，、]", t)]
    return list(dict.fromkeys(w for w in W if w))


def _entries():
    """Chaque commande sous son nom, puis sous ses autres noms : « Drop Shadow → Effet : Ombre portée »"""
    names = [(str(n), c[0], "") for n, c in enumerate(CMDS)]
    for n, c in enumerate(CMDS):
        for k, w in enumerate(autres(c)):
            if (len(w) > 2 or serre(w)) and "+" not in w and w.lower() not in c[0].lower():
                names.append((f"{n}_{k}", f"{w[0].upper()}{w[1:]}  →  {c[0]}", ""))
    return names


_ENUM = _entries()


class AK_OT_find(bpy.types.Operator):
    "Taper le nom d'une commande ou d'un effet, en français ou en anglais (Ctrl+Espace)"
    bl_idname = "nemo_kit.find"
    bl_label = "Rechercher une commande"
    bl_property = "what"
    direct: bpy.props.BoolProperty(default=False, options={"HIDDEN", "SKIP_SAVE"})
    what: bpy.props.EnumProperty(items=_ENUM)

    def invoke(self, context, event):
        if bpy.ops.nemo_kit.console.poll():             # une compo est à l'écran
            bpy.ops.nemo_kit.console("INVOKE_DEFAULT")
            return {"FINISHED"}
        if event.type == "SPACE" and not self.direct:                    # ouverte pendant l'appui, la liste se refermerait au relâchement
            where = {"window": context.window, "area": context.area, "region": context.region}
            x, y = event.mouse_x, event.mouse_y

            def later():
                with bpy.context.temp_override(**where):
                    bpy.ops.nemo_kit.find("INVOKE_DEFAULT", direct=True)
                where["window"].cursor_warp(x, y)       # sans mouvement de souris, la liste attend et n'écoute pas le clavier
            self.wait(later)
            return {"FINISHED"}
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    @staticmethod
    def wait(fn):
        bpy.app.timers.register(fn, first_interval=.05)

    def execute(self, context):
        return run(context, CMDS[int(self.what.partition("_")[0])])


def run(context, cmd):
    """Joue une commande de la liste, dans la vue de composition"""
    _n, _w, op, args, tl = cmd
    where = reperes.voisine(context, "VIEW_3D") or {"window": context.window}

    def later():                                    # la liste doit se refermer avant qu'une fenêtre s'ouvre
        with bpy.context.temp_override(**where):
            bpy.ops.nemo_kit.key("EXEC_DEFAULT", True, op=op, args=json.dumps(args), tl=bool(tl))
    bpy.app.timers.register(later, first_interval=.05)
    return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_find)


def unregister():
    bpy.utils.unregister_class(AK_OT_find)
