# Nemo for Blender

[English](README.md) · **Français**

[![Nemo Kit, la bande-annonce](docs/media/teaser.webp)](https://mysteropodes.github.io/nemo-for-blender/film.html)

**[▶ Voir la bande-annonce, avec le son (47 s)](https://mysteropodes.github.io/nemo-for-blender/film.html)** · **[Aide](https://mysteropodes.github.io/nemo-for-blender/fr/)**

[![Rejoins-nous sur Discord](https://img.shields.io/badge/Discord-Rejoins--nous-5865F2?logo=discord&logoColor=white)](https://discord.gg/r28KY7h8a)
[![Nos vidéos sur YouTube](https://img.shields.io/badge/YouTube-Nos%20vid%C3%A9os-FF0000?logo=youtube&logoColor=white)](https://www.youtube.com/@NemoKitBlender)
[![Téléchargements](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fmysteropodes%2Fnemo-for-blender%2Fcompteur%2Fcompteur.json&label=t%C3%A9l%C3%A9chargements)](../../releases/latest)

**La puissance de Blender, la simplicité d'un logiciel de motion design.** Compos, calques, clés et effets, avec les noms, les places et les raccourcis que tu connais déjà.

Dans Blender, l'extension s'appelle **Nemo Kit** (identifiant `nemo_kit`, version 0.9.0).

> **La version 0.9.0 est sortie pour Mac, Windows et Linux** : [la télécharger](../../releases/latest) · [Ce qui change](CHANGELOG.md) (en anglais)

## Pour qui

Tu connais After Effects. Tu ouvres Blender, et rien n'est là où tu l'attends.

Cette extension ajoute un onglet **Motion**. Une compo est une scène de Blender, un calque est un objet de Blender, et tout ce que tu animes est de l'animation native. Le reste de Blender est toujours là, à un onglet.

## Installer

Il faut **Blender 5.2 ou plus récent**, et rien d'autre, sur un Mac à puce Apple, sous Windows ou sous Linux (Intel ou AMD 64 bits).

**[Le guide pas à pas, pour qui n'a jamais ouvert Blender →](docs/INSTALL.fr.md)**

| | Nécessaire ? | À quoi ça sert | Licence |
|---|---|---|---|
| **Nemo Kit** (ce dépôt) | oui | l'extension | GPL-3.0-or-later |
| **[Kease pour Blender](https://davideboscolo.com/product/kease-extension-for-after-effects/)**, de Davide Boscolo | facultatif | un volet de courbes de vitesse pour les clés choisies | GPL-3.0-or-later |

## Ce que tu y trouves

- **Animation** : timeline de calques avec sa ligne d'expression, compos dans des compos, dossiers qui servent de précomps et dont le temps se remappe, plusieurs parents par calque, éditeur de graphes, trajectoires, dimensions séparées, `P` `S` `R` `T` `U` et la plupart des raccourcis que tu connais.
- **Montage** : un bac à sable où tes montages se posent côte à côte, se relient par des flèches et deviennent un film, avec les outils de rognage habituels, des transitions et une bibliothèque de sons libres.
- **Graphisme** : formes et plume, plusieurs masques par calque, caches par calque, un duplicateur animé, plus de cent effets, animateurs de texte, particules, calques 3D et caméra. Ta propre scène 3D se joue dans la compo, et ses objets passent devant tes calques.
- **Dessin 2D** : image par image, avec des crayons et des encres d'animation, des brosses réglables, pelure d'oignon réglée dessin par dessin, jeux de dessins à échanger, intervalles automatiques, couleur sur son propre calque, synchro des lèvres, dessin dans l'espace 3D, et un rig d'épingles nommé Shapper.
- **Fichiers** : `.ai`, `.svg` et `.psd` avec leurs calques, `.fla` avec ses scènes et ses symboles, modèles 3D (`.glb`, `.fbx`, `.obj`) avec leur animation, images, vidéos et sons, un cadre Figma par son lien. Suivi de mouvement, ralenti fluide. Export en MP4, ProRes, PNG et GIF, un par un ou dans une file de rendu, en SVG et vers Rive. Un fichier `.riv` se joue comme un calque, sur les trois systèmes.
- **Un panneau Projet** qui range tes médias dans des dossiers, avec étiquettes de couleur, vignettes et recherche, et qui retrouve les fichiers déplacés.
- **Expressions**, en JavaScript, avec 25 expressions prêtes et une ligne d'explication pour chaque mot du langage. **Scripts `.jsx`** aussi, mais tous ne marchent pas.

**Des parcours guidés** dans Blender t'apprennent tout ça : 57 leçons courtes, dans le menu **Aide** d'une compo.

**Tes projets s'ouvrent aussi sans Nemo Kit** : un fichier enregistré se lit et se rend dans un Blender ordinaire. [Ce qu'il faut savoir](docs/INSTALL.fr.md#ouvrir-un-projet-sans-nemo-kit).

## Ce que Nemo Kit change dans Blender

**Quand tu l'installes** : rien dans tes réglages. Il ajoute ses menus, ses volets et ses raccourcis. Les raccourcis sont rangés à part des tiens et partent avec l'extension. Ils agissent dans une compo et dans la timeline, sauf `Cmd/Ctrl + Alt + Maj + S`, qui enregistre une nouvelle version de n'importe quel projet.

**Quand tu cliques *Créer l'espace Motion***, une fenêtre dit ce qui va changer, et tu peux décocher chaque partie :

- **Habillage Nemo Kit** : les couleurs du thème, la police de l'interface et la largeur des bordures, dans tout Blender. Rien d'autre.
- **Raccourcis motion design** : dans la compo et la timeline.
- **Démarrer toujours ainsi**, décoché au départ : remplace ton fichier de démarrage de Blender.

**Pendant qu'une compo est ouverte** : trois préférences de clés automatiques changent, pour que seules les propriétés animées reçoivent une clé. Les tiennes reviennent quand tu quittes la compo.

**Pour revenir** : désactive ou désinstalle Nemo Kit, et l'apparence que tu avais revient. Une couleur que tu as changée toi-même entre-temps reste comme tu l'as mise. Pour garder Nemo Kit sans son habillage, clique **Apparence d'avant** dans ses préférences. [Le détail](docs/INSTALL.fr.md#désinstaller-et-retrouver-le-blender-davant).

**Comment il est fait** : Nemo Kit est développé avec un assistant IA, Claude. Le code est ouvert, et chaque version est essayée sur Windows et Linux avant de sortir.

## Donner ton avis

![Le panneau d'avis, ici en anglais](docs/media/feedback.png)

Dans une compo, ouvre le menu **Aide** :

- **Donner un avis…** signale un problème, propose une idée ou laisse un commentaire. **Envoyer d'ici** part directement vers le projet, sans compte GitHub ; il faut autoriser Blender à aller en ligne (**Préférences › Système › Autoriser l’accès en ligne**). **Ouvrir sur GitHub** ouvre une fiche déjà remplie dans ton navigateur. Tu la relis et tu la publies avec ton compte GitHub, et tu peux y ajouter des images.
- **Enregistrer mes actions** note les commandes que tu utilises pendant que tu montres le problème. Clique le bouton rouge **Arrêter l'enregistrement** à la fin : le panneau revient avec la liste.
- **Voir les avis déjà donnés** ouvre la liste sur GitHub.

**Ce qui part avec ton message** : les versions de Nemo Kit, de Blender et de ton système. Pour un problème, aussi tes actions enregistrées ou, sans enregistrement, tes dernières commandes (20 au plus), avec leurs réglages. **Voir la liste** les montre avant l'envoi, et décocher **Joindre mes actions** les retire. Une idée ou un avis part sans tes commandes, sauf si tu viens d'enregistrer.

**Ce qui ne part jamais** : les noms de calques et de fichiers, le texte tapé dans une compo, les chemins de dossiers. Rien ne part avant que tu cliques **Envoyer**.

**Ton message pourra être lu par tout le monde sur GitHub.** N'y mets rien de privé.

## Sous le capot

Du Python, sans paquet à installer. Le code et ses commentaires sont en **français** ; l'interface anglaise est tirée d'un dictionnaire.

- [Architecture : les principaux modules](docs/ARCHITECTURE.md) (en anglais), et [chaque fichier, une ligne chacun](docs/MODULES.md)
- [Piloter Nemo Kit depuis un terminal ou avec une IA (MCP)](docs/PILOTER.fr.md)
- [Fabriquer, tester, contribuer](CONTRIBUTING.md) (en anglais)
- [Journal des versions](CHANGELOG.md) (en anglais)

## Licence et crédits

Nemo Kit est un logiciel libre sous **licence publique générale GNU, version 3 ou ultérieure**. Tu peux l'utiliser, l'étudier, le modifier et le partager, y compris pour un travail payé. Si tu distribues une version modifiée, tu dois en donner le code source sous la même licence. Ce que tu crées avec t'appartient. Texte complet : [LICENSE](LICENSE).

Il s'appuie sur le travail d'autres personnes : Kease, la police Manrope, Acorn, le moteur de Rive et bien sûr Blender. Le détail est dans [THIRD_PARTY.md](THIRD_PARTY.md).

C'est un projet indépendant. After Effects n'est cité que pour comparer. Il n'est ni affilié à Adobe, à aescripts + aeplugins ou à la fondation Blender, ni approuvé par eux. Adobe et After Effects sont des marques d'Adobe. KBar et tous les autres noms appartiennent à leurs propriétaires.
