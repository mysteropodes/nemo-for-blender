# Réglages exposés d'une compo : conception

Une compo sert souvent de modèle : un titre, une étiquette, une fiche produit. On la pose dix fois, et chaque fois le texte, la couleur ou la photo change. Aujourd'hui, toucher un exemplaire posé change l'original et tous les autres.

## L'idée

Dans une compo, on **expose** quelques réglages. Un réglage exposé appartient ensuite à chaque exemplaire posé : on le change là, sans toucher ni à l'original ni aux autres. Tout le reste continue de remonter à l'original, comme avant.

Une seule règle à retenir : *ce qui est exposé se règle exemplaire par exemplaire, où qu'on le touche ; le reste est commun.*

## Les gestes

| Je veux | Je fais |
|---|---|
| Exposer un réglage | Clic droit dessus, dans Propriétés, dans Effets ou dans la timeline › **Exposer ce réglage** |
| Aller plus vite | Volet **Réglages exposés** › **Proposés** : un clic sur `+` |
| Régler un exemplaire | Le choisir : ses réglages sont dans Propriétés. Ou taper directement dans le texte, dans la vue |
| L'animer | Le chronomètre de la ligne. Les clés sont sur l'exemplaire, à l'heure de la compo qui le contient |
| Revenir à l'original | La flèche ronde, au bout de la ligne modifiée |
| Changer l'original d'après l'exemplaire | Clic droit ou menu de la ligne › **Envoyer vers l'original** |
| Garder une série de valeurs | **Garder comme variante…**, puis un clic sur son nom, sur n'importe quel exemplaire |
| Ranger | Volet **Réglages exposés**, l'original ouvert : nom, groupe, ordre, limites |

Les propositions se montrent aussi depuis la compo qui contient l'exemplaire : pas besoin d'ouvrir l'original pour exposer un texte.

## Ce qui est automatique

- **Proposés tout seuls** : les textes, les couleurs que plusieurs calques partagent (un seul réglage les change toutes), les images fixes. Un calque caché ou un calque guide n'est pas proposé.
- **Le nom** : celui du calque, de l'effet ou de la couleur. On le change à tout moment.
- **L'unité** : pixels, pourcentages, degrés, comme partout dans le kit. Les limites et les menus d'un effet suivent.
- **Pas touché = suit l'original.** Un exemplaire ne retient que ce qu'on a changé sur lui. Si l'original change ensuite, le reste suit.
- **Une image remplacée** rentre dans la place de l'ancienne, sans se déformer.
- **Les compos emboîtées** : le réglage d'un exemplaire peut être exposé à son tour, et ainsi de suite.
- **Une variante ne retient que ce qu'elle change.** « Anglais » ne touche que les textes, « Bleu » que la couleur : les deux se cumulent.
- **Sans le kit** : l'exemplaire est fait d'objets ordinaires de Blender, avec leurs vraies valeurs. Le fichier donne la même image.

## Ce qui est refusé, et pourquoi

- **Un réglage commandé par une expression** : elle repasserait par-dessus. Exposer plutôt ce qu'elle lit.
- **Une position qui suit une trajectoire courbe** : le chemin et la valeur se contrediraient.
- **Un tracé, un masque, un dessin** : ce n'est pas une valeur. Une variante de dessin est une autre compo.
- **Une vidéo ou une suite d'images à remplacer** : sa durée et sa cadence appartiennent au calque. À faire plus tard.
- **Un réglage d'effet qui reconstruit l'effet** (nombre de colonnes, genre de grille…) : trop lourd à refaire pour chaque exemplaire.
- **Envoyer vers l'original un réglage animé là-bas** : il faudrait choisir quelle clé changer. On ouvre l'original.

## Ce qui diffère d'After Effects

After demande d'ouvrir un panneau à part, d'y glisser chaque propriété, et de relier les couleurs une à une. Ici : un clic droit, ou un clic sur une proposition ; une couleur partagée se règle d'un coup ; le texte se tape dans la vue ; les variantes n'existent pas chez After.

## Dans le code

| Fichier | Rôle |
|---|---|
| `expose.py` | Ce qu'une compo expose : la liste, les valeurs de l'original, les unités |
| `expose_propose.py` | Ce que le kit propose tout seul |
| `expose_habit.py` | Un exemplaire porte ses réglages : poser, retirer, reconnaître ce qu'on a changé sur place |
| `expose_variantes.py` | Les variantes |
| `expose_ops.py`, `expose_ui.py` | Les commandes, le clic droit, les cartes |

La liste est rangée dans la compo d'origine. Les valeurs sont des propriétés ordinaires du contrôle de l'exemplaire (`ak_rg1`, `ak_rg2`…). Une valeur fixe est écrite telle quelle dans le reflet du calque ; une valeur animée y arrive par un pilote natif. Avant qu'un calque remonte à l'original, son reflet retire ses réglages : ils ne remontent jamais.
