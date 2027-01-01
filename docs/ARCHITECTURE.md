# Architecture

The main modules, one line each. [Every file](MODULES.md) has its own page, written from the code. Each file in `nemo_kit/` starts with a longer explanation, in French.

## The idea

- A **comp** is a scene, a **layer** is an object, a **folder** is a collection with a hidden control object.
- What you animate is native: curves, nodes, constraints, drivers. A saved file plays and renders without Nemo Kit.
- The **timeline** is drawn over Blender's Dope Sheet. The rest of the kit talks to it through one module, `timeline.py` (`units.T()`).
- Settings of an effect are properties of the object, named `fx<number>_<setting>`. Nodes read them.
- Names stored in files stay French in every language, so that a project opens everywhere.

## Start here

| Module | Role |
|---|---|
| `__init__.py` | Loads the modules in order. The order matters: later ones get the clicks and keys first. |
| `comp.py` | The comp: a scene seen from above, 100 px = 1 unit, X/Y as in After Effects. |
| `units.py` | Values shown as in After Effects: pixels from the top left corner, %, turns and degrees. Gives access to the timeline (`T()`). |
| `langue.py` | French, English or Chinese interface. Replaces the texts when the modules load, from `en.json` or `zh.json`. A text missing in Chinese shows in English. |
| `net.py` | A small node builder used by all the effects. |
| `gfx.py` | Smooth 2D drawing (rounded rectangles, lines, triangles) in one call to the graphics card. |
| `style.py` | The interface colours. |
| `keymap.py` | All the shortcuts. |
| `shortcuts.py` | The After Effects shortcuts option, and the small commands that only existed as keys. |
| `ancien_nom.py` | Projects, settings and buttons made under the old names (After Kit, the “After” tab) keep working. |
| `updates.py` | Once a day, asks this repository for a newer version. Installs it on a click, or by itself if you chose so. |

## Interface

| Module | Role |
|---|---|
| `headers.py` | After Effects headers and toolbar while a comp is shown. |
| `menus.py` | The menus: File, Edit, Composition, Layer, Animation, View, Window, Help, and the right-click menu. |
| `panes.py` | The left and right columns: NLA editors reduced to their side panel. |
| `floating.py` | Panels that can be docked, floating or closed. |
| `ui.py` | Right-hand panels: Properties, Align, Text, New layer, Composition. |
| `project.py` | Project panel: comps, images, videos and sounds of the file. |
| `visionneuse.py` | Source viewer over the comp: play a media, set its in and out, place it. |
| `entree_sortie.py` | The in and out points of a video or an image sequence, and the layer cut to them. |
| `film.py` | Reads the frames of a video one by one, without touching the comp. Needs a window. |
| `viewer.py` | The bar under the comp: zoom, resolution, transparency, region of interest, channels, exposure, snapshot. |
| `rulers.py` | Rulers and guides. |
| `cage.py` | Selection box of drawing layers. |
| `finder.py` | Command search by After Effects name, in French or English. |
| `console.py` | What the command search opens over a comp: effects, layers, presets, tools and commands, typed and run from one box. |
| `console_tri.py` | Which commands answer what is typed, and in which order. No Blender in it. |
| `commands.py` | Small commands: tools, go to in point, nudge, duplicate, align. |
| `extras.py` | More small commands: next layer, solid settings, camera, save frame. |
| `comps.py` | Several comps at once: size, frame rate, length, copy, crop. |
| `feedback.py` | Help › Send Feedback: the panel, the relay that needs no account, the form in the browser. It holds no key. |
| `actions.py` | Record My Actions: commands, frames, settings and errors, without names, typed text or paths. Nothing is written to disk. |
| `depart.py` | First launch: adds the **Motion** workspace, from `after.blend`. |
| `theme.py` | The Nemo Kit look, and the way back to the previous one. |
| `docking.py` | Arrange the panels: move, tab, detach or hide them. Toolbar on the left, right or top. |
| `toolbar.py` | The toolbar by families: one button per family, which keeps the last tool. |
| `canvas.py` | Turn and flip the view of the comp. |
| `peek.py` | Where the panels are on screen. Reads Blender's memory, never writes. |
| `align.py` | Align panel. |
| `tc.py` | Exact frame rates, drop frame, start timecode. |

