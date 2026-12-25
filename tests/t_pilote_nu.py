"""Provisoire : un pilote natif de Blender dont on change les valeurs, puis un changement d'image : la donnée suit-elle toujours ? PARTIE=nu : kit désactivé, projet rouvert ; PARTIE=kit : kit actif, sans passer par ses expressions"""
import os, sys, time
ici = os.path.dirname(os.path.abspath(__file__)); src = open(ici + "/t_expr.py", encoding="utf-8").read()
exec(compile(src[:src.index("for t, v in ((")], "t_expr.py", "exec")); E(c, A_, "time * 50"); QUI, NOM, K = os.environ.get("PARTIE") or "nu", c.name, "ak_opacite"
if QUI == "nu":
    f = os.path.join(OUT, "nu.blend"); bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
    bpy.ops.preferences.addon_disable(module="bl_ext.user_default.nemo_kit"); bpy.ops.wm.open_mainfile(filepath=f, use_scripts=False)
sc = bpy.context.scene; o = bpy.data.objects[NOM]; H = bpy.app.handlers
D = [d for d in o.animation_data.drivers if K in d.data_path]; d = D[0]; n = len(d.keyframe_points)
print("DIAG", QUI, "| kit actif", hasattr(bpy.types.Object, "ak_opacity"), "| suivis", len(H.depsgraph_update_post), len(H.frame_change_pre), len(H.frame_change_post), "| pilotes", [(q.data_path, q.array_index, q.driver.expression) for q in o.animation_data.drivers], "| clés", n, flush=True)
R1, R2 = [min(100, 4 * i) for i in range(n)], [90 if i < 18 else 10 for i in range(n)]
def pose(Y):
    P = d.keyframe_points; P.foreach_set("co", [w for i, y in enumerate(Y) for w in (1 + i, y)]); P.foreach_set("interpolation", [1] * n); d.update(); o.update_tag()
T0, N, B, V = time.time(), 0, 0, [0, 0]
while time.time() - T0 < 600:
    for Y in (R1, R2):
        sc.frame_set(49); pose(Y); bpy.context.view_layer.update(); x49 = o[K]; sc.frame_set(13); x = o[K]; N += 1
        if abs(x - Y[12]) > .5 or abs(x49 - Y[48]) > .5:
            B += 1; ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())[K]; V[abs(ev - Y[12]) > .5] += 1
            if B < 8: print("DIAG RATE geste", N, "| image 49 : lu", round(x49, 1), "voulu", Y[48], "| image 13 : lu", round(x, 1), "voulu", Y[12], "| copie calculée", round(ev, 1), "| valide", d.driver.is_valid, flush=True)
print("DIAG", QUI, N, "gestes,", B, "ratés, dont", V[1], "où la copie calculée est fausse aussi", flush=True); ok("la donnée suit toujours, " + QUI, B == 0, B); print("FIN")
