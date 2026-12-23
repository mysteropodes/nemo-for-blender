# Changelog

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
