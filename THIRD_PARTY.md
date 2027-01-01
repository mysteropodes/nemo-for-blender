# Work by others

Nemo Kit is under GPL-3.0-or-later. It includes, or works with, the following.

## Included in this repository

| What | Where | Author | Licence |
|---|---|---|---|
| **Manrope** 4.504, the interface font | `nemo_kit/fonts/Manrope-Regular.ttf` | Copyright 2019 The Manrope Project Authors, <https://github.com/sharanda/manrope> | SIL Open Font License 1.1, text in [`nemo_kit/fonts/OFL.txt`](nemo_kit/fonts/OFL.txt) |
| **Acorn** 8.15.0, a JavaScript parser | `nemo_kit/js/acorn.js` | Copyright 2012-2022 by various contributors, <https://github.com/acornjs/acorn> | MIT, text in [`nemo_kit/js/acorn-LICENSE.txt`](nemo_kit/js/acorn-LICENSE.txt) |
| **QuickJS-ng** 0.16.2, the JavaScript engine used on Windows and Linux | sources in `moteur/quickjs/`, compiled in `nemo_kit/wheels/` | Copyright 2017-2026 Fabrice Bellard, Charlie Gordon, Ben Noordhuis, Saúl Ibarra Corretgé and contributors, <https://github.com/quickjs-ng/quickjs> | MIT, text in [`moteur/quickjs/LICENSE`](moteur/quickjs/LICENSE) |
| **Rive runtime** and renderer, the engine that plays `.riv` files: Mac with Apple silicon, Linux x64, Windows x64 | `nemo_kit/moteurs/lecteur_rive_*`, built from `moteur_rive/` by the `systemes.yml` workflow | Rive, <https://github.com/rive-app/rive-runtime>, with Luau, HarfBuzz, SheenBidi, Yoga, miniaudio, libpng, libjpeg, libwebp and zlib, and the loaders of glad (Khronos specifications) | MIT for the runtime, all texts in [`nemo_kit/moteurs/LICENCES.txt`](nemo_kit/moteurs/LICENCES.txt) |
| **Vello** 0.9.0 and **wgpu** 29, which draw flat comps on the graphics card: Mac with Apple silicon, Linux x64, Windows x64 | `nemo_kit/moteurs/nemo_2d_*`, built from `moteur_2d/` by the `systemes.yml` workflow. Two Vello packages are changed, as told in `moteur_2d/vello_shaders/NEMO.md` and `moteur_2d/vello_encoding/NEMO.md` | the Vello Authors, <https://github.com/linebender/vello>; the wgpu developers, <https://github.com/gfx-rs/wgpu>; and the Rust projects they use | Apache-2.0 or MIT for both, every project and text in [`nemo_kit/moteurs/LICENCES_2D.txt`](nemo_kit/moteurs/LICENCES_2D.txt) |
| **wgpu** 29, and light formulas and a table of highlights from **EEVEE**, which preview imported 3D models: Mac with Apple silicon, Linux x64, Windows x64 | `nemo_kit/moteurs/nemo_3d_*`, built from `moteur_3d/` by the `systemes.yml` workflow | the wgpu developers, <https://github.com/gfx-rs/wgpu>, and the Rust projects they use; the Blender Foundation, <https://projects.blender.org/blender/blender> | Apache-2.0 or MIT for wgpu, GPL-2.0-or-later for EEVEE, every project and text in [`nemo_kit/moteurs/LICENCES_3D.txt`](nemo_kit/moteurs/LICENCES_3D.txt) |

The icons are drawn by `icones.py`, in this repository.

The sounds of the Edit library (`nemo_kit/sons/`) are computed by `outils/sons_libres.py`, in this repository, without any recording. They are given to the public domain (CC0): use them in any film.

## Ideas studied for the effects of 0.8.5

The node setups of these effects were written for Nemo Kit. No code from the projects below is included; they showed what each look needs.

| Project | What it helped with | Licence |
|---|---|---|
| **Nemo**, the app this extension comes from, <https://github.com/mysteropodes/nemo> | Channel Blender, Color Cycle, Print Dots, Old TV Screen, Cells, Water Rings, Flying Stars, Split Colors, Action Lines, Boiling Line | GPL-3.0 |
| **GL Transitions**, <https://github.com/gl-transitions/gl-transitions> | Burning Paper, Video Tape, Picture in Characters, Stretched Pixels, Action Lines | MIT |
| **Paper Shaders**, <https://github.com/paper-design/shaders> | Ribbed Glass, Liquid Gradient, Dithered Pixels | Apache-2.0 |
| **PixiJS Filters**, <https://github.com/pixijs/filters> | Broken Signal, Old TV Screen, Split Colors, Water Rings | MIT |

## Ideas studied for the twenty-five effects made after 0.8.9

The node setups of these effects (`nemo_kit/fx_lumieres.py`, `fx_verre.py`, `fx_optique.py`, `fx_studio.py`, `fx_matieres.py`, `fx_feuille.py`, `fx_plis.py`, `fx_touches.py`, `fx_passages.py`, `fx_poussiere.py`, `fx_volutes.py`, `fx_auras.py`) were written for Nemo Kit. No code from the projects below is included; they showed what each look needs.

