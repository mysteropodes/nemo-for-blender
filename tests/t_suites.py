"""Suites d'images : PNG 8 et 16 bits, EXR, TIFF et JPEG, relues par Blender. Un vieux projet garde ses PNG 8 bits, et la compo retrouve ses réglages"""
import os, shutil, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import export_images, renders
C, A = bpy.context, bpy.ops.nemo_kit; D = os.path.join(OUT, "suites"); shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
compo(160, 90); sc.frame_start, sc.frame_end = 1, 1; sc.eevee.taa_render_samples = 1; A.add_layer(kind="RECT", color=(1, .5, 0)); C.object.scale = (.3, .3, 1)
garde = renders._keep(sc)
PROF = {"PNG8": 8, "PNG16": 16, "EXR16": 1, "EXR32": 2}                # écrit dans le fichier même : bits du PNG, sorte de nombre de l'EXR (1 : 16 bits, 2 : 32 bits)
def bits(p):
    b = open(p, "rb").read(4000); return b[24] if p.endswith(".png") else b[b.index(b"chlist") + 13] if p.endswith(".exr") else None
for k, (_n, _d, _f, _b, alpha, fin) in export_images.SORTES.items():
    r = A.export(filepath=f"{D}/{k}", kind="PNG", image=k); L = sorted(f for f in os.listdir(D) if f.startswith(k + "_"))
    ok(f"{k} : un fichier {fin}", r == {"FINISHED"} and len(L) == 1 and all(f.endswith(fin) for f in L), L)
    i = bpy.data.images.load(f"{D}/{L[0]}", check_existing=False); q = lambda x, y: tuple(round(v, 3) for v in i.pixels[(y * 160 + x) * 4:][:4])
    ok(f"{k} : profondeur", bits(f"{D}/{L[0]}") == PROF.get(k), bits(f"{D}/{L[0]}")); coin, milieu = q(2, 2), q(80, 45)
    ok(f"{k} : fond {'transparent' if alpha else 'opaque'}, calque orange", (coin[3] == 0) == alpha and milieu[3] == 1 and milieu[0] > .95 and milieu[2] < .06, (coin, milieu))
ok("les réglages de la compo reviennent", renders._keep(sc) == garde and not renders._now)
q = renders.add(sc, D + "/vieux", "PNG"); ok("sans choix : PNG 8 bits, comme avant", q.image == "PNG8"); q.image = "EXR16"
q = renders.add(sc, D + "/suivant", "PNG"); ok("un nouvel élément reprend la sorte d'images", q.image == "EXR16"); sc.ak_rendus.clear()
renders.script([(sc, D + "/script.exr"), (sc, D + "/script2.tif")]); ok("un script qui demande .exr ou .tif l'obtient", all(any(f.startswith(a) and f.endswith(b) for f in os.listdir(D)) for a, b in (("script_", ".exr"), ("script2_", ".tif"))), os.listdir(D))
