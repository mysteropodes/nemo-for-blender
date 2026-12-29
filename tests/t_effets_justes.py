"""L'ombre d'un calque penché reste derrière lui, et « Luminosité et contraste » d'un calque d'effets donne la même image que sur le calque. Un effet d'un projet d'avant garde son ancienne image."""
import os, sys, math; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import folders, fx, fx_clip, fx_juste, fx_pile, precomp
C, N = bpy.context, bpy.ops.nemo_kit
def image(nom, trous=False):
    sc.render.film_transparent = trous; im = sc.render.image_settings; im.media_type, im.file_format, im.color_mode, im.color_depth = "IMAGE", "OPEN_EXR", "RGBA", "32"
    sc.render.filepath = os.path.join(OUT, "justes_" + nom + ".exr"); bpy.ops.render.render(write_still=True); i = bpy.data.images.load(sc.render.filepath, check_existing=False)
    a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); return a.reshape(i.size[1], i.size[0], 4)
def ajoute(o, kind, **v):
    i = fx.add(C, o, kind)
    for k, x in v.items(): o[fx_pile.prop(i, k)] = x
    fx.rebuild(o); return i
def avant(o, i): del o[fx_pile.prop(i, "juste")]; fx.rebuild(o)
def neuf(k, c, w, h):
    N.add_layer("EXEC_DEFAULT", kind=k, color=c); o = C.object; o.scale = (w, h, 1); return o
ecart = lambda a, b: float(np.abs(a - b).max())

# ---- l'ombre, calque à plat puis penché vers nous
for q, nom in ((1.0, "fine"), (0.0, "ancienne")):
    compo(480, 270, (1, 1, 1)); o = neuf("RECT", (1, 0, 0), .5, .8)
    i = ajoute(o, "shadow", direction=90.0, distance=60.0, lissage=8.0, opacite=100.0, couleur=(0, 0, 1, 1), qualite=q); a = image("plat"); avant(o, i); b = image("plat_avant")
    ok(f"{nom} : à plat, la même image qu'avant", ecart(a, b) < 1e-3 and ((a[..., 2] > .5) & (a[..., 0] < .2)).sum() > 1000, ecart(a, b))
    n = lambda a: int(((a[..., 0] > .5) & (a[..., 1] < .2)).sum())      # la surface rouge qu'on voit
    for ang in (50, -50):
        o.rotation_euler = (0, math.radians(ang), 0); vieux = image(f"penche{ang}_avant"); fx_juste.marque(o, i, "shadow"); fx.rebuild(o); neuve = image(f"penche{ang}")
        fx.save(o, [[i, "shadow", False]]); seul = image("sans"); fx.save(o, [[i, "shadow", True]]); s, v, w = n(seul), n(neuve), n(vieux)
        ok(f"{nom} : penché de {ang}, tout le calque se voit devant son ombre", v > .99 * s and s > 1000, (s, v)); avant(o, i)
        if ang < 0: ok(f"{nom} : un projet d'avant garde son image", w < .5 * s and ecart(image("encore"), vieux) < 1e-4, (w, s))

# ---- l'ombre d'un dossier entier, ses deux calques écartés de son milieu
rouge = lambda a: int(((a[..., 0] > .5) & (a[..., 1] < .2)).sum())
for neuve in (True, False):
    compo(480, 270, (1, 1, 1)); L = [neuf("RECT", (1, 0, 0), .3, .5) for _ in range(2)]; L[0].location.x, L[1].location.x = -1.2, 1.2; k = precomp.ctl(folders.new(C, L, "Boite"))
    i = ajoute(k, "shadow", direction=90.0, distance=60.0, lissage=8.0, opacite=100.0, couleur=(0, 0, 1, 1))
    if not neuve: avant(k, i)
    for ang in (0, 50, -50):
        k.rotation_euler = (0, math.radians(ang), 0); a = image(f"dossier{ang}"); fx.save(k, [[i, "shadow", False]]); s, v = rouge(image("sans")), rouge(a); fx.save(k, [[i, "shadow", True]])
        if neuve: ok(f"dossier penché de {ang} : ses calques se voient devant son ombre", v > .99 * s > 1000 and ((a[..., 2] > .5) & (a[..., 0] < .2)).sum() > 1000, (s, v))
        elif ang: ok(f"dossier d'un projet d'avant, penché de {ang} : son image d'alors", v < .8 * s, (s, v))

# ---- luminosité et contraste, sur le calque puis par un calque d'effets
def paire(lum, con, trous=False, op=100.0):
    compo(480, 270, (.1, .1, .1)); o = neuf("RECT", (.5, .25, .1), .6, .6)
    if op < 100: from bl_ext.user_default.nemo_kit import reperes; reperes.T().ensure_opacity(o); o["ak_opacite"] = op
    i = ajoute(o, "bright", lum=float(lum), con=float(con)); a = image("sur", trous); fx.save(o, [])
    N.add_layer("EXEC_DEFAULT", kind="ADJUST"); r = C.object; j = ajoute(r, "bright", lum=float(lum), con=float(con)); return a, image("par", trous), r, j
for lum, con in ((40, 0), (-20, 0), (0, 50), (30, 60), (10, -40), (0, -100)):
    a, b, r, j = paire(lum, con); ok(f"luminosité {lum}, contraste {con} : la même couleur", ecart(a[135, 240], b[135, 240]) < .01, (a[135, 240].round(3).tolist(), b[135, 240].round(3).tolist()))
a, b, r, j = paire(40, 0); avant(r, j); c = image("avant"); ok("un projet d'avant garde son image", ecart(c[135, 240, :3], np.array([.504, .254, .104])) < .004, c[135, 240].tolist())
a, b, r, j = paire(40, 0, True, 50.0); ok("fond transparent : rien ne s'éclaire dans le vide", b[5, 5].max() < 1e-4 and ecart(a[135, 240], b[135, 240]) < .01, (a[135, 240].tolist(), b[135, 240].tolist(), b[5, 5].tolist()))

# ---- copier, coller
fx_clip.held["link"] = False; d = fx_clip.read_fx(r, j, 0, 25); o = neuf("RECT", (1, 1, 1), 1, 1); k, _p = fx_clip.paste_fx(C, o, d, 0, 25); ok("collé, l'effet reste juste", fx_juste.est(o, k))
del d["raw"]["juste"]; k, _p = fx_clip.paste_fx(C, o, d, 0, 25); ok("collé d'un projet d'avant, il garde son image", not fx_juste.est(o, k))
