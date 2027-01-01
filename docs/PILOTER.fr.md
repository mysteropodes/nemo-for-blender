# Piloter Nemo Kit sans la souris

[English](PILOTER.md) · **Français** · [Retour au README](../README.fr.md)

Un projet Nemo Kit peut se faire, se lire et se rendre depuis un terminal, ou par une IA reliée à Blender. Rien de spécial à installer dans le projet : une compo est une scène Blender, un calque est un objet, et chaque bouton du kit est une commande Python.

| Tu veux… | Prends |
|---|---|
| fabriquer ou rendre des projets en série, sans ouvrir Blender | [la ligne de commande](#1-la-ligne-de-commande) |
| voir une IA travailler dans ton Blender ouvert | [le MCP](#2-le-mcp) |
| savoir quoi écrire, ou quoi donner à lire à ton IA | [les deux langages](#3-quoi-écrire) et [les pièges](#4-les-pièges) |

Il n'y a pas de serveur MCP propre à Nemo Kit. Ceux qui existent pour Blender suffisent : ils lancent du Python, et c'est par là qu'on atteint le kit.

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
| `rendre film.mp4 --format MP4` | la compo entière. Formats : `MP4`, `H265`, `PRORES`, `WEBM`, `PNG`, `SOUND`. Avec `PNG`, `--images EXR16` change la sorte d'images |

`image` et `rendre` prennent aussi `--compo <nom>`. Sans lui, c'est la compo ouverte dans le projet. `rendre` prend `--taille 25`, `50`, `75`, `100` ou `200`, et `--duree WORK` pour la seule zone de travail. `--bords VITE` accélère le rendu d'un ancien projet, `--bords FIN` lisse au mieux ; sans lui, le kit choisit. `--moteur RAPIDE` calcule aussi un ancien projet avec le moteur 2D, `--moteur BLENDER` s'en passe ; sans lui, le kit choisit.

**La réponse** est une ligne qui commence par `NEMO`, suivie de JSON. Blender écrit autour ses propres messages. En cas d'erreur, le programme sort avec un code différent de 0, à condition d'avoir mis `--python-exit-code 1`.

**Ton projet n'est pas réécrit** : seul `script --vers` enregistre, là où tu le dis. `image` remplace un fichier du même nom sans demander. `rendre` n'écrase pas un film : si le nom est pris, il écrit à côté, sous `film 2.mp4`, et la réponse dit où.

**Dans un Blender ouvert**, `bpy.ops.nemo_kit.export(...)` et la file de rendu rendent la main tout de suite : le film se fait dans un second Blender, d'après le projet tel qu'il est à cet instant. Pour savoir s'il est fini, regarde `rendu_fond.LOTS` (vide quand tout est rendu) et `rendu_fond.FIN` (`etat`, `fichier`). Pour attendre le film dans le même Blender, décoche *Rendre en arrière-plan* dans les préférences du kit. Depuis un terminal, rien ne change : `rendre` répond une fois le film écrit.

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

L'outil qui sert pour Nemo Kit est `execute_blender_code`. `render_viewport_to_path` rend la compo ouverte et répond avec l'endroit du fichier, dans un dossier temporaire.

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
| changer sa police | `O.google_font(police="Playfair Display", forme="Bold Italic")`, à partir de la 0.8.7 : une police de Google Fonts, mise dans le projet |
| animer un texte | `O.animate_text(style="UP", by="0", out="IN")` |
| souligner un texte | `O.underline()`, puis `o["fx1_lesquels"] = "2-3"; o.update_tag()` pour deux mots seulement ; `O.underline_look(i=1, look="vague")` change le trait, `O.underline_trace(i=1)` le dessine à partir de la tête de lecture |
| poser un effet | `O.fx_add(kind="glow")` |
| régler un effet | `o["fx1_rayon"] = 90.0; o.update_tag()` |
| animer ce réglage | `o.keyframe_insert('["fx1_rayon"]', frame=0)` |
| doser un effet, ou le limiter à une zone | `O.fx_dosage(do="POSE", i=1)`, puis `o["fx1_effet"] = 40.0; o.update_tag()`, en %. `O.fx_dosage(do="ZONE", i=1, genre=1)` : 1 une ellipse, 2 un rectangle, 0 pas de zone ; ou `masque=0`, le premier masque dessiné du calque. `fx1_z_x`, `z_y`, `z_l`, `z_h`, `z_angle` et `z_doux` donnent sa place, sa largeur, sa hauteur, son angle et son bord doux. `do="ENVERS"` la retourne, `do="RETIRE"` enlève tout. Pour la version après la 0.8.9 |
| écrire une expression | `O.expr_text(path="rotation_euler", text="wiggle(2, 10)")` |
| copier des clés sur d'autres calques | choisir les clés, `O.press(do="COPY")`, choisir les autres calques, `s.frame_set(40)`, `O.press(do="PASTE")` : de plusieurs calques, le premier va sur le premier choisi, de haut en bas, à partir de la 0.8.7 |
| donner seulement l'expression à un autre calque | `O.expr_copy()`, choisir l'autre calque, `O.press(do="PASTE")` : sa valeur et ses clés restent |
| changer le mode de fusion | `O.set_mode(mode="MULTIPLY")` |
| ne montrer un calque que sur ce qui est dessous | `O.keep_alpha()` ; une deuxième fois l'enlève |
| changer la qualité d'un flou | `O.fx_choice(i=1, key="qualite", v=1)` : 1 pour « Fine », 0 pour « Ancienne ». Pour Flou, Flou filé, Flou zoom et rotation, Lueur, Ombre et Masque. Un effet ajouté part à 1. Écrire directement dans `fx1_qualite` ne refait pas l'effet |
| ranger un effet au-dessus d'un autre | `O.fx_place(i=3, avant=1)` : l'effet 3 passe juste avant l'effet 1 ; `avant=0`, tout en bas |
| dupliquer un effet | `O.fx_pick(i=1)`, puis `O.duplicate()` : le double va juste après lui. Sans `fx_pick`, c'est le calque qui est dupliqué |
| retourner un calque | `O.layer_flip(axe="X")` : la gauche passe à droite ; `"Y"`, le haut passe en bas |
| glisser un calque dans le temps | `O.layers_slide(by=10)` : dix images plus tard, avec ses clés ; `to="START"` ou `"END"`, au bord de la compo |
| faire un fondu du son | `o.ak_fondu_debut = 12; o.ak_fondu_fin = 25` : en images, sur le calque qui a le son ; 0 retire le fondu |
| passer d'un son à l'autre | choisir les deux, puis `O.sound_fade(do="CROSS")` : sur l'endroit où ils se recouvrent, ou sur `frames=20` s'ils se touchent seulement. Aussi `"IN"`, `"OUT"`, `"NONE"` |
| nettoyer une voix | `O.son_net("EXEC_DEFAULT", bruit=80, grondement=True, niveau=True)` sur les calques de son choisis : le bruit en %, les grondements, le niveau pour le web. Le résultat va dans un dossier `Voix` à côté du projet ; les trois à zéro rendent le son d'origine |
| donner un timbre à un son | `O.son_regle("EXEC_DEFAULT", graves=4, bas=-2, presence=3, aigus=1, siffle=50, compresse=70, reverbe=25, lieu="SALLE")` : les quatre premiers en décibels, les trois suivants en %, `lieu` vaut `PIECE`, `SALLE` ou `NEF`. Ou un style : `depart="RADIO"`, `"CLAIR"`, `"TELEPHONE"`, `"SCENE"`, `"LOIN"` |
| retrouver le son d'origine | `O.son_brut()`. Enregistrer une voix, `O.voix()`, demande une fenêtre et un micro |
| régler un texte | `O.text_touch(do="SIZE", by=10)` : dix pixels de plus. Aussi `"TRACK"` (en %), `"LEAD"` (en pixels), et `"LEFT"`, `"CENTER"`, `"RIGHT"` |
| déplacer un point d'un tracé | `o.data.splines[0].bezier_points[0].co.x -= .5; o.data.update_tag()` : 1 vaut 100 pixels, Y monte |
| découper par un masque | `nemo.masque(o, [(800, 400), (1100, 400), (1100, 700)])`, avec `nemo.py` chargé comme plus haut |
| importer un fichier | `O.import_footage(filepath="/chemin/logo.svg")` : ses calques, dans un dossier de la compo ouverte |
| importer un `.fla` | la même commande : chaque scène et chaque symbole devient une compo, et `bpy.context.window.scene` est la première scène |
| montrer les onglets à gauche des volets | `O.tabs_left()` : une deuxième fois les remet à droite |
| importer un modèle 3D | `O.modele3d(filepath="/chemin/robot.glb")` : `.glb`, `.gltf`, `.fbx` ou `.obj`. Le calque est l'objet actif, et une image d'ambiance l'éclaire si la compo n'a aucune lumière. Il se bouge, tourne et prend des clés comme un calque 3D. `o.ak_m3d_anim = "Marche"` (une animation du fichier), `o.ak_m3d_vitesse = 150` (en %), `o.ak_m3d_boucle = False` ; `O.modele3d_regle(do="HERE")` la fait partir de l'image affichée |
| montrer les onglets des volets en icônes | `O.tabs_icons()` : une deuxième fois remet le texte |
| précomposer | `O.comp(do="NEW", name="Dedans")` : les calques choisis vont dans une compo à part, posée à leur place |
| fermer des onglets de compos | `O.comp_tabs(do="OTHERS", name="Plan 3")` : `"CLOSE"`, `"OTHERS"`, `"RIGHT"` ou `"ALL"`. Aucune compo n'est effacée ; `O.open_comp(name="Plan 5")` remet son onglet |
| défaire la précomposition | `O.unprecompose()`, la compo posée étant choisie |
| donner à une ancienne compo le rendu corrigé | `O.comp_correct()` : bords propres en export transparent, calques d'effets justes à l'image près. Ne marche que sur une compo faite avant la version après la 0.8.9 ; son image peut changer un peu |
| montrer une scène 3D dans la compo | `O.decor(do="PLACE", scene="Plateau")` : la scène a sa caméra |
| animer un objet de cette scène | `q = bpy.data.objects["Bateau"]; q.location.x = 2; q.keyframe_insert("location", frame=25)`, puis `O.decor_objet(do="ANIM")` pour voir ses clés dans la timeline |
| lui écrire une expression | `with bpy.context.temp_override(object=q): O.expr_text(path="location", text="[Math.sin(time * 3), 0, 0]")` : en mètres ; `"rotation_euler"`, trois angles en degrés ; `"scale"`, en %. Un calque le suit à l'image avec `thisComp.layer("Bateau").toComp([0, 0, 0])`. Pour la version après la 0.8.9 |
| choisir un objet de cette scène | `O.decor_objet(do="SHOW")` une fois : la scène 3D se déplie, et se replie la fois d'après. Ne choisir aucun calque dans la compo, puis `q.select_set(True, view_layer=q.users_scene[0].view_layers[0])` |
| lui donner un aspect | `O.matiere(do="ASPECT", cle="or")` : `mat`, `satin`, `plastique`, `metal`, `chrome`, `or`, `verre`, `givre`, `neon`, `irise`, `aplat`, `dessin` |
| lui donner une matière faite dans Blender | `O.matiere(do="PROJET", cle="Rouille")` ; `do="ORIGINE"` lui rend la sienne |
| lui donner un dégradé | sur son aspect (effet `matiere`) : `degrade` en %, `couleur2`, `sens` (0 de haut en bas, 1 de gauche à droite, 2 d'avant en arrière, 3 vers les bords), `milieu` et `etendue`, depuis la 0.8.8 |
| y afficher une compo, un texte par exemple | `O.compo_objet("EXEC_DEFAULT", compo="Titre", place="FACE")` : `TOUR` (enroulée autour), `UV`, `REFLET` (en reflet) ; `taille` en %, `boucle=True`, `fond=True` garde le fond de la compo, `refaire=True` redessine ses images. Avec une fenêtre, le travail continue après la commande |
| changer son opacité | `O.matiere(do="OPACITE")`, puis `q["ak_opacite"] = 40.0` |
| choisir quand il paraît | la tête de lecture sur l'image, `O.decor_duree(do="TRIM_IN")` ou `"TRIM_OUT"` ; `"TOUT"` lui rend toute la durée |
| lui ajouter un effet | `O.fx_add(kind="lisere")` : aussi `dissout`, `torsion`, `remous`, `eclat` et les effets de couleur |
| monter des plans à la suite, dans l'espace Edit | `a = nemo.montage("Ouverture", ["/chemin/titre.png", ("/chemin/plan.mp4", 2, 5), "/chemin/musique.wav"])`, avec `nemo.py` chargé comme plus haut : le titre, puis 5 secondes de la vidéo à partir de sa seconde 2, avec la musique dessous. On reçoit une compo, et chaque plan est un de ses calques. Le nom d'une compo marche aussi dans la liste |
| relier des montages en un film | `f = nemo.film("Film", [a, b], transition="fondu", duree=1)` : les montages sont reliés par des flèches dans une zone, et le film s'ouvre. Transitions : `coupe`, `fondu`, `volet`, `iris`, `lames`, `eventail`, `paves`, `pousse`. Un montage change : le film suit une fois `nemo.kit("edit_faire").accorde()` lancé |
| suspendre la vue pendant une longue série de changements, dans un Blender ouvert | `O.vue_figee(do="ON")`, puis `O.vue_figee(do="OFF")` : la compo garde son image entre les deux, comme avec Verr. Maj. Sans effet sur les rendus |
| montrer ou cacher ce qui dépasse du cadre | `O.viewer(do="wide")`, avec la souris ou un contexte sur la vue de la compo |
| ouvrir l'espace Edit | dans la fenêtre seulement : `O.edit()` ; `O.open_space(name="Motion")` rend la timeline |
| exporter | `O.export(filepath="/chemin/film.mp4", kind="MP4")` |
| exporter une suite d'images | `O.export(filepath="/chemin/plan", kind="PNG", image="EXR16")` : `PNG8`, `PNG16`, `EXR16`, `EXR32`, `TIFF16` ou `JPEG`, à partir de la 0.8.8 |
| copier l'image affichée | `O.copy_frame()`, ou `alpha=True` sans le fond : il faut une fenêtre |
| rendre transparent le noir d'une image | `O.fx_add(kind="sansnoir")` : `total` est la force, `noir` ce qui part des tons sombres |
| redessiner un calque à la plume ou à la craie | `O.fx_add(kind="croise")` pour les hachures croisées, `"craie"` pour la craie : `encre` et `papier` sont les couleurs, `fond` l'opacité du papier, `taille` l'écart des traits ou la taille du grain, `contour` le contour, `tenue` le nombre d'images que tient chaque dessin (0 : il ne change jamais), à partir de la 0.8.8 |
| poser un des vingt-cinq effets d'après la 0.8.9 | `O.fx_add(kind="neon")`. Style : `lueur`, `verre`, `pellicule`, `liquide`, `neon`, `eclaire`, `papier`, `metal`, `huile`, `holo`, `froisse`, `trie`. Flous : `objectif`, `progressif`. Fonds : `volutes`, `fuites`, `niveaux`. Déformations : `secousse`, `loupe`, `sphere`. Couleur et incrustation : `garde`, `bord`. Transitions, à animer par `fin` de 0 à 100 : `page`, `encre`, `poussiere`. `catalogue effets neon` donne les réglages |
| faire fusionner des formes, ou poser une plaque de verre | un calque d'effets au-dessus (`O.add_layer(kind="ADJUST")`), puis `O.fx_add(kind="liquide")` ou `"verre"` : `rayon` est la distance où deux formes se rejoignent, `x`, `y`, `largeur` et `hauteur` placent la plaque, en pixels depuis le centre |
| fondre un calque avec son fond | `O.fx_add(kind="bord")`, puis `o["fx1_carte"] = fond; o.update_tag()` : `fond` est l'image ou la vidéo qui est derrière |
| voir un calque à travers une vitre sous la pluie | `O.fx_add(kind="pluie")` sur une image, une vidéo ou un calque d'effets : `quantite` et `taille` règlent les gouttes, `coulures` et `nappe` l'eau qui coule et l'eau étalée, `buee` et `traces` la buée et les traces d'essuyage, `flou` le fond. `incline` est l'inclinaison de la vitre (90 : droite, 30 : un pare-brise), `vent` et `face` le vent de côté et de face, `biais` l'angle sous lequel on la regarde, `essuie` les passages d'essuie-glace par minute, après la 0.8.9 |
| mettre le feu à un calque | `O.fx_add(kind="feu")` sur une forme, un texte ou une image, puis `O.feu()` : les flammes sont un vrai fluide, calculé une fois pour toute la compo et écrit en images à côté du projet. `source` dit ce qui brûle (0 : un foyer, 1 : le contour du calque, 2 : toute sa surface), `x`, `y` et `taille` placent le foyer, `couche` met le feu devant (0), derrière (1) ou à la place du calque (2). `intensite`, `vie` (la hauteur), `turbulence` et `vent` acceptent des clés et demandent de refaire `O.feu()`, comme un calque qui bouge autrement. Les couleurs, `eclat`, `halo`, `fumee`, `braises` et `opacite` se règlent sans recalculer, après la 0.8.9 |
| dessiner une fractale | `O.fx_add(kind="fractale")` (Mandelbrot et Julia), `"newton"`, `"lyapunov"`, `"fracgeo"` (Sierpinski, Koch, arbre…), `"apollon"` (cercles), `"frac3d"` (volumes) ou `"bruit"` (bruit fractal complet), sur une forme, un texte ou une image. `zoom` compte les doublements : une clé à 0 et une à 15 zooment à vitesse égale. `fractale` : `formule` (0 à 9), `lieu` (0 : la fractale entière, 1 : le point `re`, `im`, 2 à 7 : des lieux connus), `julia` (1 : une forme de Julia, choisie par `graines` ou `cr`, `ci`), `couleurs`, `danse` pour la faire bouger. `fracgeo`, `apollon`, `frac3d` : `figure`, et `etapes` accepte les demies. `bruit` : `genre`, `etapes`, `evolution`, `boucle` (les secondes d'une boucle parfaite). Partout : `palette` (0 : vos couleurs `a` à `d`), `densite`, `evolution`, `vitesse`. Les réglages qui sont des listes demandent `fx.rebuild(o)` quand on écrit la propriété à la main, après la 0.8.9 |
| remplacer une police partout | `O.font_swap(old="Bfont", filepath="/chemin/Neuve.ttf")` ; `O.fonts_found()` cherche sur cette machine celles qui manquent |
| caler des clés sur la tête de lecture, les inverser | les clés choisies (`k.select_control_point = True` sur les calques choisis), puis `O.keys_here(mode="FIRST")` : `LAST` y amène la dernière, `BLOCK` déplace tout d'un bloc. `O.keys_flip(mode="ALL")` joue le tout à l'envers, `LAYER` chaque calque à sa place |
| faire la sortie à partir de l'entrée, étaler des clés, coller une accélération | les clés choisies, puis `O.keys_exit(mode="ALL")` à la tête de lecture (`LAYER` : le premier arrivé part en premier ; `finish_here=True` : elle y finit). `O.keys_cascade(step=3, order="CENTER", curve=0)` : `TOP`, `BOTTOM`, `EDGES`, `RANDOM` avec `seed`. `O.keys_copy()`, choisir d'autres clés, puis `O.keys_paste_part(do="EASE")` ou `VALUE` |
| ne montrer dans la timeline que les calques animés | `O.only_animated()` : une seconde fois les remontre tous |
| donner une butée à un os | choisir l'image, puis l'os (`x.data.bones.active = x.data.bones["Os 2"]`, `x` étant son armature), `O.bone_limit()`, puis `c = x.pose.bones["Os 2"].constraints["NK Butée"]; c.min_z = -.2; c.max_z = 1.5`, en radians |
| faire suivre un os par des poses | deux clés ou plus sur le calque à corriger, une par pose, aux images où l'os a l'angle qui va avec, puis `O.poses_os(cible="OS\nNom de l'armature\nOs 2")`. `"ROT\nNom du calque\n"` suit la rotation d'un calque |
| faire suivre la vidéo à un masque dessiné, retoucher un détourage | seulement dans la fenêtre : le calque choisi, `bpy.ops.nemo_kit.masque_suit("INVOKE_DEFAULT", sens="A")` (`A` vers la fin, `R` vers le début, `AR` les deux) écrit une clé de tracé par image une fois le calcul fini. `roto_retouche` se peint à la souris |
| animer la graisse d'une police | `bpy.ops.nemo_kit.axe(do="ADD", tag="wght")` sur un texte dont la police est variable (ou vient de Google Fonts avec plusieurs graisses), puis des clés sur `o["ak_axe_wght"]` ; `wdth` pour la largeur. Lettre par lettre : `bpy.ops.nemo_kit.animate_text(style="WEIGHT")` |
| étirer des lettres dans un sens, avec une traînée | `O.animate_text(style="STRETCH")` ; ou, sur un animateur de texte, `t_ex` et `t_ey` (largeur et hauteur de chaque lettre, en %), `t_tire` (en pixels), `t_tdir` (en degrés) et `t_tfond` (fondu de la traînée, en %), depuis la 0.8.8 |
| taper un texte avec un curseur qui clignote | `O.animate_text(style="CARET")` ; le curseur seul : `O.fx_add(kind="frappe")`, dont `forme` vaut 0 barre, 1 trait du dessous, 2 bloc, depuis la 0.8.8 |
| zoomer à vitesse régulière | les deux clés d'échelle choisies, puis `O.keys_zoom()` : la taille est multipliée d'autant à chaque image, depuis la 0.8.8 |
| donner du grain à un dégradé | sur l'effet Dégradé, `gforce` (0 à 100), `gpoint` (taille des points, en pixels) et `gtirage` (un autre tirage), depuis la 0.8.8 |
| éclairer des calques 3D | les choisir, puis `bpy.ops.nemo_kit.lumiere(genre="SPOT")` (`POINT`, `SUN`). `o["ak_intensite"]` sur la lampe et `o["ak_ambiance"]` sur un calque, en %, prennent des clés. `bpy.ops.nemo_kit.eclaire(do="LIT")` éclaire ou non les calques choisis ; `do="SHADOW"` dit s'ils portent une ombre |
| éclairer avec une image d'ambiance | `bpy.ops.nemo_kit.ambiance(nom="interior")` (`studio`, `city`, `courtyard`, `forest`, `sunrise`, `sunset`, `night`), ou `filepath="/chemin/ciel.hdr"`. Elle éclaire les modèles 3D, pas les calques à plat. Sur ce calque, `o["ak_intensite"]` (en %) et `o["ak_ambiance_tour"]` (en degrés) prennent des clés ; `o.ak_ambiance_montre = True` montre l'image derrière les calques |
| flouter ce qui est loin du point | `bpy.ops.nemo_kit.profondeur(do="HERE")` garde net le calque actif ; `do="ON"`, `do="OFF"`. Force : `camera.data.ak_flou`, en % de la largeur de la compo. Après `do="FREE"`, `camera["ak_nette"]`, en pixels, prend des clés |
| alléger les vidéos lourdes pendant le travail | dans une fenêtre : `bpy.ops.nemo_kit.legeres(do="HEAVY")` ; une copie plus petite se fabrique à côté et la remplace dans la vue. Le projet enregistré et l'export gardent la vraie. `do="CLEAR"` les supprime |
| faire s'écrire un texte, trait après trait | tête de lecture là où il commence, puis `O.write_text()` : deux clés sur « Écrit jusqu'à ». `o["fx1_reperes"] = 2.0; o.update_tag()` dessine aussi les flèches numérotées, à partir de la 0.8.8 |
| relever les couleurs d'une compo dans une palette reliée | `O.palette(do="COMP")` : toute la compo, dessins et compos posées compris, ou seulement ce qui est choisi. Une autre fois, la même palette reçoit les nouvelles couleurs (à partir de la 0.8.8) |
| ranger des palettes, en garder pour tous les projets, les échanger | `O.palette_ranger(name="Mer", dossier="Film/Jour")` range la palette ouverte ; `O.palette_garder(name="Mer", dossier="Client")` la met dans la bibliothèque commune (celle du même nom est remplacée) ; `O.palette_prendre(chemin="Client/Mer.ase")` la copie dans le projet, `O.palette_suivre()` reprend ses couleurs. Fichiers : `O.palette_ecrire(filepath="/chemin/mer.ase", fin=".ase")`, avec `tout=True` pour toutes, et `O.palette_open(filepath=…)`. À partir de la 0.8.8 |
| faire tourner les lettres d'un texte en 3D, les flouter, les tirer au hasard | `O.animate_text(style="FLIP")` : aussi `DOOR`, `DEEP`, `SOFTIN`, `DECODE` et `COIN`, à partir de la 0.8.8 |
| donner à des textes le style d'un autre | le modèle choisi, `O.texte_style(do="COPY")` ; puis les autres choisis, `O.texte_style(do="PASTE")` |
| corriger les couleurs ou les bords sombres d'un média | `O.media_lu(espace="sRGB", alpha="NOIR")` sur le calque actif : `DIRECTE`, `NOIR` (fondu dans du noir), `INVERSE` ou `SANS`. Tous les calques qui montrent ce fichier changent |
| couper une vidéo à chaque changement de plan, lui ajouter un flou de mouvement | seulement dans la fenêtre, le calque choisi : `O.coupe_plans("INVOKE_DEFAULT")`, ou `O.ralenti("EXEC_DEFAULT", v=100, flou=180)`. Le calcul continue après la commande ; relis `etat` quand il est fini |
| découper un bout de dessin et le déplacer | en mode Animation 2D, le calque de dessin actif : `O.lasso_zone(points="100,80 400,80 250,300")`, en pixels de la compo (`plus=True` garde ce qui est déjà pris), puis `O.lasso_fait(do="BOUGER", x=120, y=-40, angle=15, scale=80)` : aussi `DUPLIQUER`, `EFFACER`, `MIROIR_H`, `MIROIR_V`, `DEVANT`, `DERRIERE`, `CALQUE`. Rien ne se coupe avant cette seconde commande |
| colorier tous les dessins d'après l'un d'eux | colorier un dessin, y mettre la tête de lecture, le calque de trait actif, puis `O.coloriage()`. Avec `sc.ak_coloriage.modele = D.objects["Fiche"]`, les couleurs viennent d'un autre calque de dessin, une fiche couleur en une ou plusieurs poses. `O.coloriage_voir(do="NEXT")` va au prochain dessin qui a une zone à vérifier, `"GOOD"` accepte ce dessin, `"ALL"` les accepte tous |
| corriger un dessin et reporter la correction sur d'autres | en mode Animation 2D, l'image du dessin à corriger affichée : `bpy.ops.nemo_kit.correction(do="START")`, modifier les traits de ce dessin, puis `do="APPLY"` (`fondu=True` : de moins en moins loin) ou `do="STOP"`. Sans cases choisies, tous les dessins clés du calque la reçoivent |
| écrire un exposant, un indice, des petites majuscules | `O.letters_fine(do="SUP", first=5, last=5)`, `"SUB"` ou `"CAPS"` : les rangs partent de 1, et sans eux tout le texte change. Un second appel l'enlève |
| rapprocher deux lettres | `O.letters_gap(first=3, gap=-80)` : entre la troisième et la quatrième lettre, en millièmes de la taille du texte |
| mettre des retraits aux paragraphes | `O.paragraph(first=60, left=0, right=0, before=20)`, en pixels ; tout à zéro les enlève |
| lire un tableau de données dans une expression | `O.import_footage(filepath="/chemin/prix.csv")`, puis dans une expression `footage("prix.csv").dataValue([0, 1])` (colonne, ligne), `.sourceData` ou `.sourceText` |
| poser un repère | `O.guide_edit("EXEC_DEFAULT", axis="x", unit="PC", percent=50, color=(1, .2, .2))` ; `unit="PX"` avec `px=` pour des pixels |
| changer l'image ou la vidéo d'un exemplaire | l'exemplaire choisi, `O.expose_image(num=1, filepath="/chemin/film.mp4")`, `num` étant le numéro du réglage exposé : `[(e.num, e.nom) for e in compo.ak_expose]` |
| régler les dessins par numéro, sur la feuille d'exposition | en mode Animation 2D, le calque de dessin choisi : `O.feuille_pose(image=12, fin=15, dessin="3")` montre le dessin 3 des images 12 à 15, comptées depuis le début de la compo, et rend la suite à ce qu'elle montrait ; sans `fin`, le dessin est tenu jusqu'au suivant. `dessin=""` : rien à montrer. Un numéro inconnu laisse une case vide qui attend son dessin. `O.feuille_note(image=12, texte="Ah !")` écrit dans la marge, `O.feuille(do="RENUM")` renumérote. `O.feuille_xdts(do="SORT", filepath="/chemin/plan.xdts")` écrit la feuille pour un autre logiciel, `do="ENTRE"` en lit une. À partir de la version après la 0.8.9 |
| poser un décor en perspective | en mode Animation 2D : `bpy.ops.nemo_kit.decor2d(do="ROOM")`, `"STREET"`, `"BUILD"` ou `"OFF"` ; `do="D_MAN"` ajoute un personnage, `do="CALE"` montre les lignes à poser sur une image. `bpy.ops.nemo_kit.point_de_vue(do="O_OEIL")`, `"O_CONTRE"`, `"O_PLONGEE"` ou `"O_DESSUS"` règle l'angle de vue (à hauteur d'œil, contre-plongée, plongée, d'en haut), et `scene.ak_regard.plongee`, `.tour` et `.penche` le donnent en degrés. C'est un guide : il n'est pas dans le rendu, et seuls les traits dessinés à la main dans la fenêtre s'y accrochent |
| cadrer un dessin plus grand que l'image | `scene.ak_flot.cadre = False`, `bpy.ops.nemo_kit.cadrage(do="SHOW")`, puis `c = scene.ak_cadrage` : `c.feuille = "pano"` (`image`, `marge`, `haut`), `c.a` et `c.b`, les cadres de début et de fin : décalage en pixels depuis le milieu, x puis y vers le bas, et largeur en pixels. `do="C_FILM"` crée la compo filmée et l'ouvre |

Dans `fx1_rayon`, `1` est le numéro de l'effet sur ce calque et `rayon` la clé du réglage. `etat` donne les numéros, `catalogue effets` donne les clés. Ces noms sont français dans toutes les langues de l'interface, et ne changent pas d'une version à l'autre.

Les allures d'un soulignement : `fin`, `simple`, `epais`, `points`, `tirets`, `vague`, `surligne`.

Les modes : `NORMAL`, `MULTIPLY`, `SCREEN`, `OVERLAY`, `ADD`… `catalogue commandes set_mode` donne les 32.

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
- **Un script qui veut écrire un fichier, lancer une commande, exporter ou enregistrer le demande** dans une fenêtre de Blender. C'est à toi de répondre, pas à l'IA : dis-lui d'attendre et de te prévenir. La question s'affiche dans l'espace Motion, à droite, onglet **Scripts** : ailleurs, un message dit que le script attend, et où répondre (la 0.8.5 ne disait rien). Dans du code, `r.wait` dit qu'une question attend, alors que `r.err` et `r.log` restent vides. Sans fenêtre, personne ne peut répondre : fais faire l'export par `nemo.py rendre`, et l'enregistrement par `--vers`.
- **`{'FINISHED'}` ne prouve pas qu'un `.jsx` a réussi.** Son erreur n'est qu'un avertissement. Lis `r.err`, ou passe par `nemo.py`.
- **Le nom du module** : `bl_ext.user_default.nemo_kit` si tu as installé le kit depuis son `.zip`. Le mot du milieu change si tu l'as mis dans un autre dépôt d'extensions.
- **Une police de Google Fonts se télécharge la première fois** : il faut *Autoriser l'accès en ligne* dans Préférences › Système. C'est à toi de l'autoriser, pas à l'IA. Ensuite elle sert sans réseau. Sans accès, ou si le nom ou le style n'existe pas, `O.google_font` échoue en disant pourquoi, et le texte garde sa police. Sans `forme`, c'est `Regular`.
- **Deux calques ne peuvent pas porter le même nom dans un projet**, même dans deux compos : le second devient `Titre.001`. Relis `o.name` après l'avoir donné.
- **Certaines commandes attendent la souris** : dessiner à la plume, glisser une poignée, choisir entre forme et masque. Elles ne servent à rien d'ici : le tableau donne de quoi faire pareil.
- **Précomposer change des noms.** Les calques d'origine passent dans la nouvelle compo ; ceux qu'on voit ici s'appellent `Carte.001`, et le restent quand on défait. Relis `etat` après. Il donne aussi le mode de fusion de chaque calque, ses masques, et la compo que montre une compo posée (`compo_posee`).
- **Un objet d'une scène 3D n'est pas un calque.** C'est l'objet de Blender, dans sa scène : ni `ak_x`, ni expression. Sa position est dans les unités de la scène 3D, sa rotation en radians, et la scène 3D partage le numéro d'image de la compo. L'intensité d'une lumière et la focale d'une caméra s'animent sur sa donnée : `q.data.keyframe_insert("energy", frame=0)`, `"lens"`.
- **L'aspect d'un objet 3D est un effet.** Ses réglages sont des propriétés de l'objet, `q["fx1_metal"]`, `q["fx1_brillance"]`, de 0 à 100, avec le numéro de l'effet après `fx`. Ils s'animent avec `q.keyframe_insert('["fx1_metal"]', frame=0)`. Sa propre matière n'est pas modifiée : l'objet porte une copie.
- **Un export ne remplace plus un fichier du même nom** quand il passe par `O.export` : la 0.8.6 écrit à côté, sous `film 2.mp4`.
- **Le travail à plusieurs reste à toi.** Il est éteint tant que tu ne l'actives pas, et il ouvre ton projet à d'autres personnes : ne laisse pas une IA l'activer, ni accepter quelqu'un. Prêter ton ordinateur aux rendus d'un autre se décide aussi à la main. Quand un partage est ouvert et que d'autres prêtent le leur, `bpy.context.window_manager.ak_rendu_partage = True` avant l'export ou la file partage les images entre tous.
- **Un serveur Linux sans écran** ne peut pas rendre avec `blender -b` seul s'il lui manque de quoi dessiner (`libEGL`). `xvfb-run -a blender -b …` marche, lentement s'il n'y a pas de carte graphique.
- **Un projet venu de quelqu'un d'autre** : n'ajoute pas `-y` à la commande. Cette option laisse les scripts cachés dans le fichier s'exécuter.

## Ce qui a été essayé

Le 27 décembre 2026, sous Linux et sur un Mac, avec Blender 5.3.1 et Nemo Kit 0.8.5 :

- tous les ordres de `nemo.py`, les deux exemples, l'export en MP4, ProRes et PNG ;
- le serveur du Blender Lab 1.0.3, sans fenêtre, et MCP for Blender 2.7.0, avec fenêtre : faire une compo, des calques, des clés, un effet, un texte animé, lancer un `.jsx`, lire l'état, rendre une image. Un petit programme tenait la place de l'IA.

Le 28 décembre 2026, sous Linux avec Nemo Kit 0.8.6 : `etat`, `image`, `rendre` sur un nom déjà pris, `nemo.masque`, les modes de fusion, l'ordre des effets, un point de tracé, précomposer et défaire.

Le même jour, sur la 0.8.7 en préparation : dupliquer un effet, retourner un calque, le glisser dans le temps, régler un texte, copier seulement une expression, garder la transparence du dessous, et `etat` qui le dit.

Le même jour, sous Linux avec la 0.8.7 en préparation : `O.google_font`, sans fenêtre, avec le vrai Google Fonts.

Le même jour, sous Linux avec la 0.8.7 en préparation : montrer une scène 3D, animer un de ses objets et une lumière, changer sa matière, son opacité et sa durée, voir leurs clés dans la timeline, rendre.

Le même jour, sous Linux avec la 0.8.7 en préparation : les fondus du son, le fondu enchaîné, et l'export du son seul.

Le 30 décembre 2026, sous Linux, pour la version après la 0.8.9 : nettoyer une voix, lui donner un timbre, retrouver le son d'origine, sans fenêtre. Enregistrer depuis un micro simulé, avec une fenêtre.

Le même jour, sous Linux, pour la même version : doser un effet et le limiter à une zone, une expression sur un objet 3D et un calque qui le suit, un tableau CSV lu par un texte, corriger une ancienne compo, sans fenêtre.

Le 31 décembre 2026, sous Linux, pour la même version : `nemo.montage` et `nemo.film` avec une image, une vidéo rognée et un son, sans fenêtre.

Le 1er janvier 2027, sous Linux : suspendre la vue et montrer ce qui dépasse du cadre, avec une fenêtre.

Pas encore : Windows, une vraie conversation avec Claude Desktop ou Claude Code (sur le Mac, Claude Code s'est relié au serveur, sans aller plus loin), les exports H.265 et WebM.