## Timeline

| Module | Role |
|---|---|
| `timeline.py` | The single entry point of the timeline for the rest of the kit. |
| `tl_data.py` | What the timeline knows of a layer: duration, rank, colour, shown properties, opacity, parent. |
| `tl_rows.py` | Where everything falls: scale, time, top bands, rows of layers and properties. |
| `skin.py` | Draws the timeline: columns, bars, keys. |
| `tl_dessin.py` | Shape of the keys, and a plain drawing if the main one fails. |
| `columns.py` | Show or hide columns. |
| `tl_gestes.py` | What the gestures share: magnet, selection rectangle, dragged values. |
| `tl_appui.py` | Where the mouse was really pressed. |
| `tl_bords.py` | In and out points: choose and drag several. |
| `tl_defile.py` | The list scrolls by itself while you drag. |
| `tl_keys.py` | Curves and keys: read, shift, reshape, copy. |
| `tl_ops.py` | Timeline commands: keys, layers, markers, work area. |
| `tl_ordre.py` | Up and down in the layer order. |
| `tl_vue.py` | A layer shows only from its in point to its out point. |
| `tl_natif.py` | When saving, writes what the timeline hides as native drivers, so that the file is right without the kit. |
| `standalone.py` | The same for texts that change over time. |
| `tl_reprise.py` | Carries over the projects made before 0.7. |
| `workarea.py` | Work area: trim, lift, extract. |
| `expr_field.py` | The expression row and its code. |
| `text_field.py` | A code field, without Blender. |
| `lignes_texte.py` | Breaks a text into lines, Chinese included. |
| `expr_complete.py` | What is offered while typing an expression. |
| `mouse.py` | Clicks, scrolling and right-click in the timeline and the comp. |
| `gestures.py` | Key box, layer box, influence, staggering. |
| `keybar.py` | Playback controls and key tools. |
| `keylabels.py` | Label colours on keys, stored in the key itself. |
| `arrange.py` | Spread, align or reverse layers and keys in time. |
| `graph.py` | Graph editor inside the timeline: what is shown. |
| `graph_edit.py` | Graph editor: the gestures. |
| `autokey.py` | Changing an animated property sets a key. |
| `tlinks.py` | Parenting in time. |
| `dims.py` | Separate dimensions. |
| `press.py` | Copy, cut and paste layers, folders and keys. |
| `kease.py` | Bridge to the Kease add-on. |

## Layers

| Module | Role |
|---|---|
| `layers.py` | Create layers. The timeline order drives the stacking order. |
| `footage.py` | Import images, videos, sequences and sounds. |
| `folders.py` | Layer folders: a Blender collection. |
| `precomp.py` | The folder as a precomp: transform, duration, effects. |
| `mattes.py` | Track mattes, from layers or folders. |
| `mattes_image.py` | What a matte is worth at each point, and how several combine: Add, Subtract, Intersect, Difference, None. |
| `mattes_lettres.py` | Animated texts under a matte: what each letter keeps (opacity, color, blur) once the matte has cut it again. |
| `mattes_texte.py` | An animated text used as a matte: how visible each of its letters is at each point. |
| `mattes_boite.py` | The box and the underline of a text, cut at the edge of the matte like its letters. |
| `mattes_halos.py` | The shadow and the glow of a layer used as a matte. |
| `nombres.py` | Writes a node computation as a formula. |
| `caches.py` | Reads the matte list of a layer. Drawn masks and mattes from other layers share it, as two groups multiplied together. |
| `masques.py` | Masks drawn on a layer. Each one is a matte whose shape belongs to that layer: hidden, parented to it, copied and deleted with it. |
| `masques_ui.py` | Masks: the list in Properties, their rows in the timeline, the outlines in the view. |
| `export_rive_masques.py` | Masks and mattes as Rive clipping shapes, and what Rive cannot say. |
| `blending.py` | The layer's material, its mode menu, and the three modes of older projects. |
| `blur.py` | Per-layer motion blur. |
| `switches.py` | Shy and auto-orient. |
| `remap.py` | Time of videos and sequences: remap, freeze, stretch, reverse. |
| `sound.py` | Audio layers, waveform, level in dB. |
| `sound_keys.py` | Convert audio to keyframes. |

