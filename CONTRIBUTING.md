# Contributing

Thank you for looking under the hood. Bug reports are as useful as code.

## Report a bug

Open an issue with the **Bug** form. The exact steps matter most. If a project file helps, make a small new one: a `.blend` file can contain file paths and names from your computer.

## Set up

You need Blender 5.2 or later and Python 3. Some tests also need `ffmpeg`.

```sh
./construire.sh        # builds dist/nemo_kit-<version>.zip
```

The build script expects Blender in `/Applications` on a Mac. Elsewhere, run its two steps by hand:

```sh
python3 langues/anglais.py
blender --command extension build --source-dir nemo_kit --output-dir dist
```

`python3 icones.py` redraws the icons. `disposition.py` rebuilds the **Motion** workspace; `nemo_kit/after.blend` is the ready-made copy that users get. Save it without your own paths in it. Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) to find your way.

## Code

- The code, its comments and its interface texts are written in **French**. Keep it so, even with imperfect French: we will help. Issues and pull requests can be in English or French.
- Each module starts with a docstring that says what it is for, in plain words. Update it when that changes.
- Prefer native Blender data (curves, nodes, constraints, drivers). A file should render on a Blender without Nemo Kit.
- No external package. NumPy comes with Blender.
- Names stored in project files (nodes, properties) must never change: old projects would break.
- Only contribute what you wrote, or code whose licence allows it here. Never add a commercial script, icon set or preset.

## English texts

The English interface is generated. Never edit `nemo_kit/en.json`.

```sh
python3 langues/anglais.py manque     # lists the French texts that have no translation
python3 langues/anglais.py            # writes nemo_kit/en.json
```

Translations are in `langues/en_*.json`, and in `langues/js.json` for the JavaScript files.

## Another language

Simplified Chinese (`zh`) is translated by gasdyueer. The dictionary is `langues/zh.json`, laid out like `nemo_kit/en.json` with `py` and `js` (`noms` is made for you). Later additions go in `langues/zh_*.json`, as plain `"French": "Chinese"` pairs.

```sh
python3 langues/autre.py zh manque todo.json   # what is left to translate, as "French": "English"
python3 langues/autre.py zh                    # checks the dictionary, then writes nemo_kit/zh.json
python3 outils/mots_pieges.py                  # words the code needs as they are
```

The check refuses a placeholder such as `{0}` that was lost or added, changed quotes in a script, and two different effects or effect settings with the same name. In Chinese it also refuses a placeholder that only adds the French plural “s”: `{0} calque{1}` becomes `{0} 个图层`. A text that is not translated yet shows in English, so a dictionary does not have to be complete.

## Tests

`python3 tests/noms.py` finds undefined names. It needs no Blender. `python3 tests/mots_de_blender.py` finds Blender's own words, such as the `Standard` view transform, that a dictionary would translate.

Before a pull request, these need no Blender either:

```sh
python3 outils/limites.py             # the size and the level of each file: nothing may get worse
python3 outils/mots_pieges.py         # names stored in files stay French in every language
python3 outils/modules.py             # rewrites docs/MODULES.md, one line per file
```

The others run inside Blender and print `RESULTAT ok` or `ECHEC`.

```sh
tests/lancer.sh /path/to/output       # quick set, no window
```

The remaining tests open a real window and simulate the mouse and keyboard. They use a separate Blender configuration, so they do not touch yours:

```sh
export R=$PWD                         # this repository
export S=/path/to/a/work/folder       # Blender settings of the tests go in $S/iso
export AK_TESTS=$PWD/tests
tests/refaire.sh                      # builds and installs into $S/iso
tests/un.sh rig                       # runs tests/t_rig.py
```

`BL=/path/to/Blender.app` chooses another Blender. A few tests expect media files in `$S` that are not provided. They are written for a Mac.

## Pull requests

One subject per pull request. Say what changes for the user, and which test shows it. By contributing you agree that your work is published under GPL-3.0-or-later.
