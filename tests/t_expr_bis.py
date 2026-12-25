"""Provisoire : t_expr tel quel, avec un relevé quand un calcul n'est pas le bon (PARTIE=suite), ou le même geste répété (PARTIE=boucle)"""
import os, sys, time
ici = os.path.dirname(os.path.abspath(__file__)); src = open(ici + "/t_expr.py", encoding="utf-8").read()
def releve(o, quoi, x):
    d = next((d for d in o.animation_data.drivers if d.data_path == "ak_opacity"), None); ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    print("DIAG RATE", quoi, "lu", x, "| image", sc.frame_current, "| encore", round(o.ak_opacity, 2), "| copie calculée", round(ev.ak_opacity, 2), "| pilote", d and (d.driver.expression, d.driver.is_valid, d.mute, len(d.keyframe_points), [round(d.evaluate(f), 1) for f in (1, 13, 49)]), "| scène active", bpy.context.scene == sc, "| tâches", [q for q in ("RENDER", "SHADER_COMPILATION") if bpy.app.is_job_running(q)], flush=True)
    bpy.context.view_layer.update(); print("DIAG   après mise à jour", round(o.ak_opacity, 2), flush=True); sc.frame_set(12); print("DIAG   image 12", round(o.ak_opacity, 2), flush=True); sc.frame_set(13); print("DIAG   image 13", round(o.ak_opacity, 2), flush=True)
a = 'x = lu(c, "ak_opacity", 13); sc.frame_set(13);'; assert src.count(a) == 1
if os.environ.get("PARTIE") != "boucle":
    exec(compile(src.replace(a, 'x = lu(c, "ak_opacity", 13); (v is not None and abs(x - v) > 4) and releve(c, t, x); sc.frame_set(13);'), "t_expr.py", "exec"))
else:
    i = src.index("for t, v in (("); T0, N, B = time.time(), 0, 0; exec(compile(src[:i], "t_expr.py", "exec"))
    while time.time() - T0 < 420:
        for t, v in (("linear(time, 0, 1, 0, 100)", 48), ("time > .7 ? 10 : 90", 90), ("[3, 4].length + 5", 7), ("time * 50", 24)):
            sc.frame_set(49); e = E(c, A_, t); x = lu(c, "ak_opacity", 13); N += 1
            if e is not None or abs(x - v) > 1: B += 1; B < 6 and releve(c, t, x)
    print("DIAG", N, "gestes,", B, "ratés"); ok("toujours à la bonne image", B == 0, B); print("FIN")
