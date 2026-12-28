# Le contrat entre Blender et le moteur 2D (essai)

Une bibliothèque partagée, `libnemo_2d.so` / `.dylib` / `.dll`, appelée par `ctypes`. Tout reste dans la mémoire de Blender : ni fichier, ni autre programme.

- `nm2_ouvre(largeur: u32, hauteur: u32) -> *Moteur` : nul si la carte ne convient pas.
- `nm2_erreur(tampon: *u8, taille: u32) -> u32` : le dernier message, en UTF-8.
- `nm2_carte(moteur, tampon: *u8, taille: u32) -> u32` : le nom de la carte graphique.
- `nm2_fond(moteur, r, v, b, a: f32)` : couleur linéaire du fond de la compo, posée dessous à la fin (les modes ne se fondent pas avec elle).
- `nm2_forme(moteur, numero: u32, contours: u32, tailles: *u32, points: *f32, regle: u32) -> i32` : une forme, envoyée une seule fois. Les contours fermés se suivent dans `points` (x, y, dans le repère du calque) ; `tailles` compte les points de chacun ; `regle` 0 = non nul, 1 = pair-impair. Le même numéro remplace la forme.
- `nm2_plaque(moteur, numero: u32, largeur: u32, hauteur: u32, pixels: *u8) -> i32` : un calque fait de pixels, rangé avec les formes et placé comme elles. 4 octets par pixel, première ligne en haut ; les couleurs sont multipliées par l'opacité en linéaire puis codées en sRGB, comme Blender les rend. Le même numéro remplace l'image. 8 192 pixels de côté au plus, pour l'ensemble des images rangées côte à côte. La couleur du calque ne compte pas.
- `nm2_image(moteur, nombre: u32, calques: *Calque, sortie: *u8, temps: *f64) -> i32` : dessine une image, du bas de la pile vers le haut. `sortie` reçoit largeur × hauteur × 4 octets, sRGB, opacité non multipliée, première ligne en haut ; nul = dessiner sans rapporter. `temps` reçoit 4 durées en secondes : préparation, dessin, retour, total. 0 = réussi.
- `nm2_ferme(moteur)`.

`Calque`, 48 octets, ordre du C : `forme: u32`, `mode: u32` (rang dans `fusion_modes.ORDER`, 0 = Normal), `opacite: f32` de 0 à 1, `couleur: f32 × 3` linéaire, `matrice: f32 × 6` (a, b, c, d, e, f : x' = a·x + c·y + e, y' = b·x + d·y + f, en pixels de l'image, y vers le bas).

## Ce que l'essai a fixé

- **Mélange** : « Normal » recouvre en lumière linéaire, comme Blender. Les autres modes suivent les formules de `nemo_kit/fusion_modes.py`, écrites pour la carte par `fabrique_modes.py`.
- **Bords** : la part exacte du pixel couverte par chaque calque. Blender lisse un peu plus large (filtre de 1,5 pixel) : les bords ne sont donc pas identiques, ils sont un peu plus nets.
- **Tramage** : aucun. Blender ajoute un grain d'une nuance.
- **Retour d'erreur** : 0 réussi, 1 refusé, 2 panique rattrapée ; le message vaut jusqu'à l'erreur suivante.
- **Pas encore là** : le « + » (garder la transparence du dessous), dossiers composés d'un bloc, masques, dégradés, calques image, films, effets, flou de mouvement, calques 3D ou penchés. `pont/refus.py` les refuse avec leur raison.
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
