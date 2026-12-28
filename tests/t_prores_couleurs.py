"""Un ProRes exporté dit ses couleurs dans le fichier et dans chaque image, avec du son au milieu ; le relire ne change rien, un autre fichier reste intact"""
import os, re, shutil, sys, wave; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import prores_couleurs as P
from bl_ext.user_default.nemo_kit.footage import add_sound
D = os.path.join(OUT, "prores"); shutil.rmtree(D, ignore_errors=True); os.makedirs(D); A = bpy.ops.nemo_kit
compo(64, 48); sc.render.fps = 25; sc.frame_end = 12; sc.eevee.taa_render_samples = 1; A.add_layer(kind="RECT", color=(1, .5, 0))
with wave.open(D + "/s.wav", "wb") as w: w.setparams((1, 2, 48000, 0, "NONE", "")); w.writeframes(bytes(range(256)) * 450)
add_sound(bpy.context, D + "/s.wav")
def tetes(p): b = open(p, "rb").read(); return [tuple(b[m.start() + 18:m.start() + 21]) for m in re.finditer(b"icpf", b)]
for profil in ("422_HQ", "4444"):
    r = A.export(filepath=f"{D}/{profil}", kind="PRORES", profile=profil); p = f"{D}/{profil}.mov"; t = tetes(p); n = sc.frame_end - sc.frame_start + 1
    ok(f"{profil} : chaque image dit bt709", r == {"FINISHED"} and len(t) == n and set(t) == {(1, 1, 1)}, (r, len(t), n, set(t))); a = open(p, "rb").read(); ok("une seconde fois : plus rien à faire", P.annonce(p) == 0 and open(p, "rb").read() == a)
A.export(filepath=D + "/h", kind="MP4"); a = open(D + "/h.mp4", "rb").read(); ok("un MP4 reste intact", P.annonce(D + "/h.mp4") == 0 and open(D + "/h.mp4", "rb").read() == a)
open(D + "/coupe.mov", "wb").write(open(p, "rb").read()[:2000]); ok("un fichier coupé : rien, sans erreur", P.annonce(D + "/coupe.mov") == 0)