## Drawing on the comp

| Module | Role |
|---|---|
| `tools.py` | The toolbar: each tool, with the mouse in the comp. |
| `pen.py` | The pen. |
| `reshape.py` | Edit lines, on a pen path or a drawing. |
| `shape_look.py` | Fill and stroke in Properties. |
| `pivot.py` | Anchor point grid and transform reset. |
| `trace.py` | Animated paths. |
| `traj.py` | Motion path: shape and speed kept separate. |
| `motion_path.py` | Motion path: drawing and mouse handling. |
| `follow.py` | Follow a path. |
| `puppet.py` | Puppet pins. |
| `rig.py` | Shapper: chains of pins that bend a layer. |
| `rig_math.py` | Shapper: the maths. Weights, two-bone arms, springs, wind. |
| `rig_tool.py` | Shapper: the mouse tool and the panel. |
| `connect.py` | Lines that follow layers. |
| `nuls_points.py` | Nulls on the points of a path: they pull them, or follow them. `nuls_points_ui.py` is the right-click menu in the comp. |

## Effects and text

| Module | Role |
|---|---|
| `fx.py` | The effect stack of a layer, and the table of all effects. |
| `fx_ui.py` | Effect controls, and Effects & Presets. |
| `fx_color.py` | Colour effects and image blur. |
| `fx_geo.py` | Stroke, shadow, glow, soft edges and distortions, as geometry nodes. |
| `fx_path.py` | Path operations: merge, round corners, offset, trim, zigzag. |
| `fx_comp.py` | The effects of an adjustment layer, in the compositor. |
| `fx_under.py` | Shadow, glow, stroke and repeat for a whole folder. |
| `fx_time.py` | Echo and posterize time. |
| `fx_points.py` | Effect points to drag in the view. |
| `fx_turn.py` | The Drawing Slider. |
| `curves.py` | The Curves effect. |
| `presets.py` | Animation presets. |
| `text_range.py` | Text animators and range selectors. |
| `text_anim.py` | The old text animator, kept so that projects made before 0.5 still open. |
| `source_text.py` | Source text that changes over time. |

## Expressions and scripts

| Module | Role |
|---|---|
| `js.py` | The Mac's JavaScript engine. |
| `exprs.py` | JavaScript expressions, computed for the whole comp and stored in native drivers. |
| `expr.py` | Native wiggle and loop, without JavaScript. |
| `expr_ui.py` | The large expression editor. |
| `links.py` | Pick whip between properties. |
| `scripts.py` | Runs After Effects scripts, each in its own thread. Asks before writing files or running commands. |
| `script_host.py` | What the scripts ask for, done on Blender comps. |
| `script_ui.py` | The scripts' windows and the script list. |
| `kbar.py` | The button bar. |

## 2D animation

| Module | Role |
|---|---|
| `anim2d.py` | 2D Animation mode, frame by frame. |
| `cells.py` | The timeline of cells. |
| `tween.py` | Automatic in-betweens and their settings. |
| `inbetween.py` | In-betweens: the drawing engine. |
| `pairing.py` | In-betweens: which stroke becomes which. |
| `paint.py` | Paint layers. |
| `bucket.py` | The paint bucket. |
| `fill2d.py` | Paint bucket: finds the closed area around a point. |
| `flow.py` | In-betweens: *Flowing* mode, through several drawings. |

## Tracking and output

| Module | Role |
|---|---|
| `track.py` | Motion tracking and stabilisation. |
| `track_math.py` | Tracking: the maths. |
| `camera_vue.py` | 3D camera tracker on screen: one button, the points over the video, click to place a layer in the scene. |
| `camera_solve.py` | Finds the shot, tracks its details, leaves out what moves on its own, and solves the camera. |
| `camera_monde.py` | From the solve to the comp: a still camera, and a null that carries the scene. |
| `camera_math.py` | The geometry behind it. No Blender in it. |
| `roto_auto.py` | Cut Out Subject: click a subject, its masks become the matte of the video. |
| `roto_moteur.py` | Sends the frames to a local model in another program and keeps the same subject from frame to frame. |
| `roto_vision.js` | Run by `osascript`: the subject model that comes with macOS. |
| `roto_sam2.py` | Run by the Python that the user chose: SAM 2. Never imported by Blender. |
| `export.py` | MP4, ProRes 4444 and PNG. |
| `web.py` | GIF and Lottie. |
| `renders.py` | The render queue. |

