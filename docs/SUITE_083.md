# Finir la 0.8.3

Note de travail, à retirer avant la sortie. La branche `version-083` réunit toutes les nouveautés. **Rien n'est publié sans l'accord de l'auteur** : ni sortie, ni étiquette, ni fusion dans `main` ou `gh-pages`, ni réponse ou fusion sur la pull request 2. On pousse seulement sur `version-083` et `aide-083`.

Lire d'abord `docs/ARCHITECTURE.md`, `docs/MODULES.md` et la partie 0.8.3 de `CHANGELOG.md`.

## 1. Les essais
- Passage lancé le 25/12 à 11 h 23 : https://github.com/mysteropodes/nemo-for-blender/actions/runs/51769984242 (Windows et Linux, tout). Lire les journaux avec `gh api`, corriger chaque échec à sa cause, rejouer seulement les essais touchés (`seul=`). Ne jamais effacer ni affaiblir un essai pour qu'il passe.
- Ensuite un passage `langue=en` sur Ubuntu.
- À regarder en premier : `pelure`, `pelure_barres`, `pelure_volet_ecran`, `contour_ecran`, `masques`, `masques_ecran`, `precomp_choix` (surtout `piles`), `precomp_choix_ecran`, `jeu`, `jeu_ecran`, `vue_plate`, `sans_kit`, `vieux`, `groupes_3d`, `export_svg`, `export_rive`, `flou_dossier`, `teinte_dossier`, `remap_dossier`, `effets_plus`, `effets_09`, `effets_nemo`, `dispo_donnees`, `dispo_vie`, `volets`.
- `plume` et `outils` ont été adaptés aux masques (le calque reste choisi, le masque n'est plus un calque) sans avoir été rejoués : les lire en premier. Puis `boite`, `comps_film`, `fusion`, `flou_net`, `texte_trace`, `manques_lot`, `col_bords`, `caches_bulle`, `outils_groupes`, `outils_after`, `parents_bulle`.
- Le libellé « Contour progressif » d'un masque est coupé dans Propriétés : lui donner la place ou un nom plus court.
- Un essai court à écrire pour les croisements : un jeu de dessins qui porte plusieurs masques ; précomposer, dans les deux choix, un calque à plusieurs masques et un jeu de dessins.
- Défauts connus : le volet dégradé (`gwipe`) posé sur un dossier fait planter `precomp_opacite.inherit` ; `fx_grains_lisere.py` ligne 16 lit `screen` quand il n'y en a pas.

## 2. L'aide en ligne, branche `aide-083`
Dans les deux langues, dans le ton des pages voisines, pour quelqu'un qui débute dans Blender :
- la pelure d'oignon à barres : tirer une barre, passer sur plusieurs, Alt les deux côtés, Maj toutes ensemble, clic sur un numéro, « Dégradé régulier », couleurs, Images ou Dessins ;
- les jeux de dessins et le suivi d'un os ;
- plusieurs masques sur un calque et leurs modes ;
- Précomposer : laisser les attributs ici ou les déplacer, régler la durée, ouvrir la compo ;
- la page de la caméra 3D : passer en Caméra 2D garde la caméra et les calques 3D, tout revient avec Caméra 3D ; le cube 3D d'un calque met la compo en perspective.

Refaire l'index de recherche, vérifier les liens et les mentions de version. Image manquante : un commentaire `<!-- capture à faire sur Mac : … -->`, jamais une image inventée.

## 3. La version
Manifeste et README à 0.8.3, `docs/ARCHITECTURE.md` et `docs/MODULES.md` à jour, journal relu.

## Règles du code
- Code, commentaires et interface en français simple ; l'anglais dans `langues/en_*.json`. Une nouveauté = un fichier neuf, 500 lignes non vides au plus, 100 par fonction. Aucun plafond de `outils/limites.json` ne monte, aucun import en rond. Une scène ne se supprime que par `comp.drop_scene`.
- Un vieux projet se rend exactement comme avant, et un projet enregistré se lit sans l'extension.
- Couleurs de la pelure : `cells.tint` en sourdine pour l'interface, `cells.ink` pour les fantômes. Ne pas revenir à des couleurs vives dans l'interface.
- Avant chaque enregistrement : `python3 outils/limites.py` → « Rien n'a empiré » ; `python3 tests/noms.py` → 0 ; `python3 outils/mots_pieges.py` → 0 ; `cd langues && python3 anglais.py && python3 anglais.py manque` → « 0 0 » ; `python3 outils/modules.py` puis `python3 outils/modules.py verifie` → « à jour ».
- Aucun nom ni icône d'un logiciel d'Adobe à l'écran ; aucun nom de personne, adresse ou chemin personnel dans le dépôt. Les morceaux de salahhim restent à son nom.
- Titre des commits court, en anglais, avec `[skip ci]`.

Fini quand les essais sont bons sur Windows et Linux (ou les échecs restants expliqués un par un), l'aide écrite dans les deux langues, la version à 0.8.3, et un compte rendu en français simple : ce qui marche, ce qui a été corrigé, ce qui reste à voir sur le Mac.
