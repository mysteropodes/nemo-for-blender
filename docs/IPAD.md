# Nemo Kit on iPad (trial)

**English** · [Français](IPAD.fr.md) · [Back to the README](../README.md)

> **This is a trial.** There is no official Blender for iPad: the Blender Foundation put its own on hold in early 2026. You need a port made by others, such as [-=S=-](https://github.com/arshlevon/-S-) or [3D Modeling Thingy](https://github.com/Shlok-Bhakta/3d-modeling-thingy-ios). Nemo Kit was prepared by imitating an iPad on a computer. A first user could install it in 3D Modeling Thingy; the rest is not checked on a real iPad yet.

## Install

1. Install a Blender 5.2 or later for iPad, following its author's guide.
2. Save `nemo_kit-<version>-ipad.zip` in the **Files** app. The file for computers does not work: Blender refuses it on an iPad.
3. In Blender: **Preferences › Add-ons › Install from Disk…**, and choose that file.

**Nothing happens in -=S=- when you choose the file?** Wait two minutes without touching the screen: it installs add-ons with many files slowly, without showing anything. The iPad files made after the first 0.8.9 one hold almost a single file, to go faster. Also get the latest beta of -=S=-: its file picker was changed in 1.06.

Keep a copy of your projects before opening them on the iPad.

## What differs from a computer

- **Rendering** happens in the open Blender, never in the background, and without the fast 2D engine.
- **Expressions and scripts** need a JavaScript engine. The kit uses the iPad's own if the installed Blender can open it; otherwise it says so, and expressions already written are not recomputed.
- **Not on iPad**: GIF, light versions of videos, *Cut Out the Subject*, converting formats Blender cannot read, .riv export, and Rive files that need recomputing.
- **Deleted files** go to the "Corbeille Nemo Kit" folder, next to Blender's documents.
- **Updates** are done by hand, with the new iPad .zip.
- **Gestures**: the kit is designed for a mouse and a keyboard. A keyboard helps a lot; right-click and scrolling depend on the installed Blender.