## The Tools tab

| Module | Role |
|---|---|
| `workshop.py` | The tab itself: its modules, their commands in the search and in the Window menu. |
| `bench.py` | What the tools share: the panel, the chosen layers, simple curves from frame-by-frame values. |
| `copies.py` | Copies in a grid, a line, a circle or along a path. |
| `explode.py` | Text into letters, words or lines, a shape into its contours, and back. |
| `names.py` | Rename and select many layers. Expressions follow the new names. |
| `palette.py` | Colour palettes linked to layers. |
| `physics.py` | 2D physics, written as light keys. |
| `poses.py` | Pose controller: keys become positions of a joystick or a slider. |
| `spring.py` | Overshoot, bounce, anticipation, stretch by speed, fewer keys. |

## Opening documents

| Module | Role |
|---|---|
| `documents.py` | `.ai`, `.psd` and `.svg`, as an image or as a comp with its layers. |
| `import_ai.py` | Reads an `.ai` saved with its PDF, or a PDF page. |
| `import_psd.py` | Reads `.psd` and `.psb`. |
| `import_svg.py` | Reads SVG. |
| `import_fla.py` | A `.fla`: one comp per scene and per used symbol, tweens as keys, frame-by-frame layers as drawings. |
| `fla_lu.py` | Opens the `.fla`: archive, scenes, symbols, layers, keyframes. No Blender in it. |
| `fla_formes.py` | Its shapes: edges joined into closed outlines, strokes, gradients, text. |
| `fla_temps.py` | Its time: poses, eases, motion guides, looping symbols. |
| `fla_images.py` | Its lossless images. |
| `modele3d.py` | A 3D model (`.glb`, `.gltf`, `.fbx`, `.obj`) as a layer: Blender's importer fills a collection that no scene shows, and the layer draws it through Geometry Nodes. Its materials sit in the layer's own slots, so effects, opacity and blend modes work as on any 3D object. |
| `modele3d_temps.py` | Its animation: one NLA track per clip, one of them unmuted, set to the layer's start, speed and loop. `modele3d_copie.py` gives a copy its own collection as soon as its time differs. |
| `modele3d_veille.py` | Keeps models and environment in step after a copy, a deletion or an undo, and before a render or a save. |
| `ambiance.py` | The environment image: an empty layer holds the settings, native nodes in the comp's world read them. Camera rays keep seeing the background color. |
| `shapes2d.py` | The vector document read by these modules, before it becomes layers. |
| `build2d.py` | From that document to layers. |
| `pdf.py` | PDF reader. |
| `glyphs.py` | Letter shapes embedded in a PDF. |
| `sysfonts.py` | Finds the font a document asks for on the computer. |
| `icc.py` | Document colours to sRGB. |
| `modes.py` | Adobe and web blend modes to those of Nemo Kit. |
| `pixels.py` | Writes PNG files and reads image sizes. |
| `convert.py` | Formats Blender cannot read, through macOS or ffmpeg. |
| `machine.py` | What differs between Mac, Windows and Linux: `Cmd` or `Ctrl`, folders, trash, ffmpeg. |

## JavaScript (`nemo_kit/js/`)

| File | Role |
|---|---|
| `expressions.js` | The After Effects expression language |
| `donnees.js` | `footage()` in expressions: data tables read from JSON and CSV |
| `dom.js` | After Effects as its scripts see it: project, comps, layers, properties, keys |
| `scriptui.js` | ScriptUI windows and buttons |
| `files.js` | ExtendScript: `$`, `File`, `Folder`, `system` |
| `quickjs.js` | On Windows and Linux: error messages worded as on a Mac |
| `operators.js` | Array maths such as `[10, 20] + [5, 5]` |
| `repair.js` | Fixes writings that ExtendScript accepts and JavaScript refuses |
| `acorn.js` | JavaScript parser, by others (see [THIRD_PARTY.md](../THIRD_PARTY.md)) |

## Around the extension

