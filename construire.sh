#!/bin/zsh
# Fabrique dist/nemo_kit-<version>.zip. « construire.sh mac » : version pour Mac seulement, sans les moteurs de Windows et Linux ; Blender refuse de l'installer ailleurs
cd "${0:A:h}"; mkdir -p dist; python3 langues/anglais.py || exit 1; python3 outils/limites.py || exit 1; python3 moteur/liste_roues.py
SRC=nemo_kit
if [[ $1 == mac ]]; then
  SRC=$(mktemp -d)/nemo_kit; cp -R nemo_kit $SRC; rm -rf $SRC/wheels $SRC/**/__pycache__(N); M=$SRC/blender_manifest.toml
  sed -i '' -e '/^wheels = \[/,/\]/d' -e 's/^license = /platforms = ["macos-arm64"]\n&/' $M
fi
${BL:-/Applications/Blender.app}/Contents/MacOS/Blender --command extension build --source-dir $SRC --output-dir dist | grep -vE '^$|quit'
