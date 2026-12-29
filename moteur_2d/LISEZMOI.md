# Moteur 2D (essai pour la v1)

Dessiner les compos à plat de Nemo Kit sans le moteur 3D de Blender. Blender garde les calques, les clés et la 3D ; il envoie les formes et les images une fois, puis la position, l'opacité, la couleur et les réglages d'effets à chaque image. Ce qui se déforme repart à chaque image. Une scène 3D posée dans la compo reste calculée par Blender ; ses images prennent leur place entre les calques. Rien de ce dossier n'entre dans l'extension, et `nemo_kit/` ne s'en sert pas.

- `src/` : la bibliothèque, en Rust (`dessin.rs` la pile, `halos` les flous, `peintures.rs` les images, `photos` leur flou, `cumul` la moyenne du flou de mouvement). Elle s'appuie sur Vello, comme le moteur de Nemo dont vient la mise en place.
- `vello_shaders/` : la copie de Vello dont le dernier nuanceur change ([NEMO.md](vello_shaders/NEMO.md)).
- `pont/` : le côté Blender. `lit_compo.py` lit la compo ; `lit_formes.py` ses contours, `lit_matieres.py`, `noeuds.py` et `lit_flou_image.py` ses couleurs et ses images, `lit_effets.py` ses flous, ombres et lueurs, `lit_masques.py` et `lit_plume.py` ses masques et ses caches, `lit_video.py` ses vidéos. `lit_instants.py` dessine une image, avec son flou de mouvement. `refus.py` dit ce que l'essai ne sait pas dessiner, `moteur.py` appelle la bibliothèque, `tranches_3d.py` fait calculer la scène 3D par Blender, `montre.py` pose l'image dans la vue.
- `CONTRAT.md` : ce que les deux côtés s'envoient.

```sh
cargo build --release
python3 essai_modes.py target/release/libnemo_2d.so             # les 32 modes contre les formules du kit
blender -b projet.blend --python pont/essai.py -- <bibliothèque> <dossier> [scènes] [images] [échelle] [finesse 3D]
blender -b --python pont/banc_3d.py -- <projet à écrire>         # trois compos avec une scène 3D
blender -b --python pont/banc_effets.py -- <projet à écrire>     # dix compos : halos, images, masques, couleurs, bords doux, mouvement, vidéos… (il faut ffmpeg)
blender -b <ce projet> --python pont/essai_effets.py -- <bibliothèque>
./mesure.sh <dossier de travail du banc>                        # tout, sur une vraie carte graphique
```