| File | Role |
|---|---|
| `construire.sh` | Builds the zip |
| `moteur/` | The JavaScript engine for Windows and Linux: QuickJS-ng, a small C interface, and `fabrique.py`, which compiles them into a wheel |
| `tests/partout.py` | Runs the tests on any system |
| `nemo_kit/after.blend` | The **Motion** workspace, added by `depart.py` |
| `disposition.py` | Builds the workspace from scratch and can save it as the startup file |
| `outils/nemo.py` | Nemo Kit from a terminal: state of a project, catalogue, `.jsx` scripts, renders. See [PILOTER.md](PILOTER.md) |
| `icones.py` | Draws the icons |
| `langues/` | English dictionary, and `anglais.py`, which writes `nemo_kit/en.json`. `autre.py` checks and writes any other language |
| `tests/` | See [CONTRIBUTING.md](../CONTRIBUTING.md) |

## Added in 0.7

| Module | Role |
|---|---|
| `anchor.py` | Animated anchor point. |
| `snap.py` | Snapping in the comp. |
| `multiparent.py` | Several parents per layer, each with its animated weight. |
| `index.py` | Animated layer order. |
| `folder_time.py` | Time remapping of a folder. |
| `text_path.py` | Text along a path. |
| `text_vertical.py`, `text_vertical_ui.py` | Vertical text: one letter per step, one column per line. The letters are placed before the animators and the boxes. |
| `fx_clip.py` | Copy an effect or a property. |
| `fx_more.py` | Copies effector, tube and rope, extrusion. |
| `fx_rope.py` | Gravity on a stroke. |
| `fx_rough.py` | Roughened edges. |
| `rig_zone.py` | Shapper weights measured inside the shape. |
| `rig_shape.py` | The shape at rest, cut into triangles, with its weights. |
| `rig_paint.py` | Paint the weights of a pin. |
| `tirer.py` | Dragging handles in a view. |
| `drawings.py` | 2D drawings as keys in the Motion tab. |
| `svg2d.py` | SVG, `.ai` and PDF as strokes and fills in a 2D drawing. |
| `ease_strip.py` | The easing curve of each 2D in-between, under its cells. |
| `ease_curve.py` | The points of that curve, without Blender. |
| `decor.py` | A 3D scene shown in a comp: the scene is instanced in front of the comp's camera, moved by the inverse of its own camera. `decor_pose.py` has the maths, `decor_lumiere.py` the lights and the sky, `decor_veille.py` keeps them in step. |
| `decor_objets.py` | The objects of that scene in the comp's timeline: which rows, which properties, where the keys live. The row edits the object itself, nothing is copied. `decor_liste.py` draws the rows and handles their clicks, `decor_vise.py` picks and drags an object in the picture. |
| `film_pile.py` | The layers of a comp filmed by its camera, cut into slices in the view: effects layers, blend modes and folders act where they do in the render. |
| `police_unie.py` | Joins the overlapping parts of the letters of a downloaded font. |
| `fusion.py` | Blending modes and adjustment layers: the stack is cut into slices, blended by the graphics card in the view and by the compositor in the render. |
| `fusion_modes.py` | The formula of each mode, once for both. |

## Added in 0.8

| Module | Role |
|---|---|
| `comp_layer.py` | A comp placed in another one, like a layer: its layers are reflections that follow the original, and the other way round. |
| `comp_ui.py` | The gestures for it: drag from the Project panel, open, go back, turn into a folder and back. |
| `export_svg.py` | SVG export: one group per layer and per folder, in the order of the stack. |
| `svg_read.py` | What the SVG export reads in Blender: gradients, and the geometry as the effects left it. |
| `svg_trace.py` | The outlines of the SVG export: writing, trimming, finding Bézier curves in a faceted outline. |
| `expr_words.py` | The words of the expression menu, and what each one does. |
| `flybar.py` | The floating drawing bar. It changes with the tool. |
| `fx_plus.py` | The effects added in 0.8. |
| `guides2d.py` | Guides for frame-by-frame drawing: perspective, symmetry, curved ruler, predictive strokes. |
| `strokes2d.py` | What the guides do to a finished stroke: mirror it, correct it, copy it to other drawings. |
| `perspective.py` | The arithmetic of a background in perspective: a box and the camera that sees it, from its vanishing points. |
| `perspective_vue.py` | The point of view on a perspective background, in numbers: the eye turns around the scene, for low and high angles and tilted frames. |
| `perspective_suit.py` | Strokes that stay on their wall: the face each one was drawn on, and the way back when the background changes. |
| `guides_vue.py` | Changing the point of view on a perspective background: the ready angles, the three settings and the eye handle. |
| `guides_decor.py` | The background in the view and in the floating bar: room, street, building, handles, figures, matching a picture. |
| `cadrage.py` | A sheet larger than the picture, its start and end frames, and the comp that films them. |
| `cadrage_ui.py` | The two frames in the view and in the floating bar. |
| `relations.py` | What the strokes of a drawing are to each other: which one touches which, where, and on which side. |
| `tint.py` | Colour follows the line: between two drawings, a fill stays attached to the strokes around it. |
| `sans_kit.py` | Blending modes in the view of a Blender without Nemo Kit, written into the project when you save. |
| `lecteur.py` | The small reader that `sans_kit.py` leaves in the project. |

