"""Enlever le noir : l'image rendue sur du noir est celle de départ, et le noir laisse voir ce qui est dessous"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx
C, A = bpy.context, bpy.ops.nemo_kit
W_, H_ = 320, 180
yy, xx = np.mgrid[0:H_, 0:W_]
a = np.ones((H_, W_, 4), np.float32); t = xx / (W_ - 1)
a[..., 0], a[..., 1], a[..., 2] = t, t * .5, t * (yy > 90)                      # du noir à gauche, de l'orange ou du mauve à droite
i = bpy.data.images.new("feu", W_, H_); i.pixels.foreach_set(a.ravel()); i.filepath_raw = OUT + "/feu.png"; i.file_format = "PNG"; i.save()


def scene(fond):
    from bl_ext.user_default.nemo_kit.footage import add_image
    compo(W_, H_, fond); add_image(C, OUT + "/feu.png"); return C.object


def tout(nom):
    rendu(nom, 1); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); return p.reshape(H_, W_, 4)[..., :3] * 255


def regle(o, n, **v):
    for q in fx.FX["sansnoir"][3]:
        if q[0] in v: fx.set_param(o, n, q, v[q[0]])
    C.view_layer.update()


ecart = lambda p, q: float(np.abs(p - q).max())
lin = lambda c: np.where(c <= .04045, c / 12.92, ((np.clip(c, 0, None) + .055) / 1.055) ** 2.4)
def attendu(noir):
    """En lumière : ce qui reste de l'image, plus le bleu du fond là où elle est transparente"""
    c = lin(a[..., :3]); m = c.max(-1, keepdims=True); k = np.clip((m - noir ** 2.2) / (1 - noir ** 2.2), 0, 1)
    return c * k / np.maximum(m, 1e-5) + (1 - k) * np.array((0, 0, 1))


def loin(p, noir):                                      # sans le bord de l'image ni la ligne où elle change de couleur, que le rendu lisse
    d = np.abs(lin(p / 255) - attendu(noir)); d[86:95] = 0
    return float(d[3:-3, 3:-3].max())

o = scene((0, 0, 0)); avant = tout("n0"); n = fx.add(C, o, "sansnoir"); ok("sur du noir : la même image, partout", ecart(tout("n1"), avant) < 3, ecart(tout("n1"), avant))
regle(o, n, total=50); ok("à moitié aussi", ecart(tout("n2"), avant) < 3)
o = scene((0, 0, 1)); plein = tout("n3"); n = fx.add(C, o, "sansnoir"); p = tout("n4")
ok("sur du bleu : le noir le laisse voir, et la lumière s'y ajoute", loin(p, 0) < .02, loin(p, 0))
regle(o, n, noir=40); p = tout("n5"); ok("noir retiré : plus rien sous le seuil, le reste garde sa lumière", ecart(p[:, 6:118], np.array((0, 0, 255))) < 3 and loin(p, .4) < .02, (p[40, 110], loin(p, .4)))
regle(o, n, total=0, noir=0); ok("à zéro : l'image pleine", ecart(tout("n6"), plein) < 2)
regle(o, n, total=100); b = fx.add(C, o, "blur"); q = tout("n7"); ok("un flou posé après fond avec le reste, sans voile noir", q[40, 40, 2] > 245 and q[40, 160].max() > 180, (q[40, 40], q[40, 160]))
