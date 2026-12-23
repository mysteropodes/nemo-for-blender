#!/bin/zsh
# refaire.sh [tout] [script] : construit, installe dans l'essai $S/iso ; « tout » refait aussi le démarrage
B() { KEASE_USER_FOLDER=$S/kease_lib BLENDER_USER_RESOURCES=$S/iso perl -e 'alarm 55; exec @ARGV' ${BL:-/Applications/Blender.app}/Contents/MacOS/Blender "$@"; }
V=$(sed -n 's/^version = "\(.*\)"/\1/p' "$R/nemo_kit/blender_manifest.toml")
"$R/construire.sh" >/dev/null; B --command extension install-file -r user_default -e "$R/dist/nemo_kit-$V.zip" 2>&1 | grep -iE 'error|trace'
if [[ $1 == tout ]]; then [[ -f $DEPART ]] && cp "$DEPART" $S/iso/config/startup.blend   # DEPART : un fichier de démarrage à essayer, facultatif
AK_SHOT=$S/out/d1.png B --no-window-focus --enable-event-simulate --window-geometry 0 0 1800 1100 --python "$R/tests/taille.py" --python "$R/disposition.py" -- --enregistrer 2>&1 | grep -E 'rror|Trace|line|AIRES|BORD|REGIONS|VOLETS'; shift; fi
[[ -n $1 ]] && B --no-window-focus --enable-event-simulate --window-geometry 0 0 1800 1100 --python $1 2>&1 | grep -vE '^$|^Info|Read|blend  '
true
