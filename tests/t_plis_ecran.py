"""Replier les groupes d'un calque dans la timeline (Transformation, Effets, chaque effet), à la souris dans une vraie fenêtre"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import fx, fx_pile, tl_data
o = lambda: O("Rectangle"); FX, GR = skin.FX_ROW, skin.GR_ROW
def vue(): return bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW"))
def lignes(nom="Rectangle"):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): return [s[1] for s in T.rows(bpy.context, r)[1] if s[0].name == nom]
def tri(p, dx, nom="Rectangle", **m): return lambda: (lambda q: clic(q[0] + T.px(tl_places.WATCH + dx), q[1], **m))(ligne(nom, p))
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="TEXT"); bpy.ops.nemo_kit.add_layer(kind="RECT")
        for k in ("shadow", "tint", "blur"): bpy.ops.nemo_kit.fx_add(kind=k)
    T.show(o(), ()); C["p"] = [p for p in fx_pile.paths(o())]
C = {}
def tout(): x0, y = ligne("Rectangle"); clic(x0 + T.px(tl_places.TWIRL), y)
de = lambda i: [p for p in C["p"] if p.startswith(f'["fx{i}_')]
def ouvert(): L = lignes(); C["L"] = L; ok("triangle du calque : les deux groupes et les trois effets", [q for q in L if q[0] == "\x00"] == [GR + "TR", GR + "FX", FX + "1", FX + "2", FX + "3"], [q for q in L if q[0] == "\x00"]); ok("chaque réglage sous son effet", all(p in L for p in C["p"])); ok("Transformation : ses lignes juste dessous", "location" in L[1:6] and "ak_opacite" in str(L), L[:7])
def un(): L = lignes(); ok("un effet replié : ses réglages partent", not any(p in L for p in de(1)) and FX + "1" in L); ok("les autres restent", all(p in L for p in de(2) + de(3))); ok("l'effet reste allumé", all(q[2] for q in fx.stack(o())))
def deux(): ok("recliquer le rouvre", lignes() == C["L"], (len(lignes()), len(C["L"])))
def tous(): L = lignes(); ok("Cmd + clic : tous les effets repliés", not any(p in L for p in C["p"]) and [FX + str(i) in L for i in (1, 2, 3)] == [True] * 3)
def geo(): L = lignes(); ok("Transformation repliée", "location" not in L and "scale" not in L and GR + "TR" in L, L)
def eff(): L = lignes(); ok("Effets repliés : il reste les deux titres", L == [GR + "TR", GR + "FX"], L)
def memo(): ok("refermer puis rouvrir le calque garde les replis", lignes() == [GR + "TR", GR + "FX"], lignes())
def cle(): o().keyframe_insert(C["p"][0], frame=5); T.show(o(), ()); touche("U", "DOPESHEET_EDITOR")
def u_(): L = lignes(); ok("U montre la clé d'un effet replié", C["p"][0] in L and GR + "TR" not in L, L)
def pos(): touche("P", "DOPESHEET_EDITOR")
def p_(): ok("P : la position seule, sans titre de groupe", lignes() == ["location"], lignes())
def e_(): L = lignes(); ok("E : les effets, sans le titre Transformation", FX + "1" in L and not any(q.startswith(GR) for q in L), L); T.show(o(), T.base_props(o())); tl_data.plie(o(), ["FX2"], True)
def copie():
    with vue(): sel(o()); bpy.ops.nemo_kit.duplicate() if hasattr(bpy.types, "NEMO_KIT_OT_duplicate") else bpy.ops.object.duplicate()
def sel(x):
    for q in S().objects: q.select_set(q == x)
    W().view_layer.objects.active = x
def copie_(): q = next(x for x in S().objects if x.name.startswith("Rectangle") and x != o()); ok("la copie garde ses replis", "FX2" in tl_data.plis(q) == tl_data.plis(o()), (q.name, tl_data.plis(q)))
def texte(): ok("un calque sans effet n'a pas de titre de groupe", not any(q[0] == "\x00" for q in lignes(next(x.name for x in S().objects if x.type == "FONT"))))
def txt(): t = next(x for x in S().objects if x.type == "FONT"); T.show(t, T.base_props(t))
lance([cree, rien, rien, tout, rien, rien, ouvert, shot("plis_ouvert"), tri(FX + "1", -12), rien, rien, un, shot("plis_un"), tri(FX + "1", -12), rien, rien, deux, tri(FX + "1", -12, oskey=True), rien, rien, tous, tri(GR + "TR", -24), rien, rien, geo,
       tri(GR + "FX", -24), rien, rien, eff, shot("plis_tout"), tout, rien, rien, tout, rien, rien, memo, cle, rien, rien, u_, pos, rien, rien, p_, lambda: touche("E", "DOPESHEET_EDITOR"), rien, rien, rien, e_, rien, copie, rien, rien, copie_, txt, rien, rien, texte])
