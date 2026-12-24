#!/bin/bash
# Télécharge et compile le rive-runtime officiel (licence MIT) dans rive-runtime/, à la version demandée ; construire.sh en tire ensuite notre lecteur. De 10 minutes à une heure.
set -e
RIVE="${RIVE:-3b0a06b6661af0a1d5cf729e194a1210f2d6cfb4}"
[ -d rive-runtime/.git ] || git init -q rive-runtime
cd rive-runtime
git config core.longpaths true
git fetch -q --depth 1 https://github.com/rive-app/rive-runtime "$RIVE"
git checkout -q FETCH_HEAD
cd renderer
case "$(uname -s)" in MINGW*|MSYS*) PATH="$(ls -d "/c/Program Files (x86)/Windows Kits/10/bin/10."*/x64 | sort -V | tail -1):$PATH" ;; esac       # fxc, le compilateur de shaders de Windows
[ "$(uname -s)" = Darwin ] && GL=() || GL=(--no-lto)                       # hors du Mac : du code ordinaire, que tout assembleur de liens sait lire
[ "$(uname -s)" = Linux ] && GL+=(--with-pic)
../build/build_rive.sh ninja release "${GL[@]}" --with_rive_tools --with_rive_scripting --with_rive_audio=external -- \
  rive_pls_renderer rive luau_vm luau_compiler rive_harfbuzz rive_sheenbidi rive_yoga miniaudio rive_decoders libpng libjpeg libwebp zlib
cd ..
rm -rf .git tests/unit_tests/assets renderer/out/release/obj build/dependencies    # ce que le lecteur ne lit pas
ls -la renderer/out/release
