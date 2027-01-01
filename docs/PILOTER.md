# Drive Nemo Kit without the mouse

**English** · [Français](PILOTER.fr.md) · [Back to the README](../README.md)

A Nemo Kit project can be made, read and rendered from a terminal, or by an AI connected to Blender. The project needs nothing special: a comp is a Blender scene, a layer is an object, and every button of the kit is a Python command.

| You want to… | Use |
|---|---|
| make or render many projects without opening Blender | [the command line](#1-the-command-line) |
| watch an AI work in your open Blender | [MCP](#2-mcp) |
| know what to write, or what to give your AI to read | [the two languages](#3-what-to-write) and [the traps](#4-traps) |

Nemo Kit has no MCP server of its own. The ones that exist for Blender are enough: they run Python, and that is how the kit is reached.

## 1. The command line

You need Blender with Nemo Kit installed, and the file [`outils/nemo.py`](../outils/nemo.py) from this repository. It is not in the extension. Its commands and its answers are in French, like the code.

The Blender program is, depending on the machine:

- Mac: `/Applications/Blender.app/Contents/MacOS/Blender`
- Windows: `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"` (use your version)
- Linux: `blender`

Below, `blender` means that program. On a Mac, this shortcut lasts as long as the terminal:

```sh
alias blender=/Applications/Blender.app/Contents/MacOS/Blender
```

All commands look the same. What comes before `--` is for Blender, what comes after is for `nemo.py`:

```sh
blender -b [project.blend] --python-exit-code 1 --python outils/nemo.py -- <order>
```

| Order | What it does |
|---|---|
| `etat` | the comps of the project, their layers, effects and keyframes |
| `catalogue effets glow` | the effects that contain this word, with their settings and limits. Without a word: all of them |
| `catalogue commandes ease` | the same for the commands of the kit |
| `script film.jsx --vers project.blend` | runs a `.jsx` script, then saves the project there |
| `image test.png --image 25 --taille 50` | a single frame, to check: frame 25, at 50 % |
| `rendre film.mp4 --format MP4` | the whole comp. Formats: `MP4`, `H265`, `PRORES`, `WEBM`, `PNG`, `SOUND`. With `PNG`, `--images EXR16` changes the kind of images |

`image` and `rendre` also take `--compo <name>`. Without it, they use the comp that is open in the project. `rendre` takes `--taille 25`, `50`, `75`, `100` or `200` (size in %), and `--duree WORK` for the work area only. `--bords VITE` speeds up the render of an older project, `--bords FIN` gives the smoothest edges; without it, the kit chooses. `--moteur RAPIDE` uses the 2D engine for an older project too, `--moteur BLENDER` does without it; without it, the kit chooses.

**The answer** is one line that starts with `NEMO`, followed by JSON. Blender prints its own messages around it. On an error, the program exits with a code other than 0, provided you wrote `--python-exit-code 1`.

**Your project is not overwritten**: only `script --vers` saves, where you say. `image` replaces a file of the same name without asking. `rendre` does not overwrite a movie: if the name is taken, it writes next to it, as `film 2.mp4`, and the answer says where.

**In an open Blender**, `bpy.ops.nemo_kit.export(...)` and the render queue return at once: the movie is made in a second Blender, from the project as it is at that moment. To know when it is done, read `rendu_fond.LOTS` (empty once everything is rendered) and `rendu_fond.FIN` (`etat`, `fichier`). To wait for the movie in the same Blender, turn off *Render in the background* in the kit's preferences. From a terminal nothing changes: `rendre` answers once the movie is written.

### From start to finish

[`exemples/annonce.jsx`](exemples/annonce.jsx) makes a comp with a blurred card that slides and a title that wiggles:

```sh
blender -b --python-exit-code 1 --python outils/nemo.py -- script docs/exemples/annonce.jsx --vers annonce.blend
blender -b annonce.blend --python-exit-code 1 --python outils/nemo.py -- etat
blender -b annonce.blend --python-exit-code 1 --python outils/nemo.py -- image test.png --image 12 --taille 50
blender -b annonce.blend --python-exit-code 1 --python outils/nemo.py -- rendre annonce.mp4
```

[`exemples/annonce.py`](exemples/annonce.py) makes a similar comp with the commands of the kit, without `nemo.py`:

```sh
blender -b --python-exit-code 1 --python docs/exemples/annonce.py -- annonce.blend
```

## 2. MCP

An MCP server connects an AI (Claude, Cursor, Codex…) to the Blender open in front of you. You see the layers arrive, and you can undo.

> **Know this first.** The AI runs Python in your Blender, with the same rights as you on your files. Work on a copy of the project, save before, and read what you are asked to allow.

Two servers were tried with the kit. **Turn on only one**: both use port 9876 by default.

| | [Blender Lab](https://www.blender.org/lab/mcp-server/) | [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) |
|---|---|---|
| Made by | the Blender Foundation | an independent developer |
| Blender | 5.1 and later | 3.0 and later |
| Without a window (`blender -b`) | yes | no |
| The AI sees the image | it renders to a file, or captures the window | yes, with the `look` tool |
| Usage statistics | none found in its code | sent, unless you turn them off |

### The Blender Lab one

1. In Blender, **Edit › Preferences › System**, allow online access. The extension requires it, even though it only talks to your machine.
2. **Preferences › Get Extensions › Repositories**, add `https://lab.blender.org/`, then install and enable **MCP**.
3. Install [uv](https://docs.astral.sh/uv/) and git, then connect your AI. For Claude Code:

   ```sh
   claude mcp add blender -- uvx --from "git+https://projects.blender.org/lab/blender_mcp.git@v1.0.3#subdirectory=mcp" blender-mcp
   ```

   For Claude Desktop, **Settings › Developer › Edit Config**:

   ```json
   { "mcpServers": { "blender": { "command": "uvx", "args": ["--from", "git+https://projects.blender.org/lab/blender_mcp.git@v1.0.3#subdirectory=mcp", "blender-mcp"] } } }
   ```

   Keep `--from`: `uvx blender-mcp` alone installs the other server, which used to have this name.
4. Quit and reopen your AI, with Blender open.

The tool that matters for Nemo Kit is `execute_blender_code`. `render_viewport_to_path` renders the open comp and answers with the place of the file, in a temporary folder.

Without a window, on a server for example:

```sh
blender --online-mode -b project.blend --command blender_mcp
```

### MCP for Blender

1. Install [uv](https://docs.astral.sh/uv/), then the Blender add-on: `uvx mcp-for-blender install-addon`
2. In Blender, **Edit › Preferences › Add-ons**, tick **MCP for Blender**.
3. Connect your AI. For Claude Code:

   ```sh
   claude mcp add blender -e DISABLE_TELEMETRY=true -- uvx mcp-for-blender
   ```

   For Claude Desktop:

   ```json
   { "mcpServers": { "blender": { "command": "uvx", "args": ["mcp-for-blender"], "env": { "DISABLE_TELEMETRY": "true" } } } }
   ```
4. Quit and reopen your AI, with Blender open.

`execute_blender_code` runs Python. `look` shows the image to the AI: ask for `mode: "camera"`, otherwise it takes the view on screen, which may be tilted.

Its safe mode (`BLENDER_MCP_SAFE_MODE=1`) accepts the `bpy.ops.nemo_kit` commands and the `ak_…` properties, but refuses to import the modules of the kit: no `scripts.launch`, no `nemo.py`.

### What to tell the AI

In a fresh Blender, open the Motion workspace first: **Create the Motion workspace** button, or `bpy.ops.nemo_kit.start()`. That is where scripts ask their questions.

Paste this at the start of the conversation, with the file `docs/PILOTER.md`:

> You work in Blender with the Nemo Kit extension. A comp is a scene, a layer is an object. Use the `bpy.ops.nemo_kit` commands and the `ak_…` properties, not hand-made geometry. Go in small steps, and after each one read the state again and look at the image through the camera. Do not save over my project without asking me. If a `.jsx` script asks for a permission, do not answer for me: stop and tell me.

To read the state of the project, the AI can use `nemo.py` in the open Blender:

```python
import importlib.util
q = importlib.util.spec_from_file_location("nemo", "/path/to/outils/nemo.py")
nemo = importlib.util.module_from_spec(q); q.loader.exec_module(nemo)
nemo.etat(None)
```

## 3. What to write

### In `.jsx`, if the AI knows After Effects scripts

Often the shortest way: the kit reads a large part of this language, and AIs have seen a lot of it. Positions in pixels, time in seconds, expressions included.

```js
var c = app.project.items.addComp("Annonce", 1920, 1080, 1, 3, 25);
var t = c.layers.addText("Hello");
t.property("Position").setValueAtTime(0, [960, 300]);
t.property("Rotation").expression = "wiggle(2, 10)";
$.writeln(c.numLayers);          // comes back in "journal"
```

In a terminal, `nemo.py script` gives the error and its line (`erreur`), what the script wrote (`journal`), and what has no equivalent in the kit (`sans_equivalent`). A script that opens a window, asks a question or wants to write a file stops with an error: nobody is there to answer. Run it in Blender, menu **File › Scripts**.

Through MCP:

```python
from bl_ext.user_default.nemo_kit import js, scripts
js.available()                   # needed in 0.8.5, see the traps
r = scripts.launch("/path/annonce.jsx")
print(r.err, r.log, "waiting for an answer" if r.wait else "")
```

### In Python, for what only the kit has

```python
import bpy
O = bpy.ops.nemo_kit
O.comp_new(comp_name="Annonce", preset="16_9", rate="25", seconds=3)
s = bpy.context.window.scene = bpy.data.scenes["Annonce"]

O.add_layer(kind="RECT", color=(.1, .3, 1))       # SOLID TEXT RECT ELLIPSE NULL GRADIENT ADJUST
o = bpy.context.object                            # the layer just added
o.name = "Card"
```

| To… | Write |
|---|---|
| place | `o.ak_x = 400`, `o.ak_y = 300`: pixels, from the top left corner |
| scale, rotate | `o.ak_sx = 60` (in %, Y follows), `o.ak_r = 45` (degrees) |
| make transparent | `o.ak_opacity = 50` |
| set a keyframe | `s.frame_set(25); o.ak_x = 1500`, then `o.keyframe_insert("location", frame=25)`, `"scale"`, `"rotation_euler"`, `'["ak_opacite"]'` |
| ease its keyframes | `O.ease(mode="BOTH")` |
| change a text | `o.data.body = "Hello"` |
| change its font | `O.google_font(police="Playfair Display", forme="Bold Italic")`, from 0.8.7 on: a font from Google Fonts, stored in the project |
| animate a text | `O.animate_text(style="UP", by="0", out="IN")` |
| underline a text | `O.underline()`, then `o["fx1_lesquels"] = "2-3"; o.update_tag()` for two words only; `O.underline_look(i=1, look="vague")` changes the stroke, `O.underline_trace(i=1)` draws it from the playhead |
| add an effect | `O.fx_add(kind="glow")` |
| set an effect | `o["fx1_rayon"] = 90.0; o.update_tag()` |
| animate that setting | `o.keyframe_insert('["fx1_rayon"]', frame=0)` |
| set how strongly an effect acts, or limit it to a zone | `O.fx_dosage(do="POSE", i=1)`, then `o["fx1_effet"] = 40.0; o.update_tag()`, in %. `O.fx_dosage(do="ZONE", i=1, genre=1)`: 1 for an ellipse, 2 for a rectangle, 0 for no zone; or `masque=0`, the first drawn mask of the layer. `fx1_z_x`, `z_y`, `z_l`, `z_h`, `z_angle` and `z_doux` give its place, width, height, angle and soft edge. `do="ENVERS"` inverts it, `do="RETIRE"` removes it all. From the version after 0.8.9 |
| write an expression | `O.expr_text(path="rotation_euler", text="wiggle(2, 10)")` |
| copy keyframes to other layers | select the keyframes, `O.press(do="COPY")`, select the other layers, `s.frame_set(40)`, `O.press(do="PASTE")`: from several layers, the first one goes to the first selected, from top to bottom, from 0.8.7 on |
| give only the expression to another layer | `O.expr_copy()`, select the other layer, `O.press(do="PASTE")`: its value and keyframes stay |
| change the blending mode | `O.set_mode(mode="MULTIPLY")` |
| show a layer only on what is below | `O.keep_alpha()`; a second time removes it |
| change the quality of a blur | `O.fx_choice(i=1, key="qualite", v=1)`: 1 for *Fine*, 0 for *Previous*. For Blur, Motion Streak, Zoom and Spin Blur, Glow, Shadow and Mask. An effect you add starts at 1. Writing `fx1_qualite` directly does not redraw the effect |
| put an effect above another | `O.fx_place(i=3, avant=1)`: effect 3 goes right before effect 1; `avant=0`, to the bottom |
| duplicate an effect | `O.fx_pick(i=1)`, then `O.duplicate()`: the copy goes right after it. Without `fx_pick`, the layer is duplicated |
| flip a layer | `O.layer_flip(axe="X")`: left becomes right; `"Y"`, top becomes bottom |
| slide a layer in time | `O.layers_slide(by=10)`: ten frames later, with its keyframes; `to="START"` or `"END"`, to the edge of the comp |
| fade a sound | `o.ak_fondu_debut = 12; o.ak_fondu_fin = 25`: in frames, on the layer that has the sound; 0 removes the fade |
| go from one sound to the next | select both, then `O.sound_fade(do="CROSS")`: over their overlap, or over `frames=20` if they only touch. Also `"IN"`, `"OUT"`, `"NONE"` |
| clean a voice | `O.son_net("EXEC_DEFAULT", bruit=80, grondement=True, niveau=True)` on the selected sound layers: noise in %, rumble, level for the web. The result goes into a `Voix` folder next to the project; all three at zero brings the original back |
| shape the tone of a sound | `O.son_regle("EXEC_DEFAULT", graves=4, bas=-2, presence=3, aigus=1, siffle=50, compresse=70, reverbe=25, lieu="SALLE")`: the first four in decibels, the next three in %, `lieu` is `PIECE`, `SALLE` or `NEF`. Or a style: `depart="RADIO"`, `"CLAIR"`, `"TELEPHONE"`, `"SCENE"`, `"LOIN"` |
| bring back the original sound | `O.son_brut()`. Recording a voice, `O.voix()`, needs a window and a microphone |
| adjust a text | `O.text_touch(do="SIZE", by=10)`: ten pixels bigger. Also `"TRACK"` (in %), `"LEAD"` (in pixels), and `"LEFT"`, `"CENTER"`, `"RIGHT"` |
| move a point of a path | `o.data.splines[0].bezier_points[0].co.x -= .5; o.data.update_tag()`: 1 is 100 pixels, Y goes up |
| cut with a mask | `nemo.masque(o, [(800, 400), (1100, 400), (1100, 700)])`, with `nemo.py` loaded as above |
| import a file | `O.import_footage(filepath="/path/logo.svg")`: its layers, in a folder of the open comp |
| import a `.fla` | the same command: each scene and each symbol becomes a comp, and `bpy.context.window.scene` is the first scene |
| show the tabs on the left of the panels | `O.tabs_left()`: a second time puts them back on the right |
| import a 3D model | `O.modele3d(filepath="/path/robot.glb")`: `.glb`, `.gltf`, `.fbx` or `.obj`. The layer is the active object, and an environment image lights it if the comp has no light. It moves, turns and takes keyframes like any 3D layer. `o.ak_m3d_anim = "Walk"` (an animation of the file), `o.ak_m3d_vitesse = 150` (in %), `o.ak_m3d_boucle = False`; `O.modele3d_regle(do="HERE")` starts it at the current frame |
| show the panel tabs as icons | `O.tabs_icons()`: a second time brings the text back |
| pre-compose | `O.comp(do="NEW", name="Inside")`: the selected layers go into a separate comp, placed where they were |
| close comp tabs | `O.comp_tabs(do="OTHERS", name="Shot 3")`: `"CLOSE"`, `"OTHERS"`, `"RIGHT"` or `"ALL"`. No comp is deleted; `O.open_comp(name="Shot 5")` brings its tab back |
| undo a pre-compose | `O.unprecompose()`, with the placed comp selected |
| give an older comp the corrected render | `O.comp_correct()`: clean edges in transparent exports, adjustment layers right to the frame. Only works on a comp made before 0.9.0; its picture may change a little |
| show a 3D scene in the comp | `O.decor(do="PLACE", scene="Set")`: the scene has its own camera |
| animate an object of that scene | `q = bpy.data.objects["Boat"]; q.location.x = 2; q.keyframe_insert("location", frame=25)`, then `O.decor_objet(do="ANIM")` to see its keyframes in the timeline |
| write an expression on it | `with bpy.context.temp_override(object=q): O.expr_text(path="location", text="[Math.sin(time * 3), 0, 0]")`: in meters; `"rotation_euler"`, three angles in degrees; `"scale"`, in %. A layer follows it in the picture with `thisComp.layer("Boat").toComp([0, 0, 0])`. From the version after 0.8.9 |
| choose an object of that scene | `O.decor_objet(do="SHOW")` once: it unfolds the 3D scene, and folds it back the next time. Select no layer in the comp, then `q.select_set(True, view_layer=q.users_scene[0].view_layers[0])` |
| give it a look | `O.matiere(do="ASPECT", cle="or")`: `mat`, `satin`, `plastique`, `metal`, `chrome`, `or`, `verre`, `givre`, `neon`, `irise`, `aplat`, `dessin` |
| give it a material made in Blender | `O.matiere(do="PROJET", cle="Rust")`; `do="ORIGINE"` brings back its own |
| give it a gradient | on its look (effect `matiere`): `degrade` in %, `couleur2`, `sens` (0 top to bottom, 1 left to right, 2 front to back, 3 toward the edges), `milieu` and `etendue`, from 0.8.8 on |
| show a comp on it, such as a text | `O.compo_objet("EXEC_DEFAULT", compo="Title", place="FACE")`: `TOUR` (wrapped around), `UV`, `REFLET` (as a reflection); `taille` in %, `boucle=True`, `fond=True` keeps the background of the comp, `refaire=True` draws its frames again. With a window, the work goes on after the command |
| change its opacity | `O.matiere(do="OPACITE")`, then `q["ak_opacite"] = 40.0` |
| choose when it shows | playhead on the frame, `O.decor_duree(do="TRIM_IN")` or `"TRIM_OUT"`; `"TOUT"` gives back the whole duration |
| add an effect to it | `O.fx_add(kind="lisere")`: also `dissout`, `torsion`, `remous`, `eclat` and the color effects |
| edit clips one after the other, in the Edit space | `a = nemo.montage("Opening", ["/path/title.png", ("/path/shot.mp4", 2, 5), "/path/music.wav"])`, with `nemo.py` loaded as above: the title, then 5 seconds of the video from its second 2, with the music underneath. It gives back a comp, and each clip is one of its layers. The name of a comp also works in the list |
| link edits into a film | `f = nemo.film("Film", [a, b], transition="fondu", duree=1)`: the edits are linked by arrows in one area, and the film opens. Transitions: `coupe` (cut), `fondu` (crossfade), `volet` (wipe), `iris`, `lames` (slats), `eventail` (radial wipe), `paves` (blocks), `pousse` (push). Change an edit: the film follows once `nemo.kit("edit_faire").accorde()` has run |
| pause the view during a long series of changes, in an open Blender | `O.vue_figee(do="ON")`, then `O.vue_figee(do="OFF")`: the comp keeps its picture in between, like with Caps Lock. Renders are not affected |
| show or hide what goes past the frame | `O.viewer(do="wide")`, with the mouse or a context on the comp view |
| open the Edit space | in the window only: `O.edit()`; `O.open_space(name="Motion")` goes back to the timeline |
| export | `O.export(filepath="/path/film.mp4", kind="MP4")` |
| export an image sequence | `O.export(filepath="/path/shot", kind="PNG", image="EXR16")`: `PNG8`, `PNG16`, `EXR16`, `EXR32`, `TIFF16` or `JPEG`, from 0.8.8 on |
| copy the displayed frame | `O.copy_frame()`, or `alpha=True` without the background: it needs a window |
| make the black of an image transparent | `O.fx_add(kind="sansnoir")`: `total` is the strength, `noir` how much of the dark tones goes away |
| redraw a layer with a pen or with chalk | `O.fx_add(kind="croise")` for cross hatching, `"craie"` for chalk: `encre` and `papier` are the colors, `fond` the opacity of the paper, `taille` the spacing of the lines or the size of the grain, `contour` the outline, `tenue` how many frames each drawing holds (0: it never changes), from 0.8.8 on |
| add one of the twenty-five effects made after 0.8.9 | `O.fx_add(kind="neon")`. Style: `lueur` (rich glow), `verre` (liquid glass), `pellicule` (film look), `liquide` (liquid merge), `neon`, `eclaire` (lamp on a drawing), `papier` (paper cutout), `metal`, `huile` (oil paint), `holo`, `froisse` (crumpled paper), `trie` (pixel sorting). Blurs: `objectif` (lens), `progressif`. Backgrounds: `volutes` (ink swirls), `fuites` (light leaks), `niveaux` (contour lines). Distortions: `secousse` (camera shake), `loupe` (magnifier), `sphere` (ball). Color and compositing: `garde` (leave one color), `bord` (blend into background). Transitions, to animate with `fin` from 0 to 100: `page`, `encre` (ink), `poussiere` (dust). `catalogue effets neon` gives the settings |
| merge shapes, or lay a plate of glass | an adjustment layer above (`O.add_layer(kind="ADJUST")`), then `O.fx_add(kind="liquide")` or `"verre"`: `rayon` is the distance at which two shapes join, `x`, `y`, `largeur` and `hauteur` place the plate, in pixels from the center |
| blend a layer into its background | `O.fx_add(kind="bord")`, then `o["fx1_carte"] = fond; o.update_tag()`: `fond` is the image or video behind |
| see a layer through a window in the rain | `O.fx_add(kind="pluie")` on an image, a video or an effects layer: `quantite` and `taille` set the drops, `coulures` and `nappe` the trickles and the sheet of water, `buee` and `traces` the fog and the wipe marks, `flou` the background blur. `incline` is the tilt of the glass (90: upright, 30: a windshield), `vent` and `face` the side and head wind, `biais` the angle it is seen from, `essuie` the wiper sweeps per minute, after 0.8.9 |
| set a layer on fire | `O.fx_add(kind="feu")` on a shape, a text or an image, then `O.feu()`: the flames are a real fluid, calculated once for the whole comp and written as images next to the project. `source` says what burns (0: a hearth, 1: the outline of the layer, 2: its whole surface), `x`, `y` and `taille` place the hearth, `couche` puts the fire in front (0), behind (1) or instead of the layer (2). `intensite`, `vie` (height), `turbulence` and `vent` accept keyframes and need `O.feu()` again, as does a layer that moves differently. The colors, `eclat`, `halo`, `fumee`, `braises` and `opacite` are live, after 0.8.9 |
| draw a fractal | `O.fx_add(kind="fractale")` (Mandelbrot and Julia), `"newton"`, `"lyapunov"`, `"fracgeo"` (Sierpinski, Koch, tree…), `"apollon"` (circles), `"frac3d"` (volumes) or `"bruit"` (full fractal noise), on a shape, a text or an image. `zoom` counts doublings: a key at 0 and one at 15 zoom at a steady pace. `fractale`: `formule` (0 to 9), `lieu` (0: the whole fractal, 1: the point `re`, `im`, 2 to 7: known places), `julia` (1: one Julia shape, chosen by `graines` or `cr`, `ci`), `couleurs`, `danse` to make it move. `fracgeo`, `apollon`, `frac3d`: `figure`, and `etapes` accepts halves. `bruit`: `genre`, `etapes`, `evolution`, `boucle` (seconds of a perfect loop). Everywhere: `palette` (0: your colors `a` to `d`), `densite`, `evolution`, `vitesse`. Settings that are lists need `fx.rebuild(o)` after writing the property by hand, after 0.8.9 |
| replace a font everywhere | `O.font_swap(old="Bfont", filepath="/path/New.ttf")`; `O.fonts_found()` looks on this computer for the missing ones |
| snap keyframes to the playhead, reverse them | the selected keyframes (`k.select_control_point = True` on the selected layers), then `O.keys_here(mode="FIRST")`: `LAST` brings the last one there, `BLOCK` moves everything together. `O.keys_flip(mode="ALL")` plays it all backwards, `LAYER` each layer in place |
| make an exit from the entrance, stagger keyframes, paste an easing | the selected keyframes, then `O.keys_exit(mode="ALL")` at the playhead (`LAYER`: first in, first out; `finish_here=True`: it ends there). `O.keys_cascade(step=3, order="CENTER", curve=0)`: `TOP`, `BOTTOM`, `EDGES`, `RANDOM` with `seed`. `O.keys_copy()`, select other keyframes, then `O.keys_paste_part(do="EASE")` or `VALUE` |
| show only the animated layers in the timeline | `O.only_animated()`: a second time shows them all |
| limit a bone | select the image, choose the bone (`x.data.bones.active = x.data.bones["Os 2"]`, `x` being its armature), `O.bone_limit()`, then `c = x.pose.bones["Os 2"].constraints["NK Butée"]; c.min_z = -.2; c.max_z = 1.5`, in radians |
| make poses follow a bone | two keyframes or more on the layer to correct, one per pose, at the frames where the bone has the matching angle, then `O.poses_os(cible="OS\nArmature name\nOs 2")`. `"ROT\nLayer name\n"` follows the rotation of a layer |
| make a drawn mask follow the video, touch up a cutout | in the window only: with the layer selected, `bpy.ops.nemo_kit.masque_suit("INVOKE_DEFAULT", sens="A")` (`A` to the end, `R` to the start, `AR` both) writes one path keyframe per frame once it is done. `roto_retouche` is painted with the mouse |
| animate the weight of a font | `bpy.ops.nemo_kit.axe(do="ADD", tag="wght")` on a text whose font is variable (or comes from Google Fonts with several weights), then keyframe `o["ak_axe_wght"]`; `wdth` for the width. Letter by letter: `bpy.ops.nemo_kit.animate_text(style="WEIGHT")` |
| stretch letters one way, with a trail | `O.animate_text(style="STRETCH")`; or, on a text animator, `t_ex` and `t_ey` (width and height of each letter, in %), `t_tire` (pixels), `t_tdir` (degrees) and `t_tfond` (fade of the trail, in %), from 0.8.8 on |
| type a text with a blinking cursor | `O.animate_text(style="CARET")`; the cursor alone: `O.fx_add(kind="frappe")`, whose `forme` is 0 bar, 1 underline, 2 block, from 0.8.8 on |
| zoom at a steady speed | the two selected scale keyframes, then `O.keys_zoom()`: the size is multiplied by the same amount on every frame, from 0.8.8 on |
| give grain to a gradient | on the Gradient effect, `gforce` (0 to 100), `gpoint` (size of the dots, in pixels) and `gtirage` (another draw), from 0.8.8 on |
| light 3D layers | select them, then `bpy.ops.nemo_kit.lumiere(genre="SPOT")` (`POINT`, `SUN`). `o["ak_intensite"]` on the light and `o["ak_ambiance"]` on a layer, in %, take keyframes. `bpy.ops.nemo_kit.eclaire(do="LIT")` lights the selected layers or not; `do="SHADOW"` says whether they cast a shadow |
| light with an environment image | `bpy.ops.nemo_kit.ambiance(nom="interior")` (`studio`, `city`, `courtyard`, `forest`, `sunrise`, `sunset`, `night`), or `filepath="/path/sky.hdr"`. It lights 3D models, not flat layers. On that layer, `o["ak_intensite"]` (in %) and `o["ak_ambiance_tour"]` (in degrees) take keyframes; `o.ak_ambiance_montre = True` shows the image behind the layers |
| blur what is far from the focus | `bpy.ops.nemo_kit.profondeur(do="HERE")` keeps the active layer sharp; `do="ON"`, `do="OFF"`. Strength: `camera.data.ak_flou`, in % of the comp's width. After `do="FREE"`, `camera["ak_nette"]`, in pixels, takes keyframes |
| use light proxies for heavy videos while working | with a window: `bpy.ops.nemo_kit.legeres(do="HEAVY")`; a smaller copy is made in the background and stands in for the video in the view. The saved project and exports keep the original. `do="CLEAR"` deletes them |
| make a text write itself, stroke by stroke | put the playhead where it starts, then `O.write_text()`: two keyframes on *Written up to*. `o["fx1_reperes"] = 2.0; o.update_tag()` also draws the numbered arrows, from 0.8.8 on |
| pick up the colors of a comp in a linked palette | `O.palette(do="COMP")`: the whole comp, drawings and placed comps included, or only what is selected. Next time, the same palette receives the new colors (from 0.8.8) |
| organize palettes, keep some for every project, exchange them | `O.palette_ranger(name="Sea", dossier="Film/Day")` files the open palette; `O.palette_garder(name="Sea", dossier="Client")` puts it in the shared library (one with the same name is replaced); `O.palette_prendre(chemin="Client/Sea.ase")` copies it into the project, `O.palette_suivre()` takes its new colors. Files: `O.palette_ecrire(filepath="/path/sea.ase", fin=".ase")`, with `tout=True` for all of them, and `O.palette_open(filepath=…)`. From 0.8.8 |
| turn the letters of a text in 3D, blur them, draw them at random | `O.animate_text(style="FLIP")`: also `DOOR`, `DEEP`, `SOFTIN`, `DECODE` and `COIN`, from 0.8.8 on |
| give texts the style of another one | with the model selected, `O.texte_style(do="COPY")`; then with the others selected, `O.texte_style(do="PASTE")` |
| fix the colors or dark edges of a media | `O.media_lu(espace="sRGB", alpha="NOIR")` on the active layer: `DIRECTE` (straight), `NOIR` (matted with black), `INVERSE` or `SANS` (none). Every layer that shows the file changes |
| split a video at every shot change, add motion blur to it | only in the window, with the layer selected: `O.coupe_plans("INVOKE_DEFAULT")`, or `O.ralenti("EXEC_DEFAULT", v=100, flou=180)`. The work goes on after the command; read `etat` again once it is done |
| cut out part of a drawing and move it | in 2D Animation mode, with the drawing layer active: `O.lasso_zone(points="100,80 400,80 250,300")`, in comp pixels (`plus=True` keeps what is already selected), then `O.lasso_fait(do="BOUGER", x=120, y=-40, angle=15, scale=80)`: also `DUPLIQUER`, `EFFACER`, `MIROIR_H`, `MIROIR_V`, `DEVANT`, `DERRIERE`, `CALQUE`. Nothing is cut before that second command |
| color all the drawings from one of them | color one drawing, put the playhead on it, line layer active, then `O.coloriage()`. With `sc.ak_coloriage.modele = D.objects["Sheet"]`, the colors come from another drawing layer, a color model sheet in one or several poses. `O.coloriage_voir(do="NEXT")` goes to the next drawing that has an area to check, `"GOOD"` accepts this drawing, `"ALL"` accepts them all |
| correct a drawing and carry the correction over to others | in 2D Animation mode, with the drawing to correct on screen: `bpy.ops.nemo_kit.correction(do="START")`, edit the strokes of that drawing, then `do="APPLY"` (`fondu=True`: fades with distance) or `do="STOP"`. With no cells selected, every key drawing of the layer gets it |
| write a superscript, a subscript, small caps | `O.letters_fine(do="SUP", first=5, last=5)`, `"SUB"` or `"CAPS"`: ranks start at 1, and without them the whole text changes. A second call removes it |
| bring two letters closer | `O.letters_gap(first=3, gap=-80)`: between the third and fourth letters, in thousandths of the text size |
| indent paragraphs | `O.paragraph(first=60, left=0, right=0, before=20)`, in pixels; all at zero removes them |
| read a data table in an expression | `O.import_footage(filepath="/path/prices.csv")`, then in an expression `footage("prices.csv").dataValue([0, 1])` (column, row), `.sourceData` or `.sourceText` |
| place a guide | `O.guide_edit("EXEC_DEFAULT", axis="x", unit="PC", percent=50, color=(1, .2, .2))`; `unit="PX"` with `px=` for pixels |
| change the image or the video of one placed copy | with the copy selected, `O.expose_image(num=1, filepath="/path/film.mp4")`, `num` being the number of the exposed control: `[(e.num, e.nom) for e in comp.ak_expose]` |
| set drawings by number, on the exposure sheet | in 2D Animation mode, with the drawing layer selected: `O.feuille_pose(image=12, fin=15, dessin="3")` shows drawing 3 from frame 12 to 15, counted from the start of the comp, and what followed comes back after it; without `fin`, the drawing holds until the next one. `dessin=""`: show nothing. An unknown number leaves an empty cell that waits for its drawing. `O.feuille_note(image=12, texte="Ah!")` writes in the margin, `O.feuille(do="RENUM")` renumbers. `O.feuille_xdts(do="SORT", filepath="/path/shot.xdts")` writes the sheet for other software, `do="ENTRE"` reads one. From the version after 0.8.9 |
| set up a background in perspective | in 2D Animation mode: `bpy.ops.nemo_kit.decor2d(do="ROOM")`, `"STREET"`, `"BUILD"` or `"OFF"`; `do="D_MAN"` adds a figure, `do="CALE"` shows the lines to place on a picture. `bpy.ops.nemo_kit.point_de_vue(do="O_OEIL")`, `"O_CONTRE"`, `"O_PLONGEE"` or `"O_DESSUS"` sets the camera angle (eye level, low, high, from above), and `scene.ak_regard.plongee`, `.tour` and `.penche` give it in degrees. It is a guide: it is not rendered, and only strokes drawn by hand in the window stick to it |
| frame a drawing larger than the picture | `scene.ak_flot.cadre = False`, `bpy.ops.nemo_kit.cadrage(do="SHOW")`, then `c = scene.ak_cadrage`: `c.feuille = "pano"` (`image`, `marge` for a margin, `haut` for a vertical move), `c.a` and `c.b`, the start and end frames: offset in pixels from the center, x then y downwards, and width in pixels. `do="C_FILM"` creates the filmed comp and opens it |

In `fx1_rayon`, `1` is the number of the effect on this layer and `rayon` the key of the setting. `etat` gives the numbers, `catalogue effets` gives the keys (`cle`). These names are French in every interface language, and do not change from one version to the next.

The looks of an underline: `fin` (thin), `simple`, `epais` (thick), `points` (dots), `tirets` (dashes), `vague` (wave), `surligne` (highlighter).

Modes: `NORMAL`, `MULTIPLY`, `SCREEN`, `OVERLAY`, `ADD`… `catalogue commandes set_mode` gives all 32.

**Commands act on the selected layers.** To go back to an older layer:

```python
for q in bpy.context.selected_objects: q.select_set(False)
o.select_set(True); bpy.context.view_layer.objects.active = o
```

## 4. Traps

- **The first frame is number 0** in a new comp. At 25 frames per second, one second falls on frame 25.
- **Colors are linear**, as everywhere in Blender, in `.jsx` scripts too. `(.1, .3, 1)` shows as a light blue, not as `#1A4DFF`. To start from a screen color, with `v` between 0 and 1: `v / 12.92` if `v <= .04045`, else `((v + .055) / 1.055) ** 2.4`.
- **Nemo Kit 0.8.5, first script.** If nothing has loaded the JavaScript engine yet, `bpy.ops.nemo_kit.script_run` can fail with `cannot unpack non-iterable bool object`. Call `js.available()` first; 0.8.6 no longer needs it. `nemo.py` already does.
- **Go to the frame before changing a layer that is already animated**: `scene.frame_set(25)`, then `o.ak_x = 1500`, then the keyframe. On such a layer, `ak_x` and the others set a keyframe on the current frame by themselves: otherwise the second value replaces the first and nothing moves.
- **A script that wants to write a file, run a command, export or save asks first**, in a window inside Blender. You answer, not the AI: tell it to wait and let you know. The question shows in the Motion workspace, on the right, **Scripts** tab: anywhere else, a message says that the script waits, and where to answer (0.8.5 said nothing). In code, `r.wait` says a question is waiting, while `r.err` and `r.log` stay empty. Without a window nobody can answer: export with `nemo.py rendre`, and save with `--vers`.
- **`{'FINISHED'}` does not prove that a `.jsx` worked.** Its error is only a warning. Read `r.err`, or use `nemo.py`.
- **The module name** is `bl_ext.user_default.nemo_kit` if you installed the kit from its `.zip`. The middle word changes if you put it in another extension repository.
- **A Google Fonts font is downloaded the first time**: this needs *Allow Online Access* in Preferences › System. You allow it, not the AI. After that the font works without a network. Without access, or if the name or style does not exist, `O.google_font` fails and says why, and the text keeps its font. Without `forme`, you get `Regular`.
- **Two layers cannot have the same name in a project**, even in two comps: the second becomes `Title.001`. Read `o.name` again after setting it.
- **Some commands wait for the mouse**: drawing with the pen, dragging a handle, choosing between shape and mask. They are of no use from here: the table gives ways to do the same.
- **Pre-composing changes names.** The original layers go into the new comp; the ones you see here are called `Card.001`, and keep that name when you undo it. Read `etat` again afterwards. It also gives the blending mode of each layer, its masks, and the comp that a placed comp shows (`compo_posee`).
- **An object of a 3D scene is not a layer.** It is the Blender object, in its own scene: no `ak_x`, no expression. Its position is in the units of the 3D scene, its rotation in radians, and the 3D scene shares the frame number of the comp. The intensity of a light and the focal length of a camera are animated on its data: `q.data.keyframe_insert("energy", frame=0)`, `"lens"`.
- **The look of a 3D object is an effect.** Its settings are properties of the object, `q["fx1_metal"]`, `q["fx1_brillance"]`, from 0 to 100, with the number of the effect after `fx`. They are animated with `q.keyframe_insert('["fx1_metal"]', frame=0)`. Its own material is not changed: the object wears a copy.
- **An export no longer replaces a file of the same name** when it goes through `O.export`: 0.8.6 writes next to it, as `film 2.mp4`.
- **Working with others stays in your hands.** It is off until you turn it on, and it opens your project to other people: do not let an AI turn it on, or let someone in. Lending your computer to someone else's renders is also decided by hand. When sharing is open and others lend theirs, `bpy.context.window_manager.ak_rendu_partage = True` before the export or the queue splits the frames between everyone.
- **A Linux server without a screen** cannot render with `blender -b` alone if it lacks what it needs to draw (`libEGL`). `xvfb-run -a blender -b …` works, slowly without a graphics card.
- **A project that comes from someone else**: do not add `-y` to the command. This option lets scripts hidden in the file run.

## What was tried

On 27 December 2026, on Linux and on a Mac, with Blender 5.3.1 and Nemo Kit 0.8.5:

- every order of `nemo.py`, both examples, export to MP4, ProRes and PNG;
- the Blender Lab server 1.0.3, without a window, and MCP for Blender 2.7.0, with a window: make a comp, layers, keyframes, an effect, an animated text, run a `.jsx`, read the state, render an image. A small program stood in for the AI.

On December 28, 2026, on Linux with Nemo Kit 0.8.6: `etat`, `image`, `rendre` on a name already taken, `nemo.masque`, blending modes, effect order, a path point, pre-composing and undoing it.

The same day, on 0.8.7 in preparation: duplicating an effect, flipping a layer, sliding it in time, adjusting a text, copying only an expression, preserving underlying transparency, and `etat` reporting it.

The same day, on Linux with 0.8.7 in preparation: `O.google_font`, without a window, with the real Google Fonts.

The same day, on Linux with 0.8.7 in preparation: show a 3D scene, animate one of its objects and a light, change its material, its opacity and its duration, see their keyframes in the timeline, render.

The same day, on Linux with 0.8.7 in preparation: sound fades, crossfade, and exporting the sound only.

On December 30, 2026, on Linux, for 0.9.0: cleaning a voice, shaping its tone, bringing the original back, without a window. Recording from a simulated microphone, with a window.

The same day, on Linux, for the same version: set the strength and the zone of an effect, an expression on a 3D object and a layer that follows it, a CSV table read by a text, correct an older comp, without a window.

On December 31, 2026, on Linux, for the same version: `nemo.montage` and `nemo.film` with an image, a trimmed video and a sound, without a window.

On January 1, 2027, on Linux: pausing the view and showing what goes past the frame, with a window.

Not yet: Windows, a real conversation with Claude Desktop or Claude Code (on the Mac, Claude Code connected to the server and went no further), export to H.265 and WebM.
