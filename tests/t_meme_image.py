"""Un gros projet fabriqué et rendu par la version d'avant (VIEUX : son dossier « gros ») s'ouvre ici et donne les mêmes images"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import numpy as np
V, D, F = os.environ.get("VIEUX", ""), OUT + "/meme", (0, 7, 13, 25, 38, 50, 61, 74)
if not os.path.exists(V + "/gros.blend"): print("A PART pas de projet d'avant à comparer"); print("FIN"); sys.exit()
os.makedirs(D, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=V + "/gros.blend"); sc = bpy.context.scene; print("DIT", sc.name, len(sc.objects), flush=True)
def lu(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], 4)[::-1]; bpy.data.images.remove(i); return v[..., :3] * v[..., 3:]
for q in F:
    sc.frame_set(q); sc.render.filepath = f"{D}/ici_{q}.png"; bpy.ops.render.render(write_still=True); a, b = lu(f"{V}/kit_{q}.png"), lu(f"{D}/ici_{q}.png")
    d = np.abs(a - b).max(2) * 255; y, z = np.nonzero(d > 8); ok(f"image {q} : comme avant", d.mean() < .1 and (d > 8).mean() < .0005, (round(float(d.mean()), 4), len(z), (int(z.min()), int(y.min()), int(z.max()), int(y.max())) if len(z) else ""))
print("FIN")
