**Nemo Kit** makes Blender work like After Effects. [Watch the trailer (1 min 12)](https://mysteropodes.github.io/nemo-for-blender/film.html) · [Online help](https://mysteropodes.github.io/nemo-for-blender/)

**For Windows, for Linux (64-bit Intel or AMD) and for Macs with Apple silicon, Blender 5.2 or later.** The same file, `nemo_kit-0.8.6-windows-x64-mac-linux.zip`, works on all three. Windows PCs with an ARM processor have their own: `nemo_kit-0.8.6-windows-arm.zip`.

**Please update, above all if you run `.jsx` scripts**: permission questions are safer in this version. Nemo Kit asks you once more for each script you had allowed.

### New
- **Work together, live**, on the same project, with people you invite. It is an option, off when you install Nemo Kit, and it tells you the risks before you turn it on.
- **Double-click a shape** to edit the points of its path with the mouse.
- **Blending modes show in the comp** while you go through the list, before you choose.
- **Drag the effects** to change their order.
- **Undo Pre-compose**: the layers of a placed comp come back into yours, with the same picture.
- **Shape or Mask**: two buttons say what the pen and the shape tools draw on the selected layer.
- **Dragging the playhead shows the kept preview** at once, and an extra viewer goes in its own window in one click.
- **Four new guided lessons**, in the Help menu: a comp inside a comp, editing a path, shape or mask, blending modes.
- **Drive Nemo Kit from a terminal, or with an AI**: [the guide](https://github.com/mysteropodes/nemo-for-blender/blob/main/docs/PILOTER.md).

### Fixed
- After an export, the selection frame no longer stays beside the layer when you open another comp.
- An export no longer overwrites a movie or an image sequence of the same name without a word.
- Collecting files no longer mixes up two sequences with the same file names.
- A layer with several parents stays in place when the comp it is in is scaled, moved or turned in another one.
- The stroke of a blurred layer no longer comes and goes from one picture to the next.
- Physics, linked 2D drawings, nested comps and Lottie export: keys, strokes and timing are kept.

### Good to know
- **Working together**: only invite, and only join, people you trust. Everyone you let in receives a copy of the whole project, and no program can promise that a trapped file will never use a flaw in Blender itself. It has not been tried yet between two homes over the Internet. Everyone needs the same version of Blender and Nemo Kit.
- The preview of blending modes needs Blender 5.3 or later, and shows in the main view only.
- In an existing project, turn one of the effects of a layer off and on to fix its blurred stroke. The comps it is placed in follow.

[Everything that changed](https://github.com/mysteropodes/nemo-for-blender/blob/main/CHANGELOG.md)

### Which file, and the Windows Defender alert
- **`nemo_kit-0.8.6-windows-x64-mac-linux.zip`**: for almost everyone. Windows PCs with an Intel or AMD processor, Macs, Linux.
- **`nemo_kit-0.8.6-windows-arm.zip`**: only for Windows PCs with an ARM processor (Snapdragon, some Surface models).

On December 28, 2026, Windows Defender showed "Trojan:Script/Wacatac.B!ml" to one person for the file `nemo_js-0.16.2-py3-none-win_arm64.whl`. **We believe it is a false alarm.** This file is the open source QuickJS engine, which runs animation expressions on Windows ARM. [None of the 68 antivirus engines on VirusTotal flagged it](https://www.virustotal.com/gui/file/83818c5867d11c347803403c3a068fd79a494d3c10aa2b3c00561cb2591e50f4) that day, and its source code is in this repository.

Only Windows ARM PCs need this file, so it is no longer in the main download. Nothing else changed: if you already have 0.8.6, you have nothing to do. If you see the alert with the ARM file, do not force it: let Windows remove it and [tell us](https://github.com/mysteropodes/nemo-for-blender/issues).

### Install
1. Download `nemo_kit-0.8.6-windows-x64-mac-linux.zip` below (or the ARM file, see above). Do not unzip it.
2. Open Blender and drag the file onto its window, then click **OK**.
3. In **Edit > Preferences > Add-ons**, search for **Nemo Kit**, unfold it and click **Create the Motion workspace**.

Already on an earlier version? Blender tells you about the update; one click installs it.

[Full guide with pictures](https://github.com/mysteropodes/nemo-for-blender/blob/main/docs/INSTALL.md) · [Guide en français](https://github.com/mysteropodes/nemo-for-blender/blob/main/docs/INSTALL.fr.md)

`index.json` is for the update check inside Blender: you do not need it.

Independent project, not affiliated with Adobe or the Blender Foundation.

