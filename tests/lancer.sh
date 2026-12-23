#!/bin/zsh
# Usage : lancer.sh <dossier de sortie> — les lots tournent en parallèle
[[ -n $S ]] && export BLENDER_USER_RESOURCES=$S/iso KEASE_USER_FOLDER=$S/kease_lib
B=${BL:-/Applications/Blender.app}/Contents/MacOS/Blender; export AK_TESTS="${0:A:h}" AK_OUT="$1"; D="$1/src"; mkdir -p "$D/seq"
ffmpeg -v error -y -f lavfi -i "color=0x000000@0:s=240x120,format=rgba,drawbox=0:0:120:120:0xC8280A@1:fill:replace=1" -frames:v 1 "$D/mire.png"
ffmpeg -v error -y -f lavfi -i "color=red:s=480x270:r=25:d=1" -f lavfi -i "color=blue:s=480x270:r=25:d=1" -filter_complex "[0][1]concat" -pix_fmt yuv420p "$D/film.mp4"
ffmpeg -v error -y -f lavfi -i "sine=440:d=1" "$D/son.wav"
for i in {0..9}; do h=$(printf '%02X' $((20+i*20))); ffmpeg -v error -y -f lavfi -i "color=0x$h$h$h:s=480x270,format=rgb24" -frames:v 1 "$D/seq/s_00$((10+i)).png"; done
for t in calques texte medias fusion; do "$B" --background --python-exit-code 1 --python "$AK_TESTS/t_$t.py" > "$1/$t.log" 2>&1 & done; wait
grep -hE 'RESULTAT|ENCRE|Traceback|Error' "$1"/{calques,texte,medias,fusion}.log
for f in "$1"/e_*.*(N); do echo "${f:t} $(ffprobe -v error -show_entries stream=codec_name,pix_fmt,width,nb_frames -of csv=p=0 "$f" | tr '\n' ' ')"; done | sort -u -k2
