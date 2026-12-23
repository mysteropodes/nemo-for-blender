"""Tous les formats d'image, de vidéo et de son : chacun donne un calque de la bonne taille, de la bonne durée, avec sa transparence et son son."""
import os, sys, glob, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import footage, remap, sound, layers
D = os.environ["S"] + "/ech/"; C = bpy.context
def webp_lu():
    from bl_ext.user_default.nemo_kit import machine; import subprocess
    return subprocess.run([machine.ffmpeg(), "-nostdin", "-v", "error", "-i", D + "anime.webp", "-f", "null", "-"], capture_output=True).returncode == 0
def un(f, **k):
    for o in list(bpy.data.objects): 
        if o.type != "CAMERA": bpy.data.objects.remove(o)
    sc.frame_set(0); n = set(bpy.data.objects); 
    try: r = bpy.ops.nemo_kit.import_footage(filepath=D + f, **k)
    except RuntimeError as e: return None, str(e).strip()[:150]
    o = next((o for o in bpy.data.objects if o not in n), None); return o, r
compo(320, 180); sc.render.fps = 24; sc.frame_end = 100
bpy.context.scene.render.image_settings.file_format = "PNG"
i = bpy.data.images.load(D + "fixe.png"); i.pixels[0]; i.file_format = "WEBP"; i.filepath_raw = D + "fixe.webp"; i.save(); bpy.data.images.remove(i)
for f in sorted(os.listdir(D)):
    e = f.rsplit(".", 1)[-1]
    if not os.path.isfile(D + f): continue
    if f.startswith("son."):
        o, r = un(f); d = (o.ak_sortie - o.ak_entree + 1) if o else 0; ok("son " + e, o is not None and "ak_son" in o and abs(d - 48) <= 3, r if o is None else d); continue
    o, r = un(f)
    if o is None and f == "anime.webp" and not webp_lu(): print("INFO ffmpeg trop ancien pour les WebP animés : refus attendu"); continue
    if o is None: ok(f, False, r); continue
    if f == "fixe.pdf": continue
    if f.startswith("fixe"):
        p = rendu("f_" + f, 0); a, b = p(80, 90), p(240, 90); al = e in {"png", "tiff", "tga", "webp"}; c = (229, 111, 56, 255) if e in {"exr", "hdr"} else (200, 40, 10, 255); k = 20 if e == "gif" else 8
        ok(f, tuple(round(v, 2) for v in o.dimensions[:2]) == (3.2, 1.8) and proche(a, c, k) and proche(b, (0, 0, 0, 255) if al else c, k), (tuple(o.dimensions[:2]), a, b)); continue
    d = o.ak_sortie - o.ak_entree + 1; p, q = rendu("v1_" + f, 6), rendu("v2_" + f, 40); al = any(k in f for k in ("4444", "animation", "pngmov", "alpha", "anime"))
    a, b, c = p(100, 90), q(100, 90), q(240, 90); son = "ak_son" in o
    ok(f, abs(d - 48) <= 1 and a[0] > 150 > a[2] and (b[2] > 150 > b[0] or "ntsc" in f) and (c[2] < 20 if al else "ntsc" in f or c[2] > 150), "duree %d ips %.3f son %s rouge %s bleu %s droite %s" % (d, o.get("ak_fps", 0), son, a[:3], b[:3], c[:3]))
for e in "png jpg tif exr dpx tga jp2".split():
    for o in list(bpy.data.objects): 
        if o.type != "CAMERA": bpy.data.objects.remove(o)
    sc.frame_set(0)
    try: bpy.ops.nemo_kit.import_footage(directory=D + "suites/", files=[{"name": "%s_%04d.%s" % (e, 100 + i, e)} for i in range(1, 6)], sequence=True)
    except RuntimeError as x: ok("suite " + e, False, str(x)[:100]); continue
    o = bpy.context.object
    if o is None: ok("suite " + e, False); continue
    v = [rendu("s_" + e, k)(160, 90)[0] for k in (0, 4)]; w = (110, 229) if e == "exr" else (40, 200); ok("suite " + e, abs(v[0] - w[0]) < 13 and abs(v[1] - w[1]) < 13 and o.ak_sortie - o.ak_entree == 4, (v, o.ak_sortie - o.ak_entree + 1))
