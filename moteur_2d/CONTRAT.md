# Le contrat entre Blender et le moteur 2D (essai)

Une bibliothèque partagée, `libnemo_2d.so` / `.dylib` / `.dll`, appelée par `ctypes`. Tout reste dans la mémoire de Blender : ni fichier, ni autre programme.

- `nm2_ouvre(largeur: u32, hauteur: u32) -> *Moteur` : nul si la carte ne convient pas.
- `nm2_erreur(tampon: *u8, taille: u32) -> u32` : le dernier message, en UTF-8.
- `nm2_carte(moteur, tampon: *u8, taille: u32) -> u32` : le nom de la carte graphique.
- `nm2_fond(moteur, r, v, b, a: f32)` : couleur linéaire du fond de la compo, posée dessous à la fin (les modes ne se fondent pas avec elle).
- `nm2_forme(moteur, numero: u32, contours: u32, tailles: *u32, points: *f32, regle: u32) -> i32` : une forme, envoyée une seule fois. Les contours fermés se suivent dans `points` (x, y, dans le repère du calque) ; `tailles` compte les points de chacun ; `regle` 0 = non nul, 1 = pair-impair. Le même numéro remplace la forme.
- `nm2_peinture(moteur, numero: u32, largeur: u32, hauteur: u32, pixels: *u8, sorte: u32, matrice: *f32) -> i32` : une image qui remplit des formes. 4 octets par pixel, première ligne en haut. `sorte`, bit 0 : couleurs non multipliées par l'opacité (sinon multipliées en linéaire puis codées en sRGB, comme Blender les rend) ; bit 1 : préparer des versions réduites, pour une photo montrée bien plus petite. `matrice`, 6 nombres : d'un de ses pixels au repère de la forme. Le numéro 0 est interdit, le même numéro remplace l'image.
- `nm2_image(moteur, nombre: u32, calques: *Calque, sortie: *u8, temps: *f64) -> i32` : dessine une image, du bas de la pile vers le haut. `sortie` reçoit largeur × hauteur × 4 octets, sRGB, opacité non multipliée, première ligne en haut ; nul = dessiner sans rapporter. `temps` reçoit 4 durées en secondes : préparation, dessin, retour, total. 0 = réussi.
- `nm2_largeurs(moteur, numero: u32, nombre: u32, valeurs: *f32) -> i32` : pour une forme déjà envoyée, combien le bord doux s'élargit à chacun de ses points (genre 6), dans le repère du calque ; négatif = vers l'intérieur.
- `nm2_ajoute(moteur, poids: f32, neuf: u32) -> i32` : ajoute la dernière image dessinée, non rapportée, à une moyenne en linéaire ; `neuf` 1 la recommence. `nm2_moyenne(moteur, sortie: *u8) -> i32` la rend, comme `nm2_image`. C'est le flou de mouvement.
- `nm2_ferme(moteur)`.

`Calque`, 64 octets, ordre du C :

| champ | sorte | sens |
|---|---|---|
| `forme` | u32 | numéro de la forme |
| `mode` | u32 | rang dans `fusion_modes.ORDER` (0 = Normal), ou un mode du moteur |
| `opacite` | f32 | de 0 à 1 ; une lueur peut dépasser 1 |
| `couleur` | f32 × 3 | linéaire |
| `matrice` | f32 × 6 | a, b, c, d, e, f : x' = a·x + c·y + e, y' = b·x + d·y + f, en pixels de l'image, y vers le bas |
| `genre` | u32 | 0 forme pleine, 1 flou ou ombre, 2 lueur, 3 ouvre un groupe, 4 le referme, 5 image adoucie, 6 forme au bord doux |
| `rayon` | f32 | d'un flou ou d'une lueur, ou largeur du bord doux, dans le repère du calque ; pour le genre 5, écart de la cloche en pixels de l'image |
| `peinture` | u32 | l'image qui remplit la forme, 0 = la couleur |
| `tendu` | u32 | genre 5 : 1 si les bords de l'image se prolongent sous le flou |

Un groupe se compose à part, puis se pose avec son mode et son opacité. Les modes du moteur suivent les 32 du kit : 32 lumière ajoutée, 33 garder ce qui est dedans, 34 enlever, 35 la plus grande opacité, 36 l'un mais pas l'autre. Une ombre est un flou décalé, dessous ; un masque est un groupe qui ne contient que des opacités, posé avec le mode 33.

## Ce que l'essai a fixé

