# Essai d'un moteur 3D pour l'aperçu

Rien ici n'est dans le kit : c'est un essai, pour savoir si un modèle importé peut se montrer sans attendre EEVEE. L'export resterait à Blender.

- `src/` : le moteur, en Rust avec wgpu (Vulkan, Metal, DirectX 12). Il reçoit une fois les formes, les images et l'ambiance ; ensuite, à chaque image, la caméra, la place des objets et leurs os. La carte graphique plie les personnages : Blender n'a plus à recalculer leurs points ni à les renvoyer.
- Les formules de lumière suivent celles d'EEVEE (Blender 5.2, GPL) : lumière moyenne de l'ambiance, reflets flous par niveaux, soleil tiré de l'image quand elle dépasse 10. C'est pour cela que l'image est proche.
- `essais/image.py` : la même compo par Blender et par le moteur, l'écart et le temps.
- `essais/vite.py` : un personnage animé de plus en plus lourd.
- `essais/blender.py` : où passe le temps dans Blender.

Mesures sans carte graphique (processeur seul, 4 cœurs), 1080p, personnage animé, millisecondes par image :

| triangles | Blender, 16 échantillons | Blender, 1 échantillon | moteur |
|---|---|---|---|
| 20 000 | 3 590 | 322 | 75 |
| 200 000 | 4 510 | 390 | 217 |
| 1 000 000 | 7 950 | 795 | 607 |

Ces temps ne disent rien d'une vraie carte : à mesurer.

Ce qui manque : lampes de la compo, ombres douces, transparence, verre, matières à nœuds, clés de forme, plus de quatre os par point, profondeur partagée avec les calques à plat.
