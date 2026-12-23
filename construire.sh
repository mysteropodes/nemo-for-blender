#!/bin/zsh
# Fabrique dist/nemo_kit-<version>.zip
cd "${0:A:h}"; mkdir -p dist; python3 langues/anglais.py || exit 1; python3 moteur/liste_roues.py; ${BL:-/Applications/Blender.app}/Contents/MacOS/Blender --command extension build --source-dir nemo_kit --output-dir dist | grep -vE '^$|quit'
