# Ce qui change ici

Copie de `vello_shaders` 0.9.0 (crates.io, Apache-2.0 ou MIT, les auteurs de Vello). Deux fichiers seulement diffèrent :

- `shader/fine.wgsl` : les lignes marquées « NEMO » et leurs appels. Les couleurs se mélangent en lumière linéaire, comme dans Blender, avec des nombres à virgule jusqu'au bout ; le fond de la compo se pose dessous à la fin ; un calque fondu passe par les formules du kit. Deux sortes d'images en plus : linéaires en nombres courts (`nemo_large`), et la table des couleurs qui repasse sur l'image (`nemo_vue`). Quand la place réservée a manqué, il l'écrit dans l'image, que `src/charge.rs` vérifie.
- `shader/shared/nemo_modes.wgsl` : les modes de fusion, écrits par `fabrique_modes.py` depuis `nemo_kit/fusion_modes.py`.

Les aplats de couleur et les images sont passés en linéaire. Dégradés et flous de rectangle de Vello ne le sont pas encore : l'essai ne s'en sert pas.
