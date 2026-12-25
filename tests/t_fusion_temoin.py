"""Provisoire : la suite de t_fusion_rendu (F12 deux fois, une animation, puis une longue sans fenêtre de rendu). PARTIE=nu : le kit prépare le projet, puis on le désactive et on rouvre le fichier ; PARTIE=kit : avec le kit et sa file"""
import os, sys, glob, time; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
QUI, NB, V = os.environ.get("PARTIE") or "nu", 30, {"n": -1}
def pris(): return bpy.app.is_job_running("RENDER")
def pret():
    b = C["B"]; b.active_material.ak_mode = "DIFFERENCE"; b.location.x = -1; b.keyframe_insert("location", frame=0); b.location.x = 1; b.keyframe_insert("location", frame=NB); r = S().render
    S().frame_start, S().frame_end = 0, 4; S().frame_set(0); r.image_settings.media_type = "IMAGE"; r.image_settings.file_format = "PNG"
    if QUI == "nu": fusion.arm(S()); bpy.ops.wm.save_as_mainfile(filepath=D + "nu.blend", copy=True); fusion.disarm()
def quitte():
    if QUI != "nu": return
    bpy.ops.preferences.addon_disable(module="bl_ext.user_default.nemo_kit"); bpy.ops.wm.open_mainfile(filepath=D + "nu.blend", use_scripts=False)
def etat(): print("DIAG", QUI, "| kit actif :", hasattr(bpy.types.Scene, "ak_rendus"), "| scènes", len(bpy.data.scenes), "| suivis", len(bpy.app.handlers.depsgraph_update_post), len(bpy.app.handlers.frame_change_post), flush=True)
def part(animation, nom):
    def f():
        S().render.filepath = D + nom + "_####"
        with bpy.context.temp_override(window=W()):
            if QUI == "kit": bpy.ops.nemo_kit.render_now(animation=animation)
            else: bpy.ops.render.render("INVOKE_DEFAULT", animation=animation)
    return f
def longue():
    S().frame_end = NB - 1; S().render.filepath = D + "long_####"
    with bpy.context.temp_override(window=W()):
        if QUI == "kit":
            from bl_ext.user_default.nemo_kit import renders
            renders.add(S(), D + "long.png", kind=next(k[0] for k in renders.KINDS if "PNG" in k[0])); bpy.ops.nemo_kit.queue(do="RUN")
        else: bpy.context.preferences.view.render_display_type = "NONE"; bpy.ops.render.render("INVOKE_DEFAULT", animation=True)
def attend(n=6, k=[0]):
    mort = glob.glob(os.path.join(os.environ.get("TEMP", "/tmp"), "*.crash.txt")); j = len(glob.glob(D + "long_*.png"))
    if j // 5 != V["n"]: V["n"] = j // 5; print("DIAG", QUI, j, "images", flush=True)
    if mort:
        time.sleep(5); q = open(mort[0], encoding="utf-8", errors="replace").read(); [print("DIAG   ", z[:110]) for z in q[max(q.find("Stack trace"), 0):].splitlines()[:9]]
    if mort: print("DIAG", QUI, "TOMBÉ après", j, "images longues,", len(glob.glob(D + "anim_*.png")), "courtes", flush=True); ok("jusqu'au bout, " + QUI, False, j); time.sleep(10); print("FIN", flush=True); os._exit(0)
    k[0] = k[0] + 1 if not pris() else 0
    if k[0] < n: return ATTENDS
    k[0] = 0
def ferme():
    for w in bpy.context.window_manager.windows[1:]:
        with bpy.context.temp_override(window=w): bpy.ops.wm.window_close()
def bilan(): n = len(glob.glob(D + "long_*.png")); ok("jusqu'au bout, " + QUI, n == NB, n)
lance([debut, cadre, rien, pret, rien, quitte, rien, rien, etat, part(False, "f12"), attend, ferme, rien, part(False, "f12"), attend, ferme, rien, part(True, "anim"), attend, ferme, rien, longue, attend, bilan], .4)
