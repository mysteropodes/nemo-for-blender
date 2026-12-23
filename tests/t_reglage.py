# Un calque d'effets n'agit que sur ce qui est dessous, et dans son dossier
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import fusion, fusion_ordre, fx, fx_comp, layers, precomp
A = bpy.ops.nemo_kit.add_layer
lin = lambda v: v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
srgb = lambda v: round(255 * (v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055))
N = lambda q, k=1.0: tuple(srgb((1 - x) * k + x * (1 - k)) for x in q); P = lambda q: tuple(srgb(x) for x in q)
a, c, h, bg = (.2, .5, .8), (.6, .3, .1), (.9, .8, .1), (.1, .1, .2)
def pas(*L):
    for x in sc.objects: x.select_set(x in L)
    bpy.context.view_layer.objects.active = L[0]
def calque(q, k, x=0): A(kind="SOLID", color=q); o = bpy.context.object; o.scale = (k, k, 1); o.location.x = x; return o
def effet(kind, **r):
    bpy.ops.object.select_all(action="DESELECT"); A(kind="ADJUST"); o = bpy.context.object; bpy.ops.nemo_kit.fx_add(kind=kind); i = fx.stack(o)[-1][0]
    for n, v in r.items(): o[fx.prop(i, n)] = v
    o.update_tag(); return o
def voit(nom, *L, frame=1):
    layers.sync_stack(sc); bpy.context.view_layer.update(); f = rendu(nom, frame)
    for (x, y), att in L: ok(f"{nom} en {x},{y}", proche(f(x, y), att, 1), (f(x, y), att))
    return f
M, I, B = (240, 135), (150, 135), (20, 20)          # le petit calque du dessus, le moyen, le grand
compo(color=(0, 0, 0)); from bl_ext.user_default.nemo_kit import comp; comp.set_background(sc, bg)
g, m = calque(a, 1), calque(c, .5); r = effet("invert")
f = voit("tout en haut", (I, N(c)), (B, N(a))); ok("tout en haut : le compositeur de la compo, comme avant", not fusion_ordre.cuts(sc) and fx_comp.ours(sc) and not fusion.wanted(sc))
t = calque(h, .2); voit("sous un calque", (M, P(h)), (I, N(c)), (B, N(a))); ok("il coupe la pile", fusion_ordre.cuts(sc) == [r])
r["ak_opacite"] = 40.0; r.update_tag(); voit("opacité 40", (M, P(h)), (I, N(c, .4)), (B, N(a, .4))); r["ak_opacite"] = 100.0
r.ak_duree, r.ak_entree, r.ak_sortie = True, 10, 20; r.update_tag()
voit("avant l'entrée", (M, P(h)), (I, P(c)), frame=5); voit("entre les deux", (M, P(h)), (I, N(c)), frame=15); voit("après la sortie", (M, P(h)), (I, P(c)), frame=25); r.ak_duree = False
r["ak_opacite"] = 0.0; r.keyframe_insert('["ak_opacite"]', frame=0); r["ak_opacite"] = 100.0; r.keyframe_insert('["ak_opacite"]', frame=30); layers.sync_stack(sc); sc.frame_set(9); v = r["ak_opacite"] / 100; voit("opacité animée", (M, P(h)), (I, N(c, v)), frame=9); 
import glob; sc.frame_start, sc.frame_end = 0, 20; sc.render.filepath = OUT + "/an_####"; bpy.ops.render.render(animation=True); L = sorted(glob.glob(OUT + "/an_*.png")); sc.frame_start = 1
def lu(p, x, y): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; k = (y * i.size[0] + x) * 4; return tuple(round(v * 255) for v in i.pixels[k:k + 4])
for n in (0, 9, 20): sc.frame_set(n); w = r["ak_opacite"] / 100; ok(f"rendu d'une animation, image {n}", proche(lu(L[n], *I), N(c, w), 1), (lu(L[n], *I), N(c, w)))
r.animation_data_clear(); r["ak_opacite"] = 100.0
r.ak_visible = False; bpy.context.view_layer.update(); fx_comp.visibility(r, False); voit("œil fermé", (M, P(h)), (I, P(c))); r.ak_visible = True; fx_comp.visibility(r, True)
r2 = effet("invert"); voit("deux : un dessous, un tout en haut", (M, N(h)), (I, P(c)), (B, P(a))); ok("un seul coupe", fusion_ordre.cuts(sc) == [r]); bpy.data.objects.remove(r2); fx_comp.build(sc)
t.active_material.ak_mode = "MULTIPLY"; enc = lambda v: srgb(v) / 255; voit("avec un mode de fusion au-dessus", (M, tuple(round(enc(x) * enc(1 - y) * 255) for x, y in zip(h, c)))); t.active_material.ak_mode = "NORMAL"
sc.render.film_transparent = True; g.hide_render = True; g.ak_visible = False; f = voit("fond transparent", (M, P(h)), (I, N(c))); ok("les trous restent des trous", f(*B)[3] == 0, f(*B)); sc.render.film_transparent = False
f = voit("rien dessous : le fond de la compo", (I, N(c)), (B, N(bg))); g.ak_visible = True; g.hide_render = False
# dans un dossier
pas(m, r); bpy.ops.nemo_kit.folder(do="NEW"); d = next(k for k in sc.collection.children_recursive if precomp.ctl(k)); voit("dans un dossier", (M, P(h)), (I, N(c)), (B, P(a)))
pas(precomp.ctl(d), t); bpy.ops.nemo_kit.folder(do="NEW"); d2 = [k for k in sc.collection.children_recursive if precomp.ctl(k) and k != d][0]; r3 = effet("invert"); d2.objects.link(r3) if r3.name not in d2.objects else None; [k.objects.unlink(r3) for k in list(r3.users_collection) if k != d2]; voit("dossiers imbriqués", (M, N(h)), (I, P(c)), (B, P(a))); ok("les deux coupent", set(fusion_ordre.cuts(sc)) == {r, r3})
d2.ak_mode = "DARKEN"; f = voit("dossier fondu avec des effets dedans", (I, tuple(min(x, y) for x, y in zip(P(c), P(a)))))
ok("rien ne reste d'un rendu", not fusion._armed and not [s for s in bpy.data.scenes if s.name.startswith("Nemo Kit – ")])
bpy.ops.wm.save_as_mainfile(filepath=OUT + "/reglage.blend"); bpy.ops.wm.open_mainfile(filepath=OUT + "/reglage.blend"); import commun; sc = commun.sc = bpy.context.scene; f2 = rendu("relu"); ok("enregistré, rouvert", all(proche(f(*q), f2(*q), 1) for q in (M, I, B)))
# un flou garde les bords du contenu d'un dossier doux, et ne touche pas ce qui est autour
compo(); g, m = calque(a, 1), calque(c, .5); r = effet("blur", rayon=20.0); pas(m, r); bpy.ops.nemo_kit.folder(do="NEW"); f = voit("flou dans un dossier", (M, P(c)), (B, P(a))); q = f(120, 135); ok("bord doux", not proche(q, P(a), 8) and not proche(q, P(c), 8), (q, P(a), P(c)))
