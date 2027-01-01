**Nemo Kit**: the power of Blender, the simplicity of a motion design app. [Watch the teaser (1 min 09)](https://mysteropodes.github.io/nemo-for-blender/film.html) · [Online help](https://mysteropodes.github.io/nemo-for-blender/)

**For Windows, for Linux (64-bit Intel or AMD) and for Macs with Apple silicon, Blender 5.2 or later.** The same file, `nemo_kit-0.9.0-windows-x64-mac-linux.zip`, works on all three. Windows PCs with an ARM processor have their own: `nemo_kit-0.9.0-windows-arm.zip`.

**This version brings a third space, Edit.** Lay your edits side by side in a sandbox, try things, put some aside, link the good ones with arrows: they become a film. And several people can do it together, live, in the same sandbox.

### New
- **Edit**: a sandbox for all your attempts, and real cutting tools as soon as you open one: trim, slip, slide, stretch, freeze, transitions, titles, volume and fades. An edit is an ordinary comp, so Motion and Edit always show the same thing.
- **Edit together, live**: each person's mouse, with their name, and what they hold. An option, off when you install the kit. Circles at the top right show who is there.
- **A sound library**: search, listen, drag. Fifty free sounds included, plus your own folders.
- **Fire**: a real fluid simulation on a torch, a logo or a text.
- **Rain on Glass**: drops, trickles, fog and a wiper, following the angle of the glass.
- **Fractals**: a family of seven effects. Mandelbrot and Julia, lit 3D volumes, geometric figures, lace, bubbles and a full fractal noise.
- **Twenty-five more effects**: neon, liquid glass, film look, oil paint, liquid metal, page turn and others.
- **Strength and zone on every effect**: how much it acts, and where.
- **3D models in a comp** (.glb, .gltf, .fbx, .obj) with their animations, lit by an environment image. The preview kept in memory draws them with a new 3D engine made for the kit, so they get ready faster.
- **2D animation**: an exposure sheet, and the color of all your drawings from a single one.
- **Caps Lock pauses the view** while you work on a heavy comp, and a button shows what goes past the frame.
- **Voice**: record it while the comp plays, clean it, shape its tone.
- **One render shared between several computers** of people working together.
- **Kerning, superscript and indents**, data tables in expressions, videos in templates, files that reload by themselves, tabs on the left of the panels.
- **Twenty new guided lessons**, 58 in all.

### Fixed
- **A glow, a shadow or a blur** no longer changes strength at random in Blender 5.3, which could even close Blender. Older projects are fixed when you open them.
- **Cut, Copy, Paste and Duplicate** are no longer greyed out while you type a text, edit points or draw.
- **Transparent exports with a blend mode** no longer have darker edges. New comps only: older ones keep their picture until you choose *Fix the render of this comp*.
- **A comp filmed by its camera** looks the same in the view and in the render.
- **Google Fonts** such as Outfit no longer have holes in their letters.
- **The shadow or glow of a layer used as a matte** is followed exactly, in new mattes.
- **The playhead stops at the start of the comp** instead of going to a negative timecode. Reported in [this ticket](https://github.com/mysteropodes/nemo/issues/3016).
- **The two guided lessons on 3D** no longer stop in Chinese. Reported by ROTO0504.

Good to know: working together has been tried between several copies of Blender on one computer, not yet between two homes over the Internet. Fire is calculated once for the whole comp before it plays.

[Everything that changed](https://github.com/mysteropodes/nemo-for-blender/blob/main/CHANGELOG.md)

### Which file, and the Windows Defender alert
- **`nemo_kit-0.9.0-windows-x64-mac-linux.zip`**: for almost everyone. Windows PCs with an Intel or AMD processor, Macs, Linux.
- **`nemo_kit-0.9.0-windows-arm.zip`**: only for Windows PCs with an ARM processor (Snapdragon, some Surface models).

**This version adds one engine file, `nemo_3d_windows_x64.dll`**, which draws 3D models in the preview. The others are the very same as in 0.8.9, byte for byte. Neither this file nor the 2D engine `nemo_2d_windows_x64.dll` is signed, so an antivirus that has never seen them may be suspicious of them. Their source code is in this repository, in the `moteur_3d` and `moteur_2d` folders, and GitHub's machines build them from there. If Windows removes one, the kit keeps working and Blender does the drawing instead.

On December 28, 2026, Windows Defender showed "Trojan:Script/Wacatac.B!ml" to one person for `nemo_js-0.16.2-py3-none-win_arm64.whl`. **We believe it is a false alarm.** This file is the open source QuickJS engine, which runs animation expressions on Windows ARM. [None of the 68 antivirus engines on VirusTotal flagged it](https://www.virustotal.com/gui/file/83818c5867d11c347803403c3a068fd79a494d3c10aa2b3c00561cb2591e50f4) that day. Only Windows ARM PCs need it, so the main download does not have it.

If you see an alert, do not force it: let Windows remove the file and [tell us](https://github.com/mysteropodes/nemo-for-blender/issues).

### Install
1. Download `nemo_kit-0.9.0-windows-x64-mac-linux.zip` below (or the ARM file, see above). Do not unzip it.
2. Open Blender and drag the file onto its window, then click **OK**.
3. In **Edit > Preferences > Add-ons**, search for **Nemo Kit**, unfold it and click **Create the Motion workspace**.

Already on an earlier version? Blender tells you about the update; one click installs it.

**On Windows, from 0.8.6 or earlier, with the Nemo Kit look on**: before you update, open the Nemo Kit preferences, click **Previous appearance**, update, then put the look back.

[Full guide with pictures](https://github.com/mysteropodes/nemo-for-blender/blob/main/docs/INSTALL.md) · [Guide en français](https://github.com/mysteropodes/nemo-for-blender/blob/main/docs/INSTALL.fr.md)

`index.json` is for the update check inside Blender: you do not need it.

Independent project, not affiliated with Adobe or the Blender Foundation.

