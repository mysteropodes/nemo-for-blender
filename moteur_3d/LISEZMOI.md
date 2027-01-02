# Moteur 3D de l'aperçu

Montrer les modèles importés (.glb, .gltf, .fbx, .obj) dans l'aperçu sans attendre EEVEE, qui calcule chaque image seize fois. Ici, une seule passe suffit. L'export reste à Blender, et toute compo où quelque chose n'est pas reconnu aussi.

- `src/` : la bibliothèque, en Rust avec wgpu (Vulkan, Metal, DirectX 12). `moteur.rs` garde ce qui a été envoyé et dessine ; `modele.wgsl` est ce que calcule la carte ; `tuyaux.rs` les façons de dessiner ; `ciel.rs` prépare l'image d'ambiance ; `carte.rs` ouvre la carte graphique.
- Les formes, les images et l'ambiance partent une fois. À chaque image : la caméra, la place des objets, leurs os, les lampes. C'est la carte graphique qui plie les personnages : Blender n'a plus à recalculer leurs points.
- L'image est coupée en tranches par les calques à plat : ce qui est derrière un calque, puis ce qui est devant. Le moteur 2D les mêle à la pile. Limite : la face d'un modèle vue par la tranche, et coupée par plusieurs calques dans la largeur d'un point ou deux, montre un fin bord à demi transparent ; l'export, fait par Blender, n'a pas ce bord.
- Un calque à plat éclairé par une lampe reste au moteur 2D : il y est multiplié par une image de la lumière qu'il reçoit, ombres comprises (`modele3d_eclaires.py`).
- Les formules de lumière suivent celles d'EEVEE (Blender 5.2, GPL) : lumière moyenne de l'ambiance, reflets flous par niveaux, soleil tiré de l'image, reflets des lampes (`reflets.bin`, sa table), ombres plus douces loin de ce qui les fait.
- Le côté Blender est dans `../nemo_kit/` : `apercu_modele3d.py` ouvre le moteur, `modele3d_moteur.py` mène une série d'images, `modele3d_pieces.py` lit les modèles, `modele3d_mailles.py` leurs formes et leurs os, `modele3d_matieres.py` leurs matières, `modele3d_lumieres.py` l'ambiance et les lampes, `moteur_3d.py` appelle la bibliothèque.
- `CONTRAT.md` : ce que les deux côtés s'envoient.
- La bibliothèque se fabrique par `.github/workflows/systemes.yml` pour Linux et Windows ; celle du Mac sur un Mac, et se garde dans `nemo_kit/moteurs/`. Après un changement de `Cargo.lock` : `python3 licences.py`.

```sh
RUSTFLAGS="--remap-path-prefix=$HOME=~ -C link-arg=-Wl,-install_name,@rpath/libnemo_3d.dylib" cargo build --release --locked      # Mac : aucun chemin de ton ordinateur dans le fichier (ailleurs, garder seulement --remap-path-prefix)
cp target/release/libnemo_3d.dylib ../nemo_kit/moteurs/nemo_3d_macos_arm64.dylib      # ou libnemo_3d.so → nemo_3d_linux_x64.so, nemo_3d.dll → nemo_3d_windows_x64.dll
blender --python mesure.py -- <dossier d'images>      # le kit installé : le temps d'une image par Blender, puis par le moteur, et l'écart
```

Les essais du kit sont `tests/t_apercu_modele3d.py`, `tests/t_apercu_modele_reel.py` (un modèle détaillé, ou le tien : `MODELE=<fichier.glb>`) et `tests/t_apercu_eclaire.py`.

## Ce que Blender garde

Verre, vernis, velours et peau ; les matières faites d'autres nœuds que ceux d'un fichier importé ; les effets, les modes de fusion et les caches posés sur un modèle ; un modèle dans une compo posée dans une autre ; un calque éclairé qui a une lueur, une ombre de couleur, ou qui est à la fois à moitié effacé et plus éclairé que sa pleine couleur ; un calque éclairé avec un calque d'effets ou un dossier d'un bloc ; les lampes en rectangle ; l'image d'ambiance visible derrière les calques ; le lancer de rayons.

## Les écarts connus

Les bords et les très petits détails d'un relief frémissent un peu autrement : quatre points de contrôle par pixel au lieu de seize images. De même, les petits reflets d'un métal brillant au relief marqué. Une flamme très vive derrière un objet à moitié transparent est un peu moins claire.

## Mesures

Sans carte graphique (processeur seul, 4 cœurs), 1080p, personnage animé, millisecondes par image, avec la première version du moteur :

| triangles | Blender, 16 échantillons | Blender, 1 échantillon | moteur |
|---|---|---|---|
| 20 000 | 3 590 | 322 | 75 |
| 200 000 | 4 510 | 390 | 217 |
| 1 000 000 | 7 950 | 795 | 607 |

Ces temps ne disent rien d'une vraie carte : à mesurer avec `mesure.py`.
