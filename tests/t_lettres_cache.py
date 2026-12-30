"""Un texte animé lettre par lettre sous un cache : il restait invisible. Un cache plus grand que lui ne change aucun pixel, un cache à moitié le coupe net, un projet d'avant se répare à l'ouverture"""
import os, sys; sys.path.insert(0, os.environ.get("R", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/tests"); os.environ.setdefault("AK_OUT", os.environ.get("OUT", "/tmp"))
import bpy, numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import fx, mattes, text_prets as tp, text_range as tr
C, W, H = bpy.context, 480, 270
def image(nom):
    rendu(nom, 8); i = bpy.data.images.load(sc.render.filepath, check_existing=False); a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); return a.reshape(H, W, 4)[..., :3]
def texte(P, effets=()):
    compo(W, H); sc.frame_set(1); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body, o.data.size, o.data.align_x = "Bonjour", 1, "CENTER"
    i = fx.add(C, o, "texte"); tp.set_use(o, i, list(P))
    for k, v in P.items(): fx.set_param(o, i, tr.SPEC[k], v)
    for k in effets: fx.add(C, o, k)
    fx.rebuild(o); return o
def cache():
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, 0, 0)); r = C.object; C.view_layer.update()
    r.scale = (470 / (r.dimensions.x * 100 / r.scale.x), 2.4 / (r.dimensions.y / r.scale.y), 1); r.ak_x, r.ak_y = 240, 135; return r
MOITIE = {"t_debut": 50}
CAS = {"couleur et opacité": ({"t_couleur": (1, .1, 0, 1), "t_opacite": 40, **MOITIE}, ()), "place, rotation et échelle": ({"t_y": -40, "t_rot": 30, "t_ech": 130}, ()), "lettres floues": ({"t_flou": 12, **MOITIE}, ()), "avec une ombre": ({"t_opacite": 40, **MOITIE}, ("shadow",))}
for nom, (P, effets) in CAS.items():
    o = texte(P, effets); a = image("libre"); r = cache(); mot = mattes.give(C, o, r); b = image("cache"); e = np.abs(a - b)
    ok(nom + " : un grand cache ne change rien", not mot and (a.max(2) > .3).sum() > 3000 and (e > .1).sum() < 20, (mot, int((a.max(2) > .3).sum()), int((b.max(2) > .3).sum()), round(float(e.max()), 2)))
    r.ak_x = 475; d = image("moitie"); e = np.abs(a - d)
    ok(nom + " : un cache à moitié coupe net", d[:, :236].max() < .02 and (e[:, 244:] > .1).sum() < 20 and d[:, 244:].max() > .3, (round(float(d[:, :236].max()), 2), int((e[:, 244:] > .1).sum())))
# un projet d'avant : la découpe y est, sans la marque des lettres
o = texte({"t_opacite": 40, **MOITIE}); r = cache(); mattes.give(C, o, r); neuf = o["ak_mats"]; vieux = neuf.replace(', "lettres"', ""); o.modifiers.remove(o.modifiers["AK Cache"]); o["ak_mats"] = vieux
ok("un projet d'avant se répare", vieux != neuf and mattes.settle(sc) and "AK Cache" in o.modifiers and o["ak_mats"] == neuf); ok("une seule fois", not mattes.settle(sc))
bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="ELLIPSE"); q = C.object; mattes.give(C, q, r); ok("un calque sans texte animé garde sa signature d'avant", len(q.ak_mattes) == 1 and q["ak_mats"] == mattes.sign(q) and "lettres" not in q["ak_mats"], q.get("ak_mats"))
print("FIN", flush=True)
