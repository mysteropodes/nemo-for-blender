# Moteur 2D

Dessiner les compos à plat de Nemo Kit sans le moteur 3D de Blender. Blender garde les calques, les clés et la 3D ; il envoie les formes et les images une fois, puis la position, l'opacité, la couleur et les réglages d'effets à chaque image. Ce qui se déforme repart à chaque image. Une scène 3D posée dans la compo reste calculée par Blender ; ses images prennent leur place entre les calques. L'export du kit s'en sert (`nemo_kit/rendu_2d.py`, `film_2d.py`) ; les compos qui montrent une scène 3D restent à Blender pour l'instant, et Blender rend tout le film dès qu'une compo demande ce que le moteur ne sait pas faire.

- `src/` : la bibliothèque, en Rust (`dessin.rs` la pile, `halos` les flous, `peintures.rs` les images, `photos` leur flou, `cumul` la moyenne du flou de mouvement, `recettes` les matières calculées par la carte, `charge.rs` la place réservée sur la carte et le dessin par bandes). Elle s'appuie sur Vello, comme le moteur de Nemo dont vient la mise en place.
- `vello_shaders/` : la copie de Vello dont le dernier nuanceur change ([NEMO.md](vello_shaders/NEMO.md)) ; `vello_encoding/` : celle dont la place réservée se règle ([NEMO.md](vello_encoding/NEMO.md)).
- `../nemo_kit/` : le côté Blender. `lit_compo.py` lit la compo ; `lit_formes.py` ses contours, `lit_matieres.py`, `noeuds_2d.py` et `lit_flou_image.py` ses couleurs et ses images, `lit_effets.py` ses flous, ombres et lueurs, `lit_masques.py` et `lit_plume.py` ses masques et ses caches, `lit_video.py` ses vidéos, `lit_perspective.py` ses calques penchés. `recettes_2d.py` écrit une matière du kit dans le langage de la carte, `lit_calculs.py` la fait calculer. `lit_pile.py` compose les dossiers d'un bloc et les calques d'effets, avec `noeuds_ecran_2d.py` et `lit_etages.py`. `tranches_3d.py` et `place_3d.py` coupent la scène 3D entre les calques. `lit_instants.py` dessine une image, avec son flou de mouvement. `refus_2d.py` dit ce que l'essai ne sait pas dessiner, `moteur_2d.py` appelle la bibliothèque, `tranches_3d.py` fait calculer la scène 3D par Blender, `couleurs_vue.py` relève les réglages de couleur.
- `pont/` : les essais et les bancs, qui lisent les modules du kit installé dans Blender (`du_kit.py`). `film.py` écrit un film sans passer par l'export.
- L'aperçu en mémoire s'en sert aussi (`nemo_kit/apercu_moteur.py`, `apercu_envoi.py`), pour les mêmes compos.
- La bibliothèque se fabrique par `.github/workflows/systemes.yml` pour Linux et Windows. Celle du Mac se fabrique sur un Mac (`mesure.sh`, ou le même fichier avec `dessin_mac`) et se garde dans `nemo_kit/moteurs/`. Après un changement de `Cargo.lock` : `python3 licences.py`.
- `CONTRAT.md` : ce que les deux côtés s'envoient.

```sh
cargo build --release
blender -b --python essai_modes.py -- target/release/libnemo_2d.so             # les 32 modes contre les formules du kit
blender -b --python essai_tailles.py -- target/release/libnemo_2d.so           # la 4K, la 8K et des milliers de calques
blender -b projet.blend --python pont/essai.py -- <bibliothèque> <dossier> [scènes] [images] [échelle] [finesse 3D]
blender -b --python pont/banc_3d.py -- <projet à écrire>         # sept compos avec une scène 3D
blender -b --python pont/banc_effets.py -- <projet à écrire>     # dix-huit compos : halos, images, masques, couleurs, mouvement, vidéos, perspective, dossiers, calques d'effets… (il faut ffmpeg)
blender -b --python pont/banc_charge.py -- <projet à écrire>     # 300, 1000 et 3000 calques qui bougent tous
blender -b <ce projet> --python pont/essai_effets.py -- <bibliothèque>
blender -b projet.blend --python pont/bascule.py -- <bibliothèque> <dossier> [scènes]   # le film, par le moteur ou à défaut par Blender
blender -b <projet du banc> --python pont/essai_bascule.py -- <bibliothèque> <dossier>
./mesure.sh <dossier de travail du banc>                        # tout, sur une vraie carte graphique
```

Vello 0.12.1 (wgpu 30), essayé le 1er janvier 2027 sans carte graphique : images identiques au point près, en 1920 × 1080 et en 7680 × 4320, et aucun temps gagné. Il demande deux retouches (`request_adapter`, `get_mapped_range`) et nos changements de `fine.wgsl` et `config.rs` s'y reportent tels quels.
