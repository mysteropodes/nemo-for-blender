"""Des effets dosés et le moteur 2D : il donne l'image de Blender, ou laisse Blender la faire. PARTIE=image, forme ou effets"""
import glob, os, sys, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import footage, fx, fx_dosage_lu as lu, fx_dosage_pose as pose, fx_pile, pen, pen_points, groupes_3d, mattes, rendu_2d
from mathutils import Vector
C, O = bpy.context, bpy.ops.nemo_kit
L_, H_ = 480, 270; yy, xx = np.mgrid[0:H_, 0:L_]
def lit(p):
    i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); a = a.reshape(H_, L_, 4) * 255; return a[..., :3] * a[..., 3:] / 255
def exporte(nom, moteur):
    p = os.path.join(OUT, f"{nom}_{moteur}"); [os.remove(f) for f in glob.glob(p + "*")]; O.export("EXEC_DEFAULT", filepath=p, kind="PNG", moteur=moteur); return lit(p + "_0001.png")
def image():
    a = np.ones((H_, L_, 4), np.float32); a[..., 0] = .5 + .4 * np.sin(xx / 25); a[..., 1] = .5 + .4 * np.sin(yy / 20); a[..., 2] = .3
    i = bpy.data.images.new("tons", L_, H_); i.pixels.foreach_set(a.ravel()); i.filepath_raw, i.file_format = OUT + "/tons.png", "PNG"; i.save(); footage.add_image(C, OUT + "/tons.png"); C.object.scale = [v * 1.3 for v in C.object.scale]; return C.object      # plus grande que le cadre : le bord d'une image n'est pas l'affaire de cet essai
def effets(): image(); bpy.ops.object.select_all(action="DESELECT"); O.add_layer("EXEC_DEFAULT", kind="ADJUST"); return C.object
def forme(): O.add_layer("EXEC_DEFAULT", kind="ELLIPSE", color=(.8, .4, .2)); return C.object
class R:
    def report(self, *a): pass
def trace(o):
    x = pen_points.new_layer(C, o); groupes_3d.attache(x, o); m = o.matrix_world.inverted()
    pen_points.write(x.data, [{"closed": True, "pts": [[(m @ Vector((*v, 0))) for v in [q] * 3] + [False] for q in ((-3, -3), (.4, -3), (.4, 3), (-3, 3))]}]); pen.cut(R(), C, o, x); mattes.settle(sc)
FAIT = {"image": (image, "tint blur mosaic wipe polar shadow glow"), "forme": (forme, "tint blur wipe shadow glow stroke twirl"), "effets": (effets, "tint blur mosaic glow sharp aberration polar hue vignette")}
ZONES = {"force": 0, "ellipse": 1, "rectangle": 2, "masque": 3}
def essaie(quoi, sorte, zone):
    compo(w=L_, h=H_, color=(.2, .3, .5)); sc.frame_start = sc.frame_end = 1; sc.frame_set(1); o = FAIT[quoi][0]()
    if not fx_pile.fits(o, sorte) or not pose.peut(o, sorte) or zone == 3 and not (quoi != "effets" and trace(o) is None and pose.masques(o, sorte)): return
    C.view_layer.objects.active = o; i = fx.add(C, o, sorte); nom = f"{quoi}_{sorte}_{zone}"; P = {q[0]: q for q in fx.FX[sorte][3]}
    for k, v in dict(rayon=18, force=120, distance=25, fin=50, angle=60).items():
        if k in P: fx.set_param(o, i, P[k], v)
    pose.pose(o, i, sorte); pose.zone(o, i, zone, *(pose.masques(o, sorte)[:1] if zone == 3 else ())); o[f"fx{i}_effet"] = 60.0; o.update_tag(); C.view_layer.update()
    b, r = exporte(nom, "BLENDER"), exporte(nom, "RAPIDE"); d = rendu_2d.dernier; e = np.abs(b - r); g = lambda x: x[:H_ // 6 * 6].reshape(H_ // 6, 6, L_ // 6, 6, 3).mean((1, 3))
    ok(f"{quoi} · {sorte} · {[k for k, v in ZONES.items() if v == zone][0]} : l'image de Blender", b.std() > 3 and e.mean() < 1.5 and np.abs(g(b) - g(r)).max() < 14, (d["par"], str(d["raison"])[:90], round(float(e.mean()), 2), round(float(np.abs(g(b) - g(r)).max()), 1)))
for quoi, (_f, sortes) in FAIT.items():
    if os.environ.get("PARTIE", quoi) != quoi: continue
    for sorte in (os.environ.get("SORTES") or sortes.replace(" ", ",")).split(","):
        for z in ZONES.values():
            try: essaie(quoi, sorte, z)
            except Exception: traceback.print_exc(); ok(f"{quoi} · {sorte} · {z}", False, "exception")
print("FIN")
