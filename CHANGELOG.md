# Changelog

## [0.9.0] - 2027-01-02, for Mac, Windows and Linux

This is the corrected 0.9.0. A first one came out on 2027-01-01 and was withdrawn a few hours later: install this one over it by hand, as both have the same number.

**New**
- **The Edit space**, next to Motion and 2D Animation: a sandbox without edges where your edits, images, videos and sounds lie side by side, with your notes. Open an edit full size to cut it, come back out, try another version next to it. Drag an arrow from one edit to the next, enclose them in an area, and the area becomes a film that follows the arrows, with a transition on each of them.
  In an open edit: trim, close the gaps, move a cut, slip, slide, stretch the speed, freeze a frame, in and out points, markers, J K L, volume and fades. Titles, transitions and backgrounds are dragged from the *Assets* panel, and the view shows the result before you drop them.
  Good to know: an edit is an ordinary comp and each clip one of its layers, so everything you do in Motion shows in Edit, and the other way around. A project opened without the kit renders the same film.
- **Several people in the same sandbox, live**: when you share a project in *Together*, everyone can lay down edits, cards, notes, areas and arrows at the same time. You see each person's mouse with their name, and a frame in their color around what they hold. Undo only undoes your own changes.
  Good to know: working together is still an option, off when you install the kit. It has been tried between several copies of Blender on one computer, not yet between two homes. An image already packed in the project, or an included sound, does not travel if you place it as a card while sharing.
- **Who is there, at the top right**: a round button with your initial, and one for each person working on the project with you, in their own color. Click it to open *Together*, where you share the project or join someone else's. A red dot says that someone is asking to come in.
- **A sound library** in Edit (*Sounds* button, or Shift+S): search, listen, mark your favorites, and drag a sound onto an edit. Fifty free sounds come with the kit, and you can add your own folders. Those fifty are computed by the kit's own code and given to the public domain: use them in any film.
- **Caps Lock pauses the view**: while the key is on, the comp keeps its current picture and nothing is computed again. Move, adjust and scrub on a heavy comp without waiting; the handles and the timeline stay live. A red line and a message say that the view is paused. The same command is in the *View* menu, for keyboards without that key, and the key can be turned off in the preferences.
  Good to know: the view wakes up while you draw, type a text or move points, and in a free 3D view. Renders and exports are never affected.
- **See beyond the frame**: *See Around the Comp*, the last button under the comp and now in the *View* menu, shows the layers that go past the edges, with their handles, at rest and during playback. The background stops at the frame, which stays easy to see. The button applies to every comp of the project.
  Good to know: blend modes and adjustment layers only act inside the frame. The render still stops at the frame.
- **Exposure sheet (X-sheet)**, in 2D Animation: the *X-Sheet* button above the cells. Frames go down, each drawing layer has its column, and each cell says which drawing it shows. Type a number and press Enter: that drawing appears there, and the next cell is ready. The same number in several places is the same drawing, so a correction shows everywhere. Select several cells to fill them at once, drag them to move them, drag the end of a line to hold a drawing for longer. X shows nothing, and a number that does not exist yet keeps its cell for the drawing to come. Drawings you replace go to the *Drawings* panel and come back when you type their number again. Next to the frames: the sound, and a column for notes.
  *Export the Sheet* and *Import a Sheet* exchange it with other animation software as .xdts: the numbers, their timing and the notes, not the drawings themselves.
  Good to know: the .xdts files follow a public description of the format; they have not been opened in another program yet.
- **Twenty new guided lessons**, in the Help menu, 58 in all: *From Sandbox to Film*, *Beyond the Frame*, *The Exposure Sheet*, *Color From One Drawing*, *A Cleaner Voice*, *Discs That Merge*, *An Effect, Just Here*, *A 3D Model in the Comp*, *Find Anything With the Keyboard*, *A Layer Inside Another*, *One Comp, Several Texts*, *A Text, Letter by Letter*, *An Expression*, *Draw a Path*, *A Gradient*, *A Pattern That Moves*, *One Effect on Everything*, *Ready-Made Animations*, *A Camera and Some Depth* and *Bend an Arm*. As always, they play in an example comp and leave your project as it was.
- **Tabs on the left of the panels**: *Window › Layout › Tabs on the Left* moves the tabs of the Nemo Kit panels to their left side, like Blender's Properties editor, with text or with icons. It applies to every project and to detached windows. The right side stays the default.
- **Expressions on the objects of a 3D scene**: Alt+click the stopwatch of an object, a light or a camera of the 3D scene shown in your comp, and type. Positions are in meters, rotations are three angles in degrees, scale is in %. `thisComp.layer("Cube")` finds the object from any layer, and `thisComp.layer("Cube").toComp([0, 0, 0])` gives the place where the camera of the scene shows it: a text or a shape can follow it, image after image.
  Good to know: a property that already has a Blender driver is left alone, and `toComp` says so when the object follows a constraint other than *Track To* or *Damped Track*.
- **Swap a video in a template**: an exposed image can now also be a video or an image sequence. Each placed copy plays its own file, at its own frame rate, starting at the same moment as the original, with its own sound. The time remapping, effects and keyframes of the template apply to it. A shorter video holds its last frame.
- **Kerning, superscript, subscript, small caps and paragraph indents** for texts, in the *Text* panel. Two letters can be brought closer or pushed apart on their own; a whole text or a few selected letters take a superscript in one click. A paragraph gets a first-line indent, left and right indents, and space before the next one.
- **Data tables in expressions**: import a JSON or CSV file, then read it with `footage("prices.csv").dataValue([0, 1])` or `footage("prices.json").sourceData`. The table is kept inside the project, and a renamed file is followed.
- **Files changed on disk reload by themselves**: an image, a video, a sound, an Illustrator, Photoshop or PDF document, or a data table saved in another program updates in the comp. It can be turned off in the preferences.
- **Guides in color and as a percentage**: right-click a guide to give it an exact place, in pixels or as a percentage of the comp, and its own color. A guide placed as a percentage keeps its place when the comp changes size.
- **Color the rest from one drawing**: in 2D Animation, color one drawing with the paint bucket, then click *From This Drawing* in Properties. All the others take its colors, even redrawn by hand, moved, turned or made of other strokes. A color model sheet on another layer works too, in one or several poses. The areas it is not sure of get an orange mark, and two arrows take you from one to the next. What you colored yourself is never touched.
- **A render shared between several computers**: when you work together on a project, the others can lend you their computer. In *Together*, they click *Lend My Computer for Renders*; on your side, check *Render with the computers lent* in the *Render* tab or in the export. Each computer renders its own frames, never the same one twice, and the movie is made on yours, with the sound. If someone leaves, the frames they gave stay and the others do the rest.
  Good to know: only the person who shares the project can start one. A project with a simulation, a Rive layer or a file over 1 GB still renders on your computer alone. Two different graphics cards may give slightly different colors.
- **Record your voice**: New › *Voice From Microphone…*. The comp plays while you talk, after a countdown, and the take becomes a sound layer in the right place. Space keeps it, Esc throws it away. Works with the microphone chosen in your system settings.
  Good to know: wear headphones if you want to hear the comp's sounds, or the microphone picks them up too. On a Mac, the system asks for permission the first time.
- **Clean a sound**: *Clean the Sound…*, in the Layer menu and in *Properties*. Removes hiss, fans and hum, takes out the rumble, and brings the voice to the right level for the web (-16 LUFS). The original file is never touched, and one arrow brings it back.
  Good to know: it is made for voices. On music, a held note can be taken for noise: turn the noise setting down.
- **Adjust a sound**: *Adjust the Sound…*, in the same places. A four-band equalizer, softer "s" sounds, a compressor and a reverb (room, hall, cathedral), with ready-made styles: clear voice, radio, telephone, on a stage, far away. *Listen* plays six seconds before you decide.
  Good to know: these settings are computed into a new sound file next to the project, so they have no keyframes. The project plays the same without the extension.
- **Strength and zone on every effect**: a new button in the header of each effect sets how strongly it acts, from 0 to 100 %, and where: an ellipse, a rectangle or one of the layer's drawn masks, with a soft edge, inverted or not. No need to duplicate the layer anymore. The zone is moved, stretched and turned with handles in the view, and everything can be keyframed. It works on images, videos, shapes, texts, adjustment layers and, for most effects, folders.
  Good to know: the button is absent where a partial effect has no meaning: path operators, repeaters, text animators and layers of the 3D scene. A drawn mask chosen as a zone stops cutting the layer; its eye brings the cut back. An effect that bends a shape takes an ellipse or a rectangle, not a drawn mask.
- **Twenty-five new effects**, on images, videos and adjustment layers, most of them on shapes and text too:
  - *Style*: *Rich Glow*, *Liquid Glass*, *Film Look*, *Liquid Merge*, *Neon*, *Lamp on a Drawing*, *Paper Cutout*, *Liquid Metal*, *Oil Paint*, *Hologram*, *Crumpled Paper*, *Pixel Sorting*.
  - *Blur and distortion*: *Lens Blur*, *Progressive Blur*, *Camera Shake*, *Magnifier*, *Ball*.
  - *Backgrounds*: *Ink Swirls*, *Light Leaks*, *Contour Lines*.
  - *Color and compositing*: *Leave One Color*, *Blend into Background*.
  - *Transitions*: *Page Turn*, *Ink Spread*, *Turn to Dust*.
  Good to know: *Liquid Merge*, *Liquid Glass*, *Magnifier* and *Ball* act on what is below when you put them on an adjustment layer. *Oil Paint*, *Paper Cutout*, *Turn to Dust* and *Ink Swirls* take longer to compute than the others.
- **Rain on Glass**, a new effect for an image, a video, or everything below an effects layer: standing drops that show the scene upside down, trickles that stop, start again and break into beads, a sheet of water, fog with wipe marks, and a blurred background. It follows the angle of the glass: upright like a side window, tilted like a windshield, pushed by the wind or by the speed of the car, or seen from the side. *Wiper Sweeps per Minute* adds a wiper that clears the drops.
- **Fire**, a new effect for shapes, texts and images: flames that curl, stretch and break up like real ones, because they are a real fluid simulation. Light a hearth on a torch or a candle, or burn the outline of a logo or a text. Move the layer and the fire trails behind it. Strength, height, swirl and wind can be animated; colors, glow, smoke and embers change at once.
  Good to know: the flames are calculated once for the whole comp, by themselves when the effect is added, while you keep working. Moving the layer differently or changing the strength or the wind asks for a new calculation: the panel says so. The images are kept next to the project, which plays the same without the extension. SVG exports the layer as an image; Rive and Lottie leave the fire out and say so.
