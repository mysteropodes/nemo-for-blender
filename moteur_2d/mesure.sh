#!/bin/bash
# Mesure le moteur 2D sur une vraie carte graphique, face au kit. À lancer un jour où rien d'autre ne tourne.
#   mesure.sh <dossier de travail du banc> [projet du banc]
# Le dossier est celui de banc.sh, son projet s'appelle kit_11.blend. Le kit de cette branche s'installe à part, dans moteur_2d/profil : celui du banc ne bouge pas. Rien n'est écrit ailleurs, sauf target/ et la bibliothèque du kit, ici.
# Il faut Rust (cargo) et ffmpeg. Trois passages (PASSAGES=1 pour un essai) ; compter une dizaine de minutes, dont l'essentiel pour le kit.
set -u
ICI=$(cd "$(dirname "$0")" && pwd); T=$(cd "$1" && pwd) || exit 1; P=${2:-$T/kit_11.blend}; S="$T/moteur_2d"; R="$S/resultats.txt"
BL=${BL:-/Applications/Blender.app/Contents/MacOS/Blender}; export BLENDER_USER_RESOURCES="$S/profil"; VUES=${VUES:-1,10,25,50,80}
for q in cargo ffmpeg; do command -v $q >/dev/null || { echo "BANC il manque $q"; exit 1; }; done
[ -f "$P" ] || { echo "BANC pas de projet : $P"; exit 1; }
mkdir -p "$S"; : > "$R"
note() { grep -E "BANC|RESULTAT|ECHEC|REF|Error|Traceback" | tee -a "$R"; }
(cd "$ICI" && python3 fabrique_modes.py verifie && cargo build --release --locked) || exit 1
L=$(ls "$ICI"/target/release/libnemo_2d.dylib "$ICI"/target/release/libnemo_2d.so 2>/dev/null | head -1)
case "$L" in *.dylib) F=nemo_2d_macos_arm64.dylib;; *) F=nemo_2d_linux_x64.so;; esac
cp "$L" "$ICI/../nemo_kit/moteurs/$F"                                                                          # celle que l'export du kit appelle
rm -rf "$S/profil" "$S/kit.zip"; (cd "$ICI/../nemo_kit" && zip -qr "$S/kit.zip" . -x '*__pycache__*') || exit 1
"$BL" --offline-mode --command extension install-file -r user_default -e "$S/kit.zip" >/dev/null 2>&1 || { echo "BANC le kit ne s'installe pas"; exit 1; }
echo "BANC debut $(date '+%H:%M:%S') charge $(uptime | sed 's/.*averages*: //')" | note
"$BL" -b --python "$ICI/essai_modes.py" -- "$L" 2>&1 | note                                                    # les 32 modes, sur cette carte
"$BL" -b "$P" --python "$ICI/pont/essai_bascule.py" -- "$L" "$S/bascule" 2>&1 | note                                # une compo refusée passe à Blender
"$BL" -b "$P" --python "$ICI/pont/essai_lettres.py" -- "$L" 2>&1 | note                                            # les lettres bougées par le moteur : la même image que par Blender
"$BL" -b --python "$ICI/essai_tailles.py" -- "$L" 2>&1 | note                                                  # 4K, 8K, milliers de calques
AK_OUT=$(mktemp -d) "$BL" -b --python "$ICI/../tests/t_rendu_2d.py" 2>&1 | note                                       # l'export du kit : par le moteur, et le retour à Blender
for i in $(seq 1 "${PASSAGES:-3}"); do
  "$BL" -b "$P" --python "$ICI/pont/essai.py" -- "$L" "$S/images" 1_,2_,3_,4_,5_,6_,7_,8_ "$VUES" 2>&1 | note              # envoi, dessin, retour, image par image
  "$BL" -b "$P" --python "$ICI/pont/essai_film.py" -- "$L" "$S/films" 1_,2_,3_,4_,5_,6_,7_,8_ 2>&1 | note                  # le film entier, comme l'export du kit
done
"$BL" -b "$P" --python "$ICI/pont/essai.py" -- "$L" "$S/images_4k" 1_,5_ 25 2 2>&1 | note                      # la même chose en 4K
"$BL" -b "$P" --python "$ICI/pont/essai.py" -- "$L" "$S/images" 9_ 25 2>&1 | note                              # flous, ombres et lueurs dans une compo en 4K
"$BL" -b "$P" --python "$ICI/pont/essai_film.py" -- "$L" "$S/films" 9_ 2>&1 | note
"$BL" --factory-startup -P "$ICI/pont/essai_retour.py" -- vue 2>&1 | note                                      # montrer l'image dans la vue de Blender
"$BL" -b "$P" --python "$ICI/pont/reference.py" -- "$S/kit" 16 1_simple,5_modes_de_fusion "$VUES" 2>&1 | note  # les images du kit, à comparer
"$BL" -b "$P" --python "$ICI/pont/reference.py" -- "$S/kit" 16 3_textes,4_effets,7_flou_de_mouvement,8_video 25 2>&1 | note
"$BL" -b --python "$ICI/pont/banc_effets.py" -- "$S/effets.blend" >/dev/null 2>&1                               # images, dégradés, masques, effets de couleur, contours, bords doux, mouvement, vidéos
"$BL" -b "$S/effets.blend" --python "$ICI/pont/essai_effets.py" -- "$L" 2>&1 | note
"$BL" -b "$S/effets.blend" --python "$ICI/pont/essai.py" -- "$L" "$S/images" "" 50 2>&1 | note
"$BL" -b "$S/effets.blend" --python "$ICI/pont/reference.py" -- "$S/kit" 16 a_halos,b_images,c_degrades,d_masques,e_couleurs,f_contours,g_photos_floues,h_bords_doux,i_mouvement,j_videos,k_espace,l_bruits,m_tordus,n_caches,o_blocs,p_reglages,r_croises,s_gardes 50 2>&1 | note
"$BL" -b --python "$ICI/pont/banc_charge.py" -- "$S/charge.blend" >/dev/null 2>&1                               # 300, 1000 et 3000 calques qui bougent tous
"$BL" -b "$S/charge.blend" --python "$ICI/pont/essai.py" -- "$L" "$S/images" "" 50 2>&1 | note
"$BL" -b "$S/charge.blend" --python "$ICI/pont/essai.py" -- "$L" "$S/images_8k" charge_300,charge_3000 50 4 2>&1 | note
"$BL" -b --python "$ICI/pont/banc_3d.py" -- "$S/3d.blend" >/dev/null 2>&1                                       # une scène 3D et des calques : Blender calcule la 3D, le moteur le reste
"$BL" -b "$S/3d.blend" --python "$ICI/pont/essai_3d.py" -- "$L" 2>&1 | note
"$BL" -b "$S/3d.blend" --python "$ICI/pont/essai.py" -- "$L" "$S/images" 7_,8_,9_,10_,11_,12_,13_ 1,50 2>&1 | note
"$BL" -b "$S/3d.blend" --python "$ICI/pont/essai_film.py" -- "$L" "$S/films" 7_,8_,9_,10_,13_ 2>&1 | note
"$BL" -b "$S/3d.blend" --python "$ICI/pont/reference.py" -- "$S/kit" 16 7_scene_3d,8_3d_et_fusion,10_3d_dossiers,11_3d_bouge,12_3d_profondeur,13_3d_couleurs 1,50 2>&1 | note
python3 -c "import numpy, PIL" 2>/dev/null && python3 "$ICI/compare.py" "$S/images" "$S/kit" | tee -a "$R"
echo "BANC fini $(date '+%H:%M:%S') : $R" | note
