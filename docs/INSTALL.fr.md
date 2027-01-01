# Installation

[English](INSTALL.md) · **Français** · [Retour au README](../README.fr.md)

Aucune expérience de Blender n'est nécessaire. Suis les étapes dans l'ordre.

> **La version 0.8.9 est pour les Mac à puce Apple, Windows et Linux (Intel ou AMD 64 bits).** Le même fichier va sur les trois. Les PC Windows à processeur ARM (Snapdragon, certaines Surface) ont [le leur](#les-pc-windows-à-processeur-arm).

> **Tu utilises déjà Blender ?** Tes espaces de travail et tes projets restent. Tu peux [revenir en arrière](#désinstaller-et-retrouver-le-blender-davant).

## 1. Installer Blender

1. Va sur **[blender.org/download](https://www.blender.org/download/)** et télécharge Blender. C'est gratuit. Il faut la version **5.2 ou plus récente**.
2. Installe-le. Sur Mac, glisse Blender dans le dossier **Applications**.
3. Ouvre Blender une fois. Une fenêtre d'accueil, **Quick Setup**, demande ta langue (**Language**) : choisis **Français**, laisse le reste, et clique **Continuer** (**Continue** en anglais). Puis quitte Blender.

## 2. Télécharger les fichiers

| Fichier | Où |
|---|---|
| `nemo_kit-0.8.9-windows-x64-mac-linux.zip` | la [page Releases](../../../releases) de ce dépôt |
| `nemo_kit-0.8.9-windows-arm.zip`, seulement pour les PC Windows à processeur ARM | la même page |
| Kease pour Blender (facultatif) | [davideboscolo.com](https://davideboscolo.com/product/kease-extension-for-after-effects/) |

**Ne décompresse pas** les fichiers des modules. Sur Mac, Safari le fait parfois tout seul : décoche *Safari › Réglages › Général › Ouvrir automatiquement les fichiers « fiables »*, et télécharge de nouveau.

### Les PC Windows à processeur ARM

Leur fichier contient un morceau de plus, le moteur JavaScript qui calcule les expressions sur ces PC : `nemo_js-0.16.2-py3-none-win_arm64.whl`. Le 28 décembre 2026, Windows Defender a affiché « Trojan:Script/Wacatac.B!ml » à une personne pour ce morceau. **Nous pensons que c'est une fausse alerte** : c'est le moteur libre QuickJS, ses sources sont dans ce dépôt, et [aucun des 68 antivirus de VirusTotal ne l'a signalé](https://www.virustotal.com/gui/file/83818c5867d11c347803403c3a068fd79a494d3c10aa2b3c00561cb2591e50f4) ce jour-là.

Les autres PC n'ont pas besoin de ce morceau, le fichier principal ne l'a donc pas. Si l'alerte apparaît avec le fichier ARM, ne la force pas : laisse Windows le retirer et [dis-le-nous](https://github.com/mysteropodes/nemo-for-blender/issues). Si Blender répond que le fichier principal n'est pas pour cette plateforme, prends celui pour ARM.

## 3. Installer Nemo Kit

1. Ouvre Blender, et glisse `nemo_kit-0.8.9-windows-x64-mac-linux.zip` depuis le Finder (ou ton gestionnaire de fichiers) sur la fenêtre de Blender.
2. Une petite fenêtre s'ouvre. Laisse **User Default** et la case d'activation comme elles sont, et clique **OK**.

![Le zip glissé sur Blender](media/install-02-drop-zip.png)

Si rien ne se passe : **Édition › Préférences… › Obtenir des extensions** (**Get Extensions**), petite flèche **⌄** tout en haut à droite, **Installer depuis le disque…**, et choisis le fichier. Cette page propose d'aller en ligne : ce n'est pas nécessaire.

Pour **Kease**, fais pareil avec son zip. Puis quitte Blender.

## 4. Créer l'onglet Motion

Cette étape se fait une seule fois.

1. Ouvre Blender, puis **Édition › Préférences… › Add-ons**.
2. Cherche **Nemo Kit** et clique la petite flèche pour le déplier.
3. Clique **Créer l'espace Motion** (**Create the Motion workspace** en anglais).
4. Dans la petite fenêtre, laisse **Habillage Nemo Kit** coché. Laisse **Raccourcis motion design** coché pour retrouver tes touches. Décoché, les touches de Blender restent dans la compo ; `P` `S` `R` `T` `U` marchent quand même dans la timeline. Coche **Démarrer toujours ainsi** si tu veux que Blender s'ouvre chaque fois sur Motion.
5. Clique **Créer**, et ferme les Préférences.

![Le bouton dans les Préférences](media/install-03-create.png)

L'onglet **Motion** s'ouvre, avec une compo vide nommée `Compo 1` (`Comp 1` si Blender est en anglais).

![L'onglet Motion au premier lancement](media/install-04-motion-tab.png)

Les premiers essais appelaient cet onglet « After ». Un projet fait avec l'un d'eux est renommé tout seul à l'ouverture.

> **Démarrer toujours ainsi** remplace le fichier de démarrage de Blender. Si tu avais fait le tien, copie-le d'abord. Il s'appelle `startup.blend`, dans ce dossier (remplace `5.2` par ta version de Blender, `5.3` par exemple) :
>
> - Mac : `~/Library/Application Support/Blender/5.2/config/`
> - Windows : `%APPDATA%\Blender Foundation\Blender\5.2\config\`
> - Linux : `~/.config/blender/5.2/config/`

## 5. Choisir la langue

L'interface suit la langue de Blender : en français si Blender est en français, en chinois simplifié s'il est en chinois simplifié, en anglais sinon. Si tu as choisi ta langue à l'étape 1, il n'y a rien à faire.

Pour changer plus tard : **Affichage › Langue** (**View › Language** en anglais), puis **ferme et rouvre Blender**.

![Le menu Langue](media/install-05-language.png)

## 6. Autoriser l'accès en ligne (facultatif)

Deux choses ont besoin d'Internet : les mises à jour, et l'envoi d'un avis depuis Blender. Tout le reste marche sans.

Dans **Édition › Préférences… › Système**, coche **Autoriser l’accès en ligne**. Tant que la case est décochée, Nemo Kit ne va jamais en ligne.

## Mettre à jour

**Tout seul.** Une fois l'accès en ligne autorisé (étape 6), Nemo Kit demande chaque jour à ce dépôt s'il existe une version plus récente. S'il y en a une, un bouton l'installe. Coche **Installer toute seule** dans les préférences de Nemo Kit et elle s'installe sans toi. **Chercher une mise à jour**, au même endroit, regarde tout de suite. Il lit seulement la liste des versions : rien sur toi ni sur tes projets n'est envoyé.

**À la main.**

1. Télécharge le nouveau `nemo_kit-….zip`.
2. Glisse-le sur Blender et clique **OK**, comme à l'étape 3. Il remplace l'ancien.
3. Ferme et rouvre Blender.

L'étape 4 n'est pas à refaire, sauf si les notes de version le disent. Si tu utilisais AE Timeline avec une version précédente de Nemo Kit, Nemo Kit n'en a plus besoin : tes projets sont repris à l'ouverture.

## Désinstaller, et retrouver le Blender d'avant

**Tu veux juste les menus de Blender un moment ?** Dans une compo : **Affichage › Commandes Blender d'origine**.

**Tu veux juste retrouver tes couleurs ?** **Édition › Préférences… › Add-ons**, déplie **Nemo Kit**, et clique **Apparence d'avant**. Éteindre Nemo Kit le fait aussi.

Pour tout retirer, suis cet ordre :

1. Ouvre Blender, puis **Édition › Préférences…**. Désinstalle depuis Blender, pas en supprimant le dossier : c'est comme ça que les couleurs, la police et les bordures que tu avais reviennent toutes seules. Ce que tu as changé toi-même depuis reste comme tu l'as mis.
2. À gauche, clique **Obtenir des extensions**. Sous **Installées**, clique la petite flèche **⌄** à côté de **Nemo Kit**, puis **Désinstaller**. Fais pareil pour Kease si tu n'en veux plus.
3. Quitte Blender.
4. Seulement si tu avais coché **Démarrer toujours ainsi** : dans le dossier indiqué à l'étape 4, remets ta copie de `startup.blend`. Si tu n'en avais pas, supprime `startup.blend` : Blender retrouve son écran de départ.

![La ligne Nemo Kit dans les Préférences](media/install-08-previous-appearance.png)

## Ouvrir un projet sans Nemo Kit

Un projet enregistré avec Nemo Kit s'ouvre dans un Blender ordinaire, sur un ordinateur qui ne l'a pas. Calques, clés, dossiers, effets, expressions et textes animés se lisent et se rendent pareil.

- **Les modes de fusion sont approchés dans la vue, et exacts au rendu.** Pour les avoir exacts dans la vue aussi, laisse le projet lancer ses scripts quand Blender le demande (**Autoriser l'exécution**). Seulement pour un projet en qui tu as confiance.
- **Enregistre normalement avant de donner le projet.** Les sauvegardes automatiques de Blender ne contiennent pas tout ça.
- Sans Nemo Kit, les expressions et les textes animés sont figés tels qu'ils étaient à l'enregistrement : ils se lisent, mais ne se modifient plus.
- Un calque de texte qui montre plus de 1 500 textes différents ne garde que celui affiché à l'enregistrement.
- Si tu éteins Nemo Kit puis que tu enregistres, tous les calques deviennent visibles tout le temps. Éteins-le après avoir enregistré, pas avant.

## Quelque chose ne va pas

**Je ne vois pas l'onglet Motion.** Fais l'étape 4. L'espace de travail appartient au projet : dans un projet fait sans lui, refais l'étape 4. Le bouton est là tant que le projet n'a pas d'onglet Motion.

**Les menus sont ceux de Blender, pas ceux d'After.** Tu n'es pas dans une compo : clique l'onglet **Motion**. Si tu y es, décoche **Affichage › Commandes Blender d'origine**.

**Un raccourci ne fait rien.** La souris doit être sur la compo ou sur la timeline : dans Blender, une touche s'adresse au volet qui est sous la souris. Sur Windows et Linux, utilise `Ctrl` là où cette documentation dit `Cmd`.

**Les volets sont étroits ou coupés.** Mets la fenêtre de Blender aussi grande que possible. Tu peux aussi tirer le bord d'un volet pour l'élargir.

**La moitié de l'interface est dans une autre langue.** Ferme et rouvre Blender.

**Un script ne marche pas.** Certains se servent de parties d'After qui n'existent pas ici. Un script `.jsxbin` ne marche jamais.

**Sous Linux, un raccourci avec `Ctrl + Alt` fait autre chose.** Le bureau le garde pour lui : change-le dans les réglages du bureau.

**J'ai importé une vidéo et la compo rame.** Baisse la résolution dans la barre sous la compo. L'export garde la pleine qualité.

**Autre chose ?** Dis-le depuis Blender, dans une compo :

1. **Aide › Enregistrer mes actions**, puis montre le problème. Clique le bouton rouge **Arrêter l'enregistrement**, en haut.
2. Le panneau s'ouvre. Écris ce qui s'est passé, en une phrase ou plus. **Voir la liste** montre les actions qui seront jointes : des commandes et des réglages seulement, jamais un nom de calque ou de fichier, ni un texte tapé.
3. Choisis **Envoyer d'ici** (sans compte GitHub, mais **Préférences › Système › Autoriser l’accès en ligne** doit être coché) ou **Ouvrir sur GitHub** (une fiche déjà remplie s'ouvre dans ton navigateur, et il faut un compte). Puis clique **Envoyer**.

Ton message pourra être lu par tout le monde sur GitHub : n'y mets rien de privé. Pour une idée ou un commentaire, va droit à **Aide › Donner un avis…**. **Aide › Voir les avis déjà donnés** montre ce que les autres ont dit. Sans Blender : [ouvre une fiche](../../../issues).
