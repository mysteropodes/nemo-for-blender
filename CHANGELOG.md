# Changelog

## [Unreleased]

**New**
- **3D camera tracker** (Tracking panel): one button finds the camera of the shot. Click in the picture to place a text, a solid, a null or your own layer.
- **Cut Out Subject** (Layer menu): click a person or an object to remove the background over the whole video. Uses the model built into macOS 14 and later, or your own local SAM 2. Nothing is sent anywhere.
- **3D groups** (Layer menu): a folder turns in X, Y and Z and moves in depth as one block. The Roto tool can mask a whole folder.
- **Media pool** (Project panel): thumbnails or list, filter by kind, number of uses. Click a video to preview it, set in and out points, and place only that part.
- **Console** (`Shift+Space`): type a few letters to add an effect, a layer or a preset, or to run a command.
- **DaVinci Resolve shortcuts**, off by default, in the preferences.
- **Frame rate** shown in the comp while it plays: green when it holds, red when it drops.

**Fixed**
- The side columns kept an empty strip when their channel list was open.
- After `Esc`, tracking and stabilization could stop after one frame.
- In English, importing an SVG or AI file as a single picture failed.
- The Tracking panel could show an error for a video that had just become a matte.

## [0.8.1] - 2026-12-24, for Mac, Windows and Linux

One file for the three systems. Needs Blender 5.2 or later, and nothing else.

**New**
- **Linux** (64-bit Intel or AMD).
- **Guided tours**: 17 short lessons inside Blender, from the Help menu. They point at the real buttons and move on when you do the gesture.
- **Playback preview** (View menu, off by default): finished frames are kept and play back in real time, with a green bar above the timeline. Change a key and only the frames it touches are drawn again. Works in 2D Animation too.
- **Rotate from the corners** of the transform box, around the anchor point. `Shift` snaps every 45 degrees.
- **Fill and stroke swatches** in the toolbar, with swap, none and an eyedropper. Text colour is now in the Character panel.
- **Edit several layers at once** in the Properties panel.
- **Panels**: drag a panel by its title, even the comp or the timeline, into a window of its own and back. Saved layouts keep their sizes and their windows.
- **Timeline**: resize the columns, rename a layer right on its row, numbered markers from 0 to 9, scroll while you drag, slide the contents of a trimmed layer, and hover an icon to see a layer's parents or the layers it mattes.
- **Space** shows the hand in the view; press and release to play.
- **8 effects**: Shrink or Expand, Bezier Edge Warp, Color Lookup Table, Break into Pieces, Particles, Sound Spectrum, Sound Wave, Time Offset by Map.
- **Comps inside comps**: opacity and blur on the whole comp, its own camera and 3D, and three times faster while you adjust inside it.
- **2D drawing**: choose by hand which line becomes which, and bend the path each one takes.
- Folders take any label colour.

**Fixed**
- Replacing a matte with another one did nothing.
- The selection box could miss a row while the timeline scrolled.
- On Windows, a PSD stayed locked after its import.
- Opening a project made with Kease, on a machine without it, left an empty area.
- A long but correct expression could be refused on a slow computer.
- Time Offset by Map could turn a layer pink on some graphics cards. It now uses the same number of moments on every computer.
- A tooltip no longer covers the picture when the mouse rests on a selected layer.
- After changing the interface size, the side panels could stay empty.
- In Shapper, `Enter`, `Delete` and `Esc` went to Blender instead of the pin you had selected.
- Part of the text shown while trimming a layer stayed in French in the English interface.
- A script asking for a comp without its duration left an empty comp in the project.

**Known limits**
- On Windows, Blender can close by itself during a render when its own **Lock Interface** option is on. It is off by default, and Nemo Kit never turns it on.
- The playback preview does not run with a rotated view, the exposure, the channels or the checkerboard, nor for a comp placed through its own camera: the view is drawn as usual.
- In-betweens still struggle with a head that turns, or a character seen from the other side: pair those lines by hand.

## [0.8.0] - 2026-12-23, for Mac and Windows

One file for the two systems; Linux is being tested and comes next. Needs Blender 5.2 or later, and nothing else.

**New**
- **Windows.** Expressions and scripts run there too, and `Ctrl` stands in for `Cmd`, in the shortcuts and in every text.
- **Comps inside comps.** Drag a comp from the Project panel into another one. It opens in the timeline like a folder, or on its own, and its original follows every change made in either place. It has its own start time, and is cropped to its frame.
- **Export to SVG**: the current frame, the selected layers, an image sequence, or straight to the clipboard. What SVG cannot draw is exported as a picture, and the export says so.
- **22 effects**: Transform, Warp (15 styles), Mirror, Bend, Kaleidoscope, Black and White, Vibrance, gradient, iris, blocks and cards wipes, lightning, lens flare, hatching, cartoon, light rays and more. You also find them under the names you know.
- **Joystick and slider layers**, mapped to the keys you select. New controls for expressions: menu, 3D point, whole number, text, list, object and matrix.
- **Guide layers**: seen in the view, never in the render. Shy layers show it in their row.
- In the timeline, Transform, Effects and each effect fold and unfold.
- **2D drawing**: a floating bar with perspective, symmetry, a curved ruler, predictive strokes, a shadow, a grid and a view filter. It also draws on several frames at once.
- **In-betweens**: a new engine pairs the lines by how they touch each other. Colour follows the lines, and a line with no match is drawn in instead of fading.
- **Online help**, in English and French, from the Help menu: getting started, timeline, effects, expressions, shortcuts.
- Without Nemo Kit, blending modes now show in the view of plain Blender: close to the real ones, and exact once you allow the file to run its scripts.

