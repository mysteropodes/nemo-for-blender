"""Des copies en dégradé et le moteur 2D : chaque copie a son dégradé entier, comme dans Blender ; et trop de grandes images d'un coup laissent la main à Blender"""
import glob, os, sys, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, lit_calculs, rendu_2d
C, O = bpy.context, bpy.ops.nemo_kit
L_, H_ = 480, 270
def lit(p):
    i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); a = a.reshape(H_, L_, 4) * 255; return a[..., :3] * a[..., 3:] / 255
def exporte(nom, moteur):
    p = os.path.join(OUT, f"{nom}_{moteur}"); [os.remove(f) for f in glob.glob(p + "*")]; O.export("EXEC_DEFAULT", filepath=p, kind="PNG", moteur=moteur); return lit(p + "_0001.png")
def effet(o, sorte, **k):
    C.view_layer.objects.active = o; i = fx.add(C, o, sorte); P = {q[0]: q for q in fx.FX[sorte][3]}; [fx.set_param(o, i, P[n], v) for n, v in k.items()]; return i
def forme(sorte="RECT", x=-1.6, y=.8, l=.35):
    O.add_layer("EXEC_DEFAULT", kind=sorte, color=(.8, .4, .2)); o = C.object; o.location.xy = x, y; o.scale = l, l, 1; return o
def degrade(o, genre=0): effet(o, "degrade", dx=-90, dy=-60, fx=90, fy=60, genre=genre)
def rangee(): o = forme(); degrade(o); effet(o, "repeat", n=5, x=260, y=0)
def grille(): o = forme("ELLIPSE"); degrade(o, 1); effet(o, "repeat", n=4, x=260, y=0); effet(o, "repeat", n=3, x=30, y=230)
def tournee(): o = forme(); degrade(o); effet(o, "repeat", n=5, x=240, y=60, rot=25, ech=80)
def adoucie(): grille(); rangee(); bpy.ops.object.select_all(action="DESELECT"); O.add_layer("EXEC_DEFAULT", kind="ADJUST"); effet(C.object, "blur", rayon=6)
def texte(): O.add_layer("EXEC_DEFAULT", kind="TEXT"); o = C.object; o.data.body = "Nemo"; o.location.xy = -1.6, .5; degrade(o); effet(o, "repeat", n=3, x=20, y=90); return o
def unie(): o = forme(); effet(o, "repeat", n=5, x=260, y=0)
def essaie(f):
    compo(w=L_, h=H_, color=(.2, .3, .5)); sc.frame_start = sc.frame_end = 1; sc.frame_set(1); f(); C.view_layer.update()
    b, r = exporte(f.__name__, "BLENDER"), exporte(f.__name__, "RAPIDE"); d = rendu_2d.dernier; e = np.abs(b - r); g = lambda x: x[:H_ // 6 * 6].reshape(H_ // 6, 6, L_ // 6, 6, 3).mean((1, 3))
    ok(f"{f.__name__} : l'image de Blender, par le moteur", "moteur" in str(d["par"]).lower() and b.std() > 3 and e.mean() < 1.5 and np.abs(g(b) - g(r)).max() < 14, (d["par"], str(d["raison"])[:90], round(float(b.std()), 1), round(float(e.mean()), 2), round(float(np.abs(g(b) - g(r)).max()), 1)))
for f in (unie, rangee, grille, tournee, adoucie, texte):
    try: essaie(f)
    except Exception: traceback.print_exc(); ok(f.__name__, False, "exception")
avant, lit_calculs.PLANCHE = lit_calculs.PLANCHE, 1000
try: compo(w=L_, h=H_, color=(.2, .3, .5)); sc.frame_start = sc.frame_end = 1; rangee(); exporte("planche", "AUTO"); d = rendu_2d.dernier; ok("trop de grandes images : Blender prend la main, et le dit", "grandes images" in str(d["raison"]), (d["par"], str(d["raison"])[:90]))
finally: lit_calculs.PLANCHE = avant
print("FIN")
