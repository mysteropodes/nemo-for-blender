"""Effets, expressions et recherche, à la souris et au clavier dans une vraie fenêtre. AK_OUT = dossier des captures."""
DIT = {"AK Ombre": "AK Shadow", "Effet : Flou": "Effect: Blur", "Effet : Vignettage": "Effect: Vignette"}
import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import fx, fx_pile, panes, finder, langue
o = lambda: O("Rectangle")
FX = skin.FX_ROW
def vue(): return bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW"))
def cree():
    with vue():
        for k in ("GRADIENT", "NULL", "TEXT", "RECT"): bpy.ops.nemo_kit.add_layer(kind=k)
        bpy.ops.nemo_kit.fx_add(kind="shadow"); bpy.ops.nemo_kit.fx_add(kind="tint")
    S().frame_set(10); touche("E")
def v_e(): ok("E montre les effets", sorted(T.shown(o())) == sorted(fx_pile.paths(o())), T.shown(o())); col("Rectangle", skin.EYE, FX + "1")
def v_fx(): ok("fx sur la ligne eteint l'effet", fx.stack(o())[0][2] is False, fx.stack(o())); col("Rectangle", skin.EYE, FX + "1")
def v_fx2(): ok("et le rallume", fx.stack(o())[0][2] is True); ok("la ligne ne masque pas le calque", not o().hide_viewport); col("Rectangle", tl_places.WATCH, '["fx1_distance"]')
def v_cle(): n = [k.co[0] for f in T.curves_for(o(), '["fx1_distance"]') for k in f.keyframe_points]; ok("chronometre : une cle sur l'effet", n == [10], n); S().frame_set(30)
def tire():
    x0, y = ligne("Rectangle", '["fx1_distance"]'); x = x0 + T.px(tl_places.VALUE + 8); ev(x, y); ev(x, y, "LEFTMOUSE", "PRESS"); [ev(x + k * 20, y) for k in range(1, 5)]; ev(x + 80, y, "LEFTMOUSE", "RELEASE")
def v_tire(): n = [round(k.co[0]) for f in T.curves_for(o(), '["fx1_distance"]') for k in f.keyframe_points]; ok("tirer la valeur pose une cle", n == [10, 30] and o()["fx1_distance"] > 16, (n, o()["fx1_distance"])); S().frame_set(20)
def v_milieu(): ok("la valeur est animee entre les deux", 15 < o()["fx1_distance"] < T.curves_for(o(), '["fx1_distance"]')[0].evaluate(30), o()["fx1_distance"]); col("Rectangle", tl_places.VALUE + 12, '["fx1_couleur"]')
def v_coul(): shot("ex_couleur")(); esc()
def champ(): o().ak_f1_1 = 80; ok("champ du panneau : opacite", o()["fx1_opacite"] == 80, o()["fx1_opacite"]); o().ak_f1_1 = 300; ok("borne a 100", o()["fx1_opacite"] == 100)
def nom(): panes.show(bpy.context, "Projet"); x0, y = ligne("Rectangle", FX + "2"); clic(x0 + T.px(tl_places.WATCH + 10), y)
def v_nom(): r = next(r for a in W().screen.areas if panes.side_of(a) == "L" for r in a.regions if r.type == "UI"); ok("cliquer le nom ouvre Options d'effet", r.active_panel_category == "Effets", r.active_panel_category); touche("SPACE", ctrl=True)
def v_cherche(): shot("ex_recherche")(); esc()
def mene():
    r = next(r for r in A("TOPBAR").regions if r.type == "HEADER") if any(a.type == "TOPBAR" for a in W().screen.areas) else None
    clic(265, W().height - 13)
def v_menu(): shot("ex_menu_effet")(); esc()
def wig():
    __import__("random").seed(4)                          # le tirage du kit est au hasard : ici, toujours le même
    with vue(): bpy.ops.nemo_kit.expression("EXEC_DEFAULT", kind="WIGGLE", path="location", freq=3, amp=50)
