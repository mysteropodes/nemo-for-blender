# Calques d'effets sous d'autres calques : la vue montre ce que le rendu donnera
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_tranches
from bl_ext.user_default.nemo_kit import fusion_ordre
from bl_ext.user_default.nemo_kit import fx, fx_comp
def effet(kind, **r):
    a = ajoute("ADJUST"); sel(a)
    with vue(): bpy.ops.nemo_kit.fx_add(kind=kind)
    i = fx.stack(a)[-1][0]
    for n, v in r.items(): a[fx.prop(i, n)] = v
    a.update_tag(); W().view_layer.update(); return a
def dessous():
    C["r"] = effet("invert"); t = ajoute("RECT", color=(.2, .8, .4)); t.name = "Haut"; t.scale = (.3, .3, 1); t.location = (2.5, 1.5, 0)
def coupe(n=1): ok(f"{n} calque(s) d'effets coupent la pile", len(fusion_ordre.cuts(S())) == n, [o.name for o in fusion_ordre.cuts(S())])
def reg(k, v): return lambda: (C["r"].__setitem__(k, v), C["r"].update_tag())
def total(v): return lambda: reg(fx.prop(fx.stack(C["r"])[-1][0], "total"), v)()
def change(kind, **r):
    def f():
        a = C["r"]; sel(a)
        with vue(): bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=fx.stack(a)[-1][0]); bpy.ops.nemo_kit.fx_add(kind=kind)
        for n, v in r.items(): a[fx.prop(fx.stack(a)[-1][0], n)] = v
        a.update_tag()
    return f
def mode(): O("Haut").active_material.ak_mode = "OVERLAY"
def dossier():
    from bl_ext.user_default.nemo_kit import precomp
    for x in S().objects: x.select_set(x in (C["B"], C["r"]))
    W().view_layer.objects.active = C["B"]
    with vue(): bpy.ops.nemo_kit.folder(do="NEW")
    C["ctl"] = next(precomp.ctl(k) for k in S().collection.children_recursive if precomp.ctl(k))
def remonte(): bpy.data.objects.remove(O("Haut"))
def haut(): ok("remonté : plus aucune scène à part", not fusion_ordre.cuts(S()) and fx_comp.ours(S()) and not [s for s in bpy.data.scenes if "ak_effets" in s] and "prog" not in fusion_tranches._view, [s.name for s in bpy.data.scenes])
def anime():
    a = C["r"]; a["ak_opacite"] = 0.0; a.keyframe_insert('["ak_opacite"]', frame=0); a["ak_opacite"] = 100.0; a.keyframe_insert('["ak_opacite"]', frame=60); S().frame_end = 60; S().frame_set(20)
def va(n): return lambda: S().frame_set(n)
def c(n, **k): return lambda: compare(n, **k)
P2 = [rien, rien]
lance([debut, cadre, dessous, *P2, coupe, c("negatif"), shot("negatif"), total(40.0), rien, c("negatif40"), reg("ak_opacite", 50.0), rien, c("opacite50"), total(100.0), reg("ak_opacite", 100.0), mode, rien, c("mode_dessus"),
       anime, rien, c("image20"), va(45), rien, c("image45"), va(20), rien, joue, *[rien] * 6, stop, rien, c("apres_lecture"), lambda: (C["r"].animation_data_clear(), reg("ak_opacite", 100.0)()), rien,
       change("blur", rayon=12.0), *P2, c("flou"), zoom, *P2, c("zoom_flou", seuil=6), cadre, change("vignette"), *P2, c("vignette"), *[rien] * 4, repos, *[rien] * 4, lambda: repos2("calque d'effets"), change("invert"), rien, dossier, *P2, c("dossier"), shot("dossier")], .4)
