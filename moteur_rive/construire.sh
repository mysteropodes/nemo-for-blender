#!/bin/bash
# Construit le lecteur de .riv (macOS arm64) avec un rive-runtime déjà compilé. RIVE_RT = son dossier.
#   dans rive-runtime/renderer : ../build/build_rive.sh ninja release --with_rive_tools --with_rive_scripting --with_rive_audio=external
set -e
RT="${RIVE_RT:-$HOME/.cache/ae-plugin-deps/rive-runtime}"; L="$RT/renderer/out/release"; ICI="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$ICI/../nemo_kit/moteurs/lecteur_rive_macos_arm64.dylib}"; mkdir -p "$(dirname "$OUT")"
INC=(); for d in "$RT/include" "$RT/renderer/include" "$RT/scripting" "$RT/dependencies" "$RT"/renderer/dependencies/*luau*/VM/include "$RT"/renderer/dependencies/*yoga* "$RT"/renderer/dependencies/*libpng* "$L/include/libpng"; do INC+=("-I$d"); done
LIBS=(); for l in rive_pls_renderer rive luau_vm luau_compiler rive_harfbuzz rive_sheenbidi rive_yoga miniaudio rive_decoders libpng libjpeg libwebp zlib; do LIBS+=("$L/lib$l.a"); done
FW=(); for f in Metal QuartzCore Cocoa IOKit CoreText AudioToolbox CoreAudio AVFoundation CoreMedia; do FW+=(-framework "$f"); done
O="$(mktemp -d)/lecteur.o"
clang++ -c -std=c++17 -O2 -arch arm64 -mmacosx-version-min=12.0 -fobjc-arc -fno-rtti -fno-exceptions -fvisibility=hidden -include rive_luau.hpp \
  -DWITH_RIVE_TOOLS -DWITH_RIVE_TEXT -DRIVE_CANVAS -DRIVE_ORE -DWITH_RIVE_SCRIPTING -DWITH_RIVE_SCRIPTING_LUAU -DWITH_RIVE_AUDIO -DEXTERNAL_RIVE_AUDIO_ENGINE \
  -DWITH_RIVE_LAYOUT -DRELEASE -DNDEBUG -DYOGA_EXPORT= -DORE_BACKEND_METAL -DRIVE_MACOSX "${INC[@]}" "$ICI/lecteur.mm" -o "$O"
clang++ -arch arm64 -mmacosx-version-min=12.0 -flto=full -fobjc-arc -dynamiclib -install_name @rpath/lecteur_rive.dylib -Wl,-dead_strip \
  -Wl,-exported_symbol,'_rvn_*' "$O" "${LIBS[@]}" "${FW[@]}" -o "$OUT"
strip -x "$OUT"; codesign -f -s - "$OUT" 2>/dev/null
ls -la "$OUT"; lipo -info "$OUT"
