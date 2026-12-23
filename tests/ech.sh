#!/bin/zsh
# ech.sh <dossier> : fabrique les échantillons de tous les formats, avec ffmpeg et sips
cd "$1"; f() { ffmpeg -v error -y "$@" 2>/dev/null || echo "RATE : ${@[-1]}"; }
# 2 s à 25 i/s : rouge puis bleu, bande blanche à gauche ; son 440 Hz
V=(-f lavfi -i "color=red:s=320x180:r=25:d=1,format=yuv420p[a];color=blue:s=320x180:r=25:d=1,format=yuv420p[b];[a][b]concat,drawbox=0:0:40:180:white:fill" -f lavfi -i "sine=440:d=2:r=48000" -shortest)
A=(-f lavfi -i "color=red:s=320x180:r=25:d=1,format=rgba[a];color=blue:s=320x180:r=25:d=1,format=rgba[b];[a][b]concat,format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lt(X,160),255,0)'")
f $V -c:v libx264 -pix_fmt yuv420p -c:a aac h264.mp4; f $V -c:v libx264 -pix_fmt yuv420p -c:a aac h264.m4v
f $V -c:v libx265 -tag:v hvc1 -pix_fmt yuv420p -c:a aac h265.mp4; f $V -c:v libx265 -pix_fmt yuv420p10le -tag:v hvc1 h265_10.mp4
f $V -c:v prores_ks -profile:v 2 -c:a pcm_s16le prores422.mov; f $A -c:v prores_ks -profile:v 4 -pix_fmt yuva444p10le prores4444.mov
f $A -c:v qtrle -pix_fmt argb animation.mov; f $A -c:v png -pix_fmt rgba pngmov.mov
f $A -c:v libvpx-vp9 -pix_fmt yuva420p vp9alpha.webm; f $A -c:v libvpx -pix_fmt yuva420p -auto-alt-ref 0 vp8alpha.webm; f $V -c:v libsvtav1 -c:a libopus av1.webm
f $V -c:v mpeg4 -q:v 2 -c:a mp3 divx.avi; f $V -c:v libx264 -c:a flac film.mkv; f $V -c:v mpeg2video -b:v 20M -c:a pcm_s16le -ar 48000 film.mxf; f $V -c:v dnxhd -profile:v dnxhr_hq -pix_fmt yuv422p dnxhr.mov
f $V -c:v mjpeg -q:v 2 mjpeg.mov; f $V -c:v mpeg2video -b:v 8M -c:a mp2 film.mpg; f $V -c:v libx264 -c:a aac film.ts; f $V -c:v wmv2 -b:v 4M -c:a wmav2 film.wmv; f $V -c:v libx264 -c:a aac film.3gp; f $V -c:v flv -c:a mp3 -ar 44100 film.flv
f $A -vf "fps=10,split[x][y];[x]palettegen[p];[y][p]paletteuse" -loop 0 anime.gif; f $A -vf fps=10 -c:v libwebp_anim -lossless 1 -loop 0 anime.webp; f $A -vf fps=10 -f apng -plays 0 anime.apng
f -f lavfi -i "color=red:s=320x180:r=30000/1001:d=2" -c:v libx264 -pix_fmt yuv420p ntsc.mp4
I=(-f lavfi -i "color=0xC8280A:s=320x180,format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lt(X,160),255,0)'" -frames:v 1 -update 1); J=(-f lavfi -i "color=0xC8280A:s=320x180,format=rgb24" -frames:v 1 -update 1)
for e in png tiff tga webp; do f $I fixe.$e; done; for e in jpg bmp jp2 dpx ppm; do f $J fixe.$e; done; f -f lavfi -i "color=0xC8280A:s=320x180,format=gbrpf32le" -frames:v 1 -update 1 fixe.exr; f -f lavfi -i "color=0xC8280A:s=320x180,format=gbrpf32le" -frames:v 1 -update 1 fixe.hdr
sips -s format heic fixe.jpg --out fixe.heic >/dev/null; f $J -c:v libaom-av1 -still-picture 1 fixe.avif; f $I fixe.gif; sips -s format pdf fixe.jpg --out fixe.pdf > /dev/null
mkdir -p suites; for e in png jpg tif exr dpx tga jp2; do fm=rgb24; [ $e = exr ] && fm=gbrpf32le; for i in 1 2 3 4 5; do h=$(printf '%02X' $((i*40))); f -f lavfi -i "color=0x$h$h$h:s=64x36,format=$fm" -frames:v 1 -update 1 suites/${e}_$(printf '%04d' $((100+i))).$e; done; done
for e in wav mp3 m4a aac aiff flac ogg opus wma caf ac3; do f -f lavfi -i "sine=440:d=2:r=48000" -ac 2 -strict -2 son.$e; done
command -v gif2webp >/dev/null && gif2webp -quiet anime.gif -o anime.webp
ls | wc -l
