# Le contrat entre Blender et le moteur 2D (essai)

Une bibliothèque partagée, `libnemo_2d.so` / `.dylib` / `.dll`, appelée par `ctypes`. Tout reste dans la mémoire de Blender : ni fichier, ni autre programme.

- `nm2_ouvre(largeur: u32, hauteur: u32) -> *Moteur` : nul si la carte ne convient pas.
- `nm2_erreur(tampon: *u8, taille: u32) -> u32` : le dernier message, en UTF-8.
- `nm2_carte(moteur, tampon: *u8, taille: u32) -> u32` : le nom de la carte graphique.
- `nm2_fond(moteur, r, v, b, a: f32)` : couleur linéaire du fond de la compo, posée dessous à la fin (les modes ne se fondent pas avec elle).
- `nm2_forme(moteur, numero: u32, contours: u32, tailles: *u32, points: *f32, regle: u32) -> i32` : une forme, envoyée une seule fois. Les contours fermés se suivent dans `points` (x, y, dans le repère du calque) ; `tailles` compte les points de chacun ; `regle` 0 = non nul, 1 = pair-impair. Le même numéro remplace la forme.
- `nm2_peinture(moteur, numero: u32, largeur: u32, hauteur: u32, pixels: *u8, sorte: u32, matrice: *f32) -> i32` : une image qui remplit des formes. 4 octets par pixel, première ligne en haut. `sorte`, bit 0 : couleurs non multipliées par l'opacité (sinon multipliées en linéaire puis codées en sRGB, comme Blender les rend) ; bit 1 : préparer des versions réduites, pour une photo montrée bien plus petite ; bit 2 : couleurs linéaires en nombres courts, deux pixels de large pour un point ; bit 3 : la table des couleurs, qui repasse sur ce qui est déjà dessiné. `matrice`, 6 nombres : d'un de ses pixels au repère de la forme. Le numéro 0 est interdit, le même numéro remplace l'image.
- `nm2_image(moteur, nombre: u32, calques: *Calque, sortie: *u8, temps: *f64) -> i32` : dessine une image, du bas de la pile vers le haut. `sortie` reçoit largeur × hauteur × 4 octets, sRGB, opacité non multipliée, première ligne en haut ; nul = dessiner sans rapporter. `temps` reçoit 4 durées en secondes : préparation, dessin, retour, total. 0 = réussi.
- `nm2_largeurs(moteur, numero: u32, nombre: u32, valeurs: *f32) -> i32` : pour une forme déjà envoyée, combien le bord doux s'élargit à chacun de ses points (genre 6), dans le repère du calque ; négatif = vers l'intérieur.
- `nm2_ajoute(moteur, poids: f32, neuf: u32) -> i32` : ajoute la dernière image dessinée, non rapportée, à une moyenne en linéaire ; `neuf` 1 la recommence. `nm2_moyenne(moteur, sortie: *u8) -> i32` la rend, comme `nm2_image`. C'est le flou de mouvement.
- `nm2_source(moteur, numero, largeur, hauteur: u32, pixels: *u8) -> i32` : une image que liront des matières. 4 octets par pixel, sRGB, couleurs non multipliées.
- `nm2_calcul(moteur, numero: u32, demande: *Demande) -> i32` : la carte calcule elle-même une image. `Demande` porte la fonction `recette` écrite par `nemo_kit/recettes_2d.py`, ses nombres, les images qu'elle lit (quatre au plus, envoyées ou déjà calculées), les sommets où elle se dessine et la taille voulue. L'image s'emploie ensuite comme une peinture.
- `nm2_floute(moteur, vers: u32, de: u32, ecart: f32, tendu: u32) -> i32` : adoucit une image calculée dans une autre.
- `nm2_a_part(moteur, numero, largeur, hauteur, nombre: u32, calques: *Calque) -> i32` : dessine des calques dans une image que liront des matières. C'est ce qui est sous un calque d'effets, ou un calque qu'un effet tord.
- `nm2_part(moteur) -> i32` et `nm2_arrive(moteur, sortie: *u8) -> i32` : l'image dessinée part vers la mémoire sans qu'on l'attende ; la plus ancienne des images parties arrive. Huit en route au plus. `temps` nul dans `nm2_image` : ne pas attendre la carte.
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
- **Dégradés, images, volets, effets de couleur** : `noeuds_2d.py` calcule la matière du kit point par point et en fait une image, une fois. Quand la carte sait écrire cette matière (`recettes_2d.py`), c'est elle qui la calcule, à la taille vue à l'écran, aussi souvent qu'il faut.
- **Flou sur une image** : `lit_flou_image.py` adoucit l'image entière avant de l'envoyer. Le kit la lit en 32 endroits tirés au hasard, et la carte prend des versions d'autant plus réduites que l'endroit est loin : le milieu est plus net qu'une cloche, et les côtés vont plus loin. Deux cloches l'imitent, de 0,88 et 1,62 fois l'écart, la large pour un cinquième (`photos.rs`, mesuré de 6 à 90 pixels de rayon sur la carte d'un Mac et sur la simulation Mesa 22, qui donnent les mêmes nombres ; les simulations plus vieilles s'étalent davantage). Là où l'image s'arrête, une cloche simple, et une couleur qui baisse un peu : la carte y lit déjà du noir. Écart de 5 sur 255 au plus le long d'une ligne de l'image d'essai. Restent à Blender : un flou de plus de 100 pixels, et une image qui a sa propre transparence, où le kit mêle la couleur cachée sous les parties vides. Quand rien ne touche plus aux couleurs après le flou, c'est la carte qui adoucit : une force animée ne coûte alors plus de lecture. Si un effet de couleur vient après, la carte le calcule.
- **Fond transparent et modes de fusion** : le kit rend par tranches une compo qui a un mode de fusion, un bloc ou un calque d'effets au milieu ; à l'export transparent, ses couleurs sortent alors multipliées deux fois par leur transparence (il manque « Replace Alpha » au dernier nœud de `fusion.arm`). `film_2d.py` donne la même image.
- **Bords doux des masques** : même règle que `plume_masque.py`, en montée douce de part et d'autre du tracé. Quand la largeur change beaucoup autour d'un angle, le moteur arrondit le bord alors que le kit le coupe à l'aplomb de l'angle.
- **Flou de mouvement** : comme Blender, la moyenne de plusieurs images prises pendant que l'obturateur est ouvert (16 dans le kit). Deux instants pareils ne se dessinent qu'une fois. Les calques sans flou restent nets grâce aux réglages du kit lui-même. Une image coûte donc jusqu'à seize dessins.
- **Vidéos et suites** : Blender les lit, dans une copie à part, et chaque image part à la carte. Le reste du calcul se saute si le calque montre la vidéo telle quelle ou floue ; un effet de couleur se calcule sur la carte.
- **Autres effets** (contour, tracé partiel, vague, texte lettre par lettre…) : Blender calcule la forme, le moteur la dessine. Ils passent s'ils donnent une surface à plat. Un effet que la lecture ne reconnaît pas se refuse.
- **Pendant l'essai** : les effets que le moteur remplace sont éteints dans la vue ; `ferme()` les rallume.
- **Écarts connus** : une couleur plus claire que le blanc (exposition, luminosité) est ramenée au blanc avant d'être mélangée ; cela se voit seulement sur ses bords transparents. Dans un effet à seuil, les limites sont un peu plus nettes que dans le kit. Une image répétée en carreaux perd le liseré d'un pixel que Blender laisse aux raccords.
- **Textes animés** : tant que la compo est ouverte, Blender ne recalcule plus les lettres. Le moteur les prend une fois au repos, relit à chaque image les réglages des animateurs et place lui-même chaque lettre (`nemo_kit/lit_lettres.py`). À l'ouverture il compare avec Blender : au-delà d'un cinquantième de point d'écart, l'ancienne lecture sert. Restent à Blender : le tremblé, un texte de plusieurs styles, sur un tracé, vertical, encadré, ou qu'un autre objet lit.
- **Calques penchés** : chaque point de la forme passe par la caméra. Ils se rangent du plus loin au plus près, comme dans le kit, y compris quand leur ordre change en route ; deux calques à la même hauteur se refusent.
- **Dossiers composés d'un bloc** : un groupe, avec le mode et l'opacité du dossier.
- **Calques d'effets** : ce qui est dessous se dessine à part, puis la carte le change. `noeuds_ecran_2d.py` relit les nœuds que le kit donne au compositeur ; la lueur et la mosaïque passent par des images plus petites, comme dans Blender (`lit_etages.py`).
- **Grandes images** : Vello ne range que 256 cases de 256 points, et réserve une place fixe. Au-delà il rend une image incomplète ou noire, sans rien dire. `charge.rs` estime la place, dessine par bandes ce qui ne tient pas, et vérifie un point de chaque dessin : s'il a manqué de place, une erreur le dit.
- **Mode suivi d'un « + »** (garder la transparence du dessous) : le numéro du mode plus 56.
- **Pas encore là** : « resserrer / étendre » et quelques effets rares sur un calque d'effets, un mode de fusion avec des calques penchés, et les couleurs autres que « Standard » dans une compo sans scène 3D. `nemo_kit/refus_2d.py` et les lectures les refusent avec leur raison ; `pont/bascule.py` donne alors le film entier à Blender.
- **À vérifier** : le grain de « Dissoudre » compte ses pixels depuis le haut ; le compositeur de Blender peut les compter depuis le bas.
- **Relevé en route** : dans Blender 5.2.6, une opacité tenue par une expression garde parfois la valeur de l'image d'à côté (environ une lecture sur 5 000, jamais la même). L'objet évalué l'a déjà : le moteur n'y est pour rien.

