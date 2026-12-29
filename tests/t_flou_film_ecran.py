"""« Flou de mouvement d'une vidéo » dans une compo : même vitesse et même durée, une image floue par image, seul ou avec un ralenti ; enlevé, la vidéo d'origine revient"""
import shutil, subprocess, sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import ralenti, ralenti_ui as r
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
F, N = os.path.join(OUT, "disque_flou.mp4"), 20
Y, X = np.mgrid[0:180, 0:320]; FOND = 60 + 25 * np.sin(X / 9) * np.sin(Y / 7)
def image(i): a = np.repeat(FOND[..., None], 3, 2); d = np.hypot(X - 60 - 8 * i, Y - 60); a[d < 24] = np.stack([235 - 1.5 * d, 40 + 2 * d, 30 + 0 * d], -1)[d < 24]; return a.clip(0, 255).astype(np.uint8)
def etale(q): return float((np.clip(q[56:64, :, 0].astype(float).mean(0) - 95, 0, None) > 8).sum())
def ecrite(q):
    import OpenImageIO as oiio
    return oiio.ImageInput.open(os.path.join(os.path.dirname(bpy.path.abspath(image_node(R["o"]).image.filepath)), f"r_{q + 1:06d}.jpg")).read_image("uint8")
def film():
    p = subprocess.Popen([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x180", "-r", "25", "-i", "-", "-c:v", "libx264", "-crf", "4", "-pix_fmt", "yuv420p", F], stdin=subprocess.PIPE)
    for i in range(N): p.stdin.write(image(i).tobytes())
    p.stdin.close(); p.wait()
def commence():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=4, color=(0, 0, 0), mode="2D")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "travail_flou.blend"))
def importe():
    with vue(): bpy.ops.nemo_kit.import_footage(filepath=F, files=[{"name": "disque_flou.mp4"}], directory=OUT + "/")
    o = R["o"] = bpy.context.view_layer.objects.active; ralenti.adopt(o, S()); R["span"] = T.span_of(o, S()); R["avant"] = {k: o[k] for k in ("ak_first", "ak_n", "ak_fps")}, image_node(o).image
    ok("sans flou, à vitesse normale, il n'y a rien à fabriquer", ralenti.prevoit(o, S(), 100) is None); p = ralenti.prevoit(o, S(), 100, 360); ok("avec : chaque image de la vidéo, à sa cadence", p and abs(p[0] - 25) < .01 and ralenti.combien(o, p, 360) == N, p)
def fait(**k):
    def f():
        T.pick(bpy.context, [R["o"]])
        with vue(): bpy.ops.nemo_kit.ralenti("EXEC_DEFAULT", **k)
    return [f, quand(lambda: not r._etat and not r._trouve, 3, 3000), rien]
def pose():
    o, n = R["o"], etale(image(5)); e = etale(ecrite(5)) - n; ok("même durée, même cadence, images floues", o["ak_n"] == N and abs(o["ak_fps"] - 25) < .01 and o[ralenti.FLOU] == 360 and T.span_of(o, S()) == R["span"] and 3 <= e <= 11, (o["ak_n"], e, T.span_of(o, S()), R["span"]))
def lent():
    o, n = R["o"], etale(image(5)); e = etale(ecrite(10)) - n; ok("avec un ralenti : flou deux fois plus court, images entre les vraies", abs(o["ak_fps"] - 50) < .01 and o["ak_n"] == 2 * N and 1 <= e <= 7, (o["ak_fps"], o["ak_n"], e))
def rendu():
    o = R["o"]; ok("enlevé : la vidéo d'origine revient", ({k: o[k] for k in R["avant"][0]}, image_node(o).image) == R["avant"] and ralenti.FLOU not in o)
def fenetre():
    T.pick(bpy.context, [R["o"]])
    with vue(): bpy.ops.nemo_kit.ralenti("INVOKE_DEFAULT", flou=180)
deroule([esc, film, commence, importe, rien, *fait(v=100, images="FLUIDE", son="MUET", flou=360), pose, shot("flou_film"), *fait(v=50, images="FLUIDE", son="MUET", flou=360), lent, *fait(v=100, images="AUCUNE", son="MUET"), rendu, fenetre, rien, rien, shot("flou_film_fenetre")])
