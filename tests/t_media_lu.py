"""Couleurs et transparence d'un média : les bords fondus dans du noir retrouvent leur couleur, la transparence s'inverse ou s'oublie, avec des effets par-dessus, partout où le fichier se montre"""
import os, shutil, subprocess, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import aplats, fx, media_lu as M
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
C, N = bpy.context, bpy.ops.nemo_kit; compo(64, 64)
a = np.zeros((64, 64, 4), np.uint8); a[:, :32] = (200, 100, 50, 255); a[:, 32:] = (100, 50, 25, 128)          # la même couleur ; à droite, à moitié transparente et fondue dans du noir
def fichier(f, *k): p = os.path.join(OUT, f); subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "64x64", "-r", "25", "-i", "-", *k, p], input=a.tobytes() * 10, check=True); return p
F = {"image": fichier("fondu.png", "-frames:v", "1"), "vidéo": fichier("fondu.mov", "-c:v", "qtrle", "-pix_fmt", "argb")}
def pose(p):
    for o in [o for o in sc.objects if o.type == "MESH"]: bpy.data.objects.remove(o)
    N.import_footage(filepath=p, files=[{"name": os.path.basename(p)}], directory=OUT + "/"); return C.object
def vu(): sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"; sc.render.filepath = OUT + "/ml.png"; bpy.ops.render.render(write_still=True); i = bpy.data.images.load(OUT + "/ml.png", check_existing=False); i.alpha_mode = "STRAIGHT"; p = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], 4) * 255; bpy.data.images.remove(i); return p[20, 14], p[20, 50]
fond = next((o for o in sc.objects if "ond" in o.name), None)
for w in (sc.world,): print("INFO", [o.name for o in sc.objects], sc.render.film_transparent)
proche = lambda p, q, e=6: np.abs(np.array(p) - q).max() < e
for k, p in F.items():
    o = pose(p); d = vu(); print("INFO", k, d); N.media_lu(espace="sRGB", alpha="NOIR"); g = vu(); print("INFO", k, g)
    ok(f"{k} : fondu dans du noir, la couleur revient", g[1][0] > d[1][0] * 1.25 and proche(g[0], d[0], 2), (d, g))
    N.media_lu(espace="sRGB", alpha="SANS"); q = vu(); ok(f"{k} : sans transparence, tout est plein", proche(q[1][:3], (100, 50, 25), 4), q)
    N.media_lu(espace="sRGB", alpha="INVERSE"); q = vu(); ok(f"{k} : inversée, le plein disparaît", q[0][:3].max() < 30 or q[0][3] < 5, q)
    N.media_lu(espace="sRGB", alpha="NOIR"); i = fx.add(C, o, "invert"); fx.set_param(o, i, next(q for q in fx.FX["invert"][3] if q[0] == "total"), 100.0); fx.rebuild(o); e = vu(); fx.save(o, []); fx.rebuild(o); q = vu(); ok(f"{k} : un effet posé puis retiré rend la même image", proche(q[1], g[1], 2) and not proche(e[1], g[1], 20), (e, q))
    N.media_lu(espace="sRGB", alpha="DIRECTE"); fx.add(C, o, "invert"); fx.rebuild(o); N.media_lu(espace="sRGB", alpha="NOIR"); z = vu(); ok(f"{k} : corrigé sous un effet déjà posé, même résultat", proche(z[1], e[1], 2), (z[1], e[1])); fx.save(o, []); fx.rebuild(o)
    ok(f"{k} : le calque reste une image pour le reste du kit", aplats.color_source(o).type == "TEX_IMAGE"); N.duplicate(); n = C.object; N.media_lu(espace="sRGB", alpha="DIRECTE"); q = vu(); ok(f"{k} : directe, il ne reste rien, dans la copie non plus", M.CLE not in image_node(n).image and not [x for m in bpy.data.materials if m.node_tree for x in m.node_tree.nodes if x.name.startswith("AK_media")], [(m.name, m.users, x.name, x.get("ak_de"), [(y.name, y.image and y.image.name) for y in m.node_tree.nodes if y.type == "TEX_IMAGE"]) for m in bpy.data.materials if m.node_tree for x in m.node_tree.nodes if x.name.startswith("AK_media")])
o = pose(F["image"]); a0 = vu(); N.media_lu(espace="Non-Color", alpha="NOIR"); ok("l'espace de couleur change", image_node(o).image.colorspace_settings.name == "Non-Color" and vu()[0][1] > a0[0][1] + 20); o = pose(F["image"]); ok("importé de nouveau : lu de la même façon", [n for n in o.material_slots[0].material.node_tree.nodes if n.name.startswith("AK_media")])
# un effet qui relit l'image ailleurs, et un cache d'un autre calque, la lisent corrigée aussi
N.media_lu(espace="sRGB", alpha="INVERSE"); r0 = vu(); i = fx.add(C, o, "blur"); fx.rebuild(o); r1 = vu(); print("INFO flou", [q[0] for q in fx.FX["blur"][3]], r0, r1); ok("un flou relit l'image corrigée : le plein reste creux, l'autre côté reste", r1[0][3] < 60 and r1[1][3] > 100, (r0, r1))
