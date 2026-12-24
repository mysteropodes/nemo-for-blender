"""Expressions à la souris et au clavier : Alt+clic, saisie, erreur, panneau d'effets, grand éditeur, annulation, lecture."""
import os, sys, time; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, fx, expr_ui, links, source_text
Q = []; pas = lambda *F: Q.extend(F); D = "DOPESHEET_EDITOR"
trois = (rien,) * 4
def op(n, **k):
    with bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW")): return eval("bpy.ops." + n)("INVOKE_DEFAULT", **k)
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.12, .13, .2)); bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "Carré"; o.scale = (.3, .3, 1)
        for f, x in ((1, 300), (40, 1500)): S().frame_set(f); o.ak_x = x; o.keyframe_insert("location", frame=f)
        bpy.ops.nemo_kit.add_layer(kind="TEXT"); t = bpy.context.object; t.name = "Titre"; bpy.ops.nemo_kit.fx_add(kind="slider"); fx.set_param(t, 1, fx.FX["slider"][3][0], 0); t.keyframe_insert('["fx1_curseur"]', frame=1); fx.set_param(t, 1, fx.FX["slider"][3][0], 100); t.keyframe_insert('["fx1_curseur"]', frame=60)
        bpy.ops.nemo_kit.fx_add(kind="layer"); bpy.ops.nemo_kit.fx_add(kind="check"); bpy.ops.nemo_kit.fx_add(kind="color")
        T.pick(bpy.context, [t]); T.show(o, {"location", units.ROT}); S().frame_set(30); bpy.ops.ed.undo_push(message="pose")
def tape(s): w = W(); [simule(w, type="A", value="PRESS", x=900, y=500, unicode=c) or simule(w, type="A", value="RELEASE", x=900, y=500) for c in s]
pas(esc, esc, cree, *trois, lambda: col("Carré", tl_places.WATCH, units.ROT, alt=True), *trois, shot("menu"), esc, *trois)
def pose(): R["e"] = expr_commandes.put(O("Carré"), units.ROT, "time * 90"), expr_commandes.put(O("Carré"), "location", 'v = value;\nv + [0, Math.sin(time * 6) * 120]'), expr_commandes.put(O("Titre"), exprs.TEXT, 'Math.round(effect("Curseur")("Curseur")) + " %"'), expr_commandes.put(O("Titre"), units.OPA, 'efect(1)'); T.show(O("Titre"), {exprs.TEXT, units.OPA, '["fx1_curseur"]'}); bpy.ops.ed.undo_push(message="expr")
pas(pose, *trois, lambda: S().frame_set(31), *trois, shot("timeline"), lambda: ok("texte compte", O("Titre").data.body == "51 %", O("Titre").data.body), lambda: ok("trois bonnes, une fausse", R["e"][:3] == (None,) * 3 and "efect" in (R["e"][3] or ""), R["e"]))
pas(lambda: T.pick(bpy.context, [O("Carré")]), *trois, lambda: op("nemo_kit.expr_text", path=units.ROT), *trois, lambda: simule(W(), type="A", value="PRESS", x=900, y=500, oskey=True), rien, lambda: tape("value-time*45"), rien, shot("saisie"), lambda: simule(W(), type="RET", value="PRESS", x=900, y=500), rien, lambda: simule(W(), type="RET", value="PRESS", x=900, y=500), *trois,
    lambda: ok("saisie au clavier", (exprs.rec(O("Carré"), units.ROT) or {}).get("t") == "value-time*45" and abs(O("Carré").ak_r + 54 * 1.0) < 3, (exprs.rec(O("Carré"), units.ROT), O("Carré").ak_r)), shot("apres_saisie"),
    lambda: touche("Z", D, oskey=True), *trois, lambda: ok("annuler rend l'ancienne", (exprs.rec(O("Carré"), units.ROT) or {}).get("t") == "time * 90" and O("Carré").ak_r > 0, (exprs.rec(O("Carré"), units.ROT), O("Carré").ak_r)))
# tirer le calque à l'écran : la valeur d'avant change, l'expression s'ajoute toujours
pas(lambda: T.pick(bpy.context, [O("Titre")]), rien, lambda: panes_show(), *trois, shot("panneau"))
def panes_show():
    from bl_ext.user_default.nemo_kit import fx_ui
    with vue(): fx_ui.panes.show(bpy.context, "Effets")
pas(lambda: T.pick(bpy.context, [O("Carré")]), lambda: op("nemo_kit.expr_editor", path="location"), *([rien] * 12), lambda: ok("grand editeur ouvert", expr_ui.window() is not None and expr_ui.window().screen.areas[0].spaces.active.text is not None))
def ecrit(): t = expr_ui.window().screen.areas[0].spaces.active.text; t.clear(); t.write('v = value;\nv + [0, 77]')
def capt(): 
    w = expr_ui.window()
    with bpy.context.temp_override(window=w): bpy.ops.screen.screenshot(filepath=OUT + "/editeur.png")
pas(ecrit, *([rien] * 14), lambda: ok("applique pendant qu'on ecrit", exprs.rec(O("Carré"), "location")["t"].endswith("77]") and abs(O("Carré").ak_y - 617) < 1, O("Carré").ak_y), capt, rien)
def faux(): t = expr_ui.window().screen.areas[0].spaces.active.text; t.clear(); t.write('v = value;\nw + [0, 77]')
def capt2():
    w = expr_ui.window()
    with bpy.context.temp_override(window=w): bpy.ops.screen.screenshot(filepath=OUT + "/editeur_faux.png")
def ferme():
    with bpy.context.temp_override(window=expr_ui.window()): bpy.ops.wm.window_close()
pas(faux, *([rien] * 14), lambda: ok("erreur avec sa ligne", exprs.rec(O("Carré"), "location").get("line") == 2, exprs.rec(O("Carré"), "location")), capt2, rien, ferme, *trois)
def glisse():
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    r = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, A("VIEW_3D").spaces.active.region_3d, O("Carré").matrix_world.translation); return tire(r.x + q.x, r.y + q.y, 0, -50)
pas(lambda: (expr_commandes.put(O("Carré"), "location", "value + [0, 60]"), T.pick(bpy.context, [O("Carré")])), *trois, lambda: R.update(y=O("Carré").ak_y, n=len(T.curves_for(O("Carré"), "location")[0].keyframe_points)), geste(glisse), *trois, lambda: ok("tirer un calque a expression", O("Carré").ak_y - R["y"] > 30 and len(T.curves_for(O("Carré"), "location")[0].keyframe_points) == R["n"] + 1, (R["y"], O("Carré").ak_y)), shot("tire"))
# lecture
def joue(): R["t"], R["f"] = time.time(), S().frame_current; op("screen.animation_play")
pas(joue, *([rien] * 20), lambda: R.update(d=(S().frame_current - R["f"]) / (time.time() - R["t"])), lambda: op("screen.animation_play"), lambda: vite("lecture fluide", R["d"] > S().render.fps * .8, round(R["d"], 1)), lambda: ok("dessin sans erreur", not skin._error, skin._error))
deroule(Q)
