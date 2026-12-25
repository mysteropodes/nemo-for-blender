"""Provisoire : un projet avec un mode de fusion, rouvert dans un second Blender avec le kit, puis rendu tout de suite ou plus tard, par la file, F12, l'animation ou la commande de Blender"""
import os, sys, glob, time
if "--second" not in sys.argv:
    import subprocess; sys.path.insert(0, os.path.dirname(__file__))
    from fusion_vue import *
    def pret():
        b = C["B"]; b.active_material.ak_mode = "DIFFERENCE"; b.location.x = -1; b.keyframe_insert("location", frame=0); b.location.x = 1; b.keyframe_insert("location", frame=3); S().frame_start, S().frame_end = 0, 2; S().frame_set(0)
        bpy.ops.wm.save_as_mainfile(filepath=D + "avec.blend", copy=True); b.active_material.ak_mode = "NORMAL"; W().view_layer.update(); bpy.ops.wm.save_as_mainfile(filepath=D + "sans.blend", copy=True)
    def un(fic, geste, d):
        n = f"{fic}_{geste}_{d}"; j = D + n + ".log"
        with open(j, "wb") as f: x = subprocess.Popen([bpy.app.binary_path, "--window-geometry", "0", "0", "1800", "1100", *(["--gpu-backend", "opengl"] if sys.platform != "darwin" else []), D + fic + ".blend", "--python", os.path.abspath(__file__), "--", "--second", geste, str(d), D + n], stdout=f, stderr=subprocess.STDOUT)
        t = time.time(); lu = lambda: open(j, encoding="utf-8", errors="replace").read()
        while x.poll() is None and time.time() - t < 150 + d:
            time.sleep(1)
            if "ACCESS_VIOLATION" in lu(): time.sleep(5); break
        bout = x.poll() is None; x.kill() if bout else None; s = lu(); bon = "fini" in s and "fatal" not in s.lower() and "ACCESS_VIOLATION" not in s
        print("DIAG", n, "| code", x.returncode, "| arrêté par l'essai" if bout else "", "| images", len(glob.glob(D + n + "_*.png")), "|", round(time.time() - t), "s", flush=True)
        if not bon: [print("DIAG   >", l[:170]) for l in s.splitlines()[-22:]]
        ok(n, bon)
    lance([debut, cadre, rien, pret, rien, *[(lambda a=a: un(*a)) for a in (("avec", "file", 6), ("avec", "file", 3), ("avec", "f12", 6), ("avec", "f12", 25), ("avec", "natif", 6), ("sans", "file", 6), ("avec", "file", 25))]], .4)
else:
    import bpy
    if sys.platform != "win32": import faulthandler; faulthandler.enable(sys.stdout, all_threads=False)
    T0 = time.monotonic()
    def note(m, n):
        """Dit quand le kit entre dans cette fonction et en sort"""
        f = getattr(m, n)
        def g(*a, **k):
            print(round(time.monotonic() - T0, 2), "entre", n, flush=True); r = f(*a, **k); print(round(time.monotonic() - T0, 2), "sort", n, flush=True); return r
        g.__name__ = n; setattr(m, n, g)
    from bl_ext.user_default.nemo_kit import fusion, fusion_vue, fusion_ecran, fusion_menage, renders as R_
    for m, n in ((fusion_vue, "_prepare"), (fusion_vue, "_screen"), (fusion_vue, "_asides"), (fusion_vue, "_show"), (R_.fusion, "arm"), (R_, "_start"), (R_, "done")): note(m, n)
    for h in ("render_init", "render_pre", "render_post", "render_write", "render_complete", "render_cancel"): getattr(bpy.app.handlers, h).append((lambda h: bpy.app.handlers.persistent(lambda *a: print(round(time.monotonic() - T0, 2), h, flush=True)))(h))
    geste, d, P = sys.argv[-3:]; V = [0]
    def go():
        from bl_ext.user_default.nemo_kit import renders
        w = bpy.context.window_manager.windows[0]; s = w.scene; s.render.image_settings.media_type = "IMAGE"; s.render.image_settings.file_format = "PNG"; s.render.filepath = P + "_####"; print("part", geste, flush=True)
        if geste != "file": bpy.context.preferences.view.render_display_type = "NONE"
        with bpy.context.temp_override(window=w):
            if geste == "file": renders.add(s, P + "_f.png", kind=next(k[0] for k in renders.KINDS if "PNG" in k[0])); bpy.ops.nemo_kit.queue(do="RUN")
            elif geste == "f12": bpy.ops.nemo_kit.render_now()
            elif geste == "anim": bpy.ops.nemo_kit.render_now(animation=True)
            else: bpy.ops.render.render("INVOKE_DEFAULT", animation=True, scene=s.name)
        print("lancé", flush=True); bpy.app.timers.register(suit, first_interval=2)
    def suit():
        V[0] = V[0] + 1 if not bpy.app.is_job_running("RENDER") else 0
        if V[0] >= 3: print("fini", flush=True); os._exit(0)
        return 1
    bpy.app.timers.register(go, first_interval=float(d))