def v_wig():
    f = T.curves_for(o(), "location"); v = []
    for i in range(0, 50, 2): S().frame_set(i); v.append(o().ak_x)
    ok("wiggle : bouge autour de sa place", 20 < max(v) - min(v) < 160 and abs(sum(v) / len(v) - 960) < 40, (min(v), max(v)))
    ok("la profondeur ne bouge pas", all(not q.modifiers for q in f if q.array_index == 2))
    with vue(): bpy.ops.nemo_kit.expression("EXEC_DEFAULT", kind="NONE", path="location")
    ok("supprimer l'expression", all(not q.modifiers for q in f))
def boucle():
    for f, r in ((0, 0), (10, 90)): o().rotation_euler.z = math.radians(r); o().keyframe_insert("rotation_euler", frame=f)
    with vue(): bpy.ops.nemo_kit.expression("EXEC_DEFAULT", kind="CYCLE", path="rotation_euler")
    S().frame_set(5); a = o().rotation_euler.z; S().frame_set(25); ok("loopOut repete", abs(o().rotation_euler.z - a) < .01, (a, o().rotation_euler.z))
    x0, y = ligne("Rectangle", '["fx1_distance"]'); clic(x0 + T.px(tl_places.WATCH), y, alt=True)
def v_alt(): shot("ex_expression")(); esc()
def cherche(debut):
    def f():
        i = next(i for i, c in enumerate(finder.CMDS) if langue.fr(c[0]).startswith(langue.fr(debut)))
        with vue(): bpy.ops.nemo_kit.find("EXEC_DEFAULT", what=str(i))
    return f
def v_nul(): ok("recherche : nouvel objet nul", len([x for x in S().objects if x.type == "EMPTY"]) == 2); [x.select_set(x == o()) for x in S().objects]; bpy.context.view_layer.objects.active = o()
def v_flou(): ok("recherche : effet flou", [s[1] for s in fx.stack(o())] == ["shadow", "tint", "blur"], fx.stack(o()))
def v_vign(): a = [x for x in S().objects if x.get("ak_adjust")]; ok("recherche : vignettage cree un calque d'effets", len(a) == 1 and S().compositing_node_group is not None); R["a"] = a[0].name; shot("ex_calque_effets")(); col(R["a"], skin.EYE)
def v_vis(): ok("masquer le calque d'effets l'eteint", O(R["a"])["ak_vis"] == 0, O(R["a"])["ak_vis"]); col(R["a"], skin.EYE)
def v_vis2(): ok("et le rallume", O(R["a"])["ak_vis"] == 1); [x.select_set(x == o()) for x in S().objects]; bpy.context.view_layer.objects.active = o(); touche("D", oskey=True)
def v_dup():
    d = bpy.context.object; ok("Cmd+D garde les effets", d != o() and len(fx.stack(d)) == 3 and d["fx1_opacite"] == 100, d.name)
    d["fx1_opacite"] = 10.0; ok("la copie est independante", o()["fx1_opacite"] == 100)
    m = next(m for m in d.modifiers if m.name.startswith("AK Ombre")); ok("les reglages de la copie la pilotent", any(v.targets[0].id == d for c in d.animation_data.drivers for v in c.driver.variables))
    touche("BACK_SPACE")
def sauve(): R["f"] = OUT + "/essai.blend"; bpy.ops.wm.save_as_mainfile(filepath=R["f"], copy=True); bpy.ops.wm.open_mainfile(filepath=R["f"], load_ui=True)
def v_sauve(): ok("enregistrer, rouvrir : les effets restent", len(fx.stack(o())) == 3 and S().compositing_node_group is not None and any(m.name.startswith("AK ") for m in o().modifiers)); shot("ex_final")()
rien = lambda: None
lance([esc, esc, cree, rien, v_e, rien, v_fx, rien, v_fx2, rien, v_cle, rien, tire, rien, v_tire, rien, v_milieu, rien, v_coul, rien, champ, nom, rien, v_nom, rien, rien, v_cherche, rien, mene, rien, v_menu, rien, wig, v_wig, boucle, rien, v_alt, rien,
       cherche("Nouvel objet nul"), rien, v_nul, cherche("Effet : Flou"), rien, v_flou, cherche("Effet : Vignettage"), rien, rien, v_vign, rien, rien, rien, v_vis, rien, rien, v_vis2, rien, v_dup, rien, sauve, rien, rien, v_sauve])
