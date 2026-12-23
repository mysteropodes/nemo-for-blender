"""Blender s'arrête-t-il quand des rendus s'enchaînent avec sa fenêtre ? Le même enchaînement sans le kit, puis avec : la machine ou nous.
Linux sans carte graphique, 23/12 : « X Error BadAccess » pendant la file de rendu de t_fusion_rendu. Windows, même jour : même file, arrêt dans VolumeModule après deux images. Dans cet essai, une fenêtre de rendu s'est ouverte puis fermée juste avant : cas « _fenetre ».
Mac, même jour, cas file_fenetre, 1 fois sur 2 : tl_vue._frame, appelé dans le fil du rendu, lit la sélection pendant que la fenêtre s'en sert (BKE_layer_collection_sync).
Cas « vie » : des calques qui entrent et sortent à chaque image ; « _verrou » : le même avec l'interface verrouillée pendant le rendu (réglage de Blender).
Ne tourne que si on le demande (--seul diag_rendus)"""
import os, sys, subprocess, time
CAS = os.environ.get("AK_CAS")
if not CAS:
    import bpy
    def tout():
        for cas in ("nu_fenetre", "nu_scenes_fenetre", "file_fenetre", "file_fusion_fenetre", "file_fusion_fenetre_verrou", "vie", "vie_verrou"):
            for tour in (1, 2):
                a = [bpy.app.binary_path, *(["--factory-startup"] if cas.startswith("nu") else []), "--no-window-focus", "--window-geometry", "0", "0", "1200", "800", *(["--gpu-backend", "opengl"] if sys.platform != "darwin" else []), "--python", os.path.abspath(__file__)]
                t = time.time()
                try: r = subprocess.run(a, env={**os.environ, "AK_CAS": cas}, capture_output=True, timeout=120); c, s = r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
                except subprocess.TimeoutExpired as e: c, s = "TROP LONG", ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace")
                L = [l.strip() for l in s.splitlines()]; n = sum(l.startswith("RENDU FINI") for l in L); fin = "TOUT FINI" in L
                print(f"DIAG {cas:27} tour {tour} : {n} rendus finis, {'jusqu au bout' if fin else 'ARRETE AVANT LA FIN'}, code {c}, {time.time() - t:.0f} s", " | ".join([l for l in L if "X Error" in l or "opcode" in l or "Traceback" in l or "Error:" in l or "EXCEPTION" in l or "Writing:" in l][:4])[:300], flush=True)
        print("RESULTAT ok  diagnostic fait"); print("FIN"); sys.stdout.flush(); os._exit(0)
    bpy.app.timers.register(tout, first_interval=1)
else:
    import bpy
    N, E = 4, {"n": 0, "libre": 0, "lance": False, "avant": 0 if "fenetre" in CAS else 9}; D = os.path.join(os.environ["AK_OUT"], "diag_" + CAS); os.makedirs(D, exist_ok=True)
    def scenes(s):
        """Ce que font les modes de fusion, sans le kit : trois scènes réunies par le compositeur de la première"""
        t = bpy.data.node_groups.new("Trois", "CompositorNodeTree"); t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); der = None
        for k in range(3):
            q = s.copy(); q.name = f"passage {k}"; q.compositing_node_group = None; q.render.film_transparent = k > 0
            rl = t.nodes.new("CompositorNodeRLayers"); rl.scene = q
            if der is None: der = rl.outputs["Image"]; continue
            a = t.nodes.new("CompositorNodeAlphaOver"); i = [x for x in a.inputs if x.type == "RGBA"]; t.links.new(der, i[0]); t.links.new(rl.outputs["Image"], i[1]); der = a.outputs[0]
        t.links.new(der, t.nodes.new("NodeGroupOutput").inputs[0]); s.compositing_node_group = t; s.render.use_compositing = True
    def scene():
        s = bpy.context.scene
        if not CAS.startswith("nu"):
            bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=480, height=270, fps=25, seconds=1, color=(.05, .06, .08), mode="2D"); s = bpy.context.scene
            for k in range(3): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); bpy.context.object.location.x = k - 1
            if "fusion" in CAS: bpy.context.object.active_material.ak_mode = "DIFFERENCE"
            if "vie" in CAS:
                for k in range(16): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); o = bpy.context.object; o.location.x = k / 8 - 1; o.ak_entree, o.ak_sortie = 1 + k % 5, 4 + k % 5 * 2; o.ak_duree = True
        s.render.use_lock_interface = "verrou" in CAS
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 320, 180, 100; s.eevee.taa_render_samples = 1; s.frame_start, s.frame_end = 1, 12 if "vie" in CAS else 5; s.render.filepath = D + "/i_####"
        if "scenes" in CAS: scenes(s)
        bpy.context.preferences.view.render_display_type = "WINDOW" if "fenetre" in CAS else "NONE"
    def lance():
        if CAS.startswith("file"):
            from bl_ext.user_default.nemo_kit import renders
            for k in range(N): renders.add(bpy.context.scene, f"{D}/f{k}.png", kind=next(q[0] for q in renders.KINDS if "PNG" in q[0]))
            bpy.ops.nemo_kit.queue(do="RUN")
        elif CAS.startswith("nu"): bpy.ops.render.render("INVOKE_DEFAULT", animation=True)
        else: bpy.ops.nemo_kit.render_now(animation=True)
    def avant():
        """F12, fenêtre de rendu ouverte puis fermée. Rend vrai quand c'est fait"""
        if E["avant"] == 0: E["avant"] = 1; bpy.ops.render.render("INVOKE_DEFAULT"); return False
        if E["avant"] < 5: E["avant"] = 1 if bpy.app.is_job_running("RENDER") else E["avant"] + 1; return False
        W = bpy.context.window_manager.windows; print("FENETRES", len(W), flush=True)
        for w in list(W)[1:]:
            with bpy.context.temp_override(window=w): bpy.ops.wm.window_close()
        bpy.context.preferences.view.render_display_type = "NONE"; return True
    def suit():
        w = bpy.context.window_manager.windows[0]; a = next(x for x in w.screen.areas if x.type == "VIEW_3D"); r = next(x for x in a.regions if x.type == "WINDOW")
        with bpy.context.temp_override(window=w, area=a, region=r):
            if not E["lance"]: scene(); E["lance"] = True; return .3
            if E["avant"] < 9:
                if avant(): E["avant"] = 9
                return .3
            if E["avant"] == 9: E["avant"] = 10; lance(); return .3
            if CAS.startswith("file"):
                n = sum(q.state not in ("WAIT", "RUN") for q in bpy.context.scene.ak_rendus)
                while E["n"] < n: E["n"] += 1; print("RENDU FINI", E["n"], flush=True)
            else:
                E["libre"] = 0 if bpy.app.is_job_running("RENDER") else E["libre"] + 1
                if "vie" in CAS: [x.tag_redraw() for x in w.screen.areas]
                if E["libre"] < 3: a.tag_redraw(); return .02 if "vie" in CAS else .3
                E["n"] += 1; E["libre"] = 0; print("RENDU FINI", E["n"], flush=True)
                if E["n"] < N: lance()
            a.tag_redraw()
        if E["n"] >= N: print("TOUT FINI", flush=True); os._exit(0)
        return .3
    bpy.app.timers.register(suit, first_interval=2)
