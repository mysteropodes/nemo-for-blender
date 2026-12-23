"""Blender s'arrête-t-il quand des rendus s'enchaînent avec sa fenêtre ? Le même enchaînement sans le kit, puis avec : la machine ou nous.
Linux sans carte graphique, 23/12 : « X Error BadAccess » pendant la file de rendu de t_fusion_rendu. Ne tourne que si on le demande (--seul diag_rendus)"""
import os, sys, subprocess, time
CAS = os.environ.get("AK_CAS")
if not CAS:
    import bpy
    def tout():
        for cas in ("nu", "rendus", "rendus_fusion", "file", "file_fusion"):
            for tour in (1, 2):
                a = [bpy.app.binary_path, *(["--factory-startup"] if cas == "nu" else []), "--no-window-focus", "--window-geometry", "0", "0", "1200", "800", *(["--gpu-backend", "opengl"] if sys.platform != "darwin" else []), "--python", os.path.abspath(__file__)]
                t = time.time()
                try: r = subprocess.run(a, env={**os.environ, "AK_CAS": cas}, capture_output=True, timeout=150); c, s = r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
                except subprocess.TimeoutExpired as e: c, s = "TROP LONG", ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace")
                L = [l.strip() for l in s.splitlines()]; n = sum(l.startswith("RENDU FINI") for l in L); fin = "TOUT FINI" in L
                print(f"DIAG {cas:14} tour {tour} : {n} rendus finis, {'jusqu au bout' if fin else 'ARRETE AVANT LA FIN'}, code {c}, {time.time() - t:.0f} s", " | ".join([l for l in L if "X Error" in l or "opcode" in l or "Traceback" in l or "Error:" in l][:4])[:300], flush=True)
        print("RESULTAT ok  diagnostic fait"); print("FIN"); sys.stdout.flush(); os._exit(0)
    bpy.app.timers.register(tout, first_interval=1)
else:
    import bpy
    N, E = 6, {"n": 0, "libre": 0, "lance": False}; D = os.path.join(os.environ["AK_OUT"], "diag_" + CAS); os.makedirs(D, exist_ok=True)
    def scene():
        s = bpy.context.scene
        if CAS != "nu":
            bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=480, height=270, fps=25, seconds=1, color=(.05, .06, .08), mode="2D"); s = bpy.context.scene
            for k in range(3): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); bpy.context.object.location.x = k - 1
            if "fusion" in CAS: bpy.context.object.active_material.ak_mode = "DIFFERENCE"
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 480, 270, 100; s.eevee.taa_render_samples = 4; s.frame_start, s.frame_end = 1, 5; s.render.filepath = D + "/i_####"
        bpy.context.preferences.view.render_display_type = "NONE"
    def lance():
        if CAS.startswith("file"):
            from bl_ext.user_default.nemo_kit import renders
            for k in range(N): renders.add(bpy.context.scene, f"{D}/f{k}.png", kind=next(q[0] for q in renders.KINDS if "PNG" in q[0]))
            bpy.ops.nemo_kit.queue(do="RUN")
        elif CAS == "nu": bpy.ops.render.render("INVOKE_DEFAULT", animation=True)
        else: bpy.ops.nemo_kit.render_now(animation=True)
    def suit():
        w = bpy.context.window_manager.windows[0]; a = next(x for x in w.screen.areas if x.type == "VIEW_3D"); r = next(x for x in a.regions if x.type == "WINDOW")
        with bpy.context.temp_override(window=w, area=a, region=r):
            if not E["lance"]: scene(); E["lance"] = True; lance(); return .3
            if CAS.startswith("file"):
                n = sum(q.state not in ("WAIT", "RUN") for q in bpy.context.scene.ak_rendus)
                while E["n"] < n: E["n"] += 1; print("RENDU FINI", E["n"], flush=True)
            else:
                E["libre"] = 0 if bpy.app.is_job_running("RENDER") else E["libre"] + 1
                if E["libre"] < 3: a.tag_redraw(); return .3
                E["n"] += 1; E["libre"] = 0; print("RENDU FINI", E["n"], flush=True)
                if E["n"] < N: lance()
            a.tag_redraw()
        if E["n"] >= N: print("TOUT FINI", flush=True); os._exit(0)
        return .3
    bpy.app.timers.register(suit, first_interval=2)