- **Fractals**, a new family of seven effects for shapes, texts, images and videos:
  - *Mandelbrot and Julia*: ten formulas (Mandelbrot, Burning Ship, Tricorn, Celtic, Phoenix…), each with its map and its Julia shapes, a free power, six places to visit and six ways to color, one of which puts the layer's own image inside the fractal. Each zoom step doubles the size, so an animated zoom moves at a steady pace.
  - *Newton Fractal* and *Lyapunov Fractal*: lace between basins of color, and metallic shapes at the edge of chaos.
  - *Geometric Fractal*: Sierpinski triangle and carpet, Koch snowflake, a tree that sways, crosses, hexagons, any polygon. The number of steps can be animated without a jump.
  - *Circle Fractal*: bubbles, lace and nebula.
  - *3D Fractal*: Mandelbrot bulb and box, Menger sponge, pyramid, Julia in 3D, temple, lit and turning.
  - *Full Fractal Noise*: ten kinds of noise, every sub-detail setting, a perfect loop, and a blend with the layer. The *Clouds* effect stays as it was.
  Nine color palettes, or your own four colors. Everything is live, with keyframes, and a project opened without the kit renders the same.
  Good to know: zooming works down to about 2 to the power of 17 on Mandelbrot and Julia with a power of 2, and about 2 to the power of 12 on the others; beyond that the picture breaks into squares. *3D Fractal* and the *Very Fine* detail are heavy. These effects are not available on effects layers.
- **3D models in a comp**: drop a `.glb`, `.gltf`, `.fbx` or `.obj` file on the comp, or *Import*, *3D Model*. The model becomes a layer: move it, turn it, give it keyframes, an opacity, a blend mode, effects, one of the ready-made looks. If the file has animations, the *3D Model* panel picks one, sets its speed and makes it loop. The project keeps the model: no need to hold on to the file.
  Good to know: a model cannot take a matte or be one; pre-compose it first, then give the matte to that comp. In a comp that shows a 3D scene, import the model into that scene.
- **Environment image**: an image all around the comp lights the 3D models and shows in their reflections. Eight are ready to use (interior, studio, city, courtyard, forest, sunrise, sunset, night), or choose your own HDR or EXR. Its strength and rotation take keyframes, and *Show Image* puts it behind the layers. Flat layers keep their colors. A model that arrives in a comp without any light gets one by itself.
- **Much faster preview of 3D models**: the kit now has its own 3D engine for the frames kept in memory, when a comp holds imported models, lights or shadows between layers. 2D and 3D layers are drawn together, with the animations, soft shadows and reflections of the models. Nothing to choose: Blender takes over by itself for what the engine cannot draw.
  Good to know: exports are still computed by Blender, so an edge or a reflection may differ very slightly between the preview and the film. Glass, materials made of nodes, area lights, and effects or blend modes on a model go through Blender, which takes longer. On Macs with Apple silicon, Windows x64 and Linux x64.
- **Animated texts and paths are ready sooner** in the preview kept in memory, with the same picture.
- **Films made of placed comps are previewed by our engines too**: a comp that shows other comps, one after the other or on top of each other, no longer goes entirely through Blender. Only the comps visible at that moment are read, so a long film starts as quickly as a short one. A comp shown through its own camera, or holding a 3D model, is still drawn by Blender, for the time it is on screen only.
- **A comp shown through its own camera is kept apart in the preview**: change a title over it, move the background, or come back to the same moment, and its picture is used again instead of being filmed again.
- The preview of a comp with large materials or many effects starts several times sooner.

**Fixed**
- **Layers or 3D models missing from some frames**, in the preview and in fast exports, when a comp renews many large pictures from one frame to the next: the graphics card kept too many old ones. The same when many pictures of very different sizes come at once: the card then left one out without a word. The kit now foresees it and makes room first; when they cannot all fit, Blender draws the comp.
- **Working together**: a project you share no longer carries the names of your folders, and a shared render gives the work of a stuck computer to the others. The computer you lend keeps room on its disk.
- **Deleting a folder's control** in the view no longer fills the project with copies of it.
- Blender no longer closes by itself while you drag the playhead in a comp with adjustment layers or with a comp shown by its own camera.
- Fast exports: a repeated layer keeps its whole gradient on each copy, instead of one gradient stretched over all of them.
- Fast exports: layers no longer vanish when a comp holds more large pictures than the graphics card can take at once. Blender draws those comps.
- No more holes in the letters of a font opened from a file, where their strokes cross, once an effect or an animation draws them. For texts already in a project, the *Text* panel shows *Repair*.
- The green preview bar also fills when the comp shows another one through its own camera, and when a layer animated in another comp or outside its duration used to block it.
- The green preview bar no longer empties when you press play on a comp with effects or pictures: a warning that Blender adds while it plays was taken for a change. It also fills in longer runs when nobody touches the mouse.
- Large edits: the preview starts again much sooner after each gesture, because hidden materials are no longer read again for nothing.
- Large edits: dragging the playhead over the green bar shows the kept pictures at once, and the bar fills by itself as soon as the mouse rests, without having to play the comp first. The whole comp used to be read again after every click and mouse move.
- Play starts at once in large edits: what is left to check is read while it plays. Pausing with the button no longer starts the playback again. After opening a file, the green bar fills even while the mouse keeps moving: only a click or an edit stops it.
- A layer attached to a parent that grows or shrinks keeps its place in the stack: it depended on the frame the playhead was on, could pass in front of its neighbors, and made the green bar lose frames.
- Only one playhead in the timeline, the blue one: it now follows the preview while it plays and while you drag it, instead of staying behind a second green one.
- **A drawing layer made only of color fills**, with no line, no longer disappears when its comp is placed in another comp or filmed by its camera.
- **A duplicated text keeps its own color**: with a variable font or animated letters, a copy (duplicated, pasted, or in a duplicated comp) kept showing the color of the original, whatever color was chosen for it.
- **The playhead stops at the start of the comp**: Page Up, J, I and the numbered markers could take it to a negative timecode. To go there on purpose, check *Allow Negative Frames* in Blender's preferences, *Animation* section.
- **Project panel**: with an enlarged interface, at 129 % for example, the filters no longer cover the search field.
- **A guided lesson no longer stops by itself** when a panel is closed during the first seconds of a step.
- **The two guided lessons on 3D no longer stop with an error in Chinese.** *Reported by ROTO0504.*
- **A deleted adjustment layer** could leave a trace in the picture, such as a black band at the top, when the compositor runs on the processor.
- **Split Colors on an image**: the image turned white as soon as another effect was added or removed on the same layer.
- **Guided lessons on a large screen**: with an enlarged interface, the frame around the play button was a little too far to the right, and the one around a tool slid down to the next tool.
- **The shadow or the glow of a layer used as a matte** is now followed exactly: until now the matte took the whole rectangle around it.
  Good to know: this applies to the mattes you add from now on. Choose the same matte again in the menu to bring an older one up to date.
- **A shadow and a glow on the same layer** are now always drawn in the same order, the glow on top. Before, Blender put one or the other on top at random, so the same project could look a little different from one launch to the next. The same goes for several shadows: the last one in the list is on top.
- **No more holes in the letters of some Google Fonts**, such as Outfit, as soon as the text had an effect or was animated letter by letter. The kit now joins the parts of each letter when it downloads the font; the weight can still be set and animated.
  Good to know: a text already in a project keeps the font it has. Choose the font again in *Google Fonts…* to get the corrected one.
- **A comp filmed by its camera looks the same in the view and in the render**: an adjustment layer no longer acts on the layers above it, and blend modes and folders are now shown. This was a known limit of 0.8.9.
- **Three answers of expressions corrected**: `thisComp.bgColor` gives the real background, `gaussRandom` spreads as widely as it should, and the position of a layer read in another comp counts from the corner of that comp.
  Good to know: an expression already in a project keeps its result until you edit it.
- **Transparent exports are no longer darker along the edges** when the comp has a blend mode, and an adjustment layer that changes colors keeps the transparency of the layers below.
  Good to know: this applies to the comps you create from now on. A comp made with an earlier version keeps the picture it had, until you choose *Fix the Render of This Comp* in its settings; its adjustment layers then also start on the right frame in an export.
- **Cut, Copy, Paste and Duplicate are no longer greyed out while you type a text**, edit the points of a shape or draw. From the layer's menu, the top menus or the timeline, the command first ends what you were doing, keeps your letters, then acts on the layer. The same goes for *Copy as SVG*, pre-compose, folders, arrange, time and matte commands.
  Good to know: with the mouse over the view, Ctrl+C and Ctrl+V (Cmd on a Mac) still copy and paste letters while you type.
- **Splitting a layer while typing its text** lost the new letters in the second half: both halves now have them.
- **A glow, a shadow or a blur no longer changes strength at random in Blender 5.3**, and Blender no longer stops on some of them. Older projects are fixed when you open them, and look the same.
- **A project with expressions still opens when an antivirus has removed a file of the kit**: the values stay as they were, and the kit says what is missing.

## [0.8.9] - 2026-12-30, for Mac, Windows and Linux

**Fixed**
- **An animated text no longer disappears under a matte**: as soon as a text had a letter animator, a track matte or a drawn mask made it invisible in the view. Its letters now keep their opacity, color, blur and movement, and the matte cuts them cleanly. Projects made with an earlier version repair themselves when they are opened.
- **An animated text used as a matte shows what you see of it**: the opacity, color, blur and stretch of its letters now count, so a text that appears letter by letter reveals the layer below letter by letter. Until now every letter counted as fully visible.
- **The box and the underline of a text are cut cleanly by a matte**: they faded out along the edge instead of stopping there.
  Good to know: these two corrections apply to the mattes and masks you add from now on. The ones already in your projects keep the image they had; choose the same matte again in the menu and it is brought up to date.
- **SVG export**: a text with a box, an underline or a blur was missing from the file when it was under a matte.
- **A placed comp shows its adjustment layers in the view**: when the comp had a moving camera, lights or 3D, the effects of its adjustment layers only appeared in the render. Its half-transparent layers also looked solid in the view.
  Good to know: in the view, an adjustment layer of such a comp also acts on the layers above it. The render does not.
- **Blender 5.2 could crash** when you left a comp that holds one of these placed comps and came back to it.

