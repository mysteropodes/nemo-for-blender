# Piloter Nemo Kit sans la souris

[English](PILOTER.md) · **Français** · [Retour au README](../README.fr.md)

Un projet Nemo Kit peut se faire, se lire et se rendre depuis un terminal, ou par une IA reliée à Blender. Rien de spécial à installer dans le projet : une compo est une scène Blender, un calque est un objet, et chaque bouton du kit est une commande Python.

| Tu veux… | Prends |
|---|---|
| fabriquer ou rendre des projets en série, sans ouvrir Blender | [la ligne de commande](#1-la-ligne-de-commande) |
| voir une IA travailler dans ton Blender ouvert | [le MCP](#2-le-mcp) |
| savoir quoi écrire, ou quoi donner à lire à ton IA | [les deux langages](#3-quoi-écrire) et [les pièges](#4-les-pièges) |

Il n'y a pas de serveur MCP propre à Nemo Kit. Ceux qui existent pour Blender suffisent : ils lancent du Python, et c'est par là qu'on atteint le kit.

## Le plus simple : le panneau Agent

Depuis la 0.8.6, une IA peut travailler dans ton projet sans rien installer d'autre. Menu **Fenêtre › Agent**, dans l'espace Motion :

1. Relie une IA :
   - **Continuer avec ChatGPT** : la page de ChatGPT s'ouvre dans le navigateur, tu acceptes, et c'est relié. L'agent se sert de ton abonnement Plus ou Pro, sans clé.
   - **Continuer avec OpenRouter** : pareil, avec un compte à recharger qui donne accès aux IA de tous les services, Claude compris.
   - **Claude** ou **Gemini** : la page des clés s'ouvre, tu en crées une, tu la copies, puis **Coller la clé**. Un abonnement Claude Max, Ultra ou Team comprend [un crédit mensuel](https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers) qui sert avec ces clés. Pour te servir d'un abonnement Pro, passe par [le MCP](#2-le-mcp).
   - **Une IA sur cette machine** : trouve Ollama ou LM Studio s'ils sont ouverts. Gratuit, et rien ne quitte ta machine.
   - **Autre service…** : OpenAI et Mistral avec une clé, ou l'adresse de ton propre serveur.
2. Écris ce que tu veux. Tu peux joindre des images et des vidéos, coller une image copiée, ou montrer l'image de la compo.

L'agent lit le projet, pose et anime des calques, règle des effets et regarde le résultat. Chaque action s'annule avec **Édition › Annuler**, et **Arrêter** le coupe tout de suite.

- **Ce qui part chez le service** : tes messages, ce que tu joins, les noms et les textes des calques, et les images de la compo que l'agent regarde.
- **Ce que l'agent ne peut pas faire** : lire ou écrire un fichier, aller sur le réseau, ouvrir une fenêtre, exporter, enregistrer, supprimer une compo qu'il n'a pas faite.
- **La clé, ou la connexion à ChatGPT,** reste sur ta machine, dans un fichier à part, jamais dans un projet. **Se déconnecter** l'efface.
- **Une vidéo** lui arrive en huit images, sans le son.
- **Avec Ollama ou LM Studio**, il faut un modèle qui sait se servir d'outils et lire les images. Donne-lui un grand contexte, 32 000 jetons ou plus : c'est un réglage d'Ollama ou de LM Studio, pas de Nemo Kit.

La suite de ce guide sert à piloter Nemo Kit de l'extérieur, depuis un terminal ou une IA que tu as déjà.

## 1. La ligne de commande

Il faut Blender avec Nemo Kit installé, et le fichier [`outils/nemo.py`](../outils/nemo.py) de ce dépôt. Il n'est pas dans l'extension.

Le programme Blender s'appelle ainsi, selon la machine :

- Mac : `/Applications/Blender.app/Contents/MacOS/Blender`
- Windows : `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"` (mets ta version)
- Linux : `blender`

Dans la suite, `blender` veut dire ce programme. Sur Mac, ce raccourci suffit pour la durée du terminal :

```sh
alias blender=/Applications/Blender.app/Contents/MacOS/Blender
```

Toutes les commandes ont la même forme. Ce qui est avant `--` est pour Blender, ce qui est après est pour `nemo.py` :

```sh
blender -b [projet.blend] --python-exit-code 1 --python outils/nemo.py -- <ordre>
```

| Ordre | Ce qu'il fait |
|---|---|
| `etat` | les compos du projet, leurs calques, leurs effets et leurs clés |
| `catalogue effets glow` | les effets qui contiennent ce mot, avec leurs réglages et leurs bornes. Sans mot : tous |
| `catalogue commandes ease` | pareil pour les commandes du kit |
| `script film.jsx --vers projet.blend` | lance un script `.jsx`, puis enregistre le projet |
| `image essai.png --image 25 --taille 50` | une seule image, pour vérifier |
| `rendre film.mp4 --format MP4` | la compo entière. Formats : `MP4`, `H265`, `PRORES`, `WEBM`, `PNG`, `SOUND` |

`image` et `rendre` prennent aussi `--compo <nom>`. Sans lui, c'est la compo ouverte dans le projet. `rendre` prend `--taille 25`, `50`, `75`, `100` ou `200`, et `--duree WORK` pour la seule zone de travail.

**La réponse** est une ligne qui commence par `NEMO`, suivie de JSON. Blender écrit autour ses propres messages. En cas d'erreur, le programme sort avec un code différent de 0, à condition d'avoir mis `--python-exit-code 1`.

**Ton projet n'est pas réécrit** : seul `script --vers` enregistre, là où tu le dis. `rendre` et `image` remplacent un fichier du même nom sans demander.

### Du début à la fin

[`exemples/annonce.jsx`](exemples/annonce.jsx) fait une compo avec une carte floue qui glisse et un titre qui tremble :

```sh
blender -b --python-exit-code 1 --python outils/nemo.py -- script docs/exemples/annonce.jsx --vers annonce.blend
blender -b annonce.blend --python-exit-code 1 --python outils/nemo.py -- etat
blender -b annonce.blend --python-exit-code 1 --python outils/nemo.py -- image essai.png --image 12 --taille 50
blender -b annonce.blend --python-exit-code 1 --python outils/nemo.py -- rendre annonce.mp4
```

[`exemples/annonce.py`](exemples/annonce.py) fait une compo proche avec les commandes du kit, sans passer par `nemo.py` :

```sh
blender -b --python-exit-code 1 --python docs/exemples/annonce.py -- annonce.blend
```

## 2. Le MCP

Un serveur MCP relie une IA (Claude, Cursor, Codex…) au Blender ouvert devant toi. Tu vois les calques arriver, et tu peux annuler.

> **À savoir avant.** L'IA lance du code Python dans ton Blender, avec les mêmes droits que toi sur tes fichiers. Travaille sur une copie du projet, enregistre avant, et relis ce qu'on te demande d'autoriser.

Deux serveurs ont été essayés avec le kit. **N'en active qu'un** : ils prennent par défaut la même porte, 9876.

| | [Blender Lab](https://www.blender.org/lab/mcp-server/) | [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) |
|---|---|---|
| Fait par | la fondation Blender | un développeur indépendant |
| Blender | 5.1 et plus | 3.0 et plus |
| Sans fenêtre (`blender -b`) | oui | non |
| L'IA voit l'image | elle rend dans un fichier, ou capture la fenêtre | oui, outil `look` |
| Statistiques d'usage | rien trouvé dans son code | envoyées, sauf si tu les coupes |

### Celui du Blender Lab

1. Dans Blender, **Édition › Préférences › Système**, autorise l'accès en ligne. L'extension l'exige, même si elle ne parle qu'à ta machine.
2. **Préférences › Obtenir des extensions › Dépôts**, ajoute `https://lab.blender.org/`, puis installe et active **MCP**.
3. Installe [uv](https://docs.astral.sh/uv/) et git, puis relie ton IA. Pour Claude Code :

   ```sh
   claude mcp add blender -- uvx --from "git+https://projects.blender.org/lab/blender_mcp.git@v1.0.3#subdirectory=mcp" blender-mcp
   ```

   Pour Claude Desktop, **Settings › Developer › Edit Config** :

   ```json
   { "mcpServers": { "blender": { "command": "uvx", "args": ["--from", "git+https://projects.blender.org/lab/blender_mcp.git@v1.0.3#subdirectory=mcp", "blender-mcp"] } } }
   ```

   Garde bien `--from` : `uvx blender-mcp` tout court installe l'autre serveur, qui portait ce nom.
4. Ferme et rouvre ton IA, avec Blender ouvert.

L'outil qui sert pour Nemo Kit est `execute_blender_code`. Ce que le code répond se met dans `result`, qui doit être un dictionnaire : `result = {"calques": 3}`, pas un texte seul. `render_viewport_to_path` rend la compo ouverte et répond avec l'endroit du fichier, dans un dossier temporaire que Claude Code n'a pas toujours le droit de lire : demande-lui plutôt de rendre l'image dans son dossier de travail.

Sans fenêtre, par exemple sur un serveur :

```sh
blender --online-mode -b projet.blend --command blender_mcp
```

### MCP for Blender

1. Installe [uv](https://docs.astral.sh/uv/), puis l'extension de Blender : `uvx mcp-for-blender install-addon`
2. Dans Blender, **Édition › Préférences › Add-ons**, coche **MCP for Blender**.
3. Relie ton IA. Pour Claude Code :

   ```sh
   claude mcp add blender -e DISABLE_TELEMETRY=true -- uvx mcp-for-blender
   ```

   Pour Claude Desktop :

   ```json
   { "mcpServers": { "blender": { "command": "uvx", "args": ["mcp-for-blender"], "env": { "DISABLE_TELEMETRY": "true" } } } }
   ```
4. Ferme et rouvre ton IA, avec Blender ouvert.

`execute_blender_code` lance du Python. `look` montre l'image à l'IA : il faut lui demander `mode: "camera"`, sinon il prend la vue de l'écran, qui peut être de biais.

Son mode protégé (`BLENDER_MCP_SAFE_MODE=1`) accepte les commandes `bpy.ops.nemo_kit` et les propriétés `ak_…`, mais refuse d'importer les modules du kit : ni `scripts.launch`, ni `nemo.py`.

### Quoi dire à l'IA

Dans un Blender neuf, ouvre d'abord l'espace Motion : bouton **Créer l'espace Motion**, ou `bpy.ops.nemo_kit.start()`. C'est là que se posent les questions des scripts.

À coller au début de la conversation, avec le fichier `docs/PILOTER.fr.md` :

> Tu travailles dans Blender avec l'extension Nemo Kit. Une compo est une scène, un calque est un objet. Sers-toi des commandes `bpy.ops.nemo_kit` et des propriétés `ak_…`, pas de la géométrie à la main. Avance par petites étapes, et après chacune relis l'état et regarde l'image par la caméra. N'enregistre pas par-dessus mon projet sans me demander. Si un script `.jsx` demande une autorisation, ne réponds pas à ma place : arrête-toi et préviens-moi.

Pour lire l'état du projet, l'IA peut se servir de `nemo.py` dans le Blender ouvert :

```python
import importlib.util
q = importlib.util.spec_from_file_location("nemo", "/chemin/vers/outils/nemo.py")
nemo = importlib.util.module_from_spec(q); q.loader.exec_module(nemo)
nemo.etat(None)
```

## 3. Quoi écrire

### En `.jsx`, si l'IA connaît les scripts d'After Effects

C'est souvent le plus court : le kit lit une grande part de ce langage, et les IA l'ont beaucoup vu. Positions en pixels, temps en secondes, expressions comprises.

```js
var c = app.project.items.addComp("Annonce", 1920, 1080, 1, 3, 25);
var t = c.layers.addText("Bonjour");
t.property("Position").setValueAtTime(0, [960, 300]);
t.property("Rotation").expression = "wiggle(2, 10)";
$.writeln(c.numLayers);          // se retrouve dans « journal »
```

Au terminal, `nemo.py script` dit l'erreur et sa ligne, ce que le script a écrit, et ce qui n'a pas d'équivalent dans le kit. Un script qui ouvre une fenêtre, pose une question ou veut écrire un fichier s'arrête avec une erreur : personne n'est là pour répondre. Lance-le dans Blender, menu **Fichier › Scripts**.

Par le MCP :

```python
from bl_ext.user_default.nemo_kit import js, scripts
js.available()                   # nécessaire dans la 0.8.5, voir les pièges
r = scripts.launch("/chemin/annonce.jsx")
print(r.err, r.log, "attend une réponse" if r.wait else "")
```

### En Python, pour ce qui n'existe que dans le kit

```python
import bpy
O = bpy.ops.nemo_kit
O.comp_new(comp_name="Annonce", preset="16_9", rate="25", seconds=3)
s = bpy.context.window.scene = bpy.data.scenes["Annonce"]

O.add_layer(kind="RECT", color=(.1, .3, 1))       # SOLID TEXT RECT ELLIPSE NULL GRADIENT ADJUST
o = bpy.context.object                            # le calque qu'on vient de poser
o.name = "Carte"
```

| Pour… | Écris |
|---|---|
| placer | `o.ak_x = 400`, `o.ak_y = 300` : pixels, depuis le coin haut gauche |
| agrandir, tourner | `o.ak_sx = 60` (en %, Y suit), `o.ak_r = 45` (en degrés) |
| rendre transparent | `o.ak_opacity = 50` |
| poser une clé | `s.frame_set(25); o.ak_x = 1500`, puis `o.keyframe_insert("location", frame=25)`, `"scale"`, `"rotation_euler"`, `'["ak_opacite"]'` |
| adoucir ses clés | `O.ease(mode="BOTH")` |
| changer un texte | `o.data.body = "Bonjour"` |
| animer un texte | `O.animate_text(style="UP", by="0", out="IN")` |
| poser un effet | `O.fx_add(kind="glow")` |
| régler un effet | `o["fx1_rayon"] = 90.0; o.update_tag()` |
| animer ce réglage | `o.keyframe_insert('["fx1_rayon"]', frame=0)` |
| écrire une expression | `O.expr_text(path="rotation_euler", text="wiggle(2, 10)")` |
| exporter | `O.export(filepath="/chemin/film.mp4", kind="MP4")` |

Dans `fx1_rayon`, `1` est le numéro de l'effet sur ce calque et `rayon` la clé du réglage. `etat` donne les numéros, `catalogue effets` donne les clés. Ces noms sont français dans toutes les langues de l'interface, et ne changent pas d'une version à l'autre.

**Les commandes agissent sur les calques choisis.** Pour revenir sur un calque plus ancien :

```python
for q in bpy.context.selected_objects: q.select_set(False)
o.select_set(True); bpy.context.view_layer.objects.active = o
```

## 4. Les pièges

- **La première image porte le numéro 0** dans une compo neuve. À 25 images par seconde, une seconde tombe sur l'image 25.
- **Les couleurs sont linéaires**, comme partout dans Blender, dans les scripts `.jsx` aussi. `(.1, .3, 1)` s'affiche en bleu clair, pas en `#1A4DFF`. Pour partir d'une couleur de l'écran, avec `v` entre 0 et 1 : `v / 12.92` si `v <= .04045`, sinon `((v + .055) / 1.055) ** 2.4`.
- **Nemo Kit 0.8.5, premier script.** Si rien n'a encore chargé le moteur JavaScript, `bpy.ops.nemo_kit.script_run` peut échouer sur `cannot unpack non-iterable bool object`. Appelle `js.available()` avant ; la 0.8.6 n'en a plus besoin. `nemo.py` le fait déjà.
- **Va à l'image avant de changer un calque déjà animé** : `scene.frame_set(25)`, puis `o.ak_x = 1500`, puis la clé. Sur un tel calque, `ak_x` et les autres posent d'eux-mêmes une clé à l'image affichée : sans cela, la seconde valeur écrase la première et rien ne bouge.
- **Un script qui veut écrire un fichier, lancer une commande, exporter ou enregistrer le demande** dans une fenêtre de Blender. C'est à toi de répondre, pas à l'IA : dis-lui d'attendre et de te prévenir. La question s'affiche dans l'espace Motion, à droite, onglet **Scripts** : ailleurs, le script attend sans rien montrer. Dans du code, `r.wait` dit qu'une question attend, alors que `r.err` et `r.log` restent vides. Sans fenêtre, personne ne peut répondre : fais faire l'export par `nemo.py rendre`, et l'enregistrement par `--vers`.
- **`{'FINISHED'}` ne prouve pas qu'un `.jsx` a réussi.** Son erreur n'est qu'un avertissement. Lis `r.err`, ou passe par `nemo.py`.
- **Ne liste pas toutes les propriétés `ak_…` d'un calque** : il y en a des centaines, la réponse déborde. Lis celles dont tu as besoin.
- **Le nom du module** : `bl_ext.user_default.nemo_kit` si tu as installé le kit depuis son `.zip`. Le mot du milieu change si tu l'as mis dans un autre dépôt d'extensions.
- **Deux calques ne peuvent pas porter le même nom dans un projet**, même dans deux compos : le second devient `Titre.001`. Relis `o.name` après l'avoir donné.
- **Certaines commandes attendent la souris** : dessiner à la plume, glisser une poignée. Elles ne servent à rien d'ici.
- **Un serveur Linux sans écran** ne peut pas rendre avec `blender -b` seul s'il lui manque de quoi dessiner (`libEGL`). `xvfb-run -a blender -b …` marche, lentement s'il n'y a pas de carte graphique.
- **Un projet venu de quelqu'un d'autre** : n'ajoute pas `-y` à la commande. Cette option laisse les scripts cachés dans le fichier s'exécuter.

## Ce qui a été essayé

Le 27 décembre 2026, sous Linux et sur un Mac, avec Blender 5.3.1 et Nemo Kit 0.8.5 :

- tous les ordres de `nemo.py`, les deux exemples, l'export en MP4, ProRes et PNG ;
- le serveur du Blender Lab 1.0.3, sans fenêtre, et MCP for Blender 2.7.0, avec fenêtre : faire une compo, des calques, des clés, un effet, un texte animé, lancer un `.jsx`, lire l'état, rendre une image. Un petit programme tenait la place de l'IA ;
- une vraie conversation avec Claude Code sur le Mac, par le serveur du Blender Lab : à partir de ce guide, il a fait seul une compo avec un titre qui arrive lettre par lettre, puis a vérifié ses images. Devant un script qui demandait une autorisation, il s'est arrêté et l'a dit.

Le panneau Agent de la 0.8.6 a été essayé avec des réponses simulées, dans les trois façons de parler des services, et avec une fausse page de connexion pour ChatGPT et OpenRouter. Pas encore avec une vraie IA.

Pas encore : Windows, une vraie conversation avec Claude Desktop, les exports H.265, WebM et son seul.
