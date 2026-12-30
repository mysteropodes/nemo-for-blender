# Nemo Kit sur iPad (essai)

[English](IPAD.md) · **Français** · [Retour au README](../README.fr.md)

> **C'est un essai.** Il n'existe pas de Blender officiel pour iPad : la fondation Blender a mis le sien en pause début 2026. Il faut un portage fait par d'autres, comme [-=S=-](https://github.com/arshlevon/-S-) ou [3D Modeling Thingy](https://github.com/Shlok-Bhakta/3d-modeling-thingy-ios). Nemo Kit a été préparé en imitant un iPad sur un ordinateur. Un premier utilisateur a pu l'installer dans 3D Modeling Thingy ; le reste n'est pas encore vérifié sur un vrai iPad.

## Installer

1. Installe un Blender 5.2 ou plus récent pour iPad, en suivant le guide de son auteur.
2. Enregistre `nemo_kit-<version>-ipad.zip` dans l'app **Fichiers**. Le fichier pour ordinateur ne convient pas : Blender le refuse sur iPad.
3. Dans Blender : **Préférences › Add-ons › Installer depuis le disque…**, et choisis ce fichier.

**Rien ne se passe dans -=S=- quand tu choisis le fichier ?** Attends deux minutes sans toucher l'écran : il installe lentement les add-ons qui ont beaucoup de fichiers, sans rien afficher. Les fichiers pour iPad faits après celui de la 0.8.9 en ont presque un seul, pour aller plus vite. Prends aussi la dernière bêta de -=S=- : son sélecteur de fichiers a été changé dans la 1.06.

Garde une copie de tes projets avant de les ouvrir sur l'iPad.

## Ce qui change par rapport à un ordinateur

- **Rendu** : il se fait dans le Blender ouvert, jamais en arrière-plan, et sans le moteur 2D rapide.
- **Expressions et scripts** : ils demandent un moteur JavaScript. Le kit prend celui de l'iPad si le Blender installé permet de l'ouvrir ; sinon il le dit, et les expressions déjà écrites ne se recalculent pas.
- **Pas sur iPad** : le GIF, les versions légères des vidéos, « Détourer le sujet », la conversion des formats que Blender ne lit pas, l'export .riv et les fichiers Rive à recalculer.
- **Fichiers supprimés** : ils vont dans le dossier « Corbeille Nemo Kit », avec les documents de Blender.
- **Mises à jour** : à la main, avec le nouveau .zip pour iPad.
- **Gestes** : le kit est pensé pour une souris et un clavier. Un clavier aide beaucoup ; le clic droit et la molette dépendent du Blender installé.
