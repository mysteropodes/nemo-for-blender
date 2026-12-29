# Moteur 2D (essai pour la v1)

Dessiner les compos à plat de Nemo Kit sans le moteur 3D de Blender. Blender garde les calques, les clés et la 3D ; il envoie les formes et les images une fois, puis la position, l'opacité, la couleur et les réglages d'effets à chaque image. Ce qui se déforme repart à chaque image. Une scène 3D posée dans la compo reste calculée par Blender ; ses images prennent leur place entre les calques. Rien de ce dossier n'entre dans l'extension, et `nemo_kit/` ne s'en sert pas.

- `src/` : la bibliothèque, en Rust (`dessin.rs` la pile, `halos` les flous, `peintures.rs` les images, `photos` leur flou, `cumul` la moyenne du flou de mouvement, `recettes` les matières calculées par la carte, `charge.rs` la place réservée sur la carte et le dessin par bandes). Elle s'appuie sur Vello, comme le moteur de Nemo dont vient la mise en place.
- `vello_shaders/` : la copie de Vello dont le dernier nuanceur change ([NEMO.md](vello_shaders/NEMO.md)) ; `vello_encoding/` : celle dont la place réservée se règle ([NEMO.md](vello_encoding/NEMO.md)).
- `pont/` : le côté Blender. `lit_compo.py` lit la compo ; `lit_formes.py` ses contours, `lit_matieres.py`, `noeuds.py` et `lit_flou_image.py` ses couleurs et ses images, `lit_effets.py` ses flous, ombres et lueurs, `lit_masques.py` et `lit_plume.py` ses masques et ses caches, `lit_video.py` ses vidéos, `lit_perspective.py` ses calques penchés. `recettes.py` écrit une matière du kit dans le langage de la carte, `lit_calculs.py` la fait calculer. `lit_pile.py` compose les dossiers d'un bloc et les calques d'effets, avec `noeuds_ecran.py` et `lit_etages.py`. `tranches_3d.py` et `place_3d.py` coupent la scène 3D entre les calques. `lit_instants.py` dessine une image, avec son flou de mouvement. `refus.py` dit ce que l'essai ne sait pas dessiner, `moteur.py` appelle la bibliothèque, `tranches_3d.py` fait calculer la scène 3D par Blender, `couleurs_vue.py` relève les réglages de couleur, `montre.py` pose l'image dans la vue. `film.py` écrit le film ; `bascule.py` le donne à Blender quand le moteur ne sait pas faire.
- `CONTRAT.md` : ce que les deux côtés s'envoient.

```sh
cargo build --release
python3 essai_modes.py target/release/libnemo_2d.so             # les 32 modes contre les formules du kit
python3 essai_tailles.py target/release/libnemo_2d.so           # la 4K, la 8K et des milliers de calques
blender -b projet.blend --python pont/essai.py -- <bibliothèque> <dossier> [scènes] [images] [échelle] [finesse 3D]
blender -b --python pont/banc_3d.py -- <projet à écrire>         # sept compos avec une scène 3D
blender -b --python pont/banc_effets.py -- <projet à écrire>     # dix-huit compos : halos, images, masques, couleurs, mouvement, vidéos, perspective, dossiers, calques d'effets… (il faut ffmpeg)
blender -b --python pont/banc_charge.py -- <projet à écrire>     # 300, 1000 et 3000 calques qui bougent tous
blender -b <ce projet> --python pont/essai_effets.py -- <bibliothèque>
blender -b projet.blend --python pont/bascule.py -- <bibliothèque> <dossier> [scènes]   # le film, par le moteur ou à défaut par Blender
blender -b <projet du banc> --python pont/essai_bascule.py -- <bibliothèque> <dossier>
./mesure.sh <dossier de travail du banc>                        # tout, sur une vraie carte graphique
```
