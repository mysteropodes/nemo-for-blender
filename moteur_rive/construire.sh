#!/bin/bash
# Construit le lecteur de .riv de cette machine (Mac à puce Apple, Linux x64, Windows x64 dans Git Bash) avec un rive-runtime déjà compilé. RIVE_RT = son dossier.
#   dans rive-runtime/renderer : ../build/build_rive.sh ninja release --with_rive_tools --with_rive_scripting --with_rive_audio=external
set -e
RT="${RIVE_RT:-$HOME/.cache/ae-plugin-deps/rive-runtime}"; L="$RT/renderer/out/release"; ICI="$(cd "$(dirname "$0")" && pwd)"; T="$(mktemp -d)"
NOMS="rive_pls_renderer rive luau_vm luau_compiler rive_harfbuzz rive_sheenbidi rive_yoga miniaudio rive_decoders libpng libjpeg libwebp zlib"
INC=(); for d in "$RT/include" "$RT/renderer/include" "$RT/renderer/src" "$RT/scripting" "$RT/dependencies" "$RT"/renderer/dependencies/*luau*/VM/include "$RT"/renderer/dependencies/*yoga* "$RT"/renderer/dependencies/*libpng* "$RT/renderer/glad" "$RT/renderer/glad/include" "$L/include/libpng" "$L/include"; do INC+=("-I$d"); done
DEF=(-DWITH_RIVE_TOOLS -DWITH_RIVE_TEXT -DRIVE_CANVAS -DRIVE_ORE -DWITH_RIVE_SCRIPTING -DWITH_RIVE_SCRIPTING_LUAU -DWITH_RIVE_AUDIO -DEXTERNAL_RIVE_AUDIO_ENGINE -DWITH_RIVE_LAYOUT -DRELEASE -DNDEBUG -DYOGA_EXPORT=)
C=(-c -std=c++17 -O2 -fno-rtti -fno-exceptions -fvisibility=hidden -include rive_luau.hpp)
case "$(uname -s)" in
Darwin)
  OUT="${1:-$ICI/../nemo_kit/moteurs/lecteur_rive_macos_arm64.dylib}"; mkdir -p "$(dirname "$OUT")"
  A=(-arch arm64 -mmacosx-version-min=12.0); DEF+=(-DORE_BACKEND_METAL -DRIVE_MACOSX)
  LIBS=(); for l in $NOMS; do LIBS+=("$L/lib$l.a"); done
  FW=(); for f in Metal QuartzCore Cocoa IOKit CoreText AudioToolbox CoreAudio AVFoundation CoreMedia; do FW+=(-framework "$f"); done
  clang++ "${C[@]}" "${A[@]}" "${DEF[@]}" "${INC[@]}" "$ICI/lecteur.cpp" -o "$T/lecteur.o"
  clang++ "${C[@]}" "${A[@]}" -fobjc-arc "${DEF[@]}" "${INC[@]}" "$ICI/surface_metal.mm" -o "$T/surface.o"
  clang++ "${A[@]}" -flto=full -fobjc-arc -dynamiclib -install_name @rpath/lecteur_rive.dylib -Wl,-dead_strip -Wl,-exported_symbol,'_rvn_*' "$T/lecteur.o" "$T/surface.o" "${LIBS[@]}" "${FW[@]}" -o "$OUT"
  strip -x "$OUT"; codesign -f -s - "$OUT" 2>/dev/null; lipo -info "$OUT" ;;
Linux)
  OUT="${1:-$ICI/../nemo_kit/moteurs/lecteur_rive_linux_x64.so}"; mkdir -p "$(dirname "$OUT")"
  DEF+=(-DORE_BACKEND_GL -DRIVE_DESKTOP_GL)
  LIBS=(); for l in $NOMS; do LIBS+=("$L/lib$l.a"); done
  for f in lecteur surface_gl; do clang++ "${C[@]}" -fPIC "${DEF[@]}" "${INC[@]}" "$ICI/$f.cpp" -o "$T/$f.o"; done
  echo '{ global: rvn_*; local: *; };' > "$T/noms"
  clang++ -shared -static-libstdc++ -static-libgcc -Wl,--gc-sections -Wl,--version-script="$T/noms" -Wl,-z,defs "$T/lecteur.o" "$T/surface_gl.o" -Wl,--start-group "${LIBS[@]}" -Wl,--end-group -lpthread -ldl -lm -o "$OUT"
  strip --strip-unneeded "$OUT" ;;
*)
  OUT="${1:-$ICI/../nemo_kit/moteurs/lecteur_rive_windows_x64.dll}"; mkdir -p "$(dirname "$OUT")"
  DEF+=(-DORE_BACKEND_GL -DORE_BACKEND_D3D11 -DORE_BACKEND_D3D12 -DRIVE_DESKTOP_GL -DRIVE_WINDOWS -D_USE_MATH_DEFINES -DNOMINMAX)
  LIBS=(); for l in $NOMS; do LIBS+=("$(ls "$L/$l.lib" "$L/lib$l.lib" 2>/dev/null | head -1)"); done
  for f in lecteur surface_gl; do clang++ "${C[@]}" -fms-runtime-lib=static "${DEF[@]}" "${INC[@]}" "$ICI/$f.cpp" -o "$T/$f.o"; done
  clang++ -shared -fuse-ld=lld -fms-runtime-lib=static "$T/lecteur.o" "$T/surface_gl.o" "${LIBS[@]}" -ld3d11 -ld3d12 -ldxgi -ldxguid -ld3dcompiler -lgdi32 -luser32 -lole32 -lshlwapi -lws2_32 -lwinmm -o "$OUT" ;;
esac
ls -la "$OUT"