## [0.8.8] - 2026-12-30, for Mac, Windows and Linux

**New**
- **Export an image sequence in more formats**: 8 or 16-bit PNG, 16 or 32-bit EXR, 16-bit TIFF and JPEG, in *Export as Image Sequence*. EXR keeps what is brighter than white, in linear colors, for grading and compositing.
- **See which keyframes you hold**: in the timeline, the line between two selected keyframes turns blue and thicker, then orange while you drag them.
- **Remove Black**, a new effect: smoke, fire, sparks or lens flares filmed on black become transparent, without a dark fringe. One setting for the strength, one for how much of the darkest tones goes away.
- **Cross Hatching** and **Chalk**, two new effects that redraw a layer by hand: an image, a video, a shape, a text, or everything below an effects layer. *Cross Hatching* lays fine wavy pen lines that cross as the tone darkens and bend with the shading. *Chalk* rubs pigment at an angle and lets the grain of the paper show. Both draw the outline and have their own ink and paper colors, angle, contrast and size. Set *Frames per Drawing* to 2 or 3 and the drawing is redone every so many frames, like hand-made animation; at 0 it holds still.
- **Copy the displayed frame**: in the same menu as *Save Frame…*, with or without the background, to paste it in a message or another program.
- **Project Fonts**, in the *Text* panel and the project menu: the fonts of the whole project and the missing ones, a search among the fonts of your computer, and one font replaced by another everywhere at once.
- **Animated Layers Only**, in the View menu: the timeline keeps the layers that have keyframes or an expression, and the folders that hold them. A lit diamond next to the playback buttons switches it off.
- **Bone limits** in Shapper: choose a bone, *Limit of Bone 2*, two angles. The fan around the bone shows how far it goes, and it stops there with the mouse as with keyframes.
- **Poses that follow a bone**: a layer gets its corrections by itself when a joint bends. One keyframe per pose on the layer to correct, then *Poses That Follow a Bone* and the bone: its angle goes from one pose to the next. Works with Shapper bones and pins, armatures, and the rotation of a layer.
  Good to know: it corrects layers (path, position, opacity, effects), not the points of a bent image.
- **A drawn mask follows the video**: *Follow the Video*, under the list of masks. The path gets one keyframe per frame, with position, rotation and scale. Correct it with the pen where it drifts, then run it again from there: what comes before does not move.
- **Touch up a cutout over several frames**: *Touch Up the Cutout*, in the Layer menu. Paint to keep, Alt to remove; the touch-up follows the subject on the frames around it. The old masks stay on disk, undo brings them back.
- **Keep working while it renders**: exports and the render queue now run in a second Blender, without a window, on a copy of your project. What you change afterwards does not go into the file. The progress shows above the comp and in the *Render* tab, with the time left and a button to stop. Start another export meanwhile: it waits for its turn. Closing Blender does not stop a render that has started.
  Good to know: it takes its share of memory and graphics card, so a heavy project slows both down. Turn off *Render in the background* in the *Render* tab to go back to the previous way. The GIF export and the versions sent to Kitsu still render in the open Blender.
- **Much faster exports**: a 2D engine made for the kit draws your comps on the graphics card, and Blender still writes the file, with the same formats and sound. It is chosen by itself for comps made since this version's exports, and Blender takes over the whole film when the comp holds something it cannot draw. Comps that show a 3D scene or use depth blur stay on Blender. *Renderer*, in the export settings: *Automatic*, *2D engine* or *Blender*.
- **Much faster preview**: for the same comps, the 2D engine also computes the frames kept in memory, so the first playback comes sooner and the preview shows the exported image. *Compute with the 2D engine*, in the preview settings, turns it off. On each comp the kit times both and keeps the faster one, the engine or Blender.
  Good to know: it works in background renders, at 100% size, on Macs with Apple silicon, Windows x64 and Linux x64. The 16 and 32-bit image sequences stay on Blender. So do comps with a 3D scene or depth of field, and layers with Cross Hatching or Chalk. Edges can differ by a hair from Blender's, and footage shown much smaller is a little sharper.
- **Lasso** in 2D Animation, in the toolbar or with L: surround part of a drawing, freehand or click by click, and only that part is taken. Strokes and fills are cut right at the edge of the lasso, the rest stays where it was. Drag it, rotate it, scale it, drag with Alt for a copy, press Delete to erase it; right-click for flipping, order, colors or a new layer. Shift adds to the selection. In the properties: strokes and fills together, or only one of them.
  Good to know: it works on the displayed drawing of one layer at a time, and nothing is cut until you do something with the selection.
- **Correct several drawings at once**: select cells in 2D Animation, *Correct Together*, then fix one drawing with your usual tools: eraser, points, sculpting, color, new strokes. *Apply to N Drawings* carries it over to the matching strokes of the others, turned and scaled with each pose. It can fade with distance, and inbetweens follow.
  Good to know: a color poured with the bucket is not carried over; the bucket has its own command for that.
- **Video proxies**: *Video Proxies › Create for All Heavy Videos*, in the Layer menu and the project menu. A lighter copy is made in the background and stands in for the video while you work, so scrubbing 4K footage stays smooth. Saved projects and exports always use the original.
- **Lights and shadows between 3D layers**: New › *Light* adds a spot, a bulb or a sun. The selected layers, or every 3D layer, are lit and cast shadows on each other, in the shape of the layer: text, cut-out image, drawing. At 100%, a layer facing the light shows its exact color, and *Ambient* says what stays visible in the shadows. *Intensity* and *Ambient* can be animated. The other layers keep their flat color.
- **Depth blur between 3D layers**: select the camera, *Depth Blur*. The layer in focus stays perfectly sharp, those in front and behind blur with distance, shadows and transparent edges included. *Focus on This Layer* follows a layer even when it moves; *Focus Distance* can be animated.
  Good to know: the view shows the blur as soon as you stop moving things. In a comp that uses blending modes or effect layers, the view stays sharp and the blur appears in the export. Pencil drawings and placed comps are not lit.
- **Variable fonts**: the *Variable Font* panel, in the *Text* tab, adjusts the axes of a text's font: weight, width, slant, optical size and any other the font has. Each axis is a slider with its stopwatch. A text animator can now carry *Weight* and *Width* too, so letters thicken one after the other while their neighbors make room; *Weight Wave* sets it up in one click. Works with a variable `.ttf` file, and with Google Fonts families that have several weights.
  Good to know: with Google Fonts, only the weight is adjustable. Fonts in the `.otf` variable format are not read yet. A text in a box keeps its line breaks while its letters widen.
- **A text that writes itself**: *Write the text*, in the *Text* tab. Each letter appears stroke by stroke, in the order a hand makes it, whatever the font. Two keyframes set the speed; letters, words or lines can overlap, and numbered arrows can show the stroke order. Change the text or its font and the writing follows.
  Good to know: for Chinese and Japanese the stroke order is approximate. The SVG export turns it into an image; the Lottie and Rive exports do not include it yet.
- **Letters in 3D, blurred or drawn at random**: a text animator can now carry *Rotation X*, *Rotation Y*, *Position Z*, *Blur* and *Random Letters*, letter by letter, word by word or line by line, with keyframes and expressions like the others. Six ready-made animations use them: *Flip Up*, *Swing Open*, *From the Depths*, *Focus In*, *Decode* and *Coin Spin*.
  Good to know: the letters turn in perspective inside their layer; a 3D camera that moves around the text sees a flat text. An outline added to the layer stays sharp around blurred letters.
- **Letters stretched one way, with a trail**: a text animator can now carry *Scale X*, *Scale Y* and *Stretch*. The first two widen or heighten each letter by itself; the third pulls it in one direction and leaves a trail behind it, which can fade. The ready-made animation *Stretches In* uses them.
- **Typing Cursor**, a new effect: a bar, an underline or a block follows the end of the text and blinks. *Typewriter with Cursor*, in the text animations, types the text with the cursor lit, then lets it blink.
- **Steady Zoom**: select two scale keyframes, then *Steady Zoom* in *Arrange keys* or in the search. The size is multiplied by the same amount on every frame, so a big zoom no longer rushes at the start and crawls at the end. The easing you chose is kept, and the curves of a very enlarged text or path stay round.
- **Grain in a gradient**: the Gradient effect has a *Grain* setting, which turns the blend into dots, from fine to coarse, denser on one side than on the other. In the SVG export, such a layer becomes an image.
- **Gradient on a 3D object**: its look can glide from its color to a second one: top to bottom, left to right, front to back or toward the edges. It works with every look, from matte to cartoon, and can be animated.
- **Show a comp on a 3D object**: *Show a Comp…*, in the *Properties* of the object. A text, a screen or a logo made in a comp appears on the front of the object, wrapped around it, on its UV map or as a reflection, and the look of the object stays.
  Good to know: the comp is drawn once, as images next to the project. When you change it, tick *Redraw Its Frames* to update every object that shows it. The previous frames stay on the disk, for undo; *Delete Unused Slow Motions* lists them when you want the space back.
- **Motion blur added to footage**: *Add Motion Blur to Footage*, in the time menu of the layer. The kit finds what moves in the picture and blurs only that, as if the shutter had stayed open longer: 180° like in cinema, 360° for more. Also available in *Smooth Slow Motion*. The original footage comes back with *Frames: From the video*.
  Good to know: the frames are written next to the project, like those of a slow motion.
- **Footage color and transparency**: *Footage Color and Transparency…*, in the Layer menu. Choose the color space the file was saved in, and how its transparency reads: straight, matted with black (dark edges go away), inverted, or none. Every layer that shows the file changes, effects included.
- **Split at every shot change**: one command, in the Layer menu, finds the cuts of an edited video and splits the layer at each of them. A dissolve or a fade is not a cut: nothing is split there.
- **Copy and paste a text's style**: in the Edit menu, font, size, spacing, variable font settings, color and outline go from one text to the others. Their words, alignment and animation stay.
- **Palettes in folders, and a library for every project**: in the *Palette* panel, put your palettes in folders, and folders in folders. The new *Library* tab keeps the ones you want in all your projects: one click copies a palette into the open project, and *Update from Library* brings its new colors to the linked layers. *Save to a File…* writes `.ase`, `.gpl`, `.css` or `.txt`, one palette or all of them; an `.ase` with several groups opens as several palettes.
  Good to know: a project keeps its own copy of its palettes, so it stays whole on a computer without the library. The library is made of ordinary folders and `.ase` files you can copy or share.
