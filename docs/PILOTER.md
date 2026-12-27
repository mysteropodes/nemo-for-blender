# Drive Nemo Kit without the mouse

**English** · [Français](PILOTER.fr.md) · [Back to the README](../README.md)

A Nemo Kit project can be made, read and rendered from a terminal, or by an AI connected to Blender. The project needs nothing special: a comp is a Blender scene, a layer is an object, and every button of the kit is a Python command.

| You want to… | Use |
|---|---|
| make or render many projects without opening Blender | [the command line](#1-the-command-line) |
| watch an AI work in your open Blender | [MCP](#2-mcp) |
| know what to write, or what to give your AI to read | [the two languages](#3-what-to-write) and [the traps](#4-traps) |

Nemo Kit has no MCP server of its own. The ones that exist for Blender are enough: they run Python, and that is how the kit is reached.

## The simplest way: the Agent panel

Since 0.8.6, an AI can work in your project with nothing else to install. **Window › Agent** menu, in the Motion workspace:

1. Connect an AI:
   - **Continue with ChatGPT**: the ChatGPT page opens in the browser, you accept, and it is connected. The agent uses your Plus or Pro plan, with no key.
   - **Continue with OpenRouter**: the same, with one prepaid account that gives access to the AIs of every service, Claude included.
   - **Claude** or **Gemini**: the keys page opens, you create one, copy it, then **Paste the Key**. A Claude Max, Ultra or Team plan includes [a monthly credit](https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers) that works with these keys. To use a Pro plan, go through [MCP](#2-mcp).
   - **An AI on This Machine**: finds Ollama or LM Studio if they are running. Free, and nothing leaves your machine.
   - **Other Service…**: OpenAI and Mistral with a key, or the address of your own server.
2. Write what you want. You can attach images and videos, paste a copied image, or show the current frame of the comp.

The agent reads the project, adds and animates layers, adjusts effects and looks at the result. Each action is undone with **Edit › Undo**, and **Stop** cuts it off right away.

- **What is sent to the service**: your messages, what you attach, the names and texts of the layers, and the frames of the comp the agent looks at.
- **What the agent cannot do**: read or write a file, use the network, open a window, export, save, delete a comp it did not make.
- **The key, or the ChatGPT connection,** stays on your machine, in a separate file, never in a project. **Sign Out** erases it.
- **A video** reaches it as eight pictures, without its sound.
- **With Ollama or LM Studio**, you need a model that can use tools and read images. Give it a large context, 32,000 tokens or more: this is a setting of Ollama or LM Studio, not of Nemo Kit.

The rest of this guide is for driving Nemo Kit from outside, from a terminal or an AI you already have.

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
| `rendre film.mp4 --format MP4` | the whole comp. Formats: `MP4`, `H265`, `PRORES`, `WEBM`, `PNG`, `SOUND` |

`image` and `rendre` also take `--compo <name>`. Without it, they use the comp that is open in the project. `rendre` takes `--taille 25`, `50`, `75`, `100` or `200` (size in %), and `--duree WORK` for the work area only.

**The answer** is one line that starts with `NEMO`, followed by JSON. Blender prints its own messages around it. On an error, the program exits with a code other than 0, provided you wrote `--python-exit-code 1`.

**Your project is not overwritten**: only `script --vers` saves, where you say. `rendre` and `image` replace a file of the same name without asking.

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

The tool that matters for Nemo Kit is `execute_blender_code`. What the code answers goes in `result`, which must be a dictionary: `result = {"layers": 3}`, not a plain text. `render_viewport_to_path` renders the open comp and answers with the place of the file, in a temporary folder that Claude Code is not always allowed to read: ask it to render the image into its working folder instead.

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
| animate a text | `O.animate_text(style="UP", by="0", out="IN")` |
| add an effect | `O.fx_add(kind="glow")` |
| set an effect | `o["fx1_rayon"] = 90.0; o.update_tag()` |
| animate that setting | `o.keyframe_insert('["fx1_rayon"]', frame=0)` |
| write an expression | `O.expr_text(path="rotation_euler", text="wiggle(2, 10)")` |
| export | `O.export(filepath="/path/film.mp4", kind="MP4")` |

In `fx1_rayon`, `1` is the number of the effect on this layer and `rayon` the key of the setting. `etat` gives the numbers, `catalogue effets` gives the keys (`cle`). These names are French in every interface language, and do not change from one version to the next.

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
- **A script that wants to write a file, run a command, export or save asks first**, in a window inside Blender. You answer, not the AI: tell it to wait and let you know. The question shows in the Motion workspace, on the right, **Scripts** tab: anywhere else, the script waits and shows nothing. In code, `r.wait` says a question is waiting, while `r.err` and `r.log` stay empty. Without a window nobody can answer: export with `nemo.py rendre`, and save with `--vers`.
- **`{'FINISHED'}` does not prove that a `.jsx` worked.** Its error is only a warning. Read `r.err`, or use `nemo.py`.
- **Do not list every `ak_…` property of a layer**: there are hundreds and the answer overflows. Read the ones you need.
- **The module name** is `bl_ext.user_default.nemo_kit` if you installed the kit from its `.zip`. The middle word changes if you put it in another extension repository.
- **Two layers cannot have the same name in a project**, even in two comps: the second becomes `Title.001`. Read `o.name` again after setting it.
- **Some commands wait for the mouse**: drawing with the pen, dragging a handle. They are of no use from here.
- **A Linux server without a screen** cannot render with `blender -b` alone if it lacks what it needs to draw (`libEGL`). `xvfb-run -a blender -b …` works, slowly without a graphics card.
- **A project that comes from someone else**: do not add `-y` to the command. This option lets scripts hidden in the file run.

## What was tried

On 27 December 2026, on Linux and on a Mac, with Blender 5.3.1 and Nemo Kit 0.8.5:

- every order of `nemo.py`, both examples, export to MP4, ProRes and PNG;
- the Blender Lab server 1.0.3, without a window, and MCP for Blender 2.7.0, with a window: make a comp, layers, keyframes, an effect, an animated text, run a `.jsx`, read the state, render an image. A small program stood in for the AI;
- a real conversation with Claude Code on the Mac, through the Blender Lab server: from this guide, it made a comp with a title that arrives letter by letter on its own, then checked its images. When a script asked for a permission, it stopped and said so.

The Agent panel of 0.8.6 was tried with simulated answers, in the three ways services speak, and with a fake sign-in page for ChatGPT and OpenRouter. Not yet with a real AI.

Not yet: Windows, a real conversation with Claude Desktop, export to H.265, WebM and sound only.