## Added in 0.8.4

| Module | Role |
|---|---|
| `expr_sur.py` | The guard for driver expressions read back from a file: only numbers, known names, plain maths and the kit's own functions are computed. Everything else is refused, and a power, factorial, `comb` or `perm` too large for a decimal number stops at once with an error. |
| `comp_correction.py` | The button that brings a comp made with an older version up to date. Without it, the comp keeps its picture. |
| `expr_3d.py` | Expressions on the objects of the 3D scene: in which comp each one is computed, where its driver lives, and which properties it must leave alone. |
| `expr_places.py` | `toComp` and its neighbors: where a point of a layer falls in the comp, or where the camera of the 3D scene shows an object. |
| `expose.py` | Exposed settings of a comp: what each placed instance can set for itself. The list, the values and their units. Design: `REGLAGES_EXPOSES.md` (in French). |
| `expose_habit.py` | An instance wears its settings: written into its reflections, taken off before a layer goes back up to the original, put on again afterwards. |
| `expose_propose.py` | What the kit suggests exposing: texts, colours shared by several layers, still images. |
| `expose_variantes.py` | Named variants: a language, a colour, a client. |
| `expose_ops.py` | The commands and the right-click entry. |
| `expose_ui.py` | The “Exposed settings” panel. |
| `expose_police.py` | The font of a text, chosen for one instance. |
| `expose_calque.py`, `expose_choisir.py` | What a layer can expose, and choosing it by clicking in the image. |
| `liste_collee.py`, `expose_copies.py`, `expose_tableau.py` | A pasted list, the copies of a comp, and their table. |
| `modeles.py`, `modeles_ui.py` | “My templates”: comps kept outside the project, placed in any other one. |
| `precomp_choix.py` | “Pre-compose into a separate comp”: the window and its choices, the size and the time of the new comp. `convert` in `comp_layer.py` still does the conversion. |
| `precomp_attributs.py` | “Leave attributes here”: moves everything set or animated on a layer to the control of the nested comp, and points children, mattes, links and expressions at it. The key `ak_cp_boite` on that control holds the frame of the drawing, read by the effects that stay outside. |
| `unprecomp.py`, `unprecomp_ui.py` | “Undo Pre-compose”: the layers of a nested comp come back into the comp that holds it. A fixed place and a time offset are written into the layers, a movement goes to a null, and what separate layers cannot carry (`holds`) keeps an ordinary folder around them. |
| `vue_timeline.py` | The Nemo Kit timeline under a 3D view: a button in the view header opens it at the bottom of that view, the next click closes it and gives the room back. |
| `rive_options.py` | How a Rive layer plays: size, fit and alignment, background, loop, ViewModel instance, mouse. What is not set means “as in the file”, and an older layer keeps its images. |
| `rive_vignettes.py` | The artboards of a `.riv` as thumbnails, on import and from the panel. |
| `rive_calque.py`, `rive_volet.py` | The Rive layer and its panel: every input and ViewModel value is a control with keyframes, one line each, in groups. |
| `rive_moteur.py`, `rive_atelier.py` | Calls the player library (`moteur_rive/`, C++, built by the `systemes.yml` workflow for Mac, Linux and Windows) and computes the images in the background. `tests/lecteur_seul.py` tries it without Blender. |
| `rendu_2d.py`, `film_2d.py` | The export by the 2D engine (`moteur_2d/`, Rust, built by the `systemes.yml` workflow). A render engine registered for the time of the film draws an empty copy of the scene, so Blender still writes the file: same formats, sound and progress. Any refusal or failure, even mid-film, hands the whole film back to Blender. Comps without the mark `ak_finesse` stay on Blender. |
| `apercu_moteur.py`, `apercu_envoi.py` | The same engine for the preview kept in memory. `apercu_image.prend` asks it first and draws with Blender on `None`. Reading a comp can switch things off in the view, so it is open only inside `apercu_image.ailleurs`, for a run of frames; comps that are slow to open wait for the longer rest or for playback. The first opening leaves a witness file: found at the next start, it means the graphics card brought Blender down, and the preview stops using the engine until the setting is changed. |
| `lit_*.py`, `noeuds_2d.py`, `noeuds_ecran_2d.py`, `recettes_2d.py` | Read a comp for the engine: shapes once, then 64 bytes per layer and per frame. `refus_2d.py` says what the engine cannot draw; whatever is not recognized is refused. |
| `apercu_modele3d.py`, `modele3d_moteur.py`, `modele3d_pieces.py`, `modele3d_mailles.py`, `modele3d_matieres.py`, `modele3d_lumieres.py`, `modele3d_eclaires.py`, `moteur_3d.py` | Imported 3D models in the same preview, by our own 3D engine (`moteur_3d/`, Rust, built by the same workflow): one pass per slice between the flat 3D layers, with EEVEE's light formulas. Shapes, pictures and ambience are sent once, then only places, bones, lamps and camera. A flat layer lit by a lamp stays in the 2D engine, multiplied by a picture of the light it receives, shadows included. The model is evaluated in a working scene that shows its folder. Anything not recognized, and any failure, goes to Blender; the export always does. |
| `place_3d.py`, `tranches_3d.py` | A 3D scene in a comp: Blender draws it, cut in depth between the layers. Used by the trials only: the export leaves these comps to Blender. |
| `brosses_animation.py` | The settings of the animation pencils and inking pens. |
| `brosse_mines.py` | Pencil lead and rough ink textures, computed: they fade towards the edges of the stroke. Also cuts a stroke where the hand turns back. |
| `brosse_motifs.py` | The kit's own brush textures, computed: papers, chalk, bristles, chevrons, rope, chain… |
| `brosse_texture.py` | An image on the strokes of a drawing, repeated, stretched or stamped. The image is packed in the project and a second node group shows it; a drawing without texture keeps the display it had. |
| `brosses_images.py` | The “Texture” page of the brush workshop. |
| `jeu.py` | Drawing set: a folder of which one layer shows at a time, picked by an integer (the value of a “Menu” control, so keys, expressions and exposed settings already know it). Two simple native drivers per layer, on `hide_viewport` and `hide_render`, read that number; the timeline no longer writes these two itself for such a layer, it tells the driver what it wants (`ak_jeu_vue`, `ak_jeu_rendu`). |
| `jeu_dessin.py` | The same for a drawn layer: a driver sends the native Time Offset modifier to the frame of the wanted drawing. Also makes, undoes and changes a set. |
| `jeu_os.py` | The number follows a bone, two Shapper pins or the rotation of a layer: one driver reads the angle, another splits the range into equal parts. No margin against flicker at a boundary: a driver has no memory (see the header). |
| `jeu_vignettes.py`, `jeu_ui.py` | The thumbnails, painted at rest during idle time, and the “Drawing Set” panel. |
| `lecture_media.py` | “Frame Rate and Loop”: the rate of a video or an image sequence, and how many times it plays in a row. The reading itself stays in `temps_video.py`. |
| `groupes_3d.py` | 3D groups: a folder that turns and moves away as one block, and a mask drawn on a whole folder. |
| `ips.py` | Real frame rate and dropped frames while the comp plays, in the corner of the view. |
| `pelure_volet.py` | The “Onion skin” panel: one opacity bar per neighbouring drawing. The maths are in `pelure.py`. |
| `pelure_pleine.py` | Draws the onion skin ghosts, each at the height of its bar, behind the current drawing. |