| Project | What it helped with | Licence |
|---|---|---|
| **postprocessing**, <https://github.com/pmndrs/postprocessing> | Rich Glow | Zlib |
| **liquid-glass**, <https://github.com/shuding/liquid-glass> | Liquid Glass | MIT |
| **effectcraft-effects**, <https://github.com/vici0us-code/effectcraft-effects> | Lens Blur, Neon | MIT |
| **Fixer**, <https://github.com/AllastorV/Fixer> | Film Look | Apache-2.0 |
| **2DMetaballs**, <https://github.com/CaptainProton42/2DMetaballs> | Liquid Merge | MIT |
| **Paper Shaders**, <https://github.com/paper-design/shaders> | Liquid Metal, Paper Cutout | Apache-2.0 |
| **GL Transitions**, <https://github.com/gl-transitions/gl-transitions> | Page Turn, Ink Spread | MIT |
| **LightLeaksUnity**, <https://github.com/danielzeller/LightLeaksUnity> | Light Leaks | MIT |
| **kdenlive-camerashake**, <https://github.com/PakeMPC/kdenlive-camerashake> | Camera Shake | GPL-3.0 |
| **UnityURP_Kuwahara**, <https://github.com/TxN/UnityURP_Kuwahara> | Oil Paint | MIT |
| **HologramShader**, <https://github.com/andydbc/HologramShader> | Hologram | MIT |
| **pixelsort**, <https://github.com/satyarth/pixelsort> | Pixel Sorting | MIT |

## Ideas studied for the animation brushes of 0.8.5

The brushes (`nemo_kit/brosses_animation.py`) and their textures (`nemo_kit/brosse_mines.py`) were written for Nemo Kit. No file, image or code from the projects below is included; they showed which brushes animators reach for and how each one answers to the pen.

| Project | What it helped with | Licence |
|---|---|---|
| **Aotz**, a brush pack for OpenToonz by Anderson Prado, <https://github.com/andeon/aotz> | rough, B, 6B and F pencils, G-pen, round nib, rough pen | CC0 |
| **MyPaint brushes**, sets by Marcelo Cerviño, Ramón Miranda, David Revoy and Brien Dieterle, <https://github.com/mypaint/mypaint-brushes> | 2B, 4H and 8B pencils, charcoal | CC0 |
| **p5.brush** by Alejandro Campos Uribe, <https://github.com/acamposuribe/p5.brush> | the range from 2H to 2B, colored pencil, wax crayon, charcoal | MIT |

## Google Fonts

Nemo Kit does not include any of these fonts. `nemo_kit/polices_google.txt` is a list of their names and styles, made by `outils/polices_google.py` from two npm packages: **next** (MIT) and **google-font-metadata** (MIT). A font is downloaded from Google when you choose it, and stored in your project. Nearly all are under the SIL Open Font License, the others under the Apache License 2.0 or the Ubuntu Font License: they may be used in commercial work and stored in a document. See <https://fonts.google.com/attribution>.

## Installed separately, not included

| What | Needed? | Author | Licence |
|---|---|---|---|
| **Kease for Blender**, an easing panel | no | Davide Boscolo, <https://davideboscolo.com/> | GPL-3.0-or-later, as stated in its `blender_manifest.toml` |

How Nemo Kit uses them:

- **Kease.** Nemo Kit tells it which keys are selected in the timeline (`nemo_kit/kease.py`). Its files are never changed.

Versions before 0.7.0 relied on **AE Timeline**, by HYP6 ([official page](https://hyp6.booth.pm/items/9436130)). Since 0.7.0 Nemo Kit draws its own timeline and no longer uses it. `nemo_kit/tl_reprise.py` only carries over the projects made with it.

## Ideas, no code taken

The composed text animations (`nemo_kit/text_recettes.py`) are written from scratch for the letter animators of Nemo Kit. Before choosing them, we looked at the movements that free projects offer: **Moving Letters** by Tobias Ahlin (MIT), **Magic UI** (MIT), **Remotion Templates** by reactvideoeditor (MIT) and **Easy Text Effects for Unity** by Qiaozhi Lei (MIT). None of their code or files is included.

## Provided by the system

- **Blender**, by the Blender Foundation and its contributors, GPL-3.0-or-later. <https://www.blender.org/>. Motion tracking uses its libmv library.
- **JavaScriptCore**, the JavaScript engine that comes with macOS, used on a Mac. It is called, not included.

## Trademarks

This project is not affiliated with, or endorsed by, Adobe, aescripts + aeplugins, the Blender Foundation or any author named here.

Adobe and After Effects are trademarks of Adobe in the United States and other countries. Blender is a trademark of the Blender Foundation. KBar and all other names belong to their owners. They are used only to say what this software is compatible with or similar to. No Adobe or KBar code, icon or preset is included.