## Une scène 3D dans la compo

- **Qui calcule quoi** : Blender dessine la scène 3D hors de l'écran, sans les calques ; le moteur reçoit ses images et les pose dans la pile. Une image pour ce qui est derrière les calques ; une pour ce qui est devant, seulement si un objet y est. Un objet qui passe devant des calques sans les toucher à l'écran se dessine avec ce qui est derrière eux : un passage de moins pour Blender (`nemo_kit/place_3d.py`). Les quatre dernières images se gardent : une scène 3D immobile ne se redessine pas quand un calque traverse un objet puis revient.
- **Où couper** : à la hauteur des calques. Ceux qui se suivent à moins de 1/200 de leur distance se coupent ensemble. Le kit coupe entre tous (`SERRES=0` fait pareil, et donne la même image à 2 nuances sur 255 près hors des bords) : une face 3D presque parallèle aux calques peut donc passer autrement.
- **Le morceau utile** : une image qui ne montre que des objets se calcule dans le seul rectangle où ils sont, par carreaux de 64 points pour que le grain garde sa place. Une matière qui déplace la surface, des poils, des grains ou de la brume débordent de leur boîte : l'image entière se calcule alors.
- **Raccord** : deux images voisines se recouvrent un peu. Bord à bord, un filet clair suivait la coupe.
- **Scène immobile** : Blender dit ce qu'il a recalculé. Rien, et l'image d'avant ressert.
- **Ombres des calques** : ils entrent dans la scène de Blender sans que sa caméra les voie, il n'en reste que l'ombre. Un calque qui bouge fait donc redessiner la scène 3D quand elle a une lampe ; `ombres=False` s'en passe.
- **Dossiers d'un bloc et calques d'effets** : les images 3D se rangent dans la suite de calques où elles tombent ; un calque d'effets change donc aussi la 3D qui est dessous.
- **Flou de mouvement, flou de profondeur** : l'image est la moyenne de plusieurs prises (`nemo_kit/lit_instants.py`), à un instant ou d'un endroit de l'objectif différents. Si la 3D change d'une prise à l'autre, Blender la redessine avec peu d'échantillons, décalée de quelques pixels pour que le grain des ombres change de place. C'est le cas le plus lent : 64 prises pour la profondeur.
- **Autres réglages de couleur** (AgX, exposition, courbes…) : les images 3D arrivent en linéaire, sans plafond, et une table de 64 × 64 × 64 couleurs, relevée dans Blender (`nemo_kit/couleurs_vue.py`), passe sur toute l'image à la fin.
- **Différence avec le kit** : dans le flou de profondeur, le kit donne à un calque le flou de ce qui est derrière lui ; ici il a le sien, selon sa propre distance.
- **Réglages de la vue** : Blender dessine ici comme dans sa vue. Un modificateur qui a une finesse pour la vue et une autre pour le rendu prend celle de la vue.
- **Refusés** : un calque d'effets, un flou de mouvement ou de profondeur avec des couleurs autres que « Standard ».