**Fixed**
- Blender could close by itself when a render started from the window, or after a render with blending modes.
- With Blender in English, the Glow effect had no intensity. Projects saved with 0.7.0 are repaired when you open them.
- The selection frame follows a layer that moves through its keys, a parent or an expression.
- The Overlay blending mode has its right name in English.
- The position of a 3D layer is no longer cut off in the Properties panel.

**Known limits**
- In a comp placed in another, the camera, the lights and the background of the original are not carried over, and hand-drawn strokes are not cropped. At partial opacity, its overlapping layers show through each other.
- In-betweens still struggle with a head that turns, or a character seen from the other side: pair those lines by hand.

## [0.7.0] - 2026-12-23, for Mac

First public version, for Macs with Apple silicon. Needs Blender 5.2 or later, and nothing else.

**New since 0.6.0**
- Nemo Kit has its own layer timeline. AE Timeline is no longer needed. Projects made with it are carried over when you open them.
- Projects open without Nemo Kit: layers, folders, effects, expressions and animated texts play and render the same in plain Blender.
- 32 blending modes, for layers and folders. In Blender 5.2 they show in the render only; the view needs 5.3.
- An adjustment layer acts only on what is below it, and only inside its own folder. Older projects where it was not at the top change.
- Expression row in the timeline: JavaScript with colours, completion and pick whip. Its menu explains each word of the language and holds 25 ready-made expressions.
- Columns that you show or hide, key numbers, in and out points chosen and dragged together, a list that scrolls while you drag.
- Animated anchor point, snapping, several parents per layer with animated weights, animated layer order.
- Time remapping of folders. Trim the comp to the work area, lift and extract.
- 2D drawings as keys in the Motion tab, SVG in 2D drawings, and an easing curve under each in-between.
- Shapper: weights that follow the shape, a brush to paint them, bends that keep their volume.
- Rotate the view, tools grouped by family, panels that you move.
- Exact 23.976, 29.97 and 59.94 frame rates, drop frame, start timecode.
- The effects have their own names.

**Fixed**
- With motion blur on, a layer was half transparent on its first frame and left a ghost after its last one. Texts, counters and 2D drawings no longer mix two images on a key. A few frames of your older projects change.

## [0.6.0] - trial version, not published

Needed Blender 5.2 or later.

**Timeline and layers**
- Groups, stagger box for layers, stretch box for keys, ease handles on the keys.
- Folders are precomps, with their own transform, duration and effects.
- Graph editor inside the timeline, value and speed.
- Motion path with separate shape and speed, roving keys.
- Layer parenting in time.
- Time remapping, freeze, stretch and reverse for videos and image sequences.
- Per-layer motion blur, shy, auto-orient, coloured keys.
- Several track mattes per layer, from layers and folders, alpha or luma.
- Separate dimensions.

**Effects and text**
- About fifty effects, among them curves, echo, displacement map, corner pin and path operations.
- Text animators with range selectors, twelve ready-made animations.
- Stroke options, adjustable round corners, effects on the fill, the stroke or both.
- Animation presets, your own and the ones provided.

**Expressions and scripts** (Mac only)
- JavaScript expressions on any property, with a large editor and conversion to keys.
- Many After Effects `.jsx` scripts run, with their windows.
- Button bar, with import of your KBar toolbars.

**Drawing**
- 2D Animation mode: cell timeline, onion skin, automatic in-betweens, flowing mode, paint bucket with gap closing and gradients, Drawing Slider.
- Shapper, a pins rig with spring, gravity and wind.
- Edit lines on pen paths and hand-drawn strokes.

**Production**
- Import of `.ai`, `.svg` and `.psd` as an image or as a comp with its layers.
- Motion tracking and stabilisation.
- Audio layers, waveform, audio to keyframes.
- Render queue.

**Interface**
- After Effects shortcuts, optional.
- Updates from this repository, only when online access is allowed.
- One button creates the **Motion** workspace. Early trials called it “After”: a project made with one of them is renamed when you open it.
- Help › Send Feedback, straight from Blender or through GitHub. Record My Actions shows how a problem happens.
- English and French, following Blender's language.
- Detachable panels.
- Anchor point grid, transform reset, fill and stroke in Properties.