- **Mélange** : « Normal » recouvre en lumière linéaire, comme Blender. Les autres modes suivent les formules de `nemo_kit/fusion_modes.py`, écrites pour la carte par `fabrique_modes.py`.
- **Bords** : la part exacte du pixel couverte par chaque calque. Blender lisse un peu plus large (filtre de 1,5 pixel) : les bords ne sont donc pas identiques, ils sont un peu plus nets.
- **Tramage** : aucun. Blender ajoute un grain d'une nuance.
- **Retour d'erreur** : 0 réussi, 1 refusé, 2 panique rattrapée ; le message vaut jusqu'à l'erreur suivante.
- **Flous, ombres, lueurs** : ceux de qualité fine, avec les réglages de `nemo_kit/fx_flou.py`. Un petit calcul sur la carte mesure la forme au bord puis l'adoucit ; il ne se refait que si la forme ou le rayon change. Ceux d'un projet d'avant se refusent.
- **Dégradés, images, volets, effets de couleur** : `noeuds.py` calcule la matière du kit point par point et en fait une image, une fois. Si un réglage est animé, elle se refait à chaque image : c'est lent pour une photo dont une couleur est animée.
- **Flou sur une image** : `lit_flou_image.py` adoucit l'image entière avant de l'envoyer. Le kit la lit en endroits tirés au hasard, dans des versions réduites que la carte choisit, ce qui l'élargit : la cloche est élargie de 1,22, mesuré à trois forces. L'écart reste sous 5 sur 255 en moyenne, et va jusqu'à 19 au cœur d'un flou fort, où le kit laisse deviner un peu les détails. Quand rien ne touche plus aux couleurs après le flou, c'est la carte qui adoucit (`photos.rs`) : une force animée ne coûte alors plus de lecture. Si un effet de couleur vient après, l'image se refait encore à chaque image.
- **Bords doux des masques** : même règle que `plume_masque.py`, en montée douce de part et d'autre du tracé. Quand la largeur change beaucoup autour d'un angle, le moteur arrondit le bord alors que le kit le coupe à l'aplomb de l'angle.
- **Flou de mouvement** : comme Blender, la moyenne de plusieurs images prises pendant que l'obturateur est ouvert (16 dans le kit). Deux instants pareils ne se dessinent qu'une fois. Les calques sans flou restent nets grâce aux réglages du kit lui-même. Une image coûte donc jusqu'à seize dessins.
- **Vidéos et suites** : Blender les lit, dans une copie à part, et chaque image part à la carte. Le reste du calcul se saute si le calque montre la vidéo telle quelle ou floue ; un effet de couleur la fait repasser point par point, ce qui est lent.
- **Autres effets** (contour, tracé partiel, vague, texte lettre par lettre…) : Blender calcule la forme, le moteur la dessine. Ils passent s'ils donnent une surface à plat. Un effet que la lecture ne reconnaît pas se refuse.
- **Pendant l'essai** : les effets que le moteur remplace sont éteints dans la vue ; `ferme()` les rallume.
- **Écarts connus** : une couleur plus claire que le blanc (exposition, luminosité) est ramenée au blanc avant d'être mélangée ; cela se voit seulement sur ses bords transparents. Dans un effet à seuil, les limites sont un peu plus nettes que dans le kit. Une image répétée en carreaux perd le liseré d'un pixel que Blender laisse aux raccords.
- **Pas encore là** : flou directionnel ou en rotation sur une image, image tordue par un effet, grain et nuages, masque dont le tracé est animé, cache lui-même découpé, le « + » (garder la transparence du dessous), dossiers composés d'un bloc, calques d'effets, calques 3D ou penchés. `pont/refus.py` et les lectures les refusent avec leur raison.
- **À vérifier** : le grain de « Dissoudre » compte ses pixels depuis le haut ; le compositeur de Blender peut les compter depuis le bas.
- **Relevé en route** : dans Blender 5.2.6, une opacité tenue par une expression garde parfois la valeur de l'image d'à côté (environ une lecture sur 5 000, jamais la même). L'objet évalué l'a déjà : le moteur n'y est pour rien.

## Une scène 3D dans la compo

- **Qui calcule quoi** : Blender dessine la scène 3D hors de l'écran, sans les calques ; le moteur reçoit ses images et les pose dans la pile. Une image pour ce qui est derrière les calques ; une pour ce qui est devant, seulement si un objet y est.
- **Où couper** : à la hauteur des calques. Ceux qui se suivent à moins de 1/200 de leur distance se coupent ensemble. Le kit coupe entre tous (`SERRES=0` fait pareil, et donne la même image à 2 nuances sur 255 près hors des bords) : une face 3D presque parallèle aux calques peut donc passer autrement.
- **Raccord** : deux images voisines se recouvrent un peu. Bord à bord, un filet clair suivait la coupe.
- **Scène immobile** : Blender dit ce qu'il a recalculé. Rien, et l'image d'avant ressert.
- **Différence avec le kit** : les calques ne font pas d'ombre sur la scène 3D. Dans le kit ils en font sans mode de fusion ; avec un mode de fusion, elles manquent sur les objets de derrière.
- **Réglages de la vue** : Blender dessine ici comme dans sa vue. Un modificateur qui a une finesse pour la vue et une autre pour le rendu prend celle de la vue.
- **Refusés** : couleurs autres que « Standard », flou de profondeur, flou de mouvement.