- **Pick Up Comp Colors sees everything**: it now also reads the colors of your 2D drawings (lines, fills, both ends of a gradient) and links them: change a swatch and every drawing of the layer follows, inbetweens included. Select a placed comp or a folder to pick up only what it holds. Pick up again, with the round arrow next to the palette's name, and the same palette receives the new colors instead of a second one being made.
  Good to know: a stroke painted with several colors is left out, and a stroke drawn later is linked the next time you pick up.
- **Snap keyframes to the current time**: a new button above the timeline, next to the other keyframe tools. Select keyframes on one or more layers and click: the first one of each layer comes to the playhead, the others follow. Click again and each property snaps too. With Shift the last keyframe lands there instead; with Alt everything moves as one block.
- **Reverse the motion**: the button beside it plays the selected keyframes backwards, easing included, so an entrance becomes an exit and the layer that came last leaves first. With Alt, each layer is reversed in place. Both are also in *Arrange Keyframes*, by right-clicking a keyframe, where *Reverse the order in time* is now called *Reverse Each Property Separately*.
- **An exit from the entrance**: select the keyframes of an entrance and click the new button: they are copied backwards from the playhead, easing included, and the entrance stays as it is. The last layer in is the first out; with Alt, the first in leaves first. With Shift the exit ends at the playhead. If the playhead is still inside the entrance, the exit is placed at the end of the layers.
- **Stagger keyframes with the mouse**: click the button, move the mouse and each layer starts a little after the previous one. O changes the order (top to bottom, bottom to top, from the center, from the edges, random), the wheel bends the spacing, a click keeps it and Esc puts everything back. With a single layer, its properties are staggered.
- **Paste only the easing, or only the values**: copy keyframes, select others and click. They take the same acceleration, scaled to their own length and distance, even on another property; with Alt they take the values and keep their easing. All three are also in the right-click menu of a keyframe.
- **Import a `.fla`**: File › *Import*, or drop the file on the comp. Each scene becomes a comp, and so does each symbol in use, placed wherever it was, with its position, scale, rotation, opacity and timing. They are all put in one folder of the Project panel, and the first scene opens.
  - Tweens become ordinary keys, with their eases, their turns and their motion guides. A looping symbol, one that plays once or one that holds a frame does the same here.
  - A layer with a single drawing becomes shapes you can edit with the Pen. A layer drawn frame by frame becomes a drawing layer, one drawing per keyframe; shape tweens are filled in.
  - Masks, folders, hidden layers, blending modes, blurs, drop shadows, gradients, images and text come along. Guide layers are there too: you see them in the comp, never in the render.
  - A shot made of a single frame is held for five seconds, so you can animate it.
  Left out, and said so: sounds, scripts, embedded videos, symbol tints, glows and bevels. Art brushes and patterned strokes become plain strokes. A motion tween with an editable path keeps its first pose. Files saved before 2010 must first be saved again by their own application.
- **A background in perspective to draw in**: in 2D Animation, *Perspective* in the floating bar now offers a room, a street or a building. Drag its corners, the horizon or the vanishing points. Your strokes run toward the vanishing points and stay on their wall: change the background and the drawing follows, filled colors and inbetweens included. *Point of View* gives a low angle, a high angle, a view from above or a tilted frame in one click, and the round white handle on the left turns around the scene; the drawing follows there too. *Add a Figure* gives the scale, and *Match a Picture* fits the background to a photo placed below.
  Good to know: hold Shift to draw freehand. The background is a guide: it is not in the export. Strokes drawn before the background, on a locked layer, or away from its walls stay where they are.
- **Camera frames for boards and layouts**: the *Camera Frames* button of the floating bar makes the sheet larger than the picture (margin, pan, vertical move) and shows a start frame and an end frame, with safe zones and thirds. *Create the Shot* opens a comp where the camera goes from one to the other, with ordinary keyframes you can edit.
- **Eight new guided lessons**, in the Help menu: *An Entrance, Then Its Exit*, *Light Your Layers*, *A Text That Writes Itself*, *Type a text on screen*, *One Palette for the Whole Film*, *A Perspective Background*, *Framing a Large Drawing* and *Cut and move with the lasso*.

**Changed**
- **Renders much faster**: a comp without lights no longer computes 3D shadows nobody sees. The picture is the same to the last bit, in renders and in the preview, and old projects benefit too.
- **Edges: Automatic, Fast or Fine**, in the export options and the render queue. In new comps, *Automatic* computes a flat picture 16 times instead of 64 to smooth its edges, and keeps 64 with motion blur, depth of field, lights or 3D objects. Older projects render as before; choose *Fast* to speed them up.

**Fixed**
- **Blend modes in a render or an export**: a layer that was off at the playhead when the render started, because it begins later or was already over, stayed missing from the whole film.
- **Blender could crash when quitting** after showing or playing a comp with blend modes, or in the middle of a preview. The pictures kept for the view are now given back before it closes.
- In a project saved by an earlier version, an effect setting added since then now works right away, and so does its stopwatch.
- In a new expression, a layer's `active` follows its duration at each frame, whatever the playhead position, and a comp name that does not exist is reported instead of reading a layer of the open comp. Expressions already in your projects keep their result.
- **The playback preview survives closing the project.** Its frames are also kept on disk: reopen the project and they come back without computing anything. A frame that would look different is never reused: another setting, another file, another version of the kit or of Blender. It cleans up by itself: a tenth of the disk at most (50 GB), the oldest frames leave first, those unused for a month too, and 10 GB always stay free. A note stored on the comp, such as the size of the last export, no longer empties it. Size, folder and an off switch are next to *Preview in Memory*.
- The memory of the preview is now chosen from your machine instead of 1 GB; type a number to set it yourself.
- Playing text layers while they are selected is faster: the panels measured the text eleven times per frame.
- The first playback of a heavy comp no longer follows the speed of the comp played before it: it goes fast from its first frames.
- In an export, an effects layer that starts or ends during the film now acts exactly from its first to its last frame; it was one frame late. Comps made before this version keep their picture.
- Two effects were both called Swirl in English: the one for 3D objects is now Eddies. Expressions that call it Swirl still work.
- A text animator added by a .jsx script now moves the letters: its properties were written, but not switched on.
- A .jsx script that writes a setting the layer does not show, such as the threshold of a glow on a shape, no longer stops: the setting is listed in the script's notes.
- A text made by a .jsx script now has the size and tracking the script asks for, whatever the font: Arial came out about 25% too small. Texts already in your projects do not move.
- A text made by a .jsx script now sits with its first line on the layer's position, as the script expects: it came out half a capital letter too low.
- A .jsx script finds an installed font by its name (such as ArialMT) even if no layer uses it yet.
- Every frame of an exported ProRes now says its colors (Rec. 709), not only the file: some players showed wrong tints.
- In a render, the opacity or an effect setting driven by an expression no longer shows, now and then, the value of the frame before when an expression also moves the layer.
- The same goes for the view and its preview: a value driven by an expression is always the one of its frame.
- Sending colored strokes to a drawing that had no stroke color no longer turns its other strokes white.
- **Brightness and Contrast** on an effects layer now does what it does on a layer: it counted a hundred times too little.
- The shadow of a layer or a folder turned in 3D stays behind it: depending on the angle, it covered the layers.
  In your existing projects, these two effects keep their picture as it was. To get the right one, remove the effect and add it again.
- **Stroke without a fill in a placed comp**: the stroke took the color of the layer instead of its own. In an existing project, turn the stroke off and on in the original comp.
- **Stroke made of small crossing paths**: some small drawings, such as the bars of a window, were filled in completely.
- **Selection frame**: when a layer is also in another comp, its frame and handles could stay at an old place after you moved in time, until you selected the layer again.
- **Import of dense drawings** (`.svg`, `.ai`): a shape made of thousands of points could come in with its inside and outside swapped.

## [0.8.7] - 2026-12-28, for Mac, Windows and Linux

**New**
- **Animate each object of your 3D scene from the comp**: unfold the 3D scene in the timeline, and its objects are there, each on its own row. Position, Rotation, Scale, the intensity of a light, the focal length of a camera: same stopwatch, same keys, same graph and same shortcuts as a layer. The row edits the object of the 3D scene itself, so the keys it already had show too.
- Children sit under their parent and collections stay folders, everything folded at first. The search field finds an object wherever it is, and U on the 3D scene shows only what moves.
- **Select and move an object in the picture**: a click takes the whole group, a double-click goes one step down, Cmd or Ctrl+click takes the exact object. Drag what is selected, or pull its red, green or blue arrow to follow one axis; hold Shift to slide it at the same height, on the ground. A set you have not selected stays put.
  Good to know: positions are in the units of the 3D scene, the 3D scene shares the frame number of the comp, and an object takes no expression and no blending mode.
- **Change the material of a 3D object in one click**: select it, and the *Properties* panel shows twelve looks as pictures, from matte to chrome, gold, glass, neon or cartoon, then a few plain settings: color, shine, metal, transparency, light. One stopwatch animates them all, and one look glides into the next. On a group, everything it holds follows. The object's own material is never touched: *Back to Its Original Material* brings it back.
- **Materials made in Blender, from the comp**: *Project Materials*, under the pictures, puts one of them on the object with all its nodes. The button next to it opens those nodes in a separate window, and the comp follows what you change.
- **Opacity, start and end of a 3D object**: its opacity is animated like the one of a layer, and a group passes it on. Drag the ends of its bar in the timeline, or the bar itself, to choose when it shows.
- **Effects on a 3D object**: Rim Light, Dissolve, Twist, Swirl and Burst, plus the color effects of the layers.
  Good to know: a blur, a glow or a shadow works on the whole picture of the 3D scene, so it goes on the 3D scene's layer, not on one object. A look put over a material made in Blender keeps its color, its image and its relief only.
- **Google Fonts, without installing anything**: *Google Fonts…*, under the font in the *Text* panel, lists more than 1,900 families. Search by name, filter by kind, click a name and the selected texts take it right away in the view; pick a style, then *Keep*, or *Cancel* to go back. It also works on several texts at once and on the letters you are editing. The font is stored in the project: it opens and renders on any computer, without Nemo Kit and offline.
  Good to know: a font is downloaded from Google the first time you click it, then kept on your computer. This needs *Allow Online Access* in Blender's preferences; without it, the fonts already downloaded still work. Fonts newer than the list shipped with this version do not show. From a script or an AI, one command does the same: see the [guide](docs/PILOTER.md). The guided lesson on texts has a step for it.
