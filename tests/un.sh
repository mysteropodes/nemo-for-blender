#!/bin/zsh
# un.sh <nom du test> [sortie] [nb d'erreurs montrées] : lance tests/t_<nom>.py dans la configuration d'essai $S/iso
N=${2:-$1}; T=t_$1; [[ -n $AK_EN ]] && T=en; export AK_T=t_$1; mkdir -p $S/out/$N; KEASE_USER_FOLDER=$S/kease_lib BLENDER_USER_RESOURCES=$S/iso AK_OUT=$S/out/$N perl -e 'alarm 75; exec @ARGV' ${BL:-/Applications/Blender.app}/Contents/MacOS/Blender --no-window-focus --enable-event-simulate --window-geometry 0 0 1800 1100 --python "$R/tests/taille.py" --python "$R/tests/$T.py" > $S/out/$N.log 2>&1
echo "== $N : $(grep -c 'RESULTAT ok' $S/out/$N.log) ok, $(tail -1 $S/out/$N.log | cut -c1-60)"; grep -vE '^ +\|' $S/out/$N.log | grep -E "ECHEC|rror|nemo_kit/|t_$1" | cut -c1-230 | head -${3:-20}
