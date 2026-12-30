# Dans la vue, un calque d'effets d'une compo posée « par sa caméra » n'agit que sur ce qui est dessous, et ses modes de fusion et ses dossiers se voient comme au rendu
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import comp_layer as cl, film_marques, film_pile, film_vue, fx, reperes
K, PARTIE = {}, os.environ.get("PARTIE") or "plat"
def neuve(n, mode):
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT", preset="CUSTOM", width=480, height=270, fps=25, seconds=2, color=(0, 0, 0), mode=mode, comp_name=n)
    K[n] = S(); S().eevee.taa_render_samples = S().eevee.taa_samples = 8
def origine():
    """Un grand rouge, un calque d'effets qui inverse, un petit bleu au-dessus"""
    neuve("Origine", "3D"); o = ajoute("SOLID", color=(.9, .1, .1)); o.scale = (.6, .8, 1); K["r"] = o
    K["e"] = a = ajoute("ADJUST"); sel(a)
    with vue(): bpy.ops.nemo_kit.fx_add(kind="invert")
    K["b"] = b = ajoute("SOLID", color=(.1, .2, .9)); b.scale = (.2, .3, 1); sel(None)
    S().camera.location.x += 1
    if PARTIE == "volume":                              # rien n'est à plat pour la caméra : une scène par tranche
        for x in (o, b): x["ak_3d"] = True; x.rotation_euler = (.5, .4, 0)
    W().view_layer.update()
def pose():
    neuve("Hote", "2D")
    with vue(): k = cl.place(bpy.context, K["Origine"])
    ok("montrée par sa caméra", film_marques.FILM in k); sel(None)
def ouvre(n):
    def f(): W().scene = K[n]; cl.settle(S())
    return f
def pareil(n, **P):
    """La vue et le rendu ne lissent pas pareil : chaque pixel se compare à ses voisins de deux pixels. P : ce qu'on y voit"""
    def f():
        if fusion.LIVE: fusion_vue.refresh(S())
        lisse(); (v, _a), (x, _b) = posee(), rendu(n); image(n + "_vue", v); V = [np.roll(np.roll(x, i, 1), j, 0) for i in range(-2, 3) for j in range(-2, 3)]
        d = np.maximum(np.min(V, 0) - v, v - np.max(V, 0)).max(2) * 255 * C["dedans"]; ok("vue = rendu, " + n, float((d > 4).mean()) < .001, (round(float((d > 4).mean()), 5), round(float(d.max()), 1)))
        t = next(iter(film_vue.shots().values())); p = film_pile.plan(t); ok("la pile se coupe comme prévu, " + n, bool(p) == P.get("coupe", True) and (not p or bool(p["cut"]) == (PARTIE == "plat")), p and (p["cut"], len(p["prog"])))
        if "bleu" in P: k = int((np.abs(v * 255 - P["bleu"]).max(2) < 12).sum()); ok("le calque du dessus garde sa couleur, " + n, k > 2000, k)
    return f
def mode(m):
    def f(): K["b"].active_material.ak_mode = m; W().view_layer.update()
    return f
def dossier():
    from bl_ext.user_default.nemo_kit import folders
    c = folders.new(bpy.context, [K["e"], K["r"]], "Lot"); c.ak_ouvert = True; W().view_layer.update()
def avance(): S().frame_set(5)
def range_():
    film_vue._saving(); L = [s.name for s in bpy.data.scenes if reperes.backstage(s) and s.get("ak_effets") != K["e"]]; ok("rien ne reste de la compo filmée", not L, L)
def chez(*f): return [ouvre("Origine"), rien, *f, rien, *vu_de()]
vu_de = lambda: [ouvre("Hote"), rien, cadre, rien, rien, rien, rien]
BLEU = {"bleu": (89, 124, 243)} if PARTIE == "plat" else {}
lance([origine, rien, pose, *vu_de(), pareil("dessous", **BLEU), avance, rien, rien, pareil("autre_image", **BLEU),
       *chez(mode("SCREEN")), pareil("superposition"), *chez(mode("NORMAL"), dossier), pareil("dossier", **BLEU), range_], .25)