- **Underline a text**: in the *Text* tab, *Underline this text*. The stroke keeps clear of the letters that go below the line (g, j, p, q, y), follows the text when you change it, and draws itself in one click. Seven looks: thin, solid, thick, dots, dashes, wave, highlighter. While typing, it goes under the selected words only.
  Good to know: it does not follow a text on a path or a vertical text; SVG export makes it an image; Lottie and Rive exports leave it out.
- **Drag an effect or a preset onto a layer**, in the comp or in the timeline: the aimed layer lights up. Dropped on a selected layer, it goes to all the selected ones; dropped in the void, nothing happens, and Esc cancels. A plain click does what it did before.
- **Alt+drag footage from the Project panel onto a layer** replaces its footage and keeps its size, its keyframes and its effects. Image sequences are not covered yet.
- **Duplicate an effect or a mask**: with an effect or a mask selected, Cmd+D duplicates it alone, right after the original, with its settings, keyframes and expressions. Delete removes the selected mask, not its layer.
- **Eye, solo and lock on several layers at once**: one click acts on all the selected layers. Alt+click solo shows this layer alone.
- **Flip horizontally or vertically**, in the Transform menu: the keyframes follow, so the motion is mirrored too.
- **Select a layer under another one**: right-click in the comp, *Select a Layer Here* lists what is under the mouse. The next right-click on it acts on the layer you chose, not on the one that covers it.
- **Slide layers in time with the keyboard**: Alt+Page Up and Page Down, by ten frames with Shift; Alt+Home and Alt+End bring them to the start or the end of the comp.
- **Select more keyframes**: the previous ones, the following ones, or those with the same value, by right-clicking a keyframe.
- **Preserve underlying transparency**: the layer only shows where there is already a picture under it, with any blending mode, on a layer or a folder. In the Layer menu and in the properties; the Mode column then shows *T*. SVG and Rive exports ignore it and say so.
- **Adjust a text with the keyboard, while you type it**: Cmd+Shift+Up and Down for the size, by ten pixels with Alt, on the selected letters or on the whole text; Alt+arrows for tracking and leading; Cmd+Shift+L, C and R to align. Cmd+Shift+comma and period change the size of a selected text layer.
- **Copy Expression Only**, by right-clicking a property or in the expression field: pasted elsewhere, it leaves the value and the keyframes of the layer.
- **Reveal in Project**, in the Layer menu: selects the footage or the comp of the layer in the Project panel, opening its folders.
- **Fade a sound in or out**: select a layer with sound, and two dots appear at the top of its bar in the timeline. Drag them, and the fade is drawn on the waveform. Or type the two lengths under *Level* in the properties, or right-click the layer, *Sound Fade*. *Crossfade* goes from one selected sound to the next where they overlap, and extends them if they only touch. The fades follow the layer when you move, trim or split it, and still play without the add-on.
- **Panel tabs as icons**: *Window › Layout › Tabs as Icons* turns the text of the tabs on the sides into recognizable icons, so they all fit on screen. Rest the mouse on an icon to read its name. Text stays the default.  
  Good to know: this is a Blender setting, so it also applies to the sidebars of the other editors, where a tab without an icon shows its first letters.
- **Close comp tabs**: right-click a tab above the timeline to close it, close the others, close those to its right, or close them all. Nothing is deleted: the comp stays in the project, and opening it again brings its tab back. The timeline always shows one comp, so the last tab stays.
- **Several keyframes in one drag**: press the diamond of a property and drag over the diamonds of the others. If the first one adds a keyframe, they all do; if it removes one, they all do. One undo takes it all back.
- **Paste keyframes from several layers onto other layers**: copy keyframes from two layers, select two others, paste. The first copied layer goes to the first selected one, the second to the second, from top to bottom in the timeline, and the gaps between keyframes are kept. More layers selected than copied: it starts over from the first. Fewer: the last copied ones are left out, and Nemo Kit says so. Drawings, masks, key colors and other comps work too.
  With only the original layers selected, or none, the keyframes return to them as before.
- Six guided lessons, *Copy a Movement*, *Underline words*, *Quick Moves*, *Effects: Quick Moves* and the two on animating a 3D object and changing its material, and one more step in the lessons on texts, on blending modes and on the letters of the timeline.

**Changed**
- **Clean blurs**: on text and shapes, *Blur*, *Glow*, *Shadow* and the feather of *Mask* are now true soft blurs, without the small steps and creases that showed on curves, above all in 4K. On images and videos, *Blur*, *Motion Streak* and *Zoom and Spin Blur* no longer leave grain. A color erased before the blur now melts with the rest. Under a fine blur, a gradient keeps the frame of its layer instead of stretching.
  - Your projects do not change: an effect already in place keeps its look. A new *Quality* list on the effect switches it from *Previous* to *Fine*; effects you add start on *Fine*.
  - A fine blur takes a little longer to compute while its radius or its text is animated. The view uses a lighter version than the final render.
  Known limit: on an image, a blur followed by an effect that reads the picture elsewhere (raised edges, inside shadow, pixelate, tiles, distortions…) keeps the previous blur, with its grain. Put the blur last to get the fine one.
