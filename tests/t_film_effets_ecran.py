# Ticket nemo 3012 : les calques d'effets d'une compo posée « par sa caméra » se voient dans la vue comme au rendu, et ce qui y est à demi transparent aussi
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, film_effets, film_marques, film_vue, fx
K = {}
def neuve(n, mode):
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT", preset="CUSTOM", width=480, height=270, fps=25, seconds=2, color=(0, 0, 0), mode=mode, comp_name=n)
    K[n] = S(); S().eevee.taa_render_samples = S().eevee.taa_samples = 8
def origine():
    """Une compo 3D dont la caméra a bougé : posée ailleurs, elle se montre par sa caméra"""
    neuve("Origine", "3D"); o = ajoute("SOLID", color=(.9, .1, .1)); o.scale = (.5, .5, 1); K["e"] = a = ajoute("ADJUST"); sel(a)
    with vue(): bpy.ops.nemo_kit.fx_add(kind="invert")
    S().camera.location.x += 1; W().view_layer.update()
def pose(n, q):
    def f():
        neuve(n, "2D")
        with vue(): k = cl.place(bpy.context, K[q])
        ok(n + " : montrée par sa caméra", film_marques.FILM in k); sel(None)
    return f
def ouvre(n):
    def f(): W().scene = K[n]; cl.settle(S())
    return f
def total(v):
    def f(): e = K["e"]; i = fx.stack(e)[0][0]; e[fx.prop(i, "total")] = type(e[fx.prop(i, "total")])(v); e.update_tag(); cl.settle(S())
    return f
def change(kind, **v):
    def f():
        e = K["e"]; bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=fx.stack(e)[0][0]) if sel(e) is None and fx.stack(e) else None
        if kind:
            with vue(): bpy.ops.nemo_kit.fx_add(kind=kind)
        for k, x in v.items(): e[fx.prop(fx.stack(e)[0][0], k)] = x
        e.update_tag(); cl.settle(S())
    return f
def pareil(n, centre=None):
    """Aux bords près : la vue et le rendu ne lissent pas pareil"""
    def f():
        if fusion.LIVE: fusion_vue.refresh(S())
        lisse(); (v, _a), (x, _b) = posee(), rendu(n); d = np.abs(v - x).max(2) * 255 * C["dedans"]; image(n + "_vue", v)
        ok("vue = rendu, " + n, float((d > 8).mean()) < .02, (round(float((d > 8).mean()), 4), (v[135, 240] * 255).round().tolist(), (x[135, 240] * 255).round().tolist()))
        if centre: ok("l'effet se voit, " + n, np.abs(v[135, 240] * 255 - centre).max() < 6, (v[135, 240] * 255).round().tolist())
    return f
def demi():
    """Un calque à demi transparent d'une compo filmée se montrait plein"""
    o = next(o for o in S().objects if o.type == "MESH"); o["ak_opacite"] = 50.0; o.update_tag(); cl.settle(S())
def range_():
    film_vue._saving(); ok("rien ne reste dans le fichier", not [g.name for g in bpy.data.node_groups if g.name.startswith(film_effets.NOM)], [g.name for g in bpy.data.node_groups])
def vu_de(n): return [ouvre(n), rien, cadre, rien, rien, rien, rien]
ROUGE, INVERSE = (243, 89, 89), (89, 243, 243)
lance([origine, rien, pose("Hote", "Origine"), *vu_de("Hote"), pareil("inverse", INVERSE),
       ouvre("Origine"), rien, total(0), *vu_de("Hote"), pareil("reglage_a_zero", ROUGE),
       ouvre("Origine"), rien, total(100), rien, *vu_de("Hote"), pareil("remis", INVERSE),
       ouvre("Origine"), rien, change("blur", rayon=60.0), *vu_de("Hote"), pareil("flou"),
       ouvre("Origine"), rien, change(None), *vu_de("Hote"), pareil("retire", ROUGE),
       ouvre("Origine"), rien, demi, *vu_de("Hote"), pareil("demi", (179, 63, 63)), range_], .25)
