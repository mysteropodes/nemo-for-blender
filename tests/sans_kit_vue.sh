#!/bin/zsh
# sans_kit_vue.sh [cas,cas…] : fichiers faits par le kit, ouverts dans un Blender nu avec sa fenêtre, scripts refusés puis autorisés ; vue, lecture et rendu comparés à ceux du kit
export AK_SK=$S/out/sk PARTIE=$1; mkdir -p $AK_SK/vide; V=($BL/Contents/MacOS/Blender --no-window-focus --window-geometry 0 0 1800 1100)
if [[ -z $SAUTE ]]; then AK_OUT=$AK_SK perl -e 'alarm 900; exec @ARGV' $V --enable-event-simulate --python tests/taille.py --python tests/t_sans_kit_monte.py > $AK_SK/monte.log 2>&1; fi
export CAS=${1:-$(grep '^CAS' $AK_SK/monte.log | cut -c5- | tr ' ' ',')}; grep -E "ECHEC|rror|POIDS|EXPR|LIEN|MATTE" $AK_SK/monte.log | cut -c1-200
for q in ${=MODES_:-0 1}; do X=$([[ $q == 1 ]] && echo oui || echo nu); SCRIPTS=$q KEASE_USER_FOLDER=$S/kease_lib BLENDER_USER_RESOURCES=$AK_SK/vide AK_MAX=300 perl -e 'alarm 900; exec @ARGV' $V --enable-event-simulate --factory-startup --python tests/sans_kit_nu.py > $AK_SK/$X.log 2>&1
echo "== $X"; grep -E "RATÉ|rror" $AK_SK/$X.log | head -5; /usr/bin/python3 tests/sans_kit_compare.py $AK_SK $X $CAS; done
