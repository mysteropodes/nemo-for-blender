"""Une forme ou un texte avec une ombre ou une lueur sert de cache : le calque se voit à la mesure de ce halo, et non dans tout son rectangle. Un cache d'avant la 0.9.0 garde son image"""
import os, sys; sys.path.insert(0, os.environ.get("R", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/tests"); os.environ.setdefault("AK_OUT", os.environ.get("OUT", "/tmp"))
import bpy, numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import fx, fx_pile, mattes, rendu_2d, text_prets as tp, text_range as tr
C, W, H, sorte = bpy.context, 480, 270, os.environ.get("PARTIE", "")
def lit(p): i = bpy.data.images.load(p, check_existing=False); a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); return a.reshape(H, W, 4)
def image(nom): rendu(nom, 8); return lit(sc.render.filepath)[..., 0]
def pose(o, i, **P):
    for k, v in P.items(): o[fx_pile.prop(i, k)] = v
def calque(kind, *E, anime=None):
    compo(W, H); sc.frame_set(1); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind=kind, color=(1, 1, 1)); o = C.object
    if kind == "TEXT": o.data.body, o.data.size, o.data.align_x = "Bonjour", 1, "CENTER"
    else: o.scale = (.5, .5, 1)
    if anime:
        i = fx.add(C, o, "texte"); tp.set_use(o, i, list(anime))
        for k, v in anime.items(): fx.set_param(o, i, tr.SPEC[k], v)
    for k, P in E: i = fx.add(C, o, k); pose(o, i, **P)
    fx.rebuild(o); C.view_layer.update(); return o
def rect(x=240):
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT", color=(1, 0, 0)); r = C.object; C.view_layer.update()
    r.scale = (470 / (r.dimensions.x * 100 / r.scale.x), 2.6 / (r.dimensions.y / r.scale.y), 1); r.ak_x, r.ak_y = x, 135; return r
BLANC = {"couleur": (1.0,) * 4}
OMBRE, LUEUR = ("shadow", {**BLANC, "opacite": 60.0, "distance": 25.0, "lissage": 20.0}), ("glow", {**BLANC, "rayon": 40.0})
CAS = {"formes": (("rond et ombre", "ELLIPSE", (OMBRE,)), ("rond et ombre nette", "ELLIPSE", (("shadow", {**OMBRE[1], "lissage": 0.0}),)), ("rond et lueur", "ELLIPSE", (LUEUR,))),
       "textes": (("texte et ombre", "TEXT", (OMBRE,)), ("texte et lueur", "TEXT", (LUEUR,)), ("texte, ombre et lueur", "TEXT", (OMBRE, LUEUR)))}
for nom, kind, E in [c for k, L in CAS.items() if sorte in ("", k) for c in L]:
    o = calque(kind, *E); a = image("seul"); r = rect(); mot = mattes.give(C, r, o); b = image("cache"); e = np.abs(a - b)
    ok(nom + " : le cache montre ce qu'on voit du calque", not mot and r.ak_mattes[0].halos and ((a > .1) & (a < .9)).sum() > 900 and e.mean() < .004 and (e > .15).sum() < 60, (mot, int(((a > .1) & (a < .9)).sum()), round(float(e.mean()), 4), int((e > .15).sum())))
if sorte in ("", "reste"):
    calque("ELLIPSE"); nu = image("sans ombre"); o = calque("ELLIPSE", ("shadow", {**OMBRE[1], "couleur": (0.0, 0.0, 0.0, 1.0)})); r = rect()
    mattes.give(C, r, o, "LUMA"); b = image("luminance"); ok("en luminance, une ombre noire ne montre rien", (np.abs(b - nu) > .1).sum() < 20 and (b > .9).sum() > 5000, (int((np.abs(b - nu) > .1).sum()), int((b > .9).sum())))
    o = calque("TEXT", OMBRE, anime={"t_opacite": 0, "t_debut": 50}); a = image("seul"); r = rect(); mattes.give(C, r, o); b = image("cache"); e = np.abs(a - b); ok("les lettres effacées n'ont pas d'ombre non plus", e.mean() < .004 and b[:, 330:].max() < .1 < .9 < b[:, :220].max(), (round(float(e.mean()), 4), round(float(b[:, 330:].max()), 2)))
    o = calque("ELLIPSE", OMBRE); r = rect(); mattes.give(C, r, o); neuf = r["ak_mats"]; a = image("neuf"); r.ak_mattes[0].halos = False; vieux = mattes.sign(r); mattes.settle(sc); b = image("vieux")
    ok("un cache d'avant garde son rectangle et sa signature", "halos" in neuf and "halos" not in vieux and (b > .9).sum() > (a > .9).sum() * 1.2, (int((b > .9).sum()), int((a > .9).sum()))); ok("rien à refaire ensuite", not mattes.settle(sc))
    bpy.ops.nemo_kit.track_matte(do="SET", name=o.name); ok("le choisir de nouveau le met à jour", r.ak_mattes[0].halos and np.abs(image("remis") - a).max() < .02)
    k = r.copy(); sc.collection.objects.link(k); ok("un calque copié garde la marque", k.ak_mattes[0].halos); bpy.data.objects.remove(k)
    pose(o, 1, opacite=0.0); C.view_layer.update(); b = image("éteinte"); ok("le réglage de l'ombre se suit sans rien refaire", (np.abs(b - nu) > .1).sum() < 20, int((np.abs(b - nu) > .1).sum())); pose(o, 1, opacite=60.0)
    fx.drop(o, 1); fx.save(o, []); ok("l'ombre enlevée, la découpe se refait", mattes.settle(sc) and "halos" not in r["ak_mats"])
if sorte in ("", "exports"):
    o = calque("ELLIPSE", OMBRE); r = rect(); mattes.give(C, r, o); p = os.path.join(OUT, "c.svg"); sc.frame_set(8); bpy.ops.nemo_kit.svg("EXEC_DEFAULT", True, filepath=p, suite=False, link=False); t = open(p, encoding="utf-8").read(); ok("SVG : un masque, pas une découpe", "mask=" in t and "clip-path=" not in t, len(t))
    sc.frame_start = sc.frame_end = 8; I = []
    for m in ("AUTO", "BLENDER"): bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=os.path.join(OUT, f"x_{m}_"), kind="PNG", moteur=m); I.append(lit(os.path.join(OUT, next(q for q in sorted(os.listdir(OUT)) if q.startswith(f"x_{m}_"))))[..., 0])
    ok("l'export est le même avec et sans le moteur 2D", np.abs(I[0] - I[1]).max() < .02 and (I[0] > .3).sum() > 5000, (rendu_2d.dernier.get("par"), round(float(np.abs(I[0] - I[1]).max()), 3)))
print("FIN", flush=True)
