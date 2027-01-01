# Nemo for Blender

**English** · [Français](README.fr.md)

[![Nemo Kit, the trailer](docs/media/teaser.webp)](https://mysteropodes.github.io/nemo-for-blender/film.html)

**[▶ Watch the trailer, with sound (47 s)](https://mysteropodes.github.io/nemo-for-blender/film.html)** · **[Help](https://mysteropodes.github.io/nemo-for-blender/)**

[![Join us on Discord](https://img.shields.io/badge/Discord-Join%20us-5865F2?logo=discord&logoColor=white)](https://discord.gg/r28KY7h8a)
[![Watch us on YouTube](https://img.shields.io/badge/YouTube-Watch%20us-FF0000?logo=youtube&logoColor=white)](https://www.youtube.com/@NemoKitBlender)
[![Downloads](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fmysteropodes%2Fnemo-for-blender%2Fcompteur%2Fcompteur.json)](../../releases/latest)

**The power of Blender, the simplicity of a motion design app.** Comps, layers, keys and effects, with the names, places and shortcuts you already know.

In Blender the extension is called **Nemo Kit** (id `nemo_kit`, version 0.9.0).

> **Version 0.9.0 is out for Mac, Windows and Linux**: [download it](../../releases/latest) · [What is new](CHANGELOG.md)

## Who it is for

You know After Effects. You open Blender, and nothing is where you expect it.

This extension adds a **Motion** tab. A comp is a Blender scene, a layer is a Blender object, and everything you animate is native Blender animation. The rest of Blender is still there, one tab away.

## Install

You need **Blender 5.2 or later**, and nothing else, on a Mac with Apple silicon, on Windows, or on Linux (64-bit Intel or AMD).

**[Step-by-step guide, for people who have never used Blender →](docs/INSTALL.md)**

| | Needed? | What it does | Licence |
|---|---|---|---|
| **Nemo Kit** (this repository) | yes | the extension | GPL-3.0-or-later |
| **[Kease for Blender](https://davideboscolo.com/product/kease-extension-for-after-effects/)** by Davide Boscolo | optional | an easing panel for the selected keys | GPL-3.0-or-later |

## What you get

- **Animation**: layer timeline with its expression row, comps inside comps, folders that act as precomps and can be time-remapped, several parents per layer, graph editor, motion paths, separate dimensions, `P` `S` `R` `T` `U` and most of the shortcuts you know.
- **Editing**: a sandbox where your edits lie side by side, link with arrows and become a film, with the usual trimming tools, transitions and a library of free sounds.
- **Design**: shapes and pen, several masks per layer, track mattes, an animated duplicator, more than a hundred effects, text animators, particles, 3D layers and a camera. Your own 3D scene plays inside the comp, and its objects pass in front of your layers.
- **2D drawing**: frame by frame, with pencils and inks for animation, brushes you can tune, onion skin set drawing by drawing, sets of drawings you swap, automatic in-betweens, color on its own layer, lip-sync, drawing in a 3D space, and a pins rig called Shapper.
- **Files**: `.ai`, `.svg` and `.psd` with their layers, `.fla` with its scenes and symbols, 3D models (`.glb`, `.fbx`, `.obj`) with their animation, images, videos and sounds, a Figma frame by its link. Motion tracking, smooth slow motion. Export to MP4, ProRes, PNG and GIF, one by one or in a render queue, to SVG, and to Rive. A `.riv` file plays as a layer, on the three systems.
- **A project panel** that sorts your media into folders, with color labels, thumbnails and search, and finds missing files.
- **Expressions**, in JavaScript, with 25 ready-made ones and a line of explanation for each word of the language. **`.jsx` scripts** too, though not every script runs.

**Guided tours** inside Blender teach you all this: 58 short lessons, in the **Help** menu of a comp.

**Projects open without Nemo Kit too**: a saved file plays and renders in plain Blender. [What to know about it](docs/INSTALL.md#opening-a-project-without-nemo-kit).

## What Nemo Kit changes in Blender

**When you install it**: nothing in your settings. It adds its menus, its panels and its shortcuts. The shortcuts are kept apart from yours and go away with the extension. They act in a comp and in the timeline, except `Cmd/Ctrl + Alt + Shift + S`, which saves a new version of any project.

**When you click *Create the Motion workspace***, a window says what will change, and you can untick each part:

- **Nemo Kit look**: the theme colors, the interface font and the width of the borders, in all of Blender. Nothing else.
- **Motion design shortcuts**: in the comp and the timeline.
- **Always start this way**, off by default: replaces your Blender startup file.

**While a comp is open**: three auto-keying preferences change, so that only animated properties get a keyframe. Yours come back when you leave the comp.

**To go back**: disable or uninstall Nemo Kit, and the look you had returns. A color you changed yourself in the meantime stays as you set it. To keep Nemo Kit without its look, click **Previous appearance** in its preferences. [The details](docs/INSTALL.md#uninstall-and-get-the-old-blender-back).

**How it is made**: Nemo Kit is developed with an AI assistant, Claude. The code is open, and each version is tested on Windows and Linux before it comes out.

## Feedback

![The feedback panel](docs/media/feedback.png)

In a comp, open the **Help** menu:

- **Send Feedback…** reports a problem, suggests an idea or leaves a comment. **Send from here** goes straight to the project and needs no GitHub account; Blender must be allowed online (**Preferences › System › Allow Online Access**). **Open on GitHub** opens a form already filled in, in your browser. You check it and post it with your own GitHub account, and you can add pictures.
- **Record My Actions** notes the commands you use while you show the problem. Click the red **Stop recording** button when you are done: the panel comes back with the list.
- **See Existing Feedback** opens the list on GitHub.

**What goes with your message**: the versions of Nemo Kit, Blender and your system. For a problem, also your recorded actions or, without a recording, your last commands (20 at most), with their settings. **Show list** shows them before you send, and unticking **Attach my actions** leaves them out. An idea or a comment goes without your commands, unless you have just made a recording.

**What never goes**: layer names, file names, text you typed in a comp, folder paths. Nothing leaves before you click **Send**.

**Your message can be read by anyone on GitHub.** Leave out anything private.

## Under the hood

Python, with no package to install. The source code and its comments are in **French**; the English and Simplified Chinese interfaces are generated from dictionaries.

- [Architecture: the main modules](docs/ARCHITECTURE.md), and [every file, one line each](docs/MODULES.md)
- [Drive Nemo Kit from a terminal or with an AI (MCP)](docs/PILOTER.md)
- [Build, test and contribute](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

## Licence and credits

Nemo Kit is free software under the **GNU General Public License, version 3 or later**. You may use it, study it, change it and share it, including for paid work. If you distribute a modified version, you must share its source under the same licence. What you create with it is yours. Full text: [LICENSE](LICENSE).

It relies on work by others: Kease, the Manrope font, Acorn, the Rive runtime and, of course, Blender. Details in [THIRD_PARTY.md](THIRD_PARTY.md).

This is an independent project. After Effects is named only to compare. It is not affiliated with, or endorsed by, Adobe, aescripts + aeplugins or the Blender Foundation. Adobe and After Effects are trademarks of Adobe. KBar and all other names belong to their owners.
