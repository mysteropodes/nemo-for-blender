"""Provisoire : la même longue animation fondue, rendue par un second Blender. PARTIE=nu : sans le kit, réglages d'usine, le projet tel que le kit le prépare avant un rendu ; PARTIE=kit : par la file du kit"""
import os, sys, glob, time
if "--second" not in sys.argv:
    import subprocess; sys.path.insert(0, os.path.dirname(__file__))
    from fusion_vue import *
    NB, QUI = 80, os.environ.get("PARTIE") or "nu"
    def pret():
        b = C["B"]; b.active_material.ak_mode = "DIFFERENCE"; b.location.x = -1; b.keyframe_insert("location", frame=0); b.location.x = 1; b.keyframe_insert("location", frame=NB); S().frame_start, S().frame_end = 0, NB - 1; S().frame_set(0)
    def second():
        r, p, j = S().render, D + QUI + ".blend", D + QUI + ".log"
        if QUI == "nu":
            fusion.arm(S()); r.image_settings.media_type = "IMAGE"; r.image_settings.file_format = "PNG"; r.filepath = D + "nu_####"
        print("DIAG", QUI, "scènes", [q.name for q in bpy.data.scenes], flush=True); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); fusion.disarm() if fusion._armed else None
        with open(j, "wb") as f: x = subprocess.Popen([bpy.app.binary_path, "--window-geometry", "0", "0", "1800", "1100", "--gpu-backend", "opengl", *(["--factory-startup"] if QUI == "nu" else []), p, "--python", os.path.abspath(__file__), "--", "--second", QUI, D], stdout=f, stderr=subprocess.STDOUT)
        t = time.time(); lu = lambda: open(j, encoding="utf-8", errors="replace").read(); mort = ""
        while x.poll() is None and time.time() - t < 2500:
            time.sleep(5)
            if "EXCEPTION_ACCESS_VIOLATION" in lu(): time.sleep(15); mort = "planté"; break
        if x.poll() is None: x.kill(); mort = mort or "trop long"
        s = lu(); n = len(glob.glob(D + QUI + "_*.png")); print("DIAG", QUI, "|", n, "images en", round(time.time() - t), "s |", mort or "sorti", x.returncode, "| kit chargé :", "KIT oui" in s, flush=True)
        for l in s.splitlines():
            if l.startswith("Writing") or "crash.txt" in l:
                k = l.split(": ", 1)[-1].strip()
                if os.path.isfile(k):
                    q = open(k, encoding="utf-8", errors="replace").read(); [print("DIAG   ", z[:150]) for z in q[max(q.find("Stack trace"), 0):].splitlines()[:45]]
        print("\n".join("DIAG  > " + l[:200] for l in s.splitlines()[-12:]), flush=True); ok("jusqu'au bout, " + QUI, n >= NB and not mort, (n, mort))
    lance([debut, cadre, rien, pret, rien, second], .4)
else:
    import bpy
    QUI, D = sys.argv[-2:]; T0 = time.monotonic(); V = [0, 0]
    def go():
        kit = "bl_ext.user_default.nemo_kit" in sys.modules; print("KIT", "oui" if kit else "non", flush=True); w = bpy.context.window_manager.windows[0]; s = w.scene
        if QUI == "kit":
            from bl_ext.user_default.nemo_kit import renders
            renders.add(s, D + "kit.png", kind=next(k[0] for k in renders.KINDS if "PNG" in k[0]))
            with bpy.context.temp_override(window=w): bpy.ops.nemo_kit.queue(do="RUN")
        else:
            bpy.context.preferences.view.render_display_type = "NONE"
            with bpy.context.temp_override(window=w): bpy.ops.render.render("INVOKE_DEFAULT", animation=True, scene=s.name)
        bpy.app.timers.register(suit, first_interval=5)
    def suit():
        n = len(glob.glob(D + QUI + "_*.png")); V[1] = V[1] + 1 if not bpy.app.is_job_running("RENDER") else 0
        if n // 10 != V[0]: V[0] = n // 10; print("images", n, round(time.monotonic() - T0), "s", flush=True)
        if V[1] >= 4: print("fini", n, flush=True); os._exit(0)
        return 2
    bpy.app.timers.register(go, first_interval=6)
