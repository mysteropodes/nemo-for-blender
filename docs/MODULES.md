# Every file

The 1060 files of `nemo_kit/`, by level. A file only uses its own level or the ones above it in this page.

The sentences are the ones at the top of each file, in French like the rest of the source. [Architecture](ARCHITECTURE.md) explains the main ones in English.

This page is written by `python3 outils/modules.py`.

## Calculation

Knows nothing about Blender: numbers, text, files, settings.

| File | What it does, in its own words |
|---|---|
| `accord.py` | D'un trait au suivant : quel point va où |
| `ai_couleurs.py` | Fonctions et espaces de couleur d'un PDF ou d'un .ai |
| `apercu_disque.py` | L'aperçu sur le disque : des images rangées sous une clé, relues sans attendre, et un ménage qui se fait tout seul |
| `apercu_memoire.py` | L'aperçu en mémoire : quelles images garder, dans quel ordre les calculer, lesquelles laisser partir |
| `apercu_place.py` | Combien l'aperçu peut prendre à cette machine, en mémoire et sur le disque, et où il range ses images |
| `boite_modeles.py` | Les modèles de l'effet Boîte |
| `boite_table.py` | L'effet Boîte : une boîte derrière un texte, ses lignes, ses mots ou ses lettres |
| `bow.py` | La trajectoire d'un trait, courbée à la main par ses deux poignées comme dans Nemo : l'une au départ, l'autre à l'arrivée |
| `brosse_mines.py` | Les mines de crayon et les encres qui accrochent, calculées ici : une image longue de la quantité d'encre, de 0 à 1, qui va d'un bord à l'autre du trait et se répète sans couture |
| `brosse_motifs.py` | Les textures de brosse du kit, calculées ici : une image de la quantité d'encre, de 0 à 1, qui se répète sans couture |
| `brosse_trait.py` | Ce qu'une brosse fait d'un trait : pointes, pression, vitesse, plume plate, irrégularités, poils, points |
| `brosses_animation.py` | Les brosses de l'animation dessinée : les crayons du rough et du clean, les plumes et les feutres de l'encrage |
| `camera_math.py` | Les calculs du suivi de caméra 3D, sans Blender : trier ce qui bouge de ce qui est fixe, reconnaître un trépied, choisir deux images de départ, trouver le plan sous un clic |
| `cff.py` | Lettres d'une police CFF (Type 2), incluses dans un PDF ou un .ai |
| `cherche.py` | La liste des commandes que la recherche propose |
| `cles_forme.py` | La forme d'une accélération, sans son temps ni sa valeur : chaque poignée est comptée en part de l'intervalle voisin |
| `cloneur_table.py` | L'effet Duplicateur animé : ses réglages, rangés par groupes, ses listes et ses modèles prêts à l'emploi |
| `col_places.py` | Colonnes de droite de la timeline : leur place, leur largeur, leur ordre |
| `console_tri.py` | Le tri de la console, sans Blender : quelles commandes répondent à ce qu'on tape, et dans quel ordre |
| `couleurs.py` | D'une couleur de l'écran à une couleur de calcul, et retour ; et son écriture en six chiffres |
| `dispo_arbre.py` | La fenêtre découpée en zones, sous forme d'arbre : des colonnes de rangées de colonnes… Que du calcul : lire un arbre dans des rectangles, y poser ou en ôter une zone, retrouver les rectangles |
| `dispo_fournies.py` | Les dispositions fournies, et ce qu'on retient de chacune : celle qui est enregistrée, et les changements faits depuis |
| `dispo_gestes.py` | Lâcher quelque chose quelque part : quelle zone de dépôt est visée, et la disposition qui en sort |
| `dispositions.py` | Une disposition, sous forme de données |
| `ease_curve.py` | Les points d'une courbe de rythme : ajouter, déplacer, retirer, adoucir |
| `ecrire_modeles.py` | Comment une main écrit chaque lettre : ses traits, dans l'ordre, chacun dans son sens |
| `ecrire_ordre.py` | Les traits d'une lettre, dans l'ordre où une main les fait |
| `ecrire_squelette.py` | Le squelette d'une lettre : la ligne au milieu de ses traits, et l'épaisseur du trait en chaque point |
| `ecrire_table.py` | L'effet Écriture : un texte s'écrit tout seul, trait après trait, dans l'ordre où la main fait chaque lettre |
| `edit_place.py` | Où tombe chaque chose à l'écran dans le mode Edit, dans le plan comme en grand : une seule mesure pour les deux, et le glissement de l'un à l'autre |
| `edit_plan.py` | Le bac à sable du mode Edit : où est chaque montage, chaque carte, chaque zone, et dans quel ordre les flèches enchaînent les montages |
| `export_images.py` | Les suites d'images : PNG, EXR, TIFF ou JPEG, avec leur profondeur |
| `export_rive_cles.py` | Les clés de l'export Rive, sans rien de Blender : une courbe de Blender devient des clés de Rive, un réglage relevé image par image aussi, avec le moins de clés possible |
| `export_rive_rml.py` | L'écriture d'un projet Rive CLI (fichier .rml), sans rien de Blender : éléments, repères, clés, tracés, peintures |
| `expr_complete.py` | Ce qu'on propose pendant qu'on écrit une expression : le langage d'After, le JavaScript, les calques, les effets et leurs réglages |
| `expr_sur.py` | Garde-fou des expressions calculées en Python : un pilote natif garde son expression dans le fichier .blend, et Nemo la relit pour donner la valeur à une autre image que celle affichée |
| `expr_words.py` | Le menu des expressions : ce qu'on écrit le plus souvent, et ce que ça fait, en peu de mots |
| `feuille_numeros.py` | Les numéros des dessins, comme sur une feuille d'exposition : rangés sur le calque, image clé par image clé, ils suivent leur dessin quand il change d'image |
| `feuille_xdts.py` | Lire et écrire une feuille d'exposition au format .xdts, que s'échangent les logiciels d'animation dessinée : une ligne de titre, puis du JSON |
| `fichier_rendu.py` | Lire un gros fichier sans le charger en entier, et le rendre aussitôt lu |
| `figma_lu.py` | Ce que dit un document Figma, sans rien de Blender : cadres, géométrie, dégradés, images posées dans leur boîte, contours |
| `fill2d.py` | Le calcul du pot de peinture : trouver la zone fermée autour d'un point, trous compris, et en tirer un contour |
| `fla_formes.py` | Les formes d'un .fla → formes du document neutre (shapes2d.py) |
| `fla_images.py` | Les images rangées dans un .fla : telles quelles quand ce sont des JPEG, PNG ou GIF ; sinon dans le format sans perte du logiciel, à décoder |
| `fla_lu.py` | Un .fla ouvert : son archive, ses scènes, ses symboles, ses calques et ses images clés, tels qu'ils sont écrits |
| `fla_page.py` | Un .fla lu → ce qu'il faut poser : les calques de chaque scène et de chaque symbole, rangés comme build2d les attend, et le cadre de chaque symbole |
| `fla_temps.py` | Le mouvement dans un .fla : ce que devient chaque symbole, image ou texte d'une image clé à l'autre |
| `flou_film.py` | Le flou de mouvement d'une image filmée : la moyenne de ce qui se passe pendant que l'obturateur est ouvert, d'après le mouvement trouvé entre les images (image_entre.py) |
| `flow.py` | Intervalles « Enchaînés » : le mouvement traverse les dessins clés au lieu de s'arrêter sur chacun |
| `flybar_icones.py` | Les icônes de la barre flottante du dessin |
| `fract_table.py` | La table des effets de la famille « Fractales » : mêmes colonnes que fx_table.py, rangées par groupes à replier |
| `fusion_modes.py` | Les modes de fusion d'After |
| `fx_feu_fluide.py` | Le fluide de l'effet Feu : l'air, la chaleur, la fumée et les braises, avancés pas à pas sur des grilles |
| `fx_feu_foyer.py` | Ce qui brûle dans l'effet Feu : un foyer posé sur le calque, ou la forme du calque |
| `fx_feu_image.py` | Les images de l'effet Feu : ce que le fluide a calculé, rangé en trois couches dans un JPEG |
| `fx_feu_table.py` | L'effet Feu : un vrai fluide, calculé une fois puis rejoué |
| `fx_grains_table.py` | L'effet Particules : ses réglages, rangés par groupes, ses listes et ses modèles prêts à l'emploi |
| `fx_groupes.py` | Les effets à beaucoup de réglages les rangent par groupes, qu'on replie dans le volet comme dans la timeline |
| `fx_ordre.py` | Changer l'ordre des effets d'un calque : la pile après un déplacement, l'endroit visé par la souris, et les poignées des cartes retrouvées dans l'image du volet |
| `fx_pluie_table.py` | La table de la pluie sur la vitre, à la suite de fx_table_088.py : mêmes colonnes |
| `geste_champ.py` | Un nombre vient de changer dans un champ de Blender : l'a-t-on tiré à la souris, ou tapé ? Blender ne le dit pas, le système si |
| `glyphs.py` | Dessins des lettres incluses dans un PDF ou un .ai : polices TrueType et CFF (Type 2) |
| `icc.py` | Couleurs d'un document → sRVB : profils ICC (courbes et matrice, ou tables), CMJN, Lab, niveaux de gris |
| `image_entre.py` | Fabriquer l'image qui manque entre deux images d'un film : chercher où va chaque détail, puis faire la moitié du chemin depuis chacune des deux |
| `kitsu_api.py` | Parler à un serveur Kitsu : se connecter par le navigateur, lire, écrire, envoyer une vidéo |
| `kitsu_lu.py` | Ce que veulent dire les réponses de Kitsu : la taille et la durée d'un plan, la liste des tâches, les remarques et leurs dessins, chacun à son image |
| `lasso_coupe.py` | Le lasso, côté calcul : qui est dedans, et où couper |
| `liens.py` | Dessins liés : un seul dessin, posé sur plusieurs images |
| `lignes_texte.py` | Couper un texte en lignes |
| `liste_collee.py` | Une liste collée depuis un tableur, un mail ou un fichier : ses lignes, ses colonnes, et ce que veut dire chaque case |
| `machine.py` | Ce qui change d'un système à l'autre : touche Cmd ou Ctrl, dossiers, corbeille, ouverture d'un fichier, ffmpeg |
| `maille.py` | Maillage léger d'une image : des sommets, un bord, des triangles |
| `maille_poids.py` | Poids automatiques d'un maillage : quel os tire quel sommet, et combien |
| `maille_trace.py` | Contour automatique d'une image détourée : sa transparence devient un polygone de peu de sommets, autour de l'image et jamais dedans |
| `micro.py` | Écouter le micro choisi dans les réglages du système, sans rien installer : Windows, macOS et Linux ont chacun leur façon, tout le reste est commun |
| `pairing.py` | Quel trait devient lequel, d'un dessin à l'autre |
| `palette_fichiers.py` | Les palettes dans des fichiers : .ase, que lisent la plupart des logiciels de dessin, .gpl (Krita, GIMP, Inkscape), .css et .txt |
| `partage_box.py` | Demander à la box Internet d'ouvrir un passage vers cette machine, le temps d'un partage |
| `partage_code.py` | L'invitation à travailler à plusieurs : un code à copier, qui dit où joindre la machine et porte le secret qui ouvre et chiffre la liaison |
| `partage_entree.py` | Travailler à plusieurs : la porte |
| `partage_fil.py` | La liaison directe entre les machines qui travaillent ensemble : des messages, avec ou sans fichier, chiffrés d'un bout à l'autre |
| `pdf.py` | Lecteur de PDF, le format que Illustrator range dans ses fichiers .ai : objets, table des références, flux compressés |
| `pelure.py` | Les poses clés : ce que comptent la pelure d'oignon, J et K, F et Feuilleter |
| `perspective.py` | Le décor en perspective, en nombres : une pièce, une rue ou un immeuble, posés sur des points de fuite |
| `perspective_vue.py` | Le point de vue sur un décor en perspective, en nombres : plongée, contre-plongée, trois quarts, cadre penché |
| `planche_traits.py` | Les vignettes de la planche : un petit dessin fait de traits et d'aplats, calculé sans carte graphique et sans toucher à la compo |
| `police_unie.py` | Des lettres d'un seul tenant |
| `police_variable.py` | Lire une police variable (TrueType) : ses axes, et, pour ceux qu'on veut régler, les polices fixes dont le mélange redonne tous les états |
| `polices_google.py` | Les polices de Google Fonts : la liste, livrée avec le kit, et le fichier d'une police, demandé à Google une seule fois puis gardé sur la machine |
| `projet_zones.py` | Où est chaque chose dans le panneau Projet |
| `prores_couleurs.py` | Un ProRes dit ses couleurs à deux endroits : une fois pour le fichier, une fois dans chaque image |
| `psd_lu.py` | Lire les octets d'un fichier Photoshop : compressions, descripteurs, couleurs |
| `relations.py` | Ce que les traits d'un dessin sont les uns pour les autres : qui touche qui, à quel endroit et de quel côté |
| `remarques.py` | Les commentaires à l'image : leur forme, et comment deux listes se réunissent sans rien perdre |
| `rendu_partage_images.py` | Un rendu à plusieurs machines : vérifier une image reçue sans l'ouvrir |
| `rendu_partage_plan.py` | Un rendu à plusieurs machines : qui calcule quelle image |
| `reperes_compo.py` | Les repères de la compo : leur place, en pixels ou en pourcentage, et leur couleur |
| `rig_math.py` | Les calculs de Shapper Pins, en pixels de calque : influences, déformation, bras à deux os, ressorts et vent |
| `rig_zone.py` | Influences qui suivent la forme : la distance entre un point et un pin se mesure dans la matière, sans traverser le vide |
| `rive_atelier.py` | L'atelier des calques Rive : un seul fil, à part, joue les .riv et écrit leurs images pendant qu'on travaille |
| `rive_moteur.py` | Le moteur officiel de Rive, appelé depuis Python : ouvrir un .riv, savoir ce qu'il contient, le faire avancer, en tirer des images |
| `roto_sam2.py` | Détoure un sujet avec SAM 2, lancé par le Python que l'utilisateur a choisi dans les préférences : Blender et le kit ne contiennent ni PyTorch, ni le modèle |
| `shapes2d.py` | Un document vectoriel tel que lu dans un SVG, un .ai ou un PDF, avant d'en faire des calques |
| `shapes_motif.py` | Un motif d'un document vectoriel : son dessin répété dans une forme |
| `son_force.py` | La force d'un son telle que l'oreille la mesure (norme BS.1770, en LUFS), et de quoi l'amener au bon niveau : les passages faibles un peu remontés, les cris un peu retenus, et aucune saturation |
| `son_net.py` | Nettoyer une voix : le bruit qui ne change pas (souffle, ventilateur, ronflement) s'apprend dans les moments les plus calmes de chaque bande de fréquences, puis se retire (gain « log-MMSE » d'Ephraim et Malah) |
| `son_regle.py` | Régler un son : égaliseur, « s » adoucis, compresseur, réverbération |
| `son_vitesse.py` | Lire un son à une autre vitesse, qui peut changer en route, s'arrêter ou repartir à l'envers |
| `sons_fournis.py` | Les sons fournis avec le kit : leur nom affiché, et d'autres mots pour les trouver |
| `souligne_table.py` | L'effet Soulignement : un trait sous les mots, qui s'écarte des jambages |
| `style.py` | Les couleurs de l'interface : les mêmes que dans Nemo |
| `suivi_zone.py` | Suivre un morceau d'image d'une image à l'autre : des détails francs de la zone, et le mouvement qu'ils ont en commun (déplacement, rotation, échelle) |
| `svg_lu.py` | Les mots d'un SVG : nombres, longueurs, matrices, couleurs, tracés, feuille de style |
| `svg_trace.py` | Les tracés de l'export SVG, sans rien de Blender : écrire, couper à la longueur, retrouver des courbes de Bézier dans un contour en facettes, faire le tour d'un trait au pinceau, poser des étapes de dégradé |
| `sysfonts.py` | Retrouver sur la machine la police qu'un document demande, d'après la table des noms des fichiers de police |
| `tempo_calcul.py` | Le tempo : où tombent les temps et les mesures, le tempo que l'on tape, et celui d'une musique |
| `text_anim.py` | Ancien animateur de texte (jusqu'à la 0.4) : ce qu'il faut pour montrer les réglages des projets qui l'utilisent |
| `text_field.py` | Un champ de code : texte, curseur, sélection, annulation, parenthèses fermées toutes seules, couleurs |
| `text_recettes.py` | Les animations de texte composées : rebonds, grandes arrivées, passages et mouvements sans fin |
| `ties.py` | Les paires de traits choisies à la main : ce qui est écrit sur les traits, et ce que le calcul en fait |
| `tint.py` | La couleur suit le trait : entre deux dessins, le bord d'un aplat du pot de peinture reste accroché aux traits qui l'entourent, au lieu de passer tout droit d'un contour à l'autre |
| `tirer.py` | Tirer à la souris dans une vue : le même déroulé pour les outils qui bougent des poignées (os, points d'un tracé) |
| `tl_appui.py` | Où la souris a vraiment appuyé |
| `tl_survol.py` | Ce que la souris survole dans la liste de la timeline |
| `track_math.py` | Les calculs du suivi : similitudes (déplacement, rotation, échelle) entre deux nuages de points, lissage, recadrage |
| `traits_compares.py` | Comparer deux traits : place, forme, sens |
| `verr_maj.py` | La touche Verr |
| `voir_place.py` | Où ouvrir un viewer de plus : là où le plus petit de tous reste le plus grand |
| `voix.py` | Quelle bouche pour quel son ? On écoute la voix par petits bouts : le niveau, le souffle, puis l'équilibre entre grave, médium et aigu, qui dit si la bouche est ouverte et si les lèvres avancent |
| `vues3d.py` | Les vues 3D d'une compo, comme dans le menu d'After : la caméra, les six faces, et trois vues libres qu'on tourne |
| `zones_feuille.py` | Toutes les zones fermées d'un dessin, d'un seul coup : là où le pot de peinture en cherche une autour d'un clic, on numérote ici la feuille entière |
| `zones_paires.py` | Reconnaître les zones d'un dessin sur un autre : la tête reste la tête, le bras gauche le bras gauche, même si le personnage a bougé, tourné ou changé de taille |

## Layers

The comp, its layers, the effects, the render.

| File | What it does, in its own words |
|---|---|
| `a_leur_place.py` | Recalculer une compo sans déranger celle qu'on regarde |
| `ai_images.py` | Les images, les dégradés et les motifs d'un .ai ou d'un PDF |
| `ambiance.py` | L'ambiance d'une compo : une image tout autour, qui éclaire les modèles 3D et se reflète dedans |
| `anchor.py` | Point d'ancrage animable, comme dans After : chronomètre, clés, expressions, Z en 3D |
| `ancien_nom.py` | Nemo Kit s'est appelé After Kit jusqu'à la 0.5 : ses projets, ses réglages et ses boutons d'alors restent bons |
| `anciens_mots.py` | Les noms d'avant la 0.7, dans un texte |
| `ancre.py` | Point d'ancrage : le lire, sans rien changer au calque |
| `anim2d.py` | Mode Animation 2D, comme dans Nemo : la même compo et les mêmes calques, mais une timeline de cases pour dessiner image par image |
| `apercu_cadre.py` | L'aperçu en mémoire : la compo prise en entier, quels que soient le zoom, la place et l'angle de la vue |
| `apercu_cles.py` | L'aperçu en mémoire : la clé de chaque image |
| `apercu_course.py` | Qui calcule l'aperçu d'une compo le plus vite, sur cette machine : le moteur 2D ou Blender ? Le temps qui sépare deux images le dit : tout y est, dessin de la carte graphique, ouvertures de la compo, retours à la vue |
| `apercu_durable.py` | L'aperçu sur le disque : le nom d'une image qui vaut encore à la prochaine ouverture du projet |
| `apercu_envoi.py` | Donner à Blender une image du moteur 2D : RGBA 8 bits, première ligne en haut, opacité non multipliée |
| `apercu_fiche.py` | L'aperçu en mémoire : la fiche d'un élément du projet (calque, matière, arbre de nœuds, compo) |
| `apercu_garde.py` | L'aperçu en mémoire : les images gardées, et l'ordre où on les remplit |
| `apercu_image.py` | L'aperçu en mémoire : prendre la compo à une image donnée, la garder sur la carte graphique, la remontrer |
| `apercu_lus.py` | L'aperçu en mémoire : parmi les propriétés ajoutées à une compo, celles qui comptent pour l'image |
| `apercu_modele3d.py` | Les modèles 3D importés dans l'aperçu : ouvre le moteur 3D à côté de celui des calques, et garde ce qu'il a déjà reçu d'une série d'images à l'autre |
| `apercu_moteur.py` | L'aperçu en mémoire, calculé par le moteur 2D quand il sait dessiner la compo : la même image que l'export, plusieurs fois plus vite |
| `apercu_objectif.py` | L'aperçu en mémoire d'une compo qui a un flou de profondeur |
| `apercu_range.py` | L'aperçu : ce qui passe de la mémoire au disque, et retour |
| `apercu_son.py` | L'aperçu en mémoire : le son de la zone lue, monté d'après les bandes de la compo et leurs niveaux, puis rejoué en boucle |
| `apercu_yeux.py` | L'aperçu en mémoire : ce qui décide quels calques se voient, hors des fiches |
| `aplats.py` | La matière unie d'un calque : la faire, lire sa couleur |
| `attache.py` | Changer le parent d'un calque sans rien changer à l'image ni aux clés |
| `au_calme.py` | Pendant la lecture, les panneaux se redessinent à chaque image |
| `autokey.py` | Comme dans After, toucher une propriété déjà animée pose une clé, au clavier, à la souris ou dans un champ ; les autres restent sans clé |
| `autre_projet.py` | Reprendre des calques, ou une compo entière, d'un autre projet : on regarde ce qu'il contient sans l'ouvrir, puis on en copie ce qu'on a choisi |
| `axes.py` | Les axes réglables d'un texte écrit avec une police variable : graisse, largeur, inclinaison… Chacun est un réglage du calque, avec sa ligne et ses clés dans la timeline |
| `axes_noeuds.py` | Les nœuds d'une police variable : le dessin de chaque lettre est mélangé entre la police de départ et une police fixe par zone, puis les lettres suivantes sont poussées d'autant |
| `axes_pose.py` | Les modificateurs d'une police variable sur un calque texte : la part de chaque animateur, puis le mélange des dessins |
| `bench.py` | Ce que partagent les outils de l'onglet « Outils » : le volet, les calques choisis, des courbes de Bézier simples tirées de valeurs image par image |
| `blending.py` | Modes de fusion et caches, directement dans la matière du calque (visibles en direct dans la vue) |
| `blur.py` | Flou de mouvement calque par calque, comme dans After : un interrupteur sur la compo, un sur chaque calque |
| `boite.py` | L'effet Boîte, en nœuds : mesurer le texte, ses lignes, ses mots ou ses lettres, choisir lesquels, placer une boîte derrière chacun et la dessiner |
| `boite_anim.py` | Les arrivées et les départs tout prêts de l'effet Boîte : ils posent les clés d'Ouverture et de Fermeture à partir de la tête de lecture |
| `boite_coupe.py` | Le texte et sa boîte se découpent l'un l'autre : texte visible seulement dans la boîte, boîte trouée par le texte, couleur qui change, texte découvert au passage |
| `boite_forme.py` | Le dessin d'une boîte, en nœuds : son contour point par point, d'après son rectangle |
| `boite_pose.py` | Ce que l'effet Boîte demande au calque : quels nœuds poser, quelles lignes, quels mots ou quelles lettres encadrer |
| `bouches.py` | La planche de bouches : quel dessin du calque sert à quel son, puis la suite de bouches posée sous une voix |
| `brosse_texture.py` | Une image sur les traits d'un dessin : répétée ou étirée le long du trait, ou tamponnée à chaque point |
| `brosses.py` | Les brosses du dessin : celle qu'on tient, les modèles du kit et ceux qu'on garde |
| `brosses_rayon.py` | Le rangement des brosses : les familles du kit, mes dossiers, les favoris, la recherche, et les fichiers à donner |
| `bucket.py` | Pot de peinture d'Animation 2D : cliquer dans une zone fermée la remplit, glisser règle la direction du dégradé |
| `build2d.py` | D'un document vectoriel (shapes2d.py) à des calques : formes modifiables à la plume, dossiers, caches, images et textes |
| `caches.py` | Les caches d'un calque, les siens et ceux de ses dossiers |
| `caches_lecture.py` | Qui sert de cache à qui, prêt à montrer |
| `cadence.py` | Changer la cadence d'une compo sans changer sa vitesse |
| `cadrage.py` | Un plan filmé dans une feuille plus grande que l'image : la compo dessinée est posée dans une autre, et deux clés de position et d'échelle l'y font glisser d'un cadre à l'autre |
| `cadres.py` | Le cadre d'un calque ou d'un dossier, dans son propre repère |
| `cases.py` | Les cases choisies dans la grille des dessins, et les images qu'elles visent |
| `cases_groupe.py` | Œil, solo et cadenas : la case d'un calque choisi vaut pour tous les calques et dossiers choisis, comme dans After |
| `cells.py` | La timeline de cases du mode Animation 2D, dessinée et manipulée comme celle de Nemo |
| `chrono.py` | Le chronomètre d'une propriété : une première clé, ou plus aucune |
| `cles_vers.py` | Sur quels calques vont les clés collées |
| `cloneur_espace.py` | Duplicateur animé en 3D : la profondeur de chaque copie, la sphère, l'hélice, un tracé ou un volume suivis pour de bon, l'ensemble qui tourne |
| `cloneur_pose.py` | Pose les réglages du Duplicateur animé sur un calque, à la mesure de son dessin : des copies qui ne se couvrent pas dès le premier clic |
| `coins.py` | Les coins arrondis d'une forme |
| `coloriage.py` | Colorier toute une suite d'après un modèle : un dessin déjà colorié (ou la fiche couleur d'un personnage, sur un autre calque) donne ses couleurs à tous les autres |
| `comp.py` | La compo : vue de dessus, 100 px = 1 unité, X/Y comme dans After (Y vers le haut) |
| `comp_cadre.py` | Compo posée dans une autre : son cadre, qui la coupe à la taille de sa compo d'origine, ses durées et sa cadence |
| `comp_copie.py` | Compo posée dans une autre : copier ses calques vers l'origine, ou de l'origine vers le reflet |
| `comp_empreinte.py` | Compo posée dans une autre : l'empreinte d'un calque, qui dit s'il a changé d'un côté ou de l'autre |
| `comp_joue.py` | Comment une compo posée se lit : une fois, en boucle, en aller-retour, à l'envers ou sur une seule image, à sa vitesse, d'une image à une autre |
| `comp_layer.py` | Une compo posée dans une autre, comme un calque |
| `comp_lien.py` | Compo posée dans une autre : ses marques, et ce qu'elles disent |
| `comp_lu.py` | Quelle compo montre un dossier, et lesquelles s'emboîtent |
| `comp_retour.py` | Revenir dans une compo par le sélecteur de scène de Blender : ses compos posées s'accordent aussitôt, comme par la navigation du kit |
| `compo_objet.py` | Une compo affichée sur un objet 3D : un texte sur une boîte, un écran allumé, un logo qui se reflète |
| `convert.py` | Formats que Blender ne sait pas lire : convertis par sips (Mac) ou par ffmpeg s'ils sont sur la machine |
| `correction.py` | Reporter une correction d'un dessin sur les autres : on corrige un dessin avec n'importe quel outil, et ce qui a changé passe aux traits qui lui répondent ailleurs |
| `couleur.py` | Calque de couleur : le pot peint sur un calque à part, juste sous le trait, pour toute la suite de dessins, intermédiaires compris |
| `couleurs_dessin.py` | Le fond et le contour du dessin image par image : les mêmes carrés que pour les calques |
| `couleurs_vue.py` | Les réglages de couleur de Blender (AgX, exposition, contraste, courbes…), mis dans une table que lit le moteur : l'image se mélange en lumière linéaire, puis passe une fois par la table |
| `courbes.py` | Les courbes d'animation d'un objet, vues sans rien d'autre du kit |
| `curseur_frappe.py` | L'effet Curseur de frappe : une barre qui clignote juste après la dernière lettre visible du texte |
| `curves.py` | Effet Courbes : la courbe vit dans un petit groupe de nœuds par effet, branché dans toutes les matières qui la suivent |
| `decor.py` | Une scène 3D dans une compo, comme un calque : elle s'y voit par sa propre caméra, avec ses lumières et son ciel, et ses objets cachent les calques placés derrière eux |
| `decor_duree.py` | Le début et la fin d'un objet de la scène 3D : hors de sa barre, l'objet et ce qu'il porte ne se voient pas |
| `decor_duree_lue.py` | Le début et la fin d'un objet de la scène 3D, tels qu'ils sont écrits sur lui |
| `decor_lumiere.py` | Les lumières et le ciel d'une scène 3D posée dans une compo |
| `decor_marques.py` | Les marques d'une scène 3D posée dans une compo (decor.py), et ce qu'elles disent à ceux qui parcourent les calques |
| `decor_objets.py` | Les objets d'une scène 3D dans la timeline de la compo qui la montre : sous le calque de la scène, chacun a sa ligne, ses propriétés et ses clés |
| `decor_pose.py` | La place d'une scène 3D dans une compo : ce n'est pas la caméra de la compo qui va dans la scène, c'est la scène qui vient devant elle |
| `decor_veille.py` | Garde une compo d'accord avec la scène 3D qu'elle montre (decor.py) : un objet ou une lumière ajoutés, une autre caméra, un autre format |
| `dessins_curseur.py` | « Dessin au curseur » suit ses dessins quand ils changent d'image, d'où que vienne le déplacement (appelé par anim2d) |
| `dims.py` | Séparer les dimensions : X, Y et Z ont chacun leur ligne, leur chronomètre et leur courbe |
| `dims_lues.py` | Dimensions séparées : lesquelles, et leur chronomètre |
| `documents.py` | Documents d'Illustrator, de Photoshop et SVG : en métrage (une image) ou en composition (tous leurs calques), comme à l'importation dans After |
| `donnees.py` | Les tableaux de données du projet (JSON, CSV, TSV) : une expression les lit avec footage("tableau.csv") |
| `dossier.py` | Un dossier et son contrôle : lire lequel va avec lequel |
| `dossier_effets.py` | Les effets et l'opacité qu'un dossier transmet à son contenu : lesquels |
| `dossier_ouvert.py` | Ouvrir un dossier : on n'y voit que lui, et il reçoit les calques créés pendant ce temps |
| `dossiers_lus.py` | L'arbre des dossiers, dans l'ordre de la timeline : le lire, y retrouver un calque |
| `drawings.py` | « Dessins » : dans l'onglet Motion, les dessins d'un calque 2D sont une propriété à clés, une clé par dessin |
| `eclairage.py` | Des lumières qui éclairent les calques, et des calques qui se font de l'ombre |
| `ecrire.py` | L'effet Écriture, en nœuds |
| `ecrire_anim.py` | Les clés de l'effet Écriture : le texte s'écrit à partir de la tête de lecture |
| `ecrire_glyphe.py` | Le contour d'un caractère dans une police, tel que Blender le dessine, et sa découpe en mémoire : une lettre déjà vue ne se recalcule pas |
| `ecrire_maille.py` | La lettre découpée pour s'écrire : une surface à son contour exact, où chaque point sait à quel moment la plume y passe |
| `ecrire_pose.py` | Ce que l'effet Écriture demande au calque : la partition du texte et ses lettres découpées, rangées dans un maillage caché |
| `ecrire_reperes.py` | Les repères de l'écriture : une pastille numérotée au départ de chaque trait et une flèche le long de son chemin, comme sur un cahier d'écriture |
| `edit_catalogue.py` | Les assets du mode Edit qui ne sont pas des fichiers : titres et habillages |
| `edit_clips.py` | Le montage d'une compo : chaque calque est un plan, posé sur une piste |
| `edit_film.py` | Le film d'une zone : une vraie compo, dont les calques sont les montages posés, dans l'ordre des flèches |
| `edit_fondu.py` | Les transitions du mode Edit, justes au rendu : un effet du kit, animé au début du plan qui arrive, pendant que le plan d'avant continue dessous |
| `edit_range.py` | Le plan du mode Edit, écrit dans le projet : un groupe de nœuds caché porte les places en texte, et un lien vers chaque compo, image ou son |
| `edit_rogne.py` | Les retouches fines d'un montage : rogner en refermant le trou, déplacer une coupe, faire glisser le contenu d'un plan, le faire coulisser entre ses voisins, changer sa vitesse, extraire un passage |
| `empile.py` | Poser un calque dans la compo, et tenir la profondeur de tous dans l'ordre de la timeline |
| `encres.py` | La couleur des dessins d'un calque, rangée avec eux |
| `entree_sortie.py` | Le point d'entrée et le point de sortie d'une vidéo ou d'une suite d'images, choisis dans la visionneuse (visionneuse.py) |
| `espace.py` | Dessiner dans l'espace : un calque de dessin dont les traits ont leur vraie place en 3D, un plan qui dit où va la main, et des volumes pour se guider |
| `export_rive.py` | Export Rive : la compo devient un projet Rive CLI (rive.yaml, scene.rml et ses images), un artboard et une timeline dont les clés restent des clés |
| `export_rive_formes.py` | Ce que dessine un calque, en éléments Rive : tracés fixes ou animés, fond, contours, dégradés, images |
| `export_rive_lu.py` | Ce que l'export Rive relève dans une compo : les clés d'une propriété telles quelles quand elles suffisent, sinon sa valeur image par image ; la place des calques ; quand on les voit |
| `export_rive_masques.py` | Les caches et les masques d'un calque dans Rive, qui ne sait que découper : garder ce qui est dans un tracé, ou ce qui est en dehors |
| `export_rive_scene.py` | Le montage d'une compo en un artboard Rive : la hiérarchie des calques et de leurs parents, les opacités, les découpes, l'ordre d'affichage |
| `export_svg.py` | Export SVG : l'image courante en dessin vectoriel, pour Illustrator, Figma ou une page web |
| `expose.py` | Réglages exposés : ce qu'une compo laisse régler de l'extérieur, exemplaire par exemplaire (docs/REGLAGES_EXPOSES.md) |
| `expose_calque.py` | Ce qu'un calque peut laisser régler : son texte, sa police, ses couleurs, son image, sa place, et les réglages de ses effets |
| `expose_copies.py` | Les copies d'une compo, vues comme les lignes d'un tableau : une colonne par réglage exposé |
| `expose_habit.py` | Un exemplaire porte ses réglages exposés (expose.py) : ses valeurs vont dans les reflets de ses calques, et ne remontent jamais à l'original |
| `expose_propose.py` | Ce que le kit propose d'exposer tout seul : les textes, les couleurs que plusieurs calques partagent, les images fixes |
| `expose_variantes.py` | Les variantes d'une compo : des séries de réglages qui portent un nom (une langue, une couleur, un client), rangées dans l'original et posées d'un clic sur n'importe quel exemplaire |
| `expose_video.py` | Une vidéo échangée sur un exemplaire d'une compo (expose_habit.py) : le reflet lit l'autre fichier, à sa cadence et sur sa longueur, au moment où commence celle du modèle |
| `expr.py` | Les deux expressions qu'on tape tous les jours dans After : wiggle et loopOut, posées sur les courbes de la propriété |
| `expr_3d.py` | Les expressions des objets d'une scène 3D montrée dans une compo |
| `expr_actif.py` | Ce qu'une expression sait d'un calque montré ou non, et d'une compo qui n'existe pas |
| `expr_commandes.py` | Écrire, couper, figer une expression |
| `expr_empreinte.py` | L'empreinte des clés qu'une expression a lues : si elle change, l'expression se recalcule |
| `expr_notes.py` | Les expressions rangées sur un calque, et leurs derniers résultats |
| `expr_places.py` | toComp et ses voisines : où tombe, dans la compo, un point d'un calque ; et, d'un objet de la scène 3D, où sa caméra le montre |
| `expr_reflet.py` | Les expressions des calques d'une compo posée |
| `expr_valeurs.py` | Les valeurs que lisent et écrivent les expressions : clés, unités, courbes calculées |
| `exprs.py` | Expressions d'After, en JavaScript, sur n'importe quelle propriété |
| `feuille.py` | La feuille d'exposition : une colonne par calque de dessin, une ligne par image, et dans chaque case le numéro du dessin montré |
| `fichiers.py` | Les petits fichiers de réglages du kit : lire, et garder |
| `figma_texte.py` | Un texte de Figma → un vrai texte de Blender : cadre, interligne, alignements, un deuxième style et des couleurs dans la même phrase |
| `figma_web.py` | Demander un fichier à Figma, avec la clé d'accès de la personne |
| `film.py` | Lire les images d'une vidéo une par une, sans toucher à la compo |
| `film_apercu.py` | L'aperçu en mémoire d'une compo qui en montre d'autres « par leur caméra » |
| `film_effets.py` | Les calques d'effets d'une compo filmée, dans la vue : la scène qui la filme (filmed.py) porte leur compositeur, et film_vue.py la dessine à travers lui |
| `film_garde.py` | L'image de chaque compo filmée, gardée à part : elle ressert quand le même moment revient, ou quand on n'a changé que le reste de la compo |
| `film_marques.py` | Les marques d'une compo posée « par sa caméra » (filmed.py), et ce qu'elles disent à ceux qui parcourent les calques |
| `film_pile.py` | La pile d'une compo filmée, dans la vue : quand un calque d'effets, un mode de fusion ou un dossier composé d'un bloc s'y trouve entre d'autres calques, elle se dessine par tranches, comme au rendu |
| `film_rendu.py` | Le rendu d'une compo montrée par sa caméra (filmed.py) : le compositeur calcule la scène qui la filme, puis pose son image à la place de la feuille |
| `film_vue.py` | La vue d'une compo montrée par sa caméra (filmed.py) : la carte graphique dessine la scène qui la filme dans l'image de sa feuille, vite pendant un geste, finement au repos |
| `filmed.py` | Une compo posée « par sa caméra » : Blender la filme pour de bon, avec sa caméra, ses lumières, son décor et son moteur, et l'image obtenue se pose ici sur un plan, sa « feuille » |
| `finesse.py` | Combien de fois Blender calcule chaque image pour lisser les bords |
| `folder_time.py` | Le temps d'un dossier, comme le remappage temporel d'une précomp : une propriété animée dit quelle image du dossier on lit |
| `folders.py` | Dossiers de calques (Cmd+G) |
| `follow.py` | Suivre un tracé : un calque attaché au début, à la fin ou à une position d'une forme, orienté dans le sens du chemin |
| `fond_contour.py` | Le fond et le contour d'une forme ou d'un texte |
| `footage.py` | Importer images, vidéos, séquences et sons comme des calques (fichier ou glisser-déposer) |
| `formats.py` | Les documents que le kit sait ouvrir, par extension, et ce qu'on apprend d'un fichier sans l'ouvrir dans Blender |
| `formes_coupe.py` | Couper un calque en ses formes, ses lettres ou ses lignes |
| `fract_3d.py` | Les fractales en volume : un rayon part de l'œil et avance, à chaque pas, de la distance qui le sépare de la forme |
| `fract_bruit.py` | Le bruit fractal complet : des couches de bruit de plus en plus fines, chacune tournée, décalée et pliée comme on veut |
| `fract_cercles.py` | Les fractales de cercles : chaque point se retourne dans un cercle (le dedans passe dehors), se replie, et recommence |
| `fract_ensembles.py` | Les fractales qui comptent combien de tours il faut pour s'échapper, ou pour arriver : Mandelbrot, Julia et leurs cousines, Newton, Lyapounov |
| `fract_figures.py` | Les fractales géométriques : une figure se copie dans ses propres coins, encore et encore |
| `fract_noeuds.py` | Ce que les fractales partagent : des tours de calcul dans une matière, des nombres complexes, la fenêtre sur le dessin, les palettes, le relief et la sortie |
| `fusion.py` | Les modes de fusion d'After, dans la vue et au rendu |
| `fusion_ecran.py` | Les modes de fusion d'After, dans la vue : l'écran posé devant la caméra, et la petite scène à part de chaque calque d'effets |
| `fusion_menage.py` | Les scènes de passage d'un rendu (fusion.py, filmed.py) : les vider, et tout enlever quand il est fini |
| `fusion_ordre.py` | Les modes de fusion d'After : qui est fondu, et dans quel ordre |
| `fusion_tranches.py` | Les modes de fusion d'After, dans la vue : dessiner une tranche de la pile, et fondre deux images par la carte graphique |
| `fusion_vue.py` | Les modes de fusion d'After, dans la vue : quand refaire l'image, et la suite des tranches |
| `fx.py` | Effets à la manière d'After : une pile par calque, réglages animables rangés dans le calque lui-même |
| `fx_alpha.py` | Les effets qui ne changent que la transparence d'une matière |
| `fx_audio.py` | Spectre du son et Onde du son : un calque de son, dessiné entre deux points ou le long d'un tracé |
| `fx_auras.py` | Ce que les effets de la 0.9 dessinent autour ou au-dessus d'une forme et d'un texte : lueur riche, néon, papier découpé, lampe, métal liquide, bords accordés au fond |
| `fx_bend.py` | Déformer, courber, plier : la géométrie des effets arrivés avec la 0.8 |
| `fx_brule.py` | Papier brûlé, arrivé avec la 0.8.5 : le calque noircit, rougeoie puis disparaît, tache par tache |
| `fx_build.py` | Monte la pile d'effets d'un calque : un modificateur par effet, dans le bon ordre, et les matières qui vont avec |
| `fx_cadre.py` | Le cadre d'un calque avant ses effets |
| `fx_calques.py` | Les calques d'effets d'une compo : lesquels, et le composite est-il le nôtre |
| `fx_cassette.py` | Cassette vidéo, arrivée avec la 0.8.5 : tout ce qui est dessous passe par un vieux magnétoscope |
| `fx_choisis.py` | Ce que la liste d'effets retient d'une fois sur l'autre : les favoris, les derniers posés, et la façon de la montrer |
| `fx_clip.py` | Copier un effet ou une propriété, comme dans After : on clique son nom (timeline ou volet Effets), Cmd+C, puis Cmd+V sur d'autres calques |
| `fx_cloneur.py` | Duplicateur animé : les copies d'un calque, rangées, variées et mises en mouvement sans clé sur chacune |
| `fx_color.py` | Effets de couleur et flou d'image : une chaîne de nœuds entre la couleur du calque et sa matière |
| `fx_comp.py` | Calques d'effets : leurs effets passent sur ce qui est dessous |
| `fx_dedans.py` | Ce qui se lit près du bord d'un calque, vers l'intérieur : ombre intérieure et bords en relief |
| `fx_degrade.py` | Dégradé à étapes : jusqu'à huit couleurs, en ligne droite ou en cercle, entre deux points qui se tirent dans la vue |
| `fx_dosage.py` | Combien un effet dosé compte en chaque point : écrit une fois, pour la matière d'un calque, sa géométrie et le composite d'un calque d'effets |
| `fx_dosage_images.py` | Doser un effet qui fait lire l'image d'un calque ailleurs (mosaïque, flou, ondulation…) |
| `fx_dosage_lu.py` | Doser un effet, ou le limiter à une zone : sa force de 0 à 100 %, et une ellipse, un rectangle ou un masque dessiné du calque hors duquel il n'agit pas |
| `fx_dosage_pose.py` | Poser un dosage sur un effet, l'enlever, choisir sa zone |
| `fx_double.py` | Cmd+D avec un effet choisi : son double juste après lui, avec ses réglages, ses clés, ses expressions et son nom |
| `fx_echelle.py` | Combien de pixels de l'image pour un pixel de la compo : au rendu, la définition choisie ; dans la vue, son zoom |
| `fx_edge.py` | Rétrécir ou élargir ce qu'on voit d'un calque : son bord recule ou avance, sa couleur suit |
| `fx_encre.py` | Hachures croisées et craie, arrivées avec la 0.8.8 : un calque redessiné à l'encre sur du papier |
| `fx_encre_dessin.py` | Hachures croisées et craie, arrivées avec la 0.8.8 : comment une clarté devient des traits ou du pigment |
| `fx_feu.py` | L'effet Feu dans un calque : une surface grande comme la compo, qui montre l'image du feu calculé pour ce moment, et les braises |
| `fx_feu_pose.py` | Calculer un feu et le donner à son calque : le fluide avance à côté pendant qu'on travaille, ses images s'écrivent dans un dossier près du projet, et ses braises dans un maillage caché |
| `fx_feu_releve.py` | Ce que l'effet Feu lit dans la compo avant de calculer : les réglages et la place du calque à chaque image, sa forme, et l'empreinte qui dit si un feu déjà calculé est encore le bon |
| `fx_feuille.py` | La matière d'une feuille de papier, arrivée avec la 0.9 : un grain très fin éclairé de côté, des nuages plus denses, quelques fibres |
| `fx_flou.py` | Le flou fin d'une forme ou d'un texte : une vraie cloche, calculée sur une grille serrée, au lieu d'un dégradé selon la distance au bord, qui laissait des marches et des arêtes |
| `fx_flou_image.py` | Les flous fins d'une image : chaque échantillon lit l'image en beaucoup d'endroits bien répartis, au lieu d'un seul au hasard |
| `fx_forme.py` | Forme réglable : rectangle, ellipse, polygone ou étoile dont la taille, les branches et les arrondis restent des réglages, avec des clés |
| `fx_geo.py` | Effets de forme : contour, ombre, lueur, flou des bords et déformations, en nœuds de géométrie |
| `fx_grains.py` | L'effet Particules, assemblé : qui est né, d'où, à quelle vitesse, où il en est, ses enfants, puis le dessin |
| `fx_grains_choc.py` | Les grains qui se cognent : ils avancent pas à pas depuis leur naissance, et regardent à chaque pas ce qu'ils vont toucher |
| `fx_grains_dessin.py` | Dessiner les grains : un carré tourné vers la caméra par grain, dont la matière tire un rond, une lueur, un nuage, une étoile ; ou un calque |
| `fx_grains_trace.py` | La trace d'un effet Particules : un maillage caché, un point par image, qui dit combien de grains sont nés, où était l'émetteur et ce que valaient les réglages à cet instant |
| `fx_grains_vie.py` | La vie d'un grain : sa taille, son opacité et sa couleur de la naissance à la fin |
| `fx_grains_vol.py` | Où est un grain à un âge donné : une formule, sans mémoire |
| `fx_juste.py` | Deux effets rendus faux avant la 0.8.8, justes sur un effet ajouté depuis |
| `fx_lecture.py` | Lire ce qui entoure un point, pour les effets arrivés avec la 0.9 : une même formule sert à l'image d'un calque, à une forme ou un texte, et à un calque d'effets |
| `fx_lentille.py` | Courbure d'objectif et brume de chaleur : où chaque pixel d'une image va lire, et où va chaque point d'une forme |
| `fx_lumieres.py` | Les lumières arrivées avec la 0.9 : lueur riche, néon, lampe qui éclaire un dessin, bords qui prennent la couleur du fond, fuites de lumière |
| `fx_lut.py` | Table de couleurs (.cube) : l'étalonnage d'un film, posé sur un calque ou sur toute la compo |
| `fx_maille.py` | Maillage souple : une grille de points posée sur le calque |
| `fx_matieres.py` | Un calque pris dans une autre matière, arrivé avec la 0.9 : gouttes qui fusionnent, papier découpé, métal liquide |
| `fx_more.py` | Effecteur de copies, tube et corde, extrusion : trois outils de Blender habillés en effets d'After, en nœuds de géométrie |
| `fx_motifs.py` | Images faites de rien, arrivées avec la 0.8.5 : cellules, lignes de vitesse, champ d'étoiles |
| `fx_noeuds.py` | Les nœuds d'une matière que tous les effets partagent : lire un réglage, retrouver l'image et la couleur d'origine, défaire |
| `fx_noir.py` | Enlever le noir, arrivé avec la 0.8.8 : un feu, une fumée ou une étincelle filmés sur du noir deviennent transparents, sans rien perdre de leur lumière |
| `fx_optique.py` | Ce que fait un objectif ou une pellicule, arrivé avec la 0.9 : le flou d'objectif, le flou progressif, le grain et les halos d'un vieux film |
| `fx_palette.py` | Couleurs arrivées avec la 0.8.5 : mélangeur de couches, couleurs en cycle, dégradé fluide |
| `fx_papier.py` | Aquarelle : tout ce qui est dessous devient un lavis sur du papier |
| `fx_parts.py` | Deux formes à régler : « Camembert » (part, anneau, jauge, morceaux) prend la place du dessin, à sa taille ; « Coins un par un » arrondit chaque angle à son rayon |
| `fx_passages.py` | Ce qui fait partir, arriver ou bouger un calque, arrivé avec la 0.9 : la page qui tourne, l'encre qui s'étale, les pixels triés, la secousse de caméra |
| `fx_path.py` | Opérations sur les tracés d'une forme ou d'un texte : fusion, angles arrondis, contraction, zigzag, décalage, réduction, et le trait lui-même |
| `fx_pieces.py` | Briser en morceaux et Particules |
| `fx_pile.py` | La pile d'effets d'un calque : lire ses effets, leurs réglages, et ce qui leur va |
| `fx_plis.py` | Papier froissé, arrivé avec la 0.9 : la feuille est faite de petites pyramides plates, grandes puis fines |
| `fx_pluie.py` | Pluie sur la vitre : une image, une vidéo ou tout ce qui est dessous, vus à travers une vitre mouillée |
| `fx_pluie_eau.py` | Pluie sur la vitre : l'eau elle-même |
| `fx_plus.py` | Effets arrivés avec la 0.8 |
| `fx_poussiere.py` | Partir en poussière, arrivé avec la 0.9 : le bord s'effrite grain par grain, le vent emporte des grains ronds de toutes tailles, et une brume de la même couleur les suit |
| `fx_remue.py` | Mouvements arrivés avec la 0.8.5 : bandes brouillées, ronds dans l'eau, dessin qui tremble, pixels étirés, verre cannelé, couleurs décalées |
| `fx_reseau.py` | Réseau de points : des points qui flottent dans la forme, reliés dès qu'ils sont assez près |
| `fx_reste.py` | Ce que la géométrie laisse à la matière : les morceaux d'une copie qui ne doivent pas se voir |
| `fx_rope.py` | Gravité sur un trait : la forme devient une ficelle qui tombe, pend et se balance |
| `fx_rope_suivi.py` | La ficelle se recalcule quand un réglage, son tracé ou son mouvement change |
| `fx_rough.py` | Contours bruts : ronge les bords du calque, comme une encre sèche, un papier déchiré ou de la rouille |
| `fx_shift.py` | Décalage temporel : chaque endroit d'une vidéo montre un autre moment, selon la lumière d'une carte |
| `fx_studio.py` | Un studio de photo réduit à une formule : ce que renvoie une surface polie selon où elle penche |
| `fx_table.py` | La table des effets : pour chacun, son nom, sa famille, les calques qu'il accepte et ses réglages ; et les noms anglais d'After qui y mènent |
| `fx_table_085.py` | La table des effets arrivés avec la 0.8.5, à la suite de fx_table_plus.py : mêmes colonnes |
| `fx_table_088.py` | La table des effets arrivés avec la 0.8.8, à la suite de fx_table_085.py : mêmes colonnes |
| `fx_table_090.py` | La table des effets arrivés avec la 0.9, à la suite de fx_table_088.py : mêmes colonnes |
| `fx_table_3d.py` | La table des effets d'un objet 3D : sa matière et ce qui le change, à la suite de fx_table_085.py, avec les mêmes colonnes |
| `fx_table_plus.py` | La table des effets arrivés avec la 0.8.2, à la suite de fx_table.py : mêmes colonnes |
| `fx_time.py` | Effets de temps : écho et postérisation temporelle |
| `fx_tons.py` | Couleurs et lumières arrivées avec la 0.8.2 : verre coloré, équilibre des couleurs, ondes en anneaux, reflets d'eau, mélange avec un autre calque |
| `fx_touches.py` | Peinture à l'huile, arrivée avec la 0.9 : de vraies touches posées l'une sur l'autre, des plus larges aux plus fines, chacune avec sa couleur, son sens et ses poils de pinceau |
| `fx_trames.py` | Trames arrivées avec la 0.8.5 : points d'imprimerie, pixels tramés, image en caractères, écran cathodique |
| `fx_turn.py` | Dessin au curseur : les dessins d'un calque (une rotation, une bouche, un clignement) défilent avec un réglage animable, plus avec la tête de lecture |
| `fx_under.py` | Ombre, lueur, contour et répétition d'un dossier entier : un objet posé sous ses calques, bâti sur la silhouette de tout ce qu'on y voit |
| `fx_unites.py` | L'unité de chaque réglage d'effet et son nom dans le volet : des %, des °, des px, et un curseur quand la valeur va d'un bout à l'autre |
| `fx_verre.py` | Du verre devant l'image, arrivé avec la 0.9 : une plaque de verre liquide, une loupe, une boule |
| `fx_volutes.py` | Dessins et couleurs arrivés avec la 0.9 : volutes d'encre, courbes de niveau, hologramme, garder une couleur |
| `garde_dessous.py` | Garder la transparence du dessous : le calque ne se voit que là où il y a déjà une image sous lui |
| `gestes_cles.py` | Déplacer des images clés sans les perdre : les poser, les trier à la fin du geste, régler leur influence, ajouter ou retirer du temps |
| `gfx.py` | Dessin 2D lissé (rectangles arrondis, traits, triangles) en un seul envoi à la carte graphique |
| `groupes_3d.py` | Les groupes 3D : un dossier qui tourne et s'éloigne d'un bloc, avec tout ce qu'il contient, et qu'un masque découpe d'un bloc |
| `hors_saisie.py` | Les commandes de calque qu'on peut lancer pendant l'écriture d'un texte, les points d'une forme ou le dessin : elles terminent d'abord ce travail, puis agissent sur le calque |
| `import_ai.py` | Lire un fichier Illustrator (.ai enregistré avec son PDF) ou la première page d'un PDF : calques, groupes, tracés, dégradés, découpes, textes et images |
| `import_figma.py` | Un cadre de Figma → un document de calques (shapes2d.py) |
| `import_fla.py` | Importer un .fla : chaque scène devient une compo, chaque symbole utilisé aussi, posé partout où il servait, avec sa position, son échelle et son heure |
| `import_psd.py` | Lire un fichier Photoshop (.psd, .psb) : calques à leur place avec leurs pixels, groupes, masques, masques d'écrêtage, opacités et modes |
| `import_svg.py` | Lire un SVG : groupes, tracés, formes, transformations, feuilles de style, dégradés, découpes, symboles, textes et images |
| `inbetween.py` | Dessins intermédiaires : le moteur de Nemo, adapté à Blender |
| `index.py` | Animer l'ordre des calques : la propriété « Index » fait passer un calque ou un dossier devant ou derrière les autres, avec des clés toujours maintenues |
| `jeu.py` | Jeu de dessins : un dossier, ou un calque dessiné, dont une seule image se montre à la fois |
| `jeu_dessin.py` | Jeu de dessins, ce qui touche au dessin : en faire un, le défaire, choisir son image ; et le calque dessiné, dont les dessins clés deviennent ceux du jeu |
| `jeu_os.py` | Jeu de dessins, le numéro qui suit un os : la main se ferme quand le poignet tourne, la tête passe du profil à la face |
| `jeu_vignettes.py` | Jeu de dessins : les formes de chaque dessin, pour sa vignette |
| `js.py` | Moteur JavaScript, pour les expressions et les scripts d'After |
| `jumeaux.py` | Intervalles jumeaux : entre deux dessins liés à deux autres, les intermédiaires sont les mêmes |
| `kease.py` | Pont avec Kease (add-on de Davide Boscolo, installé à part) : dans une compo, il travaille sur les clés choisies dans la timeline |
| `kease_appel.py` | Demander à Kease d'appliquer sa courbe |
| `keylabels.py` | Étiquettes de couleur sur les images clés, comme dans Nemo |
| `kitsu_plan.py` | Un plan de Kitsu dans une compo : la créer à sa taille et se souvenir de quel plan il s'agit |
| `lampes.py` | Les lampes d'une compo : les ajouter bien réglées, les tourner vers un calque, et dire quels calques elles éclairent (la matière est dans eclairage.py) |
| `langue.py` | Interface en français, en anglais ou en chinois, selon la langue de Blender |
| `lasso_main.py` | Ce que le lasso tient en ce moment, et tout ce qu'on peut en faire : bouger, copier, coller, effacer, ranger, recolorer |
| `lasso_traits.py` | Le lasso, côté dessin : ce qu'il tient, et ce qu'on en fait |
| `layers.py` | Créer et ranger des calques |
| `lecteur.py` | La partie « Blender sans Nemo Kit » de la vue : sans_kit.py la met bout à bout avec les formules de fusion_modes.py et la vue de fusion.py, et range le tout en clair dans le projet |
| `legeres.py` | Les versions légères des vidéos lourdes : une copie plus petite, dont chaque image se lit seule, prend la place de la vidéo tant qu'on travaille |
| `legeres_fils.py` | Fabriquer une version légère, dans un second Blender sans fenêtre ni kit : la vidéo se réduit image par image, dans un fichier où chacune se lit seule |
| `lettres.py` | Plusieurs styles dans un même texte : la couleur, la taille, la police, la hauteur et l'écart de quelques lettres |
| `lettres_3d.py` | Les lettres d'un texte qui basculent et avancent en profondeur |
| `lettres_choisies.py` | Pendant qu'on écrit : quelles lettres sont choisies, et leur donner un style |
| `lettres_etirees.py` | Les lettres d'un texte qui s'étirent : en largeur ou en hauteur, ou dans un seul sens avec une traînée qui s'efface |
| `lettres_flou.py` | Le flou de chaque lettre, donné par les animateurs de texte |
| `lettres_hasard.py` | Des lettres tirées au hasard à la place des vraies : elles défilent, puis chacune s'arrête sur la bonne |
| `lettres_noeuds.py` | Plusieurs styles dans un texte : les nœuds |
| `lettres_pieces.py` | Un texte à plusieurs styles, coupé en morceaux : la place vraie de chaque lettre, et le style que chaque morceau emporte |
| `liens_lus.py` | Les liens et les expressions simples d'un calque : les lire, les retirer |
| `links.py` | Pickwhip entre propriétés et expressions tapées, écrites comme dans After (pixels, %, degrés) et posées en pilotes Blender |
| `lit_calculs.py` | Ce que la carte calcule à la place de Blender pour habiller un morceau : la taille de l'image, ses sommets, ses nombres, et les étapes dans l'ordre |
| `lit_compo.py` | Lire une compo de Nemo Kit et la dire dans les mots du contrat (CONTRAT.md) |
| `lit_effets.py` | Un calque en lignes pour le moteur : sa forme, ses matières, et sous elle ses ombres et ses lueurs |
| `lit_etages.py` | Les effets d'un calque d'effets qui passent par des images plus petites : la lueur, faite d'images de moins en moins fines puis remises ensemble, et la mosaïque |
| `lit_flou_image.py` | Le flou d'une image, calculé d'un coup |
| `lit_formes.py` | Les formes d'un calque : sa surface évaluée par Blender, dont il ne reste que les contours, une forme par matière |
| `lit_instants.py` | Ce qui se dessine en plusieurs prises, puis se moyenne : le flou de mouvement (le temps que l'obturateur reste ouvert) et le flou de profondeur (la largeur de l'objectif) |
| `lit_lettres.py` | Un texte animé lettre par lettre : Blender écrit ses lettres une fois, puis elles bougent ici |
| `lit_masques.py` | Les masques et les caches d'un calque : un groupe d'images d'opacité, qui ne garde du calque que ce qu'il montre |
| `lit_matieres.py` | L'habit d'une forme : la couleur, l'opacité et, si elles changent d'un point à l'autre, l'image qui les remplace (dégradé, calque image, volet, effet de couleur) |
| `lit_perspective.py` | Un calque penché, ou vu de biais par une caméra en perspective |
| `lit_pile.py` | Ce qui se compose d'un bloc : les dossiers qui ont leur propre mode ou leur propre opacité, et les calques d'effets, qui agissent sur l'image de ce qui est dessous |
| `lit_plume.py` | Le contour progressif à largeur variable d'un masque : ce que vaut la largeur à chaque point de son bord |
| `lit_posees.py` | Les compos posées dans celle que lit le moteur 2D, pour l'aperçu : on ne lit que celles qui se voient |
| `lit_surface.py` | La surface d'un morceau, en triangles : gardée seulement quand sa matière y lit ce qu'une règle droite ne dit pas (une image tordue, une valeur qui change d'un point à l'autre) |
| `lit_video.py` | Les images d'une vidéo ou d'une suite, lues une par une par Blender dans une copie à part : la compo ne voit rien bouger |
| `maille_butee.py` | La butée d'un os posé sur une image : jusqu'où il plie |
| `maille_calque.py` | Rive Mesh pour Blender : un calque image posé sur un maillage léger qui suit son contour, plié par de vrais os Blender |
| `marques.py` | Couleur et nom des marqueurs |
| `marques_calque.py` | Marqueurs posés sur un calque, comme dans After : une image, un commentaire, une durée, une couleur |
| `masque_vif.py` | Le masque qu'on vient de choisir : Suppr et Cmd+D sont pour lui |
| `masques.py` | Les masques dessinés d'un calque |
| `matiere3d.py` | Habiller un objet de la scène 3D : sa matière et son opacité, réglées depuis la compo |
| `matiere3d_aspects.py` | Les aspects tout prêts d'un objet 3D : mat, métal, verre, néon… Un aspect n'est qu'un jeu de valeurs de sa matière (fx_table_3d.py) |
| `matiere3d_degrade.py` | Le dégradé d'un objet 3D : sa matière glisse de sa couleur vers une deuxième, le long de l'objet ou vers ses bords |
| `matiere3d_effets.py` | Les effets d'un objet 3D qui changent sa surface : sa couleur, un contour lumineux, une dissolution, un volet |
| `matiere3d_formes.py` | Les effets d'un objet 3D qui déplacent ses points : torsion, remous, éclatement |
| `matiere3d_noeuds.py` | La matière d'un objet 3D, en nœuds : quelques réglages simples, lus sur l'objet lui-même |
| `matiere3d_projet.py` | Poser sur un objet 3D une matière faite avec les nœuds de Blender, sans quitter la compo, puis reprendre celle d'avant |
| `matieres_copie.py` | Un calque copié a sa propre matière |
| `mattes.py` | Caches (« track mattes ») : un calque ne se montre qu'à l'intérieur d'un autre, ou de plusieurs |
| `mattes_boite.py` | La boîte et le soulignement d'un texte sous un cache exact (posé depuis la 0.8.9) : coupés net le long du cache, comme les lettres |
| `mattes_halos.py` | Une forme ou un texte qui sert de cache avec une ombre ou une lueur : ce halo ne montre qu'à la mesure de ce qu'on en voit, au lieu de compter comme un rectangle plein |
| `mattes_image.py` | Caches (« track mattes ») : lire les réglages d'un calque caché, ce que vaut son cache en chaque point, et la découpe |
| `mattes_lettres.py` | Un texte animé lettre par lettre sous un cache : redécoupées le long du cache, ses lettres gardent leur opacité, leur couleur et leur flou |
| `mattes_texte.py` | Un texte animé lettre par lettre qui sert de cache : il montre à la mesure de l'opacité de chaque lettre, de son flou et de ce qui reste de sa traînée |
| `media_noeuds.py` | La transparence d'un média, corrigée par quelques nœuds juste après son image, avant tous les effets |
| `mips.py` | Les versions réduites d'une image que le kit dessine sur la carte graphique |
| `modele3d.py` | Un modèle 3D (.glb, .gltf, .fbx, .obj) posé dans une compo comme un calque |
| `modele3d_copie.py` | Le dossier que dessine le calque d'un modèle 3D (modele3d.py) : le trouver, en donner une copie à un calque dont l'animation part à un autre moment, et jeter ceux qui ne servent plus |
| `modele3d_eclaires.py` | Les calques à plat qu'une lampe éclaire (eclairage.py), dans l'aperçu : le moteur 2D les dessine dans leur pleine couleur, puis les multiplie par une image de la lumière qu'ils reçoivent |
| `modele3d_lumieres.py` | Ce qui éclaire les modèles 3D importés, pour le moteur 3D de l'aperçu : l'image d'ambiance, le soleil qu'elle contient, les lampes de la compo, et d'où chacune regarde pour trouver ses ombres |
| `modele3d_mailles.py` | Les formes des modèles 3D importés, pour le moteur 3D de l'aperçu |
| `modele3d_matieres.py` | Lire les matières des modèles 3D importés, pour le moteur 3D de l'aperçu : celles que fabrique un fichier .glb, .fbx ou .obj |
| `modele3d_moteur.py` | Les modèles 3D importés d'une compo, dessinés par le moteur 3D du kit pour l'aperçu (apercu_moteur.py) : là où Blender calcule chaque image seize fois, une seule passe suffit ici |
| `modele3d_pieces.py` | Les pièces d'un modèle 3D importé, pour le moteur 3D de l'aperçu : ses maillages, leur place à chaque image, les os qui les plient |
| `modele3d_temps.py` | L'animation d'un modèle 3D : ses clés sont celles du fichier, lues depuis le début de son calque, à la vitesse et en boucle si on le veut |
| `modeles.py` | Mes modèles : des compos gardées hors de tout projet, dans le dossier du kit, à reposer dans n'importe lequel |
| `modes.py` | Modes de fusion d'Adobe et du web → ceux de Nemo Kit |
| `moteur_2d.py` | Le moteur 2D, vu de Python : l'enveloppe du contrat (CONTRAT.md) |
| `moteur_2d_case.py` | La planche des images du moteur 2D, telle que la carte la remplit (guillotiere 0.7 et vello_encoding 0.9, mêmes choix pas à pas) : ce qui n'y trouve pas de place ne se dessine pas, sans un mot |
| `moteur_2d_planche.py` | Ce que chaque dessin du moteur 2D demande à la planche des images (moteur_2d_case.py), et dans quel ordre les y ranger quand elles ne tiennent pas comme elles viennent |
| `moteur_3d.py` | Le moteur 3D de l'aperçu, vu de Python : l'enveloppe de sa bibliothèque (moteur_3d/CONTRAT.md) |
| `multiparent.py` | Multi Parent : un calque suit plusieurs parents, chacun avec une influence de 0 à 100 % qui s'anime, et passe de l'un à l'autre sans sauter |
| `net.py` | Petit constructeur de nœuds : net("Type", {entrée: valeur ou prise}, attribut=…) → nœud |
| `net_boucle.py` | Des calculs dans un groupe à eux, et une boucle dans le composite, qui n'en a pas : le tour est écrit une seule fois, dans un groupe de nœuds, et ce groupe se répète |
| `net_nid.py` | Des groupes de nœuds dans un groupe |
| `net_proche.py` | Chercher le point ou le bord le plus proche, sans le défaut de Blender 5.3 : il garde d'une image à l'autre un repérage du maillage, qui vise une mémoire rendue dès qu'un script a lu ce maillage |
| `noeuds_2d.py` | Lire ce que vaut une prise d'une matière, sans carte graphique : les nœuds que le kit pose, calculés par numpy |
| `noeuds_ecran_2d.py` | Les effets d'un calque d'effets, écrits dans le langage de la carte |
| `noeuds_fils.py` | Les fils qui arrivent à une prise |
| `nombres.py` | Écrire un calcul de nœuds comme une formule |
| `nommer.py` | Donner un nom à un calque, un dossier ou une compo posée ; les expressions qui le citent suivent |
| `noms_texte.py` | Un calque de texte porte le nom de son contenu, et le suit tant qu'on ne l'a pas renommé soi-même |
| `nul_suit.py` | Où est le point d'un tracé qu'un nul suit, à une image donnée : pour les expressions et les calculs de position |
| `nuls_points.py` | Des nuls sur les points d'un tracé, tous ou ceux qu'on a choisis : ils les tirent, ou ils les suivent |
| `objet_cache.py` | L'objet caché d'un calque : un maillage hors de la scène, que ses nœuds lisent |
| `ombres.py` | Les ombres de Blender coûtent la moitié du calcul d'une image, même sans rien pour en porter : une compo sans lampe s'en passe, à l'image près |
| `outil_actif.py` | L'outil en cours dans la vue, et le calque sur lequel il travaille |
| `paint.py` | Calque de peinture : des traits de Grease Pencil, convertis à la volée en vraie matière de calque |
| `pair_span.py` | Un intervalle ouvert dans « Paires de traits » : qui va avec qui, ce qu'on impose à la main, et ce que cela donne |
| `palette_biblio.py` | La bibliothèque de palettes : celles qu'on retrouve dans tous les projets |
| `paragraphes.py` | Les retraits d'un texte : la première ligne de chaque paragraphe, ses deux bords, et l'espace entre deux paragraphes, en pixels |
| `parents_commandes.py` | Multi Parent : ajouter, enlever, passer la main, choisir ce qui suit |
| `parents_lecture.py` | De qui un calque dépend, prêt à montrer : ses parents, la part de chacun à l'image affichée, celui qui commande, et la chaîne au-dessus |
| `parents_lus.py` | Multi Parent : lire les parents d'un calque, leur influence, et ce que chacun donne |
| `parents_matrices.py` | Multi Parent : les matrices des parents, à n'importe quelle image |
| `parents_passages.py` | Multi Parent : passer d'un parent à l'autre sans saut, recevoir les copies et les réglages venus d'ailleurs |
| `parents_pose.py` | Multi Parent : bâtir les contraintes et les nuls qui font suivre les parents, et les enlever |
| `partage_adresses.py` | Travailler à plusieurs : le fichier qui part ne dit pas où le projet est rangé sur cette machine |
| `partage_avis.py` | Travailler à plusieurs : les commentaires entre les machines |
| `partage_bac.py` | Travailler à plusieurs dans le bac à sable du mode Edit : chaque montage, carte, note, zone et flèche voyage à part, avec ce qu'il montre |
| `partage_bac_sur.py` | Travailler à plusieurs dans le bac à sable d'Edit : vérifier ce qui arrive |
| `partage_bilan.py` | Travailler à plusieurs : au calme, l'hôte dit où en est chaque compo, et chacun vérifie qu'il a la même |
| `partage_colis.py` | Travailler à plusieurs : mettre des calques dans un colis, et les sortir d'un colis reçu pour qu'ils prennent la place des leurs ici |
| `partage_empreinte.py` | Travailler à plusieurs : l'empreinte de ce qu'on dessine et règle, pour savoir ce qui vient de changer, et ce qui est déjà le même des deux côtés |
| `partage_etat.py` | Travailler à plusieurs : ce que chacun sait du projet commun |
| `partage_medias.py` | Travailler à plusieurs : les images, vidéos, sons et polices que cite le projet |
| `partage_messages.py` | Travailler à plusieurs : ce que se disent les machines, et ce qu'on fait de chaque message |
| `partage_pas.py` | Travailler à plusieurs : annuler sans danger |
| `partage_session.py` | Travailler à plusieurs : la session |
| `partage_sur.py` | Travailler à plusieurs : rendre sans danger ce qui arrive d'une autre machine |
| `peinture.py` | Le fond et le contour de la sélection : ce que montrent et changent les pastilles de la barre d'outils, le volet Caractère et la pipette |
| `pen_points.py` | Lire et écrire les points d'un tracé, en ajouter un |
| `perspective_suit.py` | Les traits posés sur un décor en perspective le suivent quand il change : chacun se souvient seulement de sa face, le sol ou un mur |
| `physics.py` | Physique 2D : les calques choisis tombent, roulent, se cognent et s'empilent |
| `physique_cles.py` | Les clés qu'un calque avait avant une simulation : rangées avec lui, coupées là où la chute commence, remises quand on enlève la physique |
| `physique_notes.py` | Ce qu'un calque était avant une simulation, noté sur lui : la note suit ses changements de temps et d'ancrage |
| `pinceau_garde.py` | Le projet garde la taille, l'opacité et la couleur de ses pinceaux de dessin |
| `pivot_place.py` | Déplacer le pivot d'un calque sans que son dessin bouge |
| `pixels.py` | Écrire des PNG, connaître la taille d'une image sans l'ouvrir, et ranger les images tirées d'un document (SVG, .ai, PSD) |
| `place_3d.py` | Où sont, à l'écran, les objets d'une scène 3D et les calques d'une compo, pour couper la scène en moins d'images (tranches_3d.py) |
| `planche.py` | La planche : les dessins clés d'un calque, ou d'une compo posée, vus comme un jeu de cartes |
| `plume_masque.py` | Le contour progressif à largeur variable : la largeur se règle point par point, elle passe de l'une à l'autre le long du tracé |
| `police_entiere.py` | Ouvrir une police depuis un fichier, chaque lettre d'un seul tenant |
| `polices_projet.py` | Les polices dont le projet se sert : qui les emploie, celles dont le fichier manque sur cette machine, et l'échange d'une police contre une autre partout |
| `poses.py` | Contrôleur de poses : des clés deviennent des positions d'une manette (centre, droite, gauche, haut, bas) ou d'un curseur (autant de poses qu'on veut) |
| `poses_faites.py` | Des clés aux positions d'une manette : la fabriquer, la brancher, la défaire |
| `poses_os.py` | Des poses qui suivent un os : le coude plie, et le dessin se corrige avec lui |
| `precomp.py` | Le dossier est une précomp : il a sa position, son échelle, sa rotation, son opacité, sa durée et ses effets |
| `precomp_attributs.py` | Précomposer en laissant les attributs dehors : tout ce qui est réglé ou animé sur un calque passe sur le contrôle de la compo posée à sa place |
| `precomp_choix.py` | Précomposer : ce qu'on emporte et ce qu'on laisse |
| `precomp_opacite.py` | Le dossier est une précomp : l'opacité et les effets que son contenu en reçoit, et l'ombre posée dessous |
| `presets.py` | Préréglages d'animation : les effets, les clés et les expressions d'un calque, gardés dans un fichier et reposés sur un autre |
| `presets_film.py` | La vignette animée d'un préréglage : douze petites images rendues d'une compo, réunies dans une planche de quatre sur trois |
| `presets_garde.py` | Garder et reposer un préréglage : des clés, des effets, l'animation d'un calque, des calques entiers ou toute une compo |
| `presets_rayon.py` | Le rayon des préréglages : les miens, rangés dans de vrais dossiers du disque, et ceux qui sont livrés |
| `profondeur.py` | Le flou de profondeur entre les calques 3D : net là où l'on fait le point, de plus en plus flou devant et derrière |
| `projet_liens.py` | Les liens du projet vers ses fichiers : retrouver ceux qui manquent, rassembler tout dans un dossier, retirer ce qui ne sert pas |
| `projet_lu.py` | Le projet : ses compos, ses médias, ses dossiers, et à quoi chacun sert |
| `projet_range.py` | Ranger le projet : dossiers, étiquettes, et le rangement automatique |
| `projet_vignettes.py` | Les vignettes du panneau Projet : l'image d'un fichier, d'une compo, la forme d'onde d'un son |
| `puppet.py` | Marionnette : des coins posés sur un calque le déforment sans l'écraser, comme les coins de marionnette d'After |
| `ralenti.py` | Ralentir une vidéo sans saccade : les images qui manquent sont fabriquées entre les vraies (image_entre.py) et rangées dans une suite, à côté du projet |
| `rangement.py` | Le dossier où le kit range ses réglages, à part de tous les projets |
| `recettes_2d.py` | Une matière du kit, écrite dans le langage de la carte : elle se recalcule à chaque image sans que ses pixels passent par Blender |
| `refus_2d.py` | Ce que l'essai ne sait pas dessiner |
| `remap.py` | Le temps des vidéos et des suites d'images, comme dans After : le métrage suit son calque quand on le déplace, garde sa vraie vitesse quelle que soit la cadence de la compo, et se règle : remappage temporel, image figée, étirement, lecture à l'envers |
| `remarques_compo.py` | Les commentaires d'une compo, rangés dans le projet : les lire, les écrire, et ne pas les perdre quand on annule un geste |
| `rendu_partage_pret.py` | Un rendu à plusieurs machines : ce projet peut-il se calculer ailleurs, image par image, et donner la même chose ? Sinon on dit pourquoi, et il se rend ici, seul |
| `renommer.py` | Renommer un calque, et le faire suivre dans les expressions qui le citent |
| `reperes.py` | Où l'on en est : la timeline du kit, son espace de travail, la compo, et comment After écrit une valeur |
| `repetes.py` | Répéter des images et faire l'aller-retour, avec des dessins liés ou des copies ; rendre des dessins indépendants |
| `rig.py` | Shapper pour Blender : des pins en chaînes, posés sur un calque, le plient comme un bras |
| `rig_noeuds.py` | Le pliage d'un calque par ses pins : les nœuds |
| `rig_shape.py` | Shapper : la forme au repos, découpée en triangles, et les influences posées dessus |
| `rive_calque.py` | Un .riv comme calque : il joue calé sur la timeline, ses entrées et son ViewModel sont des contrôles du calque, avec leurs clés |
| `rive_options.py` | Comment un calque Rive se joue : sa taille, le cadrage de l'artboard dedans, son fond, la boucle d'une animation, l'instance du ViewModel, la souris |
| `sans_kit.py` | Les modes de fusion dans la vue d'un Blender sans Nemo Kit |
| `script_accord.py` | L'accord demandé avant qu'un script n'écrive un fichier, ne lance une commande ou n'enregistre : la question est posée, dessinée et reçue par le kit |
| `script_calques.py` | Les calques, tels qu'un script d'After les lit, les règle et les crée |
| `script_cles.py` | Les valeurs, les clés et les vitesses, telles qu'un script d'After les lit et les écrit |
| `script_fichiers.py` | Les fichiers qu'un script d'After lit, écrit, copie, déplace ou jette |
| `script_formes.py` | Les formes, les tracés et les masques, tels qu'un script d'After les lit et les écrit |
| `script_host.py` | Ce que les scripts d'After demandent, fait sur les compositions de Blender |
| `script_police.py` | La police et la mise en page d'un texte, dites par un script comme dans After : la taille est celle du corps |
| `script_reperes.py` | Ce qu'un script d'After désigne : une compo, un calque, un temps, une propriété |
| `son_fondu.py` | Les fondus d'un son : il monte à son début, descend à sa fin |
| `son_propre.py` | Le son nettoyé ou réglé d'un calque : un nouveau fichier prend la place du sien, qui reste noté à côté |
| `son_ralenti.py` | Le son d'un calque dont le temps est modifié : rejoué à cette vitesse dans un nouveau son, rangé dans le projet |
| `sons_biblio.py` | La bibliothèque de sons : ceux du kit, « Mes sons » (de vrais dossiers, dans celui du kit), et les dossiers de l'utilisateur, lus là où ils sont |
| `souligne.py` | L'effet Soulignement, en nœuds : mesurer les mots, faire glisser un point sous chaque ligne pour trouver où un jambage gêne, garder les morceaux libres et les dessiner |
| `souligne_anim.py` | Les clés de l'effet Soulignement : le trait se dessine, puis s'efface, à partir de la tête de lecture |
| `souligne_pose.py` | Ce que l'effet Soulignement demande au calque : quels nœuds poser et quels mots souligner ; ses allures |
| `sound.py` | Le son est un calque : une barre avec sa forme d'onde, un niveau en décibels qui s'anime, l'œil pour couper |
| `sound_keys.py` | Convertir le son en clés, comme « Convertir l'audio en images clés » : un nul « Amplitude audio » dont les curseurs suivent le son |
| `source_text.py` | « Texte source » d'After : le texte change dans le temps, par clés (toujours maintenues) ou par une expression |
| `sous_texte.py` | Les effets qui dessinent sous un texte d'après la place de ses lettres : la Boîte et le Soulignement |
| `spring.py` | Aides de clés : dépassement, rebond, anticipation, étirement selon la vitesse, et allègement des clés trop nombreuses |
| `standalone.py` | Un fichier enregistré se lit aussi sans Nemo Kit |
| `svg2d.py` | Un document vectoriel (SVG, .ai, PDF) posé dans un dessin d'Animation 2D : ses contours deviennent des traits, ses fonds des aplats |
| `svg_bits.py` | Petites pièces de l'export SVG : listes d'effets, nombres, couleurs, cadres |
| `svg_habits.py` | Ce qui habille un élément d'un SVG : découpe, masque, filtre, ombre |
| `svg_look.py` | Ce que l'export SVG sait dire d'un calque : par quel chemin il passe, son fond, son dégradé, ses contours |
| `svg_read.py` | Ce que l'export SVG lit dans Blender : le dégradé d'une matière, retrouvé dans ses nœuds, et la géométrie d'un calque telle que ses effets l'ont faite |
| `svg_shape.py` | Le dessin d'un calque en SVG : tracés nus, forme changée par les effets, dessin d'animation, texte, image du disque |
| `svg_shot.py` | Ce que l'export SVG doit rendre à part : images de secours, couleurs mesurées, caches et découpes |
| `tc.py` | Cadences et timecode : 23,976, 29,97 et 59,94 exacts (24000/1001…), drop frame, timecode de départ |
| `teinte_dossier.py` | La couleur d'un dossier dans la timeline : son étiquette de Blender, ou une couleur choisie comme pour un calque |
| `teintes.py` | Les endroits d'un calque qui portent une couleur : les lire, les changer |
| `teintes_dessin.py` | Les couleurs d'un calque de dessin : les lire dans tous ses dessins, les relier à une teinte de palette, les changer |
| `tempo.py` | Le tempo de la compo : ses réglages, ses temps en images, l'accroche, les marqueurs posés à chaque mesure, et le tempo lu dans un calque son |
| `temps_contenu.py` | Le temps d'un dossier : ce que son contenu en reçoit |
| `temps_lecture.py` | Le temps d'un dossier : lire quelle image de son contenu il montre |
| `temps_video.py` | Le temps lu dans une vidéo ou un son : sa propriété, et sa valeur à une image |
| `tete_butee.py` | La butée de la tête de lecture : elle ne va pas avant le début de la compo, sinon le timecode devient négatif |
| `text_cadre.py` | Le cadre d'un texte dont les nœuds placent les lettres : posé sur un tracé, ou à plusieurs styles |
| `text_lu.py` | Les réglages d'un animateur de texte : lesquels, et leur valeur |
| `text_noeuds.py` | Les nœuds qui découpent un texte en lettres |
| `text_path.py` | Options de tracé d'un texte, comme dans After : ses lettres se posent le long d'une forme ou d'un masque, après les animateurs |
| `text_poids.py` | Les nœuds du sélecteur d'un animateur de texte : ce qu'il donne à chaque lettre |
| `text_prets.py` | Les animations de texte prêtes à l'emploi |
| `text_range.py` | Animateurs de texte à la manière d'After et de Nemo : un sélecteur donne à chaque lettre, mot ou ligne un poids de 0 à 1, et les propriétés de l'animateur s'appliquent selon ce poids |
| `text_suivi.py` | Un texte animé suit ses réglages et la forme sur laquelle il est posé |
| `text_vertical.py` | Texte vertical : les lettres restent droites et descendent l'une sous l'autre, chaque ligne devient une colonne |
| `tl_data.py` | Ce que la timeline sait d'un calque : sa durée, son rang, sa couleur, les propriétés qu'il montre, son opacité, ses os, son parent |
| `tl_durees.py` | La durée d'un calque et l'espace de travail de la compo |
| `tl_keys.py` | Courbes et images clés : les lire, les décaler, changer leur forme, les copier |
| `tl_places.py` | Où tombe chaque chose dans la liste de la timeline |
| `tl_reprise.py` | Reprise des projets d'avant la 0.7, dont la timeline venait du module AE Timeline |
| `tl_vue.py` | Un calque ne se voit que de son entrée à sa sortie, œil ouvert : dans la vue comme au rendu, en lecture, sans fenêtre et par script |
| `tlinks.py` | Parent dans le temps, repris de Nemo : le début, la fin ou tout un calque suit un autre calque |
| `trace.py` | La propriété « Tracé » d'After : animer la forme elle-même (M dans la timeline) |
| `traces2d.py` | D'un tracé lu dans un fichier à une forme : la courbe, son remplissage, ses trous |
| `trait_choisi.py` | Un trait rempli se prend d'un seul tenant : avec l'outil « Choisir des traits », choisir le contour choisit aussi son remplissage, et les traits fins d'un même crayon |
| `trait_rempli.py` | Le remplissage d'un trait : la forme que dessine le geste se remplit de la couleur de Fond, sous son contour, pendant qu'on dessine |
| `traits_points.py` | Les points des traits d'un dessin : où ils sont, et à l'écran |
| `traits_pose.py` | Prendre des traits de crayon, les poser ailleurs, en écrire de nouveaux |
| `traj.py` | Trajectoire et vitesse séparées, comme dans After |
| `traj_cles.py` | Trajectoire : les clés de position et leurs tangentes, lues et écrites |
| `traj_main.py` | Un geste de la main, enregistré à son rythme, devient des clés de position : le moins possible, et le chemin reste à moins de l'écart demandé |
| `traj_modele.py` | Trajectoire : où en est le calque à chaque instant, à partir des clés |
| `tranches_3d.py` | La scène 3D d'une compo, calculée par Blender puis donnée au moteur comme des images |
| `tremble.py` | Le trait qui tremble : un dessin tenu reste vivant, sans rien redessiner |
| `tween.py` | Intervalles automatiques, comme dans Nemo : entre deux dessins clés, les intermédiaires se calculent, et se refont tout seuls dès qu'on retouche, déplace ou remplace un des deux |
| `tween_coupe.py` | Couper un intervalle : un intermédiaire devient un dessin clé, et chaque moitié garde ses réglages et son bout de trajectoire |
| `tween_lu.py` | Les intervalles d'un dessin : ce qui en est rangé sur le calque, et comment le relire |
| `units.py` | Valeurs affichées comme dans After : position en pixels depuis le coin haut gauche, échelle en %, rotation en tours + degrés |
| `unprecomp.py` | Défaire la précomposition : les calques d'une compo posée reviennent dans la compo qui la contient, à sa place dans la pile et au même moment |
| `valeurs.py` | Valeurs affichées comme dans After : position en pixels depuis le coin haut gauche, échelle en %, rotation en degrés |
| `vecto.py` | D'une image à des tracés : quelques couleurs, des zones nettes, puis le contour de chacune, suivi par l'outil de Blender (Grease Pencil) |
| `video_branche.py` | Brancher la vidéo d'un calque et ses copies sur le temps |
| `voir.py` | Les viewers en plus : ce que chacun montre |
| `voir_image.py` | Les viewers en plus : l'image d'une compo qui n'est pas celle qu'on a ouverte, effets et modes de fusion compris |
| `voir_suivi.py` | Pendant qu'on déplace un calque, les compos où il se montre le voient bouger tout de suite |
| `vue_figee_etat.py` | Une vue figée ne calcule plus rien : Blender y dessine en fil de fer, sous l'image figée (vue_figee.py) |
| `vue_prise.py` | Tenir un point de la compo sous la souris : pour zoomer dessus et pour tirer la vue, droite, tournée ou en miroir |
| `vue_tournee.py` | Une vue tournée masque les calques d'effets qui ont une direction : le compositeur travaille à plat sur l'écran |
| `web_temps.py` | Le temps d'un export Lottie : ce que lit chaque calque à chaque image de la compo, et quand il se voit |

## Interface

Timeline, panels, menus, gestures, shortcuts.

| File | What it does, in its own words |
|---|---|
| `actions.py` | Enregistrer ce qu'on fait, pour raconter un problème : commandes, outils, images, réglages déplacés, annulations et erreurs du kit |
| `agrandit.py` | Agrandir le volet sous la souris à toute la fenêtre, et revenir : la touche au-dessus de Tab, ou un double-clic sur un onglet, un titre ou le vide d'un en-tête |
| `align.py` | Panneau Aligner : six alignements, six distributions, sur la sélection ou sur la composition, comme dans After |
| `ambiance_ui.py` | L'ambiance d'une compo : en choisir une toute prête, ou une image à soi, et la régler |
| `anchor_vue.py` | La cible de l'ancrage dans la vue, et l'anneau de rotation posé sur elle |
| `anim2d_ops.py` | Mode dessin : passer d'un mode à l'autre, et ce que font les touches F5, F6, F7… |
| `apercu_barre.py` | L'aperçu en mémoire, ce qu'on en voit : la barre verte dans la règle, l'image par-dessus la vue ; ses réglages, dans les menus Aperçu et Affichage |
| `apercu_lecture.py` | L'aperçu en mémoire : lire la compo |
| `apercu_peint.py` | L'aperçu en mémoire : remontrer dans la vue une image gardée de la compo, où que la vue soit : agrandie, tirée, tournée, en miroir, une couche seule, exposée ou sur le damier |
| `apercu_range_ui.py` | L'aperçu sur le disque : ses réglages, et de quoi le vider |
| `apercu_tete.py` | Une seule tête de lecture, celle de Blender, sur l'image que l'aperçu montre |
| `apercu_tire.py` | L'aperçu en mémoire : tirer la tête de lecture |
| `arrange.py` | Ranger des calques ou des clés dans le temps : les menus de clic droit de Nemo |
| `autre_projet_ops.py` | « Reprendre des calques d'un autre projet » : choisir le fichier, puis la compo et les calques |
| `avant_rendu.py` | Juste avant de lancer un rendu dans la fenêtre : tout ce que le kit accorde au départ d'un rendu l'est ici, dans le fil principal |
| `axes_ui.py` | Le volet « Police variable » : choisir les axes d'un texte, les régler, les animer |
| `boite_ui.py` | L'effet Boîte : le bouton du volet Texte, la grille des modèles en images, les arrivées et les départs, et ses groupes de réglages |
| `bouches_ui.py` | Le volet « Synchro labiale », sous la planche : une case par bouche, la voix à suivre, et la proposition |
| `brosses_atelier.py` | L'atelier de brosse : le volet « Brosses » quand on en modifie une |
| `brosses_encre.py` | Dessiner un trait de brosse dans un volet, bord lissé, d'après les nombres de brosse_trait.py |
| `brosses_images.py` | La page « Texture » de l'atelier : choisir une image pour le trait, du kit ou à soi, et la régler |
| `brosses_ops.py` | Les commandes du rangement des brosses : en créer une, la copier, la renommer, la ranger, la donner |
| `brosses_ui.py` | Le petit panneau des brosses, sous la main : les favorites et les dernières prises |
| `brosses_vitrine.py` | Le volet « Brosses » : toutes les brosses avec un vrai trait de chacune, dans leurs dossiers |
| `bulle.py` | La bulle de la liste : la souris s'arrête sur une icône, et ce qu'elle cache s'ouvre à côté de la ligne, sans la couvrir |
| `caches_bulle.py` | Les bulles des caches : sur le badge d'un calque qui sert de cache, ceux qui s'en servent ; sur l'icône Cache d'un calque qui en a plusieurs, ses caches |
| `cadrage_ui.py` | Les cadres de caméra sur la compo : une feuille plus grande que l'image, un cadre de début, un cadre de fin, et la compo qui les filme |
| `cadre_tourne.py` | Tourner un calque par les coins de son cadre : la souris juste à l'extérieur d'un coin, une flèche courbe s'affiche, et on tire |
| `cage.py` | Cadre de sélection des calques de dessin |
| `calques_dessous.py` | Le clic droit dans la compo, quand plusieurs calques se superposent sous la souris : en choisir un par son nom |
| `calques_temps.py` | Glisser les calques choisis dans le temps au clavier : une image, dix avec Maj, ou jusqu'au bord de la composition |
| `camera_monde.py` | Du suivi de caméra à la compo |
| `camera_solve.py` | Le suivi de caméra 3D : semer des détails sur toute l'image, les suivre, écarter ce qui bouge, puis retrouver la caméra |
| `camera_vue.py` | Le suivi de caméra 3D à l'écran : « Suivre la caméra » fait tout d'un clic, les points retrouvés s'affichent sur la vidéo, et un clic pose un texte, un solide, un objet nul ou le calque choisi dans le décor |
| `canvas.py` | Tourner et retourner la vue de la compo, comme la rotation du canvas de Nemo : Alt+glisser, l'outil « Tourner la vue », ou l'angle affiché sous la compo |
| `case_bouton.py` | La case de Blender : la taille d'un bouton carré, en pixels |
| `cells_ui.py` | La barre au-dessus des cases, et leurs menus |
| `cle_valeur.py` | Double-clic sur une clé : sa valeur se tape dans une boîte, sans y amener la tête de lecture |
| `cles_cascade.py` | Étaler les clés choisies à la souris : chaque calque part un peu après le précédent, dans l'ordre qu'on veut, avec une courbe |
| `cles_colle.py` | Coller une partie seulement des clés copiées, sur les clés choisies : l'accélération, ou les valeurs |
| `cles_glisse.py` | Les losanges de la liste : un clic pose ou retire la clé à la tête de lecture, et le glissé fait pareil sur chaque losange survolé |
| `cles_instant.py` | Deux outils de la barre des clés : caler les clés choisies sur l'instant courant, et les jouer à l'envers |
| `cles_sortie.py` | Une sortie toute prête à partir de l'entrée : les clés choisies sont recopiées à l'envers plus loin, l'entrée ne change pas |
| `cles_voisines.py` | Choisir d'autres clés à partir de celles qu'on tient : toutes celles d'avant, d'après, ou de la même valeur, sur les mêmes propriétés |
| `cles_zoom.py` | Zoom régulier : entre deux clés d'échelle, le calque grandit de la même proportion à chaque image, au lieu de foncer au début et de traîner à la fin |
| `clic_dossier.py` | Cliquer les cases d'un dossier : œil, solo, cadenas, étiquette, triangle, et son cube 3D |
| `clics_vue.py` | Clics d'After dans la compo : le rectangle qui choisit les calques, et le menu du calque au clic droit |
| `cloneur_ui.py` | Le panneau du Duplicateur animé : les modèles, les groupes repliables, et ce qu'il attend tant qu'il n'a pas de tracé |
| `coins_angles.py` | Dans les Propriétés, un rayon par angle : l'effet « Coins un par un » (fx_parts.py), qui prend la suite de l'arrondi unique, et l'inverse |
| `col_bords.py` | Titres des colonnes de la timeline, à la souris, comme dans After : tirer un bord change la largeur, le double-clic l'ajuste au plus long contenu, tirer un titre déplace la colonne |
| `coloriage_ui.py` | « Colorier la suite » : colorier un dessin avec le pot, puis un clic colorie les autres |
| `columns.py` | Les colonnes de la timeline, comme dans After : clic droit sur leurs titres pour les afficher ou les masquer, F4 pour alterner Options et Modes |
| `commands.py` | Petites commandes d'After : outils, aller au point d'entrée, pousser au pixel, dupliquer, aligner, plume |
| `comp_correction.py` | Corriger une compo faite avec une version plus ancienne |
| `comp_joue_ui.py` | La lecture d'une compo posée, dans les Propriétés : chaque réglage agit tout de suite |
| `comp_ops.py` | Compo : la créer, la régler |
| `comp_ui.py` | Les gestes d'une compo posée dans une autre : l'ouvrir, revenir, la convertir en dossier et l'inverse |
| `compo_objet_ui.py` | « Afficher une compo sur l'objet… » : la fenêtre où l'on choisit la compo et sa place, ses images qui se dessinent une par une, puis la pose (compo_objet.py) |
| `comps.py` | Régler plusieurs compos à la fois (taille, cadence, durée, fond), en faire une copie vraiment indépendante, la recadrer sur son contenu |
| `connect.py` | Relier des calques par un trait qui les suit, et détacher une forme de ce qui tire ses points |
| `console.py` | La console, comme FX Console dans After : ce que « Rechercher une commande » (finder.py) ouvre dans une compo |
| `copie_image.py` | Copier l'image affichée : elle se colle telle quelle dans un message, un document ou un logiciel de dessin |
| `copies.py` | Copies en grille, en ligne, en cercle ou le long d'un tracé, avec un décalage progressif de rotation, d'échelle, d'opacité et de temps |
| `correction_ui.py` | « Corriger plusieurs dessins » : on choisit des cases, on corrige un seul dessin avec ses outils habituels, puis un clic reporte la correction sur les autres |
| `couleurs_choix.py` | Choisir le fond ou le contour du dessin image par image, puis dessiner aussitôt |
| `coupe_plans.py` | Couper une vidéo à chaque changement de plan : ses images sont comparées une à une (image_entre.py), et le calque se scinde là où tout change d'un coup |
| `decor_duree_ui.py` | Tirer la barre d'un objet de la scène 3D dans la timeline : ses bouts pour couper, son milieu pour déplacer avec ses clés |
| `decor_liste.py` | Les lignes des objets d'une scène 3D dans la timeline : leur dessin, le survol, les clics et le clic droit |
| `decor_ui.py` | Les gestes d'une scène 3D dans une compo (decor.py) : la montrer, l'ouvrir depuis la 3D dans une compo toute neuve, régler sa profondeur, l'enlever |
| `decor_vise.py` | Choisir et déplacer un objet de la scène 3D dans l'image de la compo, quand son calque est déplié dans la timeline |
| `depart.py` | Premier lancement : pose l'espace de travail « Motion » et l'habillage, à partir de l'extension seule |
| `dispo_colonnes.py` | Les colonnes de la timeline font partie d'une disposition : elle les note en se gardant, et les remet quand on y revient |
| `dock_bord.py` | Tirer le bord entre deux zones de l'espace Motion |
| `dock_dessin.py` | Ce qu'on voit pendant qu'on déplace un volet : la moitié ou le groupe visé en bleu translucide, le trait d'insertion, et une étiquette qui dit ce qui va se passer |
| `dock_geste.py` | Réarranger les fenêtres à la souris |
| `dock_menus.py` | Ranger les volets par les menus : le menu Fenêtre, les dispositions, tout ce qu'on peut faire d'un volet, et leurs lignes dans la recherche |
| `dock_onglets.py` | Ce qu'on peut prendre dans une zone pour la déplacer : les points du titre d'un volet, un onglet, le bas de la bande d'onglets pour tout le groupe, l'en-tête de la compo, de la timeline ou de Kease |
| `docking.py` | La disposition en cours : ses volets sont inscrits à leur place, la fenêtre et les fenêtres détachées la suivent, et ce que l'utilisateur change à la souris y est noté |
| `ease_strip.py` | Animation 2D : sous la rangée de cases d'un calque, la courbe de lissage de chaque intervalle, alignée sur ses cases, à régler sur place comme dans Nemo |
| `eclairage_ui.py` | Le volet « Lumière et profondeur » : éclairer des calques, régler une lampe, flouter ce qui est loin du point |
| `ecrire_ui.py` | L'effet Écriture : son bouton et sa carte |
| `edit_aide.py` | Ce qui guide la main dans un montage ouvert : la ligne qui dit quoi faire, le chiffre près de la souris, l'entrée et la sortie, les marqueurs, le trou choisi, et là où tomberaient les plans qu'on tire ensemble |
| `edit_apercu.py` | Voir le résultat avant de lâcher : ce qu'on tient est vraiment posé dans la compo le temps du survol, joué en boucle dans la vue, puis retiré sans laisser de trace |
| `edit_assets.py` | Le volet Assets du mode Edit : transitions, titres, habillages et mes modèles, à glisser sur un montage |
| `edit_commandes.py` | Les touches et les boutons du mode Edit, et le petit volet qui renomme |
| `edit_depot.py` | Lâcher dans le mode Edit : un élément du panneau Projet, un effet, un préréglage, ou des fichiers venus de l'ordinateur |
| `edit_dessin.py` | Dessiner le bac à sable : les zones, les cartes, les notes, les flèches et leurs ronds de transition, puis le montage ouvert en grand par-dessus |
| `edit_dessin_montage.py` | Dessiner un montage : ses pistes, ses plans et leurs images, sa règle, sa tête de lecture |
| `edit_faire.py` | Ce qu'on fait dans le mode Edit : poser, déplacer, couper, relier, enfermer, retirer |
| `edit_menus.py` | Les menus du clic droit et l'en-tête du mode Edit |
| `edit_mode.py` | Le mode Edit : un bac à sable infini à la place de la timeline, où l'on étale ses éléments et où l'on ouvre un montage pour le monter |
| `edit_outils.py` | Les outils d'un montage ouvert en grand : ajuster, rogner et refermer, déplacer une coupe, étirer, glisser le contenu, faire coulisser, prendre la suite, et tirer plusieurs plans ensemble |
| `edit_plume.py` | Dessiner le mode Edit en points d'interface, y vers le bas, comme il se mesure |
| `edit_raccourcis.py` | Les commandes du montage ouvert : rogner à la tête de lecture, aller de coupe en coupe, entrée et sortie, marqueurs, copier et coller, navette, figer, vitesse |
| `edit_son.py` | Un son dans un montage ouvert : sa ligne de volume et ses deux ronds de fondu, à tirer sur le plan |
| `edit_sons.py` | Le panneau flottant des sons, posé sur le bac à sable : ce qu'il montre, où est chaque chose, et son dessin |
| `edit_sons_main.py` | Les gestes du panneau des sons : écouter, chercher, ranger, et glisser un son sur un montage |
| `edit_souris.py` | La souris dans le mode Edit : choisir, tirer, rogner, couper, relier, tracer une zone, se promener |
| `edit_sous.py` | Ce qu'il y a sous la souris dans le mode Edit, et où tomberait ce qu'elle tient |
| `edit_vignettes.py` | Les images du mode Edit : une bande de vignettes par vidéo, lue peu à peu quand rien ne bouge, et la vignette des compos et des images |
| `espace_cadre.py` | Le cadre du plan de dessin : la distance de ses bords au centre, qui ne saute jamais, et la grille gardée d'un dessin à l'autre |
| `espace_plan.py` | Tirer les poignées du plan de dessin : la grille suit la main en direct, d'un mouvement régulier quel que soit l'angle de vue |
| `espace_trait.py` | Le geste du dessin dans l'espace : la souris suit le plan de dessin ou la surface des objets, la brosse fait le reste |
| `espace_ui.py` | Dessiner dans l'espace, à l'écran : la commande qui crée le calque, les boutons de la barre flottante, la grille du plan et ses poignées |
| `espace_vue.py` | La vue et le curseur du dessin dans l'espace : la vue se tourne d'elle-même vers un plan qu'elle voit par la tranche, et un cercle posé sur le plan montre où et comment le trait va tomber |
| `etapes.py` | Des étapes jouées l'une après l'autre : Blender ne place les zones et n'ouvre les fenêtres qu'au dessin suivant |
| `explode.py` | Décomposer : un texte en lettres, mots ou lignes ; une forme en un calque par contour |
| `export.py` | Exports prêts à l'emploi, dont ProRes 4444 avec transparence pour After |
| `expose_choisir.py` | Choisir dans l'image ce qu'une compo laisse régler : on survole, le calque s'entoure ; on clique, ses réglages se cochent |
| `expose_ops.py` | Les commandes des réglages exposés : exposer, ranger, revenir à l'original, lui envoyer une valeur, remplacer une image ou une vidéo, garder et poser une variante |
| `expose_police.py` | La police d'un exemplaire, prise dans un fichier |
| `expose_tableau.py` | Le tableau des copies : une ligne par copie de la compo, une colonne par réglage exposé, et tout se règle sur place |
| `expose_ui.py` | Le volet « Réglages exposés » |
| `expr_dessin.py` | Le dessin du champ d'expression dans la timeline, de ses propositions, de la ligne « Expression : … » et du graphe du résultat |
| `expr_field.py` | Le champ d'expression d'After, dans la timeline : la ligne « Expression : Opacité » sous la propriété, et son code en face, dans la zone des barres |
| `expr_saisie.py` | Le champ d'expression de la timeline : ce qui est écrit, ce qui est déplié, la place du champ à l'écran, et l'expression en train de s'écrire |
| `expr_seule.py` | Copier une expression sans sa valeur ni ses clés, pour la coller sur d'autres calques |
| `expr_ui.py` | Le grand éditeur d'expression : une fenêtre de texte, appliquée pendant qu'on écrit, avec le menu du langage d'After |
| `extras.py` | Petites commandes d'After : calque voisin, réglages de solide, caméra, image arrêtée |
| `feedback.py` | Donner un avis : un petit panneau du menu Aide envoie le message sur la page GitHub de Nemo Kit, sans compte, par le relais du projet |
| `fenetre_rendu.py` | La fenêtre qui montre le rendu suit la compo ouverte |
| `fenetres_os.py` | Ce que Blender ne sait pas faire d'une fenêtre détachée : lui donner un nom, la garder au-dessus de la principale, lire et choisir sa place |
| `feuille_dessin.py` | Dessiner la feuille d'exposition dans son volet : les images de haut en bas, le son, une colonne par calque, les notes |
| `feuille_main.py` | La souris et le clavier sur la feuille d'exposition : choisir, déplacer, tenir, défiler, et taper un numéro de dessin |
| `feuille_vue.py` | Le volet « Feuille d'expo » : la feuille d'exposition des dessinateurs |
| `fichiers_choisis.py` | Les fichiers qu'on vient de choisir dans la fenêtre de Blender, ou de lâcher sur la compo |
| `figma_ui.py` | « Importer de Figma » : coller un lien, choisir les cadres, et les retrouver en calques |
| `film_2d.py` | Un film dessiné par le moteur 2D et écrit par Blender (rendu_2d.py) |
| `filtre_animes.py` | « Calques animés seulement » : la timeline ne montre plus que les calques qui ont des clés ou une expression |
| `finder.py` | Recherche de commandes par leur nom dans After, en français ou en anglais (Ctrl+Espace, comme FX Console) |
| `floating.py` | Les fenêtres détachées et ce qu'elles montrent |
| `flybar.py` | La barre flottante du dessin, comme dans Nemo : posée sur la compo, elle change avec l'outil |
| `flybar_bulle.py` | L'infobulle de la barre flottante : une phrase au-dessus de la barre |
| `flybar_vise.py` | Barre flottante : la souris qui va vers le menu ouvert passe sur les boutons voisins sans le changer, même lentement |
| `folders_ops.py` | Les dossiers de la timeline : commandes, menus, et le glisser des lignes |
| `follow_ops.py` | Attacher un calque à un tracé : les commandes |
| `footage_ops.py` | Importer et remplacer un métrage : les commandes, et le glisser-déposer |
| `forme_vive.py` | Branches, rayon intérieur et arrondis d'une étoile ou d'un polygone, dans les Propriétés |
| `fusion_suivi.py` | Quand les modes de fusion agissent : la vue suit le projet, l'enregistrement emporte le montage de chaque compo, le rendu se prépare puis se range |
| `fx_cartes.py` | Les cartes d'Options d'effet : une par effet, qu'on replie, éteint ou renomme, et une ligne par réglage |
| `fx_degrade_ui.py` | Le dégradé à étapes dans les volets : la bande de couleurs de Blender, reliée aux réglages du calque, et une ligne par étape pour ses clés |
| `fx_dosage_ui.py` | Le dosage d'un effet dans sa carte : sa force, la zone où il agit, et de quoi l'enlever |
| `fx_feu_ui.py` | L'effet Feu dans le volet Effets : ses groupes de réglages, le bouton qui le calcule, et l'avancement |
| `fx_grains_lisere.py` | Le liseré de sélection de Blender entoure chaque grain et cache ses couleurs : on l'éteint tant qu'un calque à particules est sélectionné |
| `fx_grains_ui.py` | Le panneau de l'effet Particules : les modèles, les groupes repliables, les courbes de la vie d'un grain |
| `fx_groupes_ui.py` | Dans le volet Effets : les groupes de réglages des effets longs, avec leur titre à replier |
| `fx_lut_ui.py` | Choisir le fichier d'une table de couleurs |
| `fx_maille_ui.py` | Le maillage dans la vue : ses points, ses lignes, les points choisis, et sa ligne dans les options d'effet |
| `fx_ops.py` | Les boutons et les champs du panneau des effets : poser, viser, ranger, choisir, écrire une valeur |
| `fx_poignee.py` | La poignée au bout du titre de chaque effet, dans Options d'effet : la montrer, et retrouver dans l'image du volet où Blender l'a posée |
| `fx_points.py` | Les points d'effet dans la vue : quatre coins, centre d'un tourbillon ou d'un renflement, contrôle Point |
| `fx_tire.py` | Tirer un effet au-dessus ou au-dessous des autres, par le titre de sa carte, dans Options d'effet |
| `fx_ui.py` | Le panneau « Options d'effet » (à gauche, F3) : ce que montre chaque carte |
| `fx_vitrine.py` | Le volet « Liste d'effets » : les effets en vignettes, chacune une vraie image de l'effet ; favoris, récents, familles et recherche |
| `fx_zone_vue.py` | La zone d'un effet dosé, dans la vue : son contour, son centre et ses deux tailles, qu'on tire à la souris |
| `garde_ui.py` | L'interrupteur « Garder la transparence du dessous », dans le menu Calque, au clic droit et dans les Propriétés |
| `gestes_dessin.py` | Ce que les gestes montrent par-dessus la timeline : boîtes, cases d'influence, repère d'aimantation et TimeOffset |
| `gestes_glisse.py` | Faire défiler le contenu sous un calque coupé, comme dans After : le début et la fin de la barre restent, la vidéo ou le son glisse dessous |
| `gestes_survol.py` | Survol de la zone des barres : la zone qui s'allume, le curseur, et la case d'influence |
| `gestes_tenue.py` | Ce qu'un geste tient pendant qu'on tire : calques, clés, points d'entrée et de sortie |
| `gestes_zones.py` | Ce qui se tire dans la zone des barres : quelle zone est sous la souris |
| `gestures.py` | Tout ce qui se tire dans la zone des barres : clés, points d'entrée et de sortie, calques, rectangle de sélection, bandes du haut |
| `graph.py` | Éditeur de graphes dans la timeline : la liste de calques et de propriétés reste à gauche, les barres laissent la place aux courbes |
| `graph_edit.py` | Gestes dans l'éditeur de graphes : clés, poignées, courbes, boîte de transformation, sélection, déplacement de la vue |
| `guides2d.py` | Les guides du dessin image par image, comme dans la fenêtre flottante de Nemo : perspective, symétrie, règle courbe, trait prédictif |
| `guides_decor.py` | Le décor en perspective dans la vue : une pièce, une rue ou un immeuble quadrillés, qu'on règle en tirant leurs coins, l'horizon et les points de fuite |
| `guides_vue.py` | Changer de point de vue sur le décor en perspective : à hauteur d'œil, contre-plongée, plongée, vue d'en haut, cadre penché |
| `headers.py` | En-têtes et barre d'outils d'After dans une compo |
| `hors_cadre.py` | Voir ce qui dépasse du cadre de la compo, comme dans Nemo : les calques continuent autour, sur la couleur de la fenêtre |
| `hors_cadre_garde.py` | Voir autour de la compo pendant la lecture de l'aperçu : le pourtour de chaque image, gardé lui aussi |
| `index_ui.py` | Animer l'ordre des calques : le menu et les commandes de la propriété « Index » |
| `ips.py` | Les images par seconde pendant la lecture, en haut à gauche de la compo, comme dans Resolve : un point vert tant que la lecture tient la cadence, rouge dès qu'elle en perd |
| `jeu_ui.py` | Le volet « Jeu de dessins » : une vignette par dessin, le numéro et ses clés, l'os à suivre et la réglette des angles |
| `kbar.py` | La barre de boutons : ses outils à portée de clic, comme KBar dans After |
| `keybar.py` | Ce qui était en bas de la timeline : la lecture passe à côté du temps, les outils de clés n'apparaissent que si des clés sont choisies |
| `keymap.py` | Raccourcis d'After |
| `kitsu_session.py` | La session ouverte sur Kitsu et ce qu'on en a lu : projets, plans, états |
| `kitsu_ui.py` | Le volet Kitsu : se connecter à son serveur, ouvrir un plan en compo, envoyer une version, lire les retours |
| `largeurs.py` | La largeur d'un volet dans sa zone, et la place des bords entre zones |
| `lasso.py` | L'outil Lasso de l'Animation 2D : entourer un bout de dessin, à main levée ou point par point |
| `lasso_vue.py` | Ce que le lasso montre dans la vue : le tour en cours, ce qui est pris, son cadre et ses poignées |
| `lecture_media.py` | La cadence d'une vidéo ou d'une suite d'images, et le nombre de fois qu'elle se lit de suite |
| `legeres_ui.py` | Les versions légères des vidéos, à l'écran : les créer dans un second Blender pendant qu'on travaille, les montrer ou non, les jeter |
| `lettres_fines.py` | Le détail d'un texte, dans le volet Texte : l'écart entre deux lettres, les exposants, les indices, les petites majuscules, et les retraits de paragraphe |
| `lettres_ui.py` | Plusieurs styles dans un texte : la partie du volet Texte qui apparaît pendant qu'on écrit |
| `lignes_prises.py` | Les lignes d'un calque : les trouver, les choisir, les pousser |
| `liste_calque.py` | La liste de la timeline : la ligne d'un calque et celle d'un dossier, avec leurs colonnes de droite |
| `liste_lignes.py` | La liste de la timeline : les lignes sous un calque (effet, groupe, cache, parents, os, propriété) selon ce qu'elle porte |
| `liste_survol.py` | Survol de la liste de la timeline : la ligne et l'icône sous la souris s'éclairent, le curseur dit ce qui se tire |
| `liste_titres.py` | La liste de la timeline : les titres des colonnes, leurs bords, et le titre qu'on déplace |
| `loupe_zone.py` | La loupe encadre une zone et la vue s'en remplit, comme dans After |
| `maille_butee_ui.py` | La butée d'un os, à l'écran : un bouton et deux angles dans le volet Shapper, un éventail autour de l'os choisi |
| `maille_outil.py` | Geste « Os » de Shapper : poser de vrais os sur une image découpée en maillage, les plier à la souris |
| `maille_volet.py` | Maillage d'une image dans le volet Shapper : le contour, les points à l'intérieur, l'élargissement, les poids |
| `marques_calque_ui.py` | Les marqueurs d'un calque à la souris et au clavier : poser, tirer, allonger, nommer, colorer, supprimer |
| `marqueurs.py` | Marqueurs de la timeline : les colorer, les copier, les supprimer, et le clic droit sur les deux bandes du haut |
| `marqueurs_numeros.py` | Marqueurs numérotés, comme dans After : Maj + un chiffre en pose un à la tête de lecture, le chiffre seul y retourne |
| `masque_suit.py` | Un masque dessiné suit la vidéo de son calque : les détails qu'il contient donnent son mouvement, et son tracé reçoit une clé par image |
| `masques_ui.py` | La liste des masques d'un calque : dans ses Propriétés, et sous sa ligne dans la timeline |
| `matiere3d_ui.py` | Dans « Propriétés », quand un objet de la scène 3D est choisi : son opacité, douze aspects en images et les quelques réglages de sa matière, chacun avec son chronomètre |
| `media_lu.py` | Comment se lit un média : son espace de couleur, et ce que vaut sa transparence |
| `menus.py` | Menus d'After : Composition, Calque et Animation dans la barre du haut, et au clic droit |
| `modele3d_ui.py` | Importer un modèle 3D, et ses réglages dans « Propriétés » : l'animation qu'il joue, sa vitesse, sa matière, son ombre |
| `modele3d_veille.py` | Garde une compo d'accord avec ses modèles 3D et son ambiance : un calque effacé, copié, posé dans une autre compo, une opacité qui s'anime |
| `modeles_ui.py` | Le volet « Mes modèles » : l'étagère des compos gardées d'un projet à l'autre |
| `modes_survol.py` | La liste des modes de fusion : le mode sous la souris se voit tout de suite dans la compo, comme dans les logiciels d'image |
| `modes_ui.py` | Choisir un mode de fusion, poser un cache |
| `motion_path.py` | La trajectoire de la Position sur la compo, comme dans After : un point par image, un carré par clé, à attraper à la souris |
| `mouse.py` | Clics, défilement et clic droit dans la timeline et la compo, avec les gestes d'After |
| `names.py` | Renommer beaucoup de calques d'un coup, et choisir des calques par leur nom, leur sorte ou leur couleur d'étiquette |
| `naviguer.py` | Molette, deux doigts et touches de zoom : dans la timeline et dans la compo, avec les gestes d'After |
| `nom_saisie.py` | Renommer sur place, dans la liste de la timeline : le champ prend la place du nom du calque, du dossier ou de la compo posée |
| `nouveau_calque.py` | La commande Nouveau calque : solide, texte, forme, nul, dégradé, calque d'effets, manette |
| `nuls_points_ui.py` | Clic droit sur un point d'un tracé : des nuls sur ce point, sur les points choisis ou sur tout le tracé, et un nul qui voyage le long du tracé |
| `onglets_compo.py` | Les onglets des compos, au-dessus de la timeline |
| `onglets_cote.py` | Les onglets des volets à gauche du volet plutôt qu'à droite, au choix, comme dans l'éditeur Propriétés de Blender |
| `onglets_icones.py` | Les onglets des volets de côté en icônes plutôt qu'en texte, au choix |
| `outils_clic.py` | Reconnaître le double-clic sur un bouton d'outil : Blender n'envoie à un bouton que des clics simples |
| `outils_compo.py` | Les outils qui agissent à la souris dans la compo : tracer une forme ou un objet, poser un texte ou un coin, zoomer, bouger la caméra |
| `outils_double.py` | Double-clic sur un bouton d'outil, comme dans After : une forme aux mesures de la compo ou de l'image choisie, la vue ajustée, ou à 100 % |
| `outils_familles.py` | Les familles d'outils, comme dans After : quels outils, quelle touche, et le dernier pris |
| `outils_inscrits.py` | Les outils du kit entrent dans la barre de Blender une fois toutes leurs commandes inscrites |
| `pair_bow.py` | Dans « Paires de traits » : la trajectoire des traits choisis, posée sur le résultat, et ses deux poignées à tirer |
| `pair_view.py` | Le dessin de « Paires de traits » : le départ, l'arrivée et le résultat côte à côte, et ce qui se trouve sous la souris |
| `pairs_tool.py` | « Paires de traits » : voir quel trait devient lequel, le corriger en tirant de l'un à l'autre, et juger tout de suite du mouvement |
| `palette.py` | Palettes de couleurs reliées aux calques : changer une teinte change tous les calques qui la portent, dans toutes les compos du fichier |
| `palette_ops.py` | Ranger les palettes : dans des dossiers du projet, dans la bibliothèque commune à tous les projets, dans un fichier à envoyer |
| `palette_releve.py` | Relever les couleurs d'une compo : tous ses calques, ses dessins, et ce que contiennent les dossiers et les compos posées |
| `palette_volet.py` | Le volet « Palette » : la palette ouverte et l'arbre de celles du projet ; à côté, la bibliothèque commune à tous les projets |
| `panes.py` | Les colonnes de gauche et de droite de l'onglet Motion : des éditeurs NLA dont on ne garde que le volet |
| `parcours.py` | Parcours guidés, dans le menu Aide : une leçon assombrit l'interface, encadre le vrai élément et explique un geste dans une bulle |
| `parcours_bulle.py` | Parcours guidés : le dessin d'une leçon |
| `parcours_etat.py` | Parcours guidés : ce qui entoure une leçon |
| `parcours_gestes.py` | Parcours guidés : de quoi écrire une leçon |
| `parcours_lecons.py` | Les leçons des parcours guidés : textes, gestes attendus et compo d'exemple |
| `parcours_lecons_088.py` | Les leçons des parcours guidés, suite : une entrée et sa sortie, puis des calques éclairés |
| `parcours_lecons_2d.py` | Les leçons des parcours guidés, fin : les cycles et la couleur d'Animation 2D |
| `parcours_lecons_3d.py` | Les leçons des parcours guidés, suite : animer et habiller un objet de la scène 3D depuis la compo |
| `parcours_lecons_cache.py` | Les leçons des parcours guidés, suite : un calque qui ne se voit que dans un autre, et un effet sur tout ce qui est dessous |
| `parcours_lecons_calques.py` | Les leçons des parcours guidés, suite : la compo dans une compo, les points d'un tracé, forme ou masque, les modes de fusion |
| `parcours_lecons_cherche.py` | Les leçons des parcours guidés, suite : la console, qui trouve un effet, un calque ou une commande par son nom |
| `parcours_lecons_coloriage.py` | Les leçons des parcours guidés, suite : un dessin colorié, puis tous les autres |
| `parcours_lecons_copie.py` | Les leçons des parcours guidés, suite : les clés de deux calques, copiées sur deux autres |
| `parcours_lecons_copies.py` | Les leçons des parcours guidés, suite : un dessin répété par le Duplicateur, un dégradé, et des compos posées qui ont chacune leur texte |
| `parcours_lecons_decor.py` | Les leçons des parcours guidés, fin : le décor en perspective et les cadres de caméra d'Animation 2D |
| `parcours_lecons_dosage.py` | Les leçons des parcours guidés, suite : doser un effet et le limiter à une zone |
| `parcours_lecons_ecrire.py` | Les leçons des parcours guidés, suite : un texte qui s'écrit comme à la main |
| `parcours_lecons_edit.py` | Les leçons des parcours guidés, suite : le mode Edit, où l'on coupe un montage, le relie à un autre et en fait un film |
| `parcours_lecons_entrees.py` | Les leçons des parcours guidés, suite : des entrées et des sorties toutes faites, pour les lettres d'un texte puis pour n'importe quel calque |
| `parcours_lecons_expr.py` | Les leçons des parcours guidés, suite : une expression, et un chemin dessiné à la souris |
| `parcours_lecons_feuille.py` | Les leçons des parcours guidés, suite : la feuille d'exposition, où un numéro tapé dans une case montre ce dessin |
| `parcours_lecons_frappe.py` | Les leçons des parcours guidés, suite : un texte tapé lettre après lettre, avec son curseur |
| `parcours_lecons_lasso.py` | Les leçons des parcours guidés, suite : couper et déplacer un bout de dessin au lasso |
| `parcours_lecons_liquide.py` | Les leçons des parcours guidés, suite : deux ronds qui fusionnent comme des gouttes, avec l'effet Fusion liquide |
| `parcours_lecons_modele.py` | La leçon des parcours guidés sur les modèles 3D : une petite fusée, son animation, et l'image qui l'éclaire |
| `parcours_lecons_outils.py` | Les leçons des parcours guidés, suite : outils, effets et propriétés, animation 2D |
| `parcours_lecons_palette.py` | Les leçons des parcours guidés, suite : une palette relevée, reliée aux calques, rangée dans un dossier |
| `parcours_lecons_rendu.py` | Les leçons des parcours guidés, suite : la file de rendu, et le rendu pendant lequel on continue à travailler |
| `parcours_lecons_texte.py` | Les leçons des parcours guidés, suite : souligner des mots |
| `parcours_lecons_vite.py` | Les leçons des parcours guidés, suite : les gestes rapides sur les calques et sur les effets |
| `parcours_lecons_voix.py` | Une leçon des parcours guidés : nettoyer une voix, lui donner un timbre, revenir au son d'origine |
| `parcours_lecons_volume.py` | Les leçons des parcours guidés, suite : une caméra entre des calques en profondeur, et un bras plié avec Shapper |
| `parcours_lecons_vue.py` | La leçon sur la vue de la compo : voir ce qui dépasse du cadre, et suspendre l'actualisation le temps de régler |
| `parcours_lieux.py` | Où se trouve chaque élément de l'interface, mesuré au moment du dessin : lignes, colonnes et clés de la timeline, calques de la compo, outils, volets, barres |
| `parents_bulle.py` | La bulle de l'icône Parent : les parents d'un calque, la part de chacun, celui qui commande et la chaîne au-dessus |
| `partage_option.py` | Travailler à plusieurs est une option, éteinte à l'installation |
| `partage_ui.py` | Le panneau « À plusieurs » : ouvrir le projet aux autres, copier une invitation, rejoindre, voir qui est là et le suivre |
| `partage_vue.py` | Travailler à plusieurs : voir les autres dans la compo |
| `partage_vue_bac.py` | Travailler à plusieurs : voir les autres dans le bac à sable du mode Edit |
| `pastilles.py` | Les deux carrés de couleur de la barre d'outils, Fond et Contour, l'un sur l'autre comme dans After : clic pour choisir la couleur, double flèche pour les échanger, pastille barrée pour « aucune », et la pipette |
| `peek.py` | Où sont les volets à l'écran : Blender ne le dit pas à Python |
| `pelure_calage.py` | Caler la pelure : déplacer ou tourner les dessins voisins, à l'écran seulement, pour les poser sous celui qu'on fait |
| `pelure_pleine.py` | La pelure réglée dessin par dessin : chaque dessin voisin en une couleur, à la hauteur de sa barre |
| `pelure_traits.py` | La pelure en contour seul : les dessins voisins en lignes fines, sans épaisseur ni aplat, pour voir où passe le trait |
| `pelure_volet.py` | Le volet « Pelure d'oignon » : une barre par dessin voisin, les précédents à gauche, les suivants à droite |
| `pen.py` | La plume, comme dans After |
| `pen_choix.py` | Ce que la plume et les outils de forme dessinent quand un calque est choisi : un masque sur ce calque, ou une forme sur le sien |
| `pen_choix_ui.py` | Les deux boutons Forme et Masque, en haut de la compo, tant que la plume ou un outil de forme est en main et qu'un calque est choisi |
| `pen_plume.py` | La plume de contour progressif : on tire le bord d'un masque ou d'une forme, à l'endroit voulu, pour y adoucir plus ou moins le fondu |
| `petites_touches.py` | Les petites commandes d'After qui n'ont qu'une touche : toutes les clés, clé d'ancrage, compos voisines, et les signes que Blender ne reconnaît pas sur un clavier français |
| `pinceau_fond.py` | Pinceau de remplissage : peindre large SOUS le trait, sans l'abîmer |
| `pivot.py` | Point d'ancrage : la grille de neuf points du panneau Propriétés, et « Réinitialiser » le groupe Transformer, comme dans After |
| `planche_vue.py` | Le volet « Planche » : une vignette par dessin clé du calque choisi, ou de la compo posée |
| `points_souris.py` | Double-clic sur un calque de forme : les points de son tracé apparaissent et se modifient à la souris, sans prendre la plume |
| `points_trace.py` | Les points du tracé qu'on modifie à la souris : lesquels sont choisis, où ils sont à l'écran, et ce qu'il y a sous le curseur |
| `police_entiere_ui.py` | Dans le volet Texte, sous la police : ses lettres sont faites de morceaux qui se recouvrent, et de quoi les refaire d'un seul tenant |
| `polices_google_ui.py` | « Google Fonts… », dans le volet Texte : choisir une police sans l'installer |
| `polices_projet_ui.py` | « Polices du projet… » : la liste des polices employées, celles qui manquent en tête, et de quoi en changer une partout d'un coup |
| `preferences.py` | Les préférences de l'extension : raccourcis, alignement, influence des lissages, lecteur des modes de fusion, habillage |
| `presets_ops.py` | Les commandes des préréglages : garder, reposer, ranger, donner |
| `presets_vitrine.py` | Le volet « Préréglages » : les miens dans leurs dossiers, puis ceux qui sont livrés, chacun avec sa petite animation |
| `press.py` | Copier, couper et coller des calques ou des dossiers, d'une compo à l'autre |
| `prise_ui.py` | « Enregistrer une voix… » : on parle pendant que la compo se lit, et la prise devient un calque de son, calée sur l'image où l'on a commencé |
| `progres_vue.py` | Le petit panneau en bas de la vue pendant un outil : un titre, une aide, une barre d'avancement |
| `project.py` | Panneau Projet : compositions, images, vidéos et sons du fichier, rangés dans des dossiers |
| `projet_dessin.py` | Le dessin du panneau Projet : la fiche de l'élément choisi, les filtres, la liste ou la grille, et la barre du bas |
| `projet_filtres.py` | Les filtres du panneau Projet : une barre d'icônes avec leur nombre, et la ligne des fichiers introuvables |
| `projet_ligne.py` | Les éléments du panneau Projet : cliquer choisit, double-cliquer ouvre, glisser range dans un dossier ou pose dans la compo |
| `projet_menus.py` | Les menus du panneau Projet |
| `projet_montre.py` | Du calque à son média : le choisir dans le panneau Projet |
| `projet_ops.py` | Les gestes du panneau Projet : dossiers, étiquettes, renommer, retirer, fichiers introuvables, rangement automatique |
| `projet_remplace.py` | Alt et tirer un média du panneau Projet sur un calque : il remplace celui du calque, qui garde sa place, ses clés, ses effets et ses caches |
| `projet_souris.py` | La souris dans le panneau Projet : ce qu'elle survole, ce qu'un clic fait de chaque chose dessinée par projet_dessin.py |
| `ralenti_menage.py` | « Supprimer les ralentis inutilisés » : chaque réglage d'un ralenti écrit une nouvelle suite d'images, et l'ancienne reste sur le disque |
| `ralenti_ui.py` | « Ralenti fluide… » : la fenêtre où on le règle, la barre d'avancement pendant que les images se fabriquent, puis la pose dans la compo (ralenti.py) |
| `rechargement.py` | Un fichier modifié dans un autre logiciel se recharge tout seul : images, suites d'images, vidéos, sons, documents à calques et tableaux de données |
| `remarques_pastille.py` | Les pastilles des commentaires passent devant les poignées du calque choisi : un clic dessus les ouvre, et s'arrête là |
| `remarques_ui.py` | Commenter une image : le panneau « Commentaires », poser une remarque sur l'image, y dessiner, répondre, cocher ce qui est fait |
| `remarques_vue.py` | Les commentaires montrés sur l'image et dans la timeline : la pastille numérotée à sa place, la note dessinée, et une marque à l'image du commentaire |
| `renders.py` | La file d'attente de rendu : plusieurs compos, plusieurs formats, rendus l'un après l'autre |
| `rendu_2d.py` | L'export par le moteur 2D |
| `rendu_fond.py` | Le rendu en arrière-plan : une copie du projet part dans un second Blender, sans fenêtre, et l'on continue à travailler dans le premier |
| `rendu_fond_fils.py` | Le rendu en arrière-plan, côté second Blender : il ouvre la copie du projet, rend ce qu'on lui a confié et note où il en est |
| `rendu_fond_ui.py` | Le rendu en arrière-plan, à l'écran : l'avancement dans la file de rendu et au-dessus de la compo, le bouton qui l'arrête, et le choix de rendre à part |
| `rendu_partage.py` | Un rendu à plusieurs machines, chez celui qui partage le projet : la copie du projet part chez ceux qui prêtent leur ordinateur, chacun reçoit des images qui se suivent, et le fichier se fait ici avec tout ce qui revient |
| `rendu_partage_atelier.py` | Un rendu à plusieurs machines : l'atelier, un dossier de travail et le Blender sans fenêtre qui rend dedans |
| `rendu_partage_fils.py` | Un rendu à plusieurs machines, côté second Blender : il ouvre la copie du projet et la garde ouverte, puis rend les suites d'images qu'on lui demande, l'une après l'autre |
| `rendu_partage_invite.py` | Un rendu à plusieurs machines, chez celui qui prête son ordinateur |
| `rendu_partage_ui.py` | Un rendu à plusieurs machines, à l'écran : prêter son ordinateur dans le panneau « À plusieurs », et choisir de partager un rendu dans la file et dans l'export |
| `reperes_ui.py` | Modifier un repère au clic droit : sa place, en pixels ou en pourcentage, son sens et sa couleur |
| `reshape.py` | Modifier les lignes, une par une, dans un dessin comme dans un tracé à la plume |
| `retard.py` | Le temps d'un rendu, une valeur tenue par une expression arrive à l'heure |
| `retourner.py` | Retourner un calque à l'horizontale ou à la verticale, autour de son point d'ancrage |
| `rig_choix.py` | Shapper : les pins choisis, celui sous la souris, et les points du tracé |
| `rig_paint.py` | Shapper, geste « Peindre » : l'influence du pin choisi, en couleurs sur le calque, se peint au pinceau |
| `rig_prise.py` | Ce que la souris tient dans Shapper : un pin, plusieurs, un bras |
| `rig_tool.py` | Shapper à la souris : poser des pins, les bouger, plier un bras à deux os, pousser les points du tracé, régler les influences |
| `rig_volet.py` | Shapper : le volet et ses boutons |
| `rive_vignettes.py` | Les artboards d'un .riv en images : à l'import d'un fichier qui en a plusieurs, et d'un clic dans le volet |
| `rive_volet.py` | Le volet d'un calque Rive, en tête d'« Options d'effet » : ce qu'il joue et comment, puis ses contrôles, une ligne chacun, rangés par groupes comme dans le fichier |
| `ronds_personnes.py` | Travailler à plusieurs : les ronds en haut à droite |
| `roto_auto.py` | Le détourage d'un clic, comme le Roto Brush d'After : cliquer un sujet, il est suivi sur toute la vidéo et le fond s'en va |
| `roto_moteur.py` | Le détourage automatique : écrire les images de la vidéo, les confier à un modèle local dans un autre programme, et garder le même sujet d'une image à l'autre |
| `roto_retouche.py` | Retoucher un détourage au pinceau : ce qu'on ajoute ou retire sur une image suit le sujet sur les images voisines |
| `rulers.py` | Règles et repères de la compo (Cmd+R) : tirer un repère depuis une règle, le glisser, le rapporter sur la règle pour l'enlever |
| `rythme.py` | Poser des cases vides selon un rythme, avant de dessiner : tant de dessins entre deux poses, serrés ou écartés comme on le veut |
| `script_ui.py` | Les fenêtres des scripts d'After, dessinées dans l'onglet « Scripts » de la colonne de droite, et la liste des scripts |
| `scripts.py` | Lancer les scripts d'After (.jsx, .jsxinc, .js) : chacun tourne dans son propre fil avec son moteur JavaScript, et demande au fil principal tout ce qui touche à Blender |
| `shape_look.py` | Fond et Contour des formes et des textes, en direct dans le panneau Propriétés |
| `shortcuts.py` | Les raccourcis d'After : une option du kit, et les petites commandes qui n'existaient qu'au clavier |
| `skin.py` | La timeline telle qu'on la voit : colonnes, barres et clés à la manière d'After, valeurs dans ses unités |
| `snap.py` | Aligner (Snapping), comme dans After : déplacer un calque, tirer une poignée ou l'ancrage accroche aux autres calques, à la compo, aux marges et aux repères |
| `son_fondu_barre.py` | Les fondus du son dans la barre du calque : leur courbe, et les deux points à tirer |
| `son_fondu_ui.py` | Les fondus du son à l'écran : les deux points de la barre à tirer, une ligne dans les Propriétés, et les commandes, dont le passage d'un son à l'autre |
| `son_net_ui.py` | « Nettoyer le son… » : la fenêtre des réglages, l'avancement pendant le calcul, puis la pose sur les calques |
| `son_regle_ui.py` | « Régler le son… » : l'égaliseur, les « s » adoucis, le compresseur et la réverbération, avec des points de départ tout faits |
| `sons_ecoute.py` | Écouter un son de la bibliothèque sans le faire entrer dans le projet, et voir sa forme |
| `souligne_ui.py` | L'effet Soulignement : son bouton, le choix de l'allure, le trait qui se dessine ou s'efface, et ses groupes de réglages |
| `sous_souris.py` | Quel volet est sous la souris, dans n'importe quelle fenêtre : pour tirer quelque chose d'un volet à l'autre |
| `strokes2d.py` | Ce que les guides font aux traits : le pinceau de Blender reste celui qui dessine, puis le trait fini est copié en miroir, corrigé ou reporté sur d'autres dessins |
| `switches.py` | Trois options de calque d'After : timide (caché de la liste, pas de l'image), guide (dans la vue, jamais au rendu) et orientation automatique le long de la trajectoire |
| `tempo_ui.py` | Le tempo à l'écran : ses lignes dans la timeline, son petit volet, et taper au rythme |
| `text_path_ui.py` | Texte sur un tracé : commandes et volet |
| `text_range_ui.py` | Les animateurs de texte : commandes, menus et volet |
| `text_vertical_ui.py` | Texte vertical : la commande, et son bouton dans le volet Texte |
| `texte_cadre.py` | L'outil Texte à la souris, comme dans After : cliquer écrit à partir de ce point, tirer dessine un cadre où le texte passe à la ligne |
| `texte_poignees.py` | Retailler le cadre d'un texte pendant qu'on l'écrit, comme dans After : le texte repasse à la ligne, les lettres gardent leur taille |
| `texte_style.py` | Copier le style d'un texte et le donner à d'autres : police, taille, espacements, couleur, contour |
| `texte_touches.py` | Régler un texte au clavier : la taille des lettres, leur écartement, l'interligne et l'alignement, pendant l'écriture ou calque choisi |
| `theme.py` | Habillage de Blender aux couleurs de Nemo, avec sa police : les couleurs du thème, la police et la largeur des bordures, rien d'autre |
| `timeline.py` | Point d'entrée de la timeline : tout ce que le reste du kit lui demande passe par ici, sous un seul nom (units.T()) |
| `tire_calque.py` | Tirer un effet, un préréglage ou un média de son volet jusqu'à un calque, dans la vue ou dans la timeline |
| `tl_bords.py` | Points d'entrée et de sortie des calques : on les choisit un par un ou à plusieurs, et on les tire ensemble |
| `tl_colonnes.py` | Les colonnes de la timeline telles que l'utilisateur les a réglées : masquées, élargies, déplacées |
| `tl_defile.py` | Pendant qu'on tire un fil ou un calque, la liste défile d'elle-même quand la souris arrive en haut ou en bas, et à la molette |
| `tl_dessin.py` | Forme des clés, et dessin de secours quand celui de la timeline échoue |
| `tl_gestes.py` | Ce que les gestes de la timeline partagent : l'aimant, le rectangle de sélection, les deux bandes du haut, et la valeur qu'on tire |
| `tl_natif.py` | Le même projet dans un Blender sans le kit |
| `tl_ops.py` | Commandes de la timeline : calques, propriétés affichées, parent, marqueurs, zone de travail |
| `tl_ops_base.py` | Ce que partagent les commandes de la timeline : les réglages, d'où vient l'appel, les calques qu'on a le droit de toucher |
| `tl_ops_cles.py` | Commandes de la timeline : les images clés |
| `tl_ordre.py` | Monter et descendre dans l'ordre des calques, sans quitter son dossier |
| `tl_rows.py` | Où tombe chaque chose dans la timeline : échelle, temps, bandes du haut, lignes des calques et de leurs propriétés |
| `tl_saisie.py` | Changer une valeur dans la timeline : la tirer à la souris, ou cliquer et la taper |
| `tl_tete.py` | La tête de lecture qu'on tire : c'est le geste de Blender (son, images par seconde), et avec Maj elle saute de clé en bord de calque, en marqueur et en bout de zone de travail |
| `tl_valeurs.py` | Ce que la timeline lit et écrit dans un calque : valeurs dans les unités d'After, noms, clés, durée et parent, dossiers et effets compris |
| `tl_zoom.py` | Le zoom dans le temps, comme dans After : au clavier autour de la tête de lecture, à la molette sous la souris, et d'une touche entre l'image et toute la compo |
| `toolbar.py` | La barre d'outils rangée par familles, comme dans After : un bouton par famille, qui garde le dernier outil pris |
| `tools.py` | La barre d'outils d'After : chaque outil agit à la souris dans la compo, avec les mêmes touches |
| `touches_after.py` | Les gestes d'After qui passent devant les touches de Blender et celles du reste du kit : inscrits en dernier par keymap, donc prioritaires |
| `touches_base.py` | Inscrire et retirer des touches : ce que partagent les fichiers qui posent des raccourcis |
| `touches_menus.py` | Les raccourcis écrits dans les menus du haut |
| `touches_muettes.py` | Les touches de Blender qui n'ont pas de sens dans une compo : une frappe au hasard fusionnait des calques, remettait une position à zéro ou perdait la vue |
| `touches_volets.py` | La souris est sur Projet, Propriétés, Effets ou Kease : les raccourcis agissent quand même sur la compo et la timeline |
| `tous_ensemble.py` | Plusieurs calques choisis : ce qu'on règle dans Propriétés et dans Texte les change tous, comme dans After |
| `track.py` | Suivi du mouvement et stabilisation, comme le panneau Suivi d'After |
| `track_points.py` | Suivi du mouvement : la vidéo, son temps, les points suivis, le calcul |
| `track_poses.py` | Suivi du mouvement : ce qu'on en fait, attacher, épingler, stabiliser |
| `trait_cles.py` | Le trait qui relie les clés d'une propriété : violet au repos, bleu et plus épais entre deux clés choisies, orange pendant qu'on les tire |
| `traits_calque.py` | Envoyer des traits sur un autre calque de dessin, ou sur un nouveau, sans qu'ils bougent à l'écran : trait d'un côté, couleur de l'autre, un bras à part… Le calque qui reçoit garde ses dessins : s'il tenait une image plus ancienne, elle est recopiée ici d'abord, et rien ne change avant |
| `traj_main_ui.py` | Dessiner la trajectoire à la souris : on lance, on appuie dans la compo et on bouge |
| `traj_outils.py` | Trajectoire : lisser, tourner, suivre un tracé |
| `tremble_ui.py` | Le volet « Trait qui tremble » d'un calque de dessin : le poser, le régler, l'enlever |
| `tween_ui.py` | Les intervalles : leurs réglages dans un volet |
| `ui.py` | Panneaux de droite : Propriétés, Aligner, Texte, Liste d'effets, Nouveau calque (touche N) |
| `unprecomp_ui.py` | La commande « Défaire la précomposition » ; ce qu'elle fait est dans unprecomp.py |
| `updates.py` | Mises à jour : une fois par jour, demande au dépôt s'il existe une version plus récente, et l'installe d'un clic, ou toute seule si on l'a choisi |
| `valeurs_choisies.py` | Une valeur changée sur un calque choisi change sur tous les calques choisis : tirée, chacun garde son écart ; tapée, tous prennent la même |
| `vecto_ops.py` | « Vectoriser une image » : l'image du calque choisi, ou un fichier, devient des calques de forme à retoucher à la plume |
| `viewer.py` | La barre sous la compo, comme dans le viewer d'After : zoom, résolution, transparence, zone cible, repères, couches, exposition, instantané |
| `visionneuse.py` | La visionneuse : regarder un média du panneau Projet avant de le poser, et choisir son point d'entrée et son point de sortie (entree_sortie.py), comme la visionneuse source de DaVinci Resolve |
| `vitrine.py` | Une vitrine : un volet qui montre des images, en vignettes ou en liste, avec leur nom, une étoile et des titres |
| `vitrine_images.py` | Les images des vitrines : pour les effets une planche d'images fixes, et pour chaque effet ou préréglage une petite planche de douze images qui bougent |
| `voir_barre.py` | La barre du bas des viewers en plus, comme sous la compo : zoom, résolution, transparence, repères, couches, exposition, vue 3D |
| `voir_vue.py` | Les viewers en plus, à l'écran : leur image, la barre du haut avec le cadenas, la souris, et le minuteur qui les tient à jour pendant qu'on travaille dans une autre compo |
| `vue_figee.py` | Suspendre l'actualisation de la vue |
| `vue_main.py` | Espace, comme dans After : tenue, la main apparaît et tirer déplace la vue ou la timeline ; relâchée sans avoir tiré, elle lance ou arrête la lecture |
| `vue_timeline.py` | La timeline du kit sous une vue 3D : un bouton de l'en-tête de la vue l'ouvre en bas de cette vue, le clic suivant la referme |
| `vues3d_calques.py` | Le contour des calques dans les vues 3D : de côté ou de dessus, un calque plat n'a pas d'épaisseur, on ne verrait rien |
| `vues3d_ui.py` | Changer de vue 3D : le menu de la barre sous la compo et de chaque viewer, et tourner la vue principale à la souris |
| `web.py` | Export pour le web : GIF animé (avec ffmpeg, s'il est sur l'ordinateur) et Lottie (formes, textes, aplats et images, en vectoriel) |
| `workarea.py` | La zone de travail, comme dans After : raccourcir la composition à cette zone, la prélever (elle laisse un trou) ou l'extraire (le trou se referme) |
| `workshop.py` | L'onglet « Outils » de la colonne de droite : les modules qui le composent, leurs commandes dans la recherche, leurs lignes dans le menu Fenêtre |
| `zones.py` | Les zones de l'écran, chacune sous un nom : « VIEW » la compo, « TIME » la timeline, « KEASE », « L », « R », « G1 »… les groupes de volets, le type d'éditeur pour le reste |
