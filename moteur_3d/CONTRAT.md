# Ce que Blender envoie au moteur 3D

Appels en C, depuis `nemo_kit/moteur_3d.py`. Tous les nombres sont en petit-boutien, sur 4 octets sauf mention. Un appel rend 0, ou un code : `nm3_erreur` donne alors le texte. Toutes les matrices sont rangées colonne par colonne. Un numéro de forme, d'image ou de matière est choisi par l'appelant ; renvoyer le même remplace.

## Ouvrir, fermer

- `nm3_ouvre(largeur, hauteur)` → le moteur, ou nul ; `nm3_ferme(m)`.
- `nm3_erreur(sortie, place)`, `nm3_carte(m, sortie, place)` : un texte fini par un zéro.

## Une fois

- `nm3_maille(m, numéro, points, p, faces, f)` : `p`, 48 octets par point : place (3), normale (3), dépliage (2), quatre os (entiers de 2 octets), leurs poids (entiers de 2 octets, 65535 = tout). `f` : trois rangs de point par triangle.
- `nm3_image(m, numéro, largeur, hauteur, p, vraie)` : rouge, vert, bleu, opacité, un octet chacun, première ligne en haut. `vraie` : une couleur en sRGB ; sinon des nombres.
- `nm3_matiere(m, numéro, nombres, images)` : 256 octets, puis six numéros d'images (0 : aucune) dans cet ordre : couleur, rugueux, métal, relief, émission, opacité.
  - couleur et opacité (4) ; émission (3) et un vide ; rugueux, métal, force du relief, part renvoyée de face (4)
  - les images présentes, un bit chacune ; 1 : ne se voit que de devant ; le seuil d'opacité, -1 pour une vraie transparence ; un vide
  - six fois : deux lignes de la place dans l'image. Quatrième nombre de la première : 1 = ne se répète pas, 2 = sans lissage, 3 = les deux. De la seconde : le canal à lire, 4 pour la clarté.
- `nm3_oublie(m, numéro)` : une forme, une image ou une matière qui ne sert plus.
- `nm3_ciel(m, largeur, hauteur, p, seuil, soleil)` : l'image d'ambiance, quatre nombres linéaires par point, première ligne en haut. Ce qui dépasse le seuil devient un soleil, rendu dans `soleil` : direction (3), largeur, couleur (3), un vide.

## À chaque image

`nm3_prepare(m, vue, combien, places, quoi, os, lampes, ombres, plans)` ; `combien` : le nombre d'objets, d'os, de lampes, d'ombres et de plans. Les ombres se calculent ici.

- `vue`, 208 octets : projection × vue, profondeur de -1 à 1 (16) ; l'œil et 1, ou la direction vers lui et 0 quand la caméra est sans perspective (4) ; le tour de l'ambiance (3 × 4) ; sa lumière moyenne (4 × 4) ; sa force, le nombre de lampes, celui de plans et un vide (4).
- `places`, 128 octets par objet : sa place (16) ; celle de ses normales (3 × 4) ; le rang de son premier os, 1 s'il en a, 1 s'il est retourné ; son opacité.
- `quoi`, quatre entiers par objet : forme, matière, sorte, 1 s'il fait de l'ombre. Sorte 0 : plein ; 1 : ne se voit pas, sert à `nm3_lumiere` ; 2 : ne fait que de l'ombre ; 3 et plus : à moitié effacé. Les objets d'une même sorte à moitié effacée se suivent, et seul leur devant se voit ; les sortes se dessinent dans l'ordre reçu, du plus loin au plus proche.
- `os` : une matrice chacun, de la pose de repos à celle du moment.
- `lampes`, 96 octets : place et genre (0 soleil, 1 tout autour, 2 cône) ; direction vers la lampe et rayon ; droite et portée ; couleur et part des reflets ; cône et distances de l'ombre ; rang de sa première ombre (-1 : aucune).
- `ombres` : une matrice par ombre, du monde à ce que voit la lampe ; six de suite pour une lampe qui éclaire tout autour.
- `plans` : ceux des calques à plat, du plus loin au plus proche, normale et distance.

`nm3_tranche(m, rang, morceau, sortie)` : ce morceau de l'image (x, y, largeur, hauteur, depuis le haut), entre le plan de ce rang et le suivant ; -1 : derrière tous. Sortie : rouge, vert, bleu déjà multipliés par l'opacité, en sRGB, puis l'opacité, un octet chacun.

`nm3_lumiere(m, objet, trop, morceau, sortie)` : ce que reçoit de lumière l'objet de ce rang, lui seul, pour un calque à plat que dessine le moteur 2D. Un carré blanc à la place du calque, dont les trois premiers nombres des places d'image portent la couleur du calque (linéaire). Sortie : par combien multiplier sa couleur à l'écran (mode « Produit ») ; avec `trop`, ce qui dépasse 1, pour le mode « Densité couleur - ».