- **Two files to download**: the main one, for Macs, Linux and most Windows PCs, no longer holds the JavaScript engine of Windows ARM, which Windows Defender took for a virus on one PC, very likely by mistake. Windows PCs with an ARM processor have their own file, and [the installation guide](docs/INSTALL.md#windows-pcs-with-an-arm-processor) explains the alert. Updates choose the right one.
- **Editable SVG export** now also names a font that is stored in the project when its file is not on the computer.

**Fixed**
- **The play buttons no longer disappear when many comps are open**: the tabs keep to their own space, the open comp always shows its tab, and a *+14* button lists the ones that do not fit.
- **Updating on Windows** failed when the Nemo Kit look was on: Blender kept the font of the kit open, so the old version stayed while the kit said the new one was installed. The font and the engines are now read from a copy, and the kit checks the version that is really there.
  Going from 0.8.6 or older to 0.8.7 on Windows still goes through the old code: first click *Previous appearance* in the preferences of Nemo Kit, update, then put the look back.
- **Shortcuts with the mouse on a field or a button of a panel**: Blender kept K, I, Alt+I, Cmd+D and Cmd+Shift+C for itself there. K did nothing, and Cmd+D could tie a color to a driver instead of duplicating the layer. They now act on the comp, as they do from the empty part of the panel. I and Alt+I still set and remove the keyframe of a field that Blender can animate, such as the *Fill* color.
- **Guided lessons on a Full HD screen**: the setting to change could sit below the edge of the panel. The panel now scrolls to it.
- **Memory with many comps**: the small picture of each comp in the *Project* panel kept everything Blender needs to draw a whole view. With nine comps, that was more than 7 GB for nothing.
- **Exporting the sound only** ignored the keyframes of the sound level: the whole file came out at one single level. It now follows them, as the preview and the video exports already did. An old project with an animated level therefore gives a different sound file, the one you hear in the comp.
- **Expressions and scripts**: linking Y to a layer no longer removes the link of X. Choosing wiggle or loopOut in the menu works on a property that already has an expression or a link. `comp("B")` reads comp B, `timeToTimecode` follows the rate it is given, compact code such as `return-x` and curly quotes inside a text are read correctly. Scripts that create, duplicate, pre-compose, rename or unparent act on the right comp and leave the layers in place.
- **Parents, nulls and paths**: removing or deleting a parent no longer makes its children jump. Nulls keep their own points when you add or remove some, and move only once with their folder. Arrow keys push a layer once when its parent is also selected.
- **Time**: typing the value of a keyframe, setting a keyframe and separating dimensions happen at the right time in a stretched, shifted or reversed comp. *Trim Comp* takes placed comps into account. Layers brought from a project at another frame rate keep their speed. Esc fully undoes a gesture on a motion path.
- **Time remapping and final render**: in a placed comp whose time is remapped, an animated path or text keeps its own time in the final render, as in the view, when a layer uses a blending mode or an effect that works on the whole picture. It took the frame of the parent comp. Projects made with an earlier version that were in this case now render as the view shows them; the others do not change. Changing the time no longer adds a keyframe to an animated text.
- **Layers and comps**: *Composition Settings* keeps the render engine and the colors. In a duplicated folder, effects and nulls aim at the copies. *Fit* and *Center* hold on an animated layer. Erasing a duplicated image leaves the original alone. The interface no longer slows down with a thousand objects.
- **Effects and presets**: a preset keeps the curves, the *Acts on* setting and the chosen item of a list. *Reset* gives back the real starting settings. A new effect no longer takes the palette link of the one you deleted. Setting each corner on its own keeps the animated rounding.
- **2D animation and rig**: a dot made with a tapered brush is visible, a new brush no longer replaces one of the same name, drawing out of the camera view no longer empties the held drawing, and inserting frames keeps *Drawing from Slider* right. Renaming a rigged layer keeps its nulls. Points of an image mesh retouched by hand stay when you change *Expand*. *Clear Inbetweens* clears all of them.
- **SVG and PDF import**: a transparent group whose shapes overlap comes in as a folder that fades as a whole. Symbols show only where they are used, small PDF images no longer swap their content, gradient stencils and patterns with gradient strokes come in, and large files open much faster.
- **Images and tracking**: the first picture of a sequence can also be imported alone, and *Image Sequence* on a file without a number imports it as an image. A tracking point no longer slows the view on a long video. A missing video is said in words.
- **Render queue**: clearing finished items or renaming the comp during a render no longer blocks the next ones, and an export asked while Blender is rendering is refused instead of being marked as done. *Save Image* keeps the color depth.
- **Brushes**: the settings you changed on a brush stay when you open another project or close Blender.
- **And also**: both ends of a stroke can be deleted, a line between layers follows an animated anchor point, a panel in its own tab keeps its name, Esc puts everything back with the camera and puppet tools, and layer names no longer appear in the recorded actions of a bug report.
  Good to know: an older project keeps its picture. Expressions written before this version, and path keyframes set before it, are still computed the way they were; the corrected results apply as soon as you edit the expression or set the keyframe again.

## [0.8.6] - 2026-12-28, for Mac, Windows and Linux

**New**
- **Working together, as an option**: the *Together* panel, also in the Window menu, opens your project to people you invite. Copy an invitation *to edit* or *to comment* and send it; the project opens on their side. You see each other's mouse and selection, changes arrive as they are made, and undo only undoes your own. If two people change the same layer at once, both versions are kept. Nothing goes through a server: the computers talk to each other directly, encrypted, and nothing starts before you click.
- **Off when you install it, with its risks told first**: turn it on in the *Together* panel or in the add-on's preferences. Until then nothing of it is loaded and nothing listens. An invitation is not enough to come in: you see the person's name and a four-digit number, which must match the one on their screen, then you let them in or refuse. Refusing or sending someone away makes the old invitation useless.
  Good to know: everyone needs the same version of Blender and Nemo Kit. It works on the same network, and over the Internet when your router allows it; it has been tried on Mac, Windows and Linux, but not yet between two homes over the Internet. Scripts, code and paths to other files are removed from what arrives, but no program can promise that a trapped file will never use a flaw in Blender itself. Only invite, and only join, people you trust: everyone you let in receives a copy of the whole project. Files over 1 GB, Rive sources and changes made inside a 3D scene do not travel.
- **Drive Nemo Kit from a terminal, or with an AI**: a [guide](docs/PILOTER.md) and a small tool, `outils/nemo.py`, to read a project, run a script and render without opening a window, or to let an AI work in your open Blender through an MCP server made for Blender.
- **Shape or Mask, with the Pen and the shape tools**: with a layer selected, two buttons at the top of the comp say what you draw, a shape on its own layer or a mask on the selected layer. It works on shapes, solids, text, images and folders. Until you choose, the tools do what they did before: a mask on an image, a shape elsewhere. Changing your mind in the middle of a path finishes that path. Double-clicking a shape tool puts a mask at the size of the layer.
- **Edit a path with the mouse**: double-click a shape in the comp, with the Selection tool, and the points of its path appear. Drag a point, a handle or an edge; Shift+click or a box selects several points, Alt+click turns a corner into a curve and back, Delete removes the selected points, the arrow keys move them by a pixel. If the path is animated, a key is set. Click outside the shape, or press Esc or V, to go back to the layer. Double-clicking used to switch to the Pen, where a click beside the path added a point.
- **Undo Pre-compose**: right-click a comp placed in another one, and its layers come back into the open comp, in the same place, at the same time and with the same picture. Also in the search, and with Cmd+Shift+G. The original comp stays in the project.
  - If the nested comp moves, turns in 3D or has a parent, a null takes over and the layers follow it.
  - If it has effects, an opacity, a matte, a blend mode or another speed, its layers stay in a folder that keeps them, and the kit says why. Ungroup that folder to take them out without it.
  - Layers are no longer cut by the frame of the nested comp.
- **Blending modes show in the comp while you go through the list**: open the Mode list, and the mode under the mouse shows right away in the view, with the mouse, the arrow keys or the wheel. Nothing is written until you click. Leave the list or press Esc, and the comp is as before. It works from the Mode column, the Mode field of the properties and the Layer menu, on one or several layers and on folders.
  Known limits: Blender 5.3 or later only, in the main view, not in the extra viewers; a layer whose mode was set before version 0.8 changes on click, as before.
- **Reorder effects by dragging**: in the effects panel, take an effect by its title and drop it above or below the others. A blue line shows where it goes, the panel scrolls at its edges, Esc cancels. With several effects selected (Shift+click), they move together. *Move Up* and *Move Down* are still in the menu of each effect.
- **Four new guided lessons**, in the Help menu: a comp inside a comp, editing a path, shape or mask, blending modes. The lesson on effects also shows how to reorder them. During a lesson, Esc first closes the path you are editing instead of quitting the lesson.

**Changed**
- **Dragging the playhead uses the playback preview.** Over the frames under the green bar, the view shows the kept picture at once instead of computing it again. A green playhead with its time follows the mouse, the blue one marks where you started, and Esc goes back there. The extra viewers that show the open comp through its camera follow along. Frames that are not kept yet are computed as before. With Blender's *Audio Scrubbing* on, or the onion skin showing, the drag stays Blender's own.
  Known limit: while you drag over the kept frames, a viewer that shows another comp, or this one in a 3D view or with its transparency, catches up when you let go.
- The time shown above the timeline and under the comp now runs while the preview plays.
- **An extra viewer goes in its own window in one click**: the *Detach* button at the top right of the viewer. *Attach back*, in the same place, returns it to the main window. In a narrow viewer, only the icon shows.
- In the Layer menu, *Blending Mode…* opens the list on its own instead of a submenu.

**Fixed**
- **Export and render**: a movie or an image sequence of the same name is no longer overwritten without a word. The settings of the comp come back after a render, even if you save or undo meanwhile. A folder that cannot be written is said, and the render counts as failed.
- **Collect files**: two sequences with the same file names no longer erase each other, retouched pictures and the images of Rive layers come along.
- **Lottie export**: reversed folders, drawings used several times, solo layers, placed comps and folders opened on their own play at the right time.
- **Physics**: adding a fall keeps the keys from before it, and removing it gives back all the keys and modifiers.
- **Layers on a path**: a layer you put on an open path with straight segments now faces you right up to the two ends, instead of disappearing there. Layers already on a path keep their picture.
- **2D drawing**: leaving the strokes of one drawing alone, or sending them to another layer, no longer touches the linked drawings.
- **Multi Parent in a placed comp**: a layer with several parents, or one that follows its parent only in part, now stays in place when you scale, move or turn the comp it is in. Comps already placed keep their picture: change that layer, or place the comp again, to get it right.
- **After an export**, the selection frame and its handles no longer stay beside the layer when you open another comp.
- **Stroke with a blur**: on a blurred layer, the stroke came and went from one picture to the next, in the view as in the render. It now always stays sharp on top. In an existing project, turn one of the effects of the layer off and on to get the fix; the comps this one is placed in follow.
- **Comps**: changing the length, the frame or the frame rate of a comp keeps the comps, cameras and drawings it holds in place.
- **Expressions**: a layer that redefines a name of the language no longer breaks the expressions of the others, and an infinite value is refused with a message. Converting an expression on the rotation of a 3D layer keeps the keys of the two other axes.
- A color table pasted after an undo or in another project no longer risks closing Blender. Two layers that follow each other no longer run away. Opening a project no longer moves its layers into the folder left open. Mouse controls keep their keys when you change the language.
- Without a window, the first `.jsx` script no longer stops with an error.

**Security**
- Before a script writes a file, runs a command, opens an application or saves the project, the permission question is now asked by Nemo Kit itself. All earlier versions are concerned.
- A script that renders to a file, or that starts a menu command reaching outside the open comp, now asks too. Scripts can no longer write in the folders of Blender and of Nemo Kit.
- Outside the Motion workspace, a message now says that a script waits for an answer, and where.
- Permissions given with *Always for this script* start from zero: Nemo Kit asks you once more for each script. If the script changes, it asks again.

## [0.8.5] - 2026-12-27, for Mac, Windows and Linux

**New**
- **Your 3D scene inside the comp**: click + next to a 3D scene in the Project panel, or *View in Motion* in the 3D view. The scene shows in the Motion viewer through its own camera, with its lights, sky, depth of field and colors, and the picture is the one the scene renders on its own. Its objects hide the layers placed behind them: text goes behind a character with no matte. One number, *Layer Depth*, moves the layers in front of or behind things; *Just Behind the Subject* finds it for you.
- In the timeline it is a layer: drag its start and its end, hide it, or right-click it to replace it with another 3D scene. The new one keeps the bar and the layers attached to it. Outside its bar, or when hidden, the comp shows its own background.
- **Colors of the layers**: when the 3D scene uses Blender's AgX colors, the layers change color too, and white turns gray. The kit says so when the scene comes in. In the 3D Scene panel, *Colors*, *From the Comp* keeps the exact layer colors.
- Nothing is copied: edit the 3D scene, add an object or a light, and the comp follows. A layer whose parent is the 3D scene stays in the set when the camera moves.
- Blending modes and adjustment layers work with it, in the view and in the render.
- **Comments on the image**: open the *Comments* panel from the Window menu, click the picture to leave a remark at that frame, or draw on it. Remarks show as numbered marks on the image and on the timeline, can be answered, ticked and erased, and are kept in the project. They never appear in a render.
- **Import from Figma, by link**: copy the link of a frame in Figma, paste it in the comp (or File › *Import from Figma*), and its shapes, texts, images, masks, shadows and folders arrive as layers you can animate. A link to a whole file lists its frames: tick the ones you want, each becomes a comp. Transparent colors look as they do in Figma. The first time, Nemo Kit asks for a Figma access key: it stays on your computer, never in a project. A `figma.json` you already downloaded works too, with no key and no Internet.
  Several shadows on one layer become one. Left out, and said so: inner shadows, background blur, image adjustments, tables and connectors.
- **Smooth slow motion**: right-click a video, Time, *Smooth Slow Motion…*. The missing frames are created between the real ones by following the movement, or blended. They are kept as a picture sequence next to the project, so it renders without Nemo Kit. With time remapping, the video follows its keyframes: slower, stopped or backwards.
- **Delete Unused Slow Motions…**, in the Project panel menu: each new setting writes a new picture folder. This lists the ones the project no longer reads, with their size, and only erases those you tick.
- **Sound that slows down with the picture**, keeping its pitch or getting deeper like a tape. It is stored in the project. Projects made before keep their sound silent at other speeds, as they were.
- **21 more text animations**, by family, in the Text panel and in the presets: big entrances (Zoom from close, Whirl in, Roll in, Gather, Unfold, Center to edges, Edges to center, Out of blur, Movie title), bounces (Bounce, Spring, Elastic, Swing, Stamp), passing through (Passing pulse, Pirouette, Karaoke, Neon, Glitch) and endless (Endless wave, Float). By letter, word or line; entrances and bounces also play in reverse to make the text leave.
- **18 effects**, each with its animated thumbnail:
  - Color: *Channel Blender* (each channel mixed from all three) and *Color Cycle* (five colors that follow the light of the picture and turn).
  - Print and screens: *Print Dots* (one ink, image colors, or four inks), *Dithered Pixels*, *Picture in Characters*, *Old TV Screen* and *Video Tape*.
  - Movement: *Broken Signal*, *Split Colors*, *Water Rings*, *Boiling Line* (a drawing redrawn a few times per second), *Stretched Pixels* and *Ribbed Glass*.
  - Pictures from nothing: *Cells*, *Action Lines*, *Flying Stars* and *Liquid Gradient*.
  - Transition: *Burning Paper*.

  The ones that move do so on their own, with a speed you can set to zero, and an evolution you can animate. *Several come from the Nemo app.*
- **Nulls on path points**: right-click a point of a path in the comp and add a null on it, on the points you selected, or on the whole path. The nulls control the points, or follow them. They also follow animated paths and shapes bent by Shapper.
- **A null along a path**: one command puts a null on the path, and its position from start to end, offset and orientation are in Effect controls, ready to animate.
- **Choose in the image**: hover over a layer, click it, tick what each copy of the comp can change. A number marks the layers that already have some.
- **Table of copies**: every copy of a comp in one table, one row per copy, one column per exposed setting. Paste a list from a spreadsheet, or open a CSV file, and the copies are filled and placed.
- **My templates**: keep a comp with its exposed settings and place it in any other project with one click, from the Templates tab.
- **Exposed font**: a copy can have its own font, apart from its words.
- **17 brushes for drawn animation**, in two new families. *Animation pencils*: animation, rough, clean-up, construction, multi-line sketch, mechanical, 6B, 4H, side of the lead, colored, wax crayon and charcoal stick. *Inking*: G-pen, round nib, nib on rough paper, brush pen and fineliner. The paper shows through, the edges are grainy, and pressing harder darkens the line.
- **Eight pencil and ink textures** for your own brushes, on the Texture page of the brush studio.
- Pencil strokes darken where they cross, instead of cutting a white gap in the stroke below.
- **Animated duplicator**, an effect for shapes, text, images and drawn layers: copies in a line, a grid, circles, a spiral, a sunflower, along a path or inside a shape. Two keyframes bring them in one after the other, a wave moves them with no keyframe at all, up to four drawings can alternate, and the copies can repeat the motion of the layer with a delay. Presets set everything in one click. The Repeater stays as it was.
- **The duplicator in 3D**: a sphere, a helix, a grid with depth, a tunnel, a 3D path or the surface of a 3D object. Copies turn in X, Y and Z, can always face the camera and fade with distance, and the whole set can spin with no keyframe.
- **Playback of a placed comp**: once, loop, back and forth, reverse or a single frame, with its speed, its first and last frames and an offset. In Properties. A comp that loops, runs backwards or changes speed plays without its sound.
- **Pie**, an effect for shapes: gauges, rings and slices that open, spread apart and get rounded corners.
- **One radius per corner**: the button next to Corners, in Properties, gives four radii you can animate.
- **Kitsu**, the production tracker, off until you turn it on in the preferences. Log in through your browser, pick one of your tasks and the shot opens as a comp with its size, frame rate and duration. Send a version with its status and a note; comments, checklists and drawings come back on their frame. The login is forgotten when Blender closes, and neither your account nor your server's address goes into a project. The feedback you read does, with the names of its authors.
- **Fill Brush**: a wide brush that paints under the line and keeps its own size and color.
- **Fill and stroke colors in 2D Animation**: the two squares of the toolbar are there too. Stroke is the color of the brush, fill the color of the paint bucket and of the *Flat fill* brush. The double arrow swaps them.
- **Stroke and fill in one gesture**: with a Fill color on, the shape you draw is filled while you draw it, under the stroke of the brush you hold. The crossed-out square turns off the fill or the stroke, never both. Picking a stroke picks its fill with it, and the fill follows when you move or reshape the stroke, each symmetric copy has its own, and the paint bucket paints over it. The Fill starts off: brushes draw as before until you pick one.
- **Shifted onion skin**: drag the neighboring drawings in the view to line them up under the current one. On screen only.
- **Send strokes to another layer**: the selected strokes, all lines or all fills, on one drawing or all of them, without moving on screen.
- **Several viewers**: the button at the top right of the comp opens another viewer, up to six. Close its padlock and it stays on its comp while you work in another one: change the logo on one side, see it in the film on the other. The layer you drag moves in every viewer at once, with or without keys, and each comp keeps its own current frame. Viewers move, detach and close like any panel, share the space evenly as you open more, and are saved with the project, zoom included.
- **An options bar under each viewer**: zoom, resolution, 3D view, transparency, grids and guides, channels, exposure and time. Each viewer has its own settings, and none of them changes the comp or the render. When a viewer gets narrow, the options move into a menu, so that nothing is cut.
- **3D views**: active camera, front, left, top, back, right, bottom and three custom views, from a menu under the comp and under each viewer. `Alt`+drag turns around the comp. Every layer shows its outline there, so a flat layer can be seen from the side, and so does what the camera sees.

**Changed**
- A brush stroke no longer changes while you draw it, or when you let go: tapers, texture and smoothing used to be worked out again over the whole stroke. A taper now follows the size of the brush, not the length of the stroke. Drawings you already made stay as they are.
- The tooltips of the floating bar open above it, and each button now says what it does. They used to cover the settings that open below.
- Nemo Kit no longer names other companies' programs on screen: the keys option is now called **Motion design shortcuts**, and files are named by their format (`.psd`, `.ai`, `.jsx`). Nothing else changes, and the command search still finds the old words.
- **The playback preview keeps its frames when you move the view.** Zoom, pan, rotate or mirror the view, show one channel or change the exposure: the green bar stays, and playback goes on while you do it. Before, any of these started it again from zero or stopped it.
- The playback preview follows *Resolution*: at half resolution, four times more frames fit in the same memory. Zoom in, and its frames play at once, then get sharper when you rest.
- Kept frames play back more smoothly on comps with effects: the view no longer computes the effects underneath.

**Fixed**
- Expressions that read an effect are no longer computed again at every change once the layer has a renamed effect, or two of the same kind. *Reported and first fixed by gasdyueer.*
- A masked layer with a drop shadow could be drawn behind its own shadow.
- Thin slivers of a shape under a mask could be missing in the render.
- A comp that only holds other comps or closed folders no longer says “Empty comp” over their bars. When every layer is shy and hidden, the timeline now says so.
- The Import and Replace windows show every file Nemo Kit can open again: `.svg`, `.ai`, `.psd`, `.riv`, `.wav`, `.mp3` and others were hidden there. Dropping them on the comp already worked.
- A layer switched to 3D keeps its place in the picture. It used to fall behind the flat layers. At the same depth, the timeline order now decides. Layers already in 3D in your projects stay exactly where they are; to get the new behavior on one of them, turn its cube off and on.
- Turning a position expression into keyframes no longer stops with an error.
- A layer that follows another one through an expression now stays right when its comp is placed in another comp: in the viewers, in the render, and after reopening the project. Such a layer used to stay in the center there, and expressions on time or *wiggle* followed the wrong comp. An older project that does this will therefore render differently, and correctly. Projects without expressions in a placed comp render as before.
- On Windows, a font that is not on the computer is now reported when you import a file that asks for it. It used to turn into Arial without a word.
- A project keeps the size, opacity and color of its drawing brushes. After a restart of Blender they were back to a small pale green brush.
- One French word is gone from the English interface, in the range of **Follow a bone**.
- A Rive layer no longer turns pink for a moment after you change one of its controls. The same happened to an image sequence when you reloaded or relinked it.
- Tracking the camera of a video keeps the size of the comp. When the video was smaller than the comp and scaled up to fill it, the comp took the size of the video file and the picture looked too large.
- The export report for Rive and SVG writes large sizes in MB, such as `1.1 MB`, no longer `1.12e+03 KB`.
- The guided tours say that new keyframes are already eased at 33%, and what `F9` really does.
- Drawing in space: the plane follows its handles while you drag them. The grid used to stay frozen until you let go. The angle or distance shows next to the mouse, `Shift` turns by steps of 15°, `Esc` cancels.
- Drawing in space: the plane is held like a sheet. Pull one of its four edges to tilt it, the corner arrow to push it. When the plane you pick is seen edge-on, the view turns toward it, so a stroke is never refused. The cursor lies flat on the plane, and `Alt` + drag orbits from the camera view too.
- Floating bar: its menu stays open while the mouse heads to it, even across the next button.
- A whole comp taken from another project no longer renders empty when it holds blend modes. Projects where this happened are repaired when you open them.
- With blend modes, the picture now turns with the view. It used to stay upright inside a rotated or mirrored frame.

**Known limits**
- In the extra viewers, layers cannot be dragged: double-click opens the comp to edit it. During playback only the open comp plays, the other viewers catch up when it stops. In a 3D view other than the camera, blend modes and adjustment layers do not show, and flat layers at the same depth may cover each other in another order than the timeline. Blend modes take a lot of memory in each extra viewer that shows another comp (several GB with three of them): close the ones you do not need. While you drag a layer, what follows it through an exposed control may only catch up in the other viewers when you let go.
- **Import from Figma** has been tested with a stand-in and files already downloaded, not yet with Figma's own site. If you try it, tell us how it goes.
- *Split Colors* on an image with a transparent background stays inside its outline. On an adjustment layer the colors go past it.
- *Stretched Pixels*, *Ribbed Glass* and *Split Colors* work on images and adjustment layers, not directly on a shape or a text. *Video Tape* works on an adjustment layer only.
- On a layer that holds one of these pencils, a half-transparent plain stroke lets the strokes under it show, and gets darker where it crosses itself.
- The playback preview keeps frames no larger than the comp itself. It still steps aside for a snapshot, a region of interest, and a comp placed through its own camera.

**Known limits of 3D scenes in a comp**
- One 3D scene per comp. The scene and the comp share the same frame number: no time offset between them.
- An adjustment layer placed between two layers only changes what is behind it, objects included. On top of everything, it changes the whole picture.
- With a blending mode, a faint line one pixel high can show on the floor, where the layer meets it.
- When the 3D camera has depth of field, blending modes show in the render, not in the viewer.
- A blending mode on a layer tilted in 3D ignores the objects in front of it.
- Panoramic cameras, volumes in the sky and the sun of the Sky texture are not matched.
- A comp has one set of colors: with *From the Comp*, the 3D picture no longer quite has the colors of its Blender render.
- The 3D scene layer cannot be copied, split, parented or put in a folder; its duration is set with its bar.

## [0.8.4] - 2026-12-26, for Mac, Windows and Linux

**New**
- **Exposed settings**: choose the few settings of a comp that matter, and change them on each copy of that comp in the timeline. Keep sets of values as variants.
- **Rive layers have options**: artboard, state machine, inputs and values, and they now play on Mac, Windows and Linux.
- **Textured brushes**: five materials and eight patterns, or your own image, in the nib of a brush.
- **Pre-compose, your way**: leave the attributes here (position, opacity, effects, masks, mattes, parent, speed) and get a comp the size of the layer with only its content, or move everything into the comp as before. Fit the duration to the selected layers, open the new comp right away.
- **Frame rate and loop** of a video or an image sequence, in one window.
- **Several masks on one layer**: draw as many as you like with the pen, and give each one a mode (Add, Subtract, Intersect, Difference, None), a name, an eye, Invert, feather, opacity and expansion. The list is in Properties and in the timeline, and its order counts.
- **3D groups**: put layers in one group that turns in X, Y and Z and moves in depth as a whole. A folder gets the 3D cube too, and a mask drawn on it cuts all of it at once. *By salahhim.*
- **Vertical text**: one click writes a text from top to bottom, one column per line. The spacing and the order of the columns are settings you can animate.
- **Drawing sets**: a hand in five drawings, a head in three views. Turn a folder or a drawn layer into a set, click a thumbnail to swap the drawing with one keyframe, or let it follow the angle of a bone.
- **Onion skin, one bar per drawing**: a small opacity bar for each drawing before and after. Drag a bar, sweep across several, click a number to hide that drawing. Alt sets both sides, Shift sets them all.
- **Frame rate during playback**, at the top left of the comp: green when it holds, red with the number of dropped frames when it does not. *By salahhim.*
- **Source viewer**: click the large thumbnail of a media in the Project panel to play it, set its in and out points with `I` and `O`, and place only that part. Videos, image sequences and pictures. *By salahhim.*
- **One command search**: `Ctrl+Space` over a comp finds effects, layers, presets, tools and commands in one box, by their French or English name, their initials or a few letters. What you use most comes first, and each command shows its shortcut. *By salahhim.*
- **3D camera tracker**, in the Tracking panel: one button finds the camera of the shot under the playhead. Then click in the picture to place a text, a solid, a null or your own layer in the scene, lying on the surface or facing the camera. *By salahhim.*
- **Cut Out Subject**, in the Layer menu: click a person or an object, and the background goes away over the whole video. The result is an ordinary matte. On a Mac with macOS 14 or later, nothing to install and nothing sent anywhere. On Windows and Linux, it needs SAM 2, which you install yourself and point to in the preferences. *By salahhim.*
- **Keep Blender's Dope Sheet next to the timeline**: a button in the header switches one area between the two, and the project remembers it. The Nemo Kit timeline also shows in any workspace: open a comp from the scene list, and set an area to Dope Sheet. Or click the clock button of a 3D view's header: the timeline opens at the bottom of that view, and closes again with the next click. *Asked by slrgt.*
- **Simplified Chinese interface**, for Blender in Simplified Chinese: panels, menus, guided tours, effects and messages. Effects and commands are still found by their English names too, or by their pinyin initials in the command search. *Translated by gasdyueer.*

**Fixed**
- **Security**: an expression read from a project file is now checked before Nemo Kit computes it. Anything other than plain maths is refused, so a project received from someone else can no longer run code on your computer. A calculation too large to finish, such as `9**9**9`, stops at once instead of freezing Blender.
- Switching a comp to the flat view and back to 3D now brings the camera back exactly as it was: keyframes, lens, angle and links.
- Turning on the 3D cube of a layer gives the comp its perspective at once. In a flat comp it used to squash the layer.
- Tracking no longer stops after one frame once Esc has been pressed. *Reported and first fixed by salahhim.*
- The side columns of the Motion layout no longer open an empty strip next to their panel. *By salahhim.*
- The Tracking panel no longer writes in the project while it draws. *By salahhim.*
- A drawn layer cut by a matte or a mask no longer disappears.
- The gradient wipe effect works on a folder.
- English interface: the text alignment and Rive placement menus no longer show “Gauche” and “Droite”.
- Tabs of the side columns: they now show in the order of your layout, a click opens the tab you point at, and any tab can go to the top. *Reported by rofoto.*
- Dragging the edge of a side column now resizes it on both sides of the line, instead of grabbing the tab next to it or doing nothing. *Reported by slrgt.*
- Opening a comp from the scene list outside the Motion workspace no longer hides that list, and **3D scene** brings the 3D scene back. *Reported by slrgt.*
- The Nemo Kit look only touches the theme colors, the font and the border width. It no longer changes the region overlap, the splash screen or the translation settings of Blender.
- Your previous appearance comes back by itself when you disable or uninstall Nemo Kit. What you changed yourself since then stays.
- The **Create the Motion workspace** window says exactly what changes in Blender, and how to go back.
- Fitting the comp to the view leaves nothing hidden under the toolbar or the bar at the bottom.
- On Blender 5.2, changing the layout or moving a panel no longer stops halfway with an error.

**Known limits**
- A drawing with many strokes is slow to show and render once a mask or a matte cuts it: every stroke is cut again on each frame.
- With the OpenGL graphics backend, Blender can close by itself while it renders an animation or the render queue in a comp that uses blend modes. The cause is in Blender, and 0.8.2 does it too. We have never seen it with Metal on a Mac, and Vulkan, the usual setting on Windows and Linux (*Preferences › System*), has not been tested for it. Save your project before a long render.
- Chinese: the interface and the command search are tested, but typing with a real input method (pinyin) is not. If you use one, tell us how it goes.
- **Cut Out Subject** with SAM 2 has been tested with a stand-in, never with the real model. If you try it, tell us how it goes.

## [0.8.2] - 2026-12-25, for Mac, Windows and Linux

One file for the three systems. Needs Blender 5.2 or later, and nothing else.

**New: drawing**
- **Brushes**: twenty to start with, in four families (inks, pencils, paint, textures). Tune the tips, the nib and the texture, and keep your own from one project to the next. Give a brush to strokes you already drew.
- **Brushes tab**: a real stroke of every brush, as thumbnails or a list, with favorites, recent, search and your own folders. Each brush keeps its size and opacity. A single `.nemobrosses` file shares one brush, a folder, or all of yours.
- **Brush studio**: a pad to try the brush, where your strokes are redone with every setting, and handles to drag on the nib, the tips and the pressure curve. The 2D Drawing layout keeps the brushes under Properties.
- **Draw in space**: strokes in a 3D scene, on a drawing plane you move and turn, with guide volumes that never render.
- **Drawings panel**: every key drawing as a thumbnail. Click one to place it, linked or as a copy.
- **Linked drawings**: fix one and every repeat follows. Loops back and forth in one command.
- **Color on its own layer**: one click fills the area on every drawing, and the color follows the line.
- **Shaky line**, frames placed on a rhythm, onion skin on key poses or as outlines.
- **Mouths**: a lip-sync track suggested from the voice, one click to correct.

**New: shapes and text**
- **Gradients with two to eight colors** on a fill or a stroke, straight or round, with keyframes on each color.
- **Stars and polygons stay adjustable**: points, inner radius and rounded tips, in Properties, with a stopwatch.
- **A box behind a text**: labels, highlights, speech bubbles, ribbons, subtitles. One box for the whole text, per line, per word or per letter, or only on the words you select. 29 presets shown as pictures, 13 shapes, and 28 ready-made ways in and out.
- **Several styles in one text**: select letters, then change their color, size or font.
- **Mask Feather tool**: press `G` until you reach it, then pull the outline of a mask to soften its edge there, more or less from one place to the next. The widths animate with the mask path.

**New: motion**
- **Motion path drawn with the mouse**: press, move, release. The layer follows your hand at the same pace, with as few keyframes as possible.
- **Layer markers** with a comment, a duration and a color. They follow their layer, and expressions can read them. The `*` key now puts the marker on the selected layer; with nothing selected, it still goes on the comp.
- **Bones for images**: cut-out pictures get a mesh and bend with bones, from the Shapper panel.
- **Soft mesh**: a grid of points to pull on any image, shape or text.
- **Particles**, rewritten: birth, life, wind, bounces, trails and ten ready-made looks.
- **12 effects**: inner shadow, bevel, color balance, haze, water reflections, watercolor…
- **Effect cards**: one card per effect, which you can fold, with units, sliders and menus. X and Y share one line, keyframe arrows show only on animated values, and a right-click adds an expression.
- **Effect list with pictures**: favorites, recent, categories and search, as thumbnails, animated thumbnails or a list.
- **Presets tab**: keep keyframes, effects, an animation, layers or a whole comp, and put them back at the playhead. With your own folders, favorites, a stagger between layers, and a single `.nemopresets` file to share them.
- **Tempo grid**: beats and bars found from the sound or tapped, with snapping. Colored markers.
- **Trace an image** into shapes, and bring layers over from another project (File menu).
- **Rive**: export an animated project, and play a `.riv` file as a layer (Mac only for now).

**New: project panel**
- Media sorted in folders, with color labels, thumbnails, a list or a grid, filters and search.
- **Tidy up** files the whole project by kind, as on your disk, or by color, and can file the next imports too.
- Find missing files, replace, reload, collect everything in one folder, remove what is not used.
- One click now selects an item; double-click opens a comp. Importing from this panel adds the file to the project only.

**Fixed**
- Exporting at another size shrank the blur of adjustment layers twice.
- An error could show in the color squares right after detaching a panel.
- In a brand new Blender, layers landed in the default "Collection" folder, so an adjustment layer did not touch the background. New comps now start clean, with the playhead at 0.
- An animated text broken up into shapes became invisible.
- An extruded shape became flat when the project was opened again. Projects already flattened get their depth back.
- Blur and other spreading effects on an adjustment layer looked too strong when the view was zoomed out, and came out twice as wide at half resolution. The view now matches the render.
- In boxed text, changing the font size moved the top of the box.
- Clean shapes: a square or a rectangle drawn by hand sometimes turned into an ellipse, or was left as it was. Both are now recognized.
- Ready-made presets that play on opacity ended at 1% instead of 100%.
- With Blender in English, rendering a comp filmed by a camera stopped with an error, and so did importing a page flattened to a picture.
- With two Blender windows open, closing a comp in one could lose your own automatic keyframe settings in the other.
- Blender could close by itself when a render started right after opening a project that uses blending modes.

**Known limits**
- `.riv` layers: some colors come out slightly different from the file, and a simple animation played on its own ignores the settings of its ViewModel. Both will be fixed in the next version.
- Blender itself sometimes keeps the value of the previous frame when you edit an expression and then change frame, mostly on Windows. Moving to another frame puts it right. It happens in Blender without Nemo Kit too.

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
