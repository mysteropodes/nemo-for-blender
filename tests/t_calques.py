import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import layers
compo(color=(0, 0, 1))
f = rendu("fond"); ok("fond bleu exact", proche(f(5, 5), (0, 0, 255, 255)), f(5, 5))
A = bpy.ops.nemo_kit.add_layer
A(kind="SOLID", color=(1, 0, 0)); rouge = bpy.context.object
f = rendu("solide"); ok("solide remplit la compo", all(proche(f(*c), (255, 0, 0, 255)) for c in ((1, 1), (478, 268), (240, 135))), f(1, 1))
A(kind="RECT", color=(0, 1, 0)); vert = bpy.context.object; vert.scale = (.3, .3, 1)
A(kind="ELLIPSE", color=(1, 1, 1)); blanc = bpy.context.object; blanc.scale = (.2, .2, 1); blanc.location.x = 0.5
f = rendu("pile"); ok("dernier calque devant", proche(f(280, 135), (255, 255, 255, 255)), f(280, 135))
blanc.ak_ordre, vert.ak_ordre = vert.ak_ordre, blanc.ak_ordre
layers.sync_stack(sc); f = rendu("pile2")
ok("ordre timeline = ordre image", proche(f(280, 135), (0, 255, 0, 255)) and proche(f(325, 135), (255, 255, 255, 255)), (f(280, 135), f(325, 135)))
ok("position animable intacte", blanc.location.z == 0 and vert.location.z == 0)
vert["ak_opacite"] = 50.0; vert.update_tag(); f = rendu("opacite"); a = f(230, 135)
ok("opacite 50 melange", 100 < a[0] < 215 and 100 < a[1] < 215, a)
blanc.location = (1, 1, 0); bpy.context.view_layer.update(); av = [tuple(round(v, 4) for v in o.matrix_world.translation) for o in (vert, blanc)]
vert.select_set(True); blanc.select_set(True); rouge.select_set(False); bpy.ops.nemo_kit.group(); bpy.context.view_layer.update()
ap = [tuple(round(v, 4) for v in o.matrix_world.translation) for o in (vert, blanc)]
n = bpy.context.object; ok("regrouper sans bouger", av == ap and vert.parent == n and n.type == "EMPTY" and vert.users_collection[0] == blanc.users_collection[0], (av, ap))
n.location.x += 1; bpy.context.view_layer.update(); ok("le nul entraine le groupe", abs(vert.matrix_world.translation.x - av[0][0] - 1) < 1e-4)
A(kind="NULL"); ok("nul", bpy.context.object.type == "EMPTY")
A(kind="TEXT", color=(1, 1, 0)); t = bpy.context.object; t.data.size = 1; bpy.context.view_layer.update(); bpy.ops.nemo_kit.arrange(action="FIT"); bpy.context.view_layer.update()
ok("ajuster", max(t.dimensions.x / 4.8, t.dimensions.y / 2.7) > 0.99, tuple(t.dimensions))
bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=480, height=270, fps=25, seconds=2, color=(0, 0, 0), mode="3D")
ok("camera 3D", sc.camera.data.type == "PERSP" and len([o for o in sc.objects if o.type == "CAMERA"]) == 1)
for o in list(sc.objects):
    if o.type != "CAMERA" and o != rouge: bpy.data.objects.remove(o)
rouge.scale = (.5, .5, 1); f = rendu("persp"); ok("3D garde le cadre", f(124, 135)[0] > 200 and f(115, 135)[0] < 60, (f(115, 135), f(124, 135)))
bpy.ops.nemo_kit.comp_new(preset="9_16", fps=30, seconds=3, comp_name="Verticale"); s2 = bpy.data.scenes.get("Verticale")
ok("nouvelle compo", s2 and s2.render.resolution_y == 1920 and (s2.frame_start, s2.frame_end) == (0, 89) and s2.camera is not None and s2.ak_timeline)
