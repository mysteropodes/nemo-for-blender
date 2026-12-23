"""Diagnostic des machines d'essai : carte graphique, taille de la fenêtre, et un rendu suivi d'une fermeture (CAS = nu, kit ou compo)"""
import bpy, gpu, os, sys
CAS, OUT = os.environ.get("CAS", "nu"), os.environ["AK_OUT"]
def dis(*a): print("DIAG", CAS, *a, flush=True)
dis(bpy.app.version_string, "|", bpy.context.preferences.system.gpu_backend)
def carte(): p = gpu.platform; dis(p.backend_type_get(), p.vendor_get(), p.renderer_get(), p.version_get())
if CAS == "fenetre":
    def f():
        w = bpy.context.window_manager.windows[0]; carte(); dis("fenêtre", w.width, w.height, "pixel", bpy.context.preferences.system.pixel_size, "échelle", bpy.context.preferences.system.ui_scale)
        for a in w.screen.areas: dis(a.ui_type, a.x, a.y, a.width, a.height)
    # une touche puis un clic, le déplacement de la souris dans le même tour de boucle ou à part
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import ecran as E
    from bl_ext.user_default.nemo_kit import shortcuts as K
    def monte():
        with E.vue():
            if not E.S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
            bpy.ops.nemo_kit.add_layer(kind="RECT")
        o = bpy.context.object; o.name = "A"
        for q in (0, 50): o.keyframe_insert("location", frame=q)
        E.S().frame_set(20)
    montre = lambda n: lambda: dis(n, "| U reçu", K.AK_OT_reveal_more.last, "| lignes", list(E.T.shown(E.O("A"))), "| actif", E.W() == bpy.context.window, "| choisis", [o.name for o in E.T.picked_layers(bpy.context)], "| fenêtres", len(bpy.context.window_manager.windows))
    def milieu(ou): r = E.G(ou, "WINDOW"); return r.x + r.width // 2, r.y + r.height // 2
    def seul(k, ou, **m): return [lambda: E.ev(*milieu(ou)), E.rien, lambda: E.ev(*milieu(ou), k, "PRESS", **m), lambda: E.ev(*milieu(ou), k, "RELEASE", **m), E.rien]
    r3 = [E.rien] * 3
    def touches():
        wm = bpy.context.window_manager
        dis("modaux", [o.bl_idname for o in E.W().modal_operators], "| option", K.wanted(), "| jeu", wm.keyconfigs.active.name)
        for nom, kc in (("addon", wm.keyconfigs.addon), ("user", wm.keyconfigs.user)):
            for km in kc.keymaps:
                L = [(i.idname, i.active, i.any, i.shift, i.ctrl, i.alt, i.oskey, i.value) for i in km.keymap_items if i.type == "U"]
                if L and km.name in ("Object Mode", "Dopesheet", "Animation Channels", "Animation", "Markers", "Window", "Screen", "User Interface"): dis("touche U", nom, km.name, L[:4])
    def captures():
        import subprocess, numpy as np, time
        q = os.environ["AK_OUT"] + "/capture.png"
        def lu(p):
            i = bpy.data.images.load(p, check_existing=False); v = np.array(i.pixels[:]).reshape(-1, 4)[:, :3]; bpy.data.images.remove(i); return round(float(v.mean()), 3), round(float((v.max(1) > .02).mean()), 3)
        for n in range(3):
            with bpy.context.temp_override(window=E.W()): bpy.ops.screen.screenshot(filepath=q); dis("capture", n, lu(q)); bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
        if sys.platform.startswith("linux"):
            x = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-video_size", "1800x1100", "-i", os.environ.get("DISPLAY", ":0") + "+0,0", "-frames:v", "1", q[:-4] + "_x.png"], capture_output=True, text=True); dis("x11grab", x.returncode, x.stderr[-200:], lu(q[:-4] + "_x.png") if not x.returncode else "")
    Q = [f, captures, monte, *r3, touches, montre("avant"), lambda: E.touche("U"), *r3, montre("U vue, d'un coup"), *seul("U", "VIEW_3D"), *r3, montre("U vue, à part"), lambda: E.touche("U", "DOPESHEET_EDITOR"), *r3, montre("U timeline, d'un coup"),
         *seul("U", "DOPESHEET_EDITOR"), *r3, montre("U timeline, à part"), lambda: E.touche("I", oskey=True), *r3, montre("Cmd+I, d'un coup"), *seul("I", "VIEW_3D", oskey=True), *r3, *r3, montre("Cmd+I, à part"), lambda: os._exit(0)]
    def pas():
        g = Q.pop(0)
        try: g()
        except Exception as e: dis("ERREUR", type(e).__name__, e)
        return .5
    bpy.app.timers.register(pas, first_interval=4)
else:
    if CAS == "compo":
        bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); bpy.ops.nemo_kit.add_layer(kind="RECT")
    r = bpy.context.scene.render; r.resolution_x, r.resolution_y, r.filepath = 320, 180, os.path.join(OUT, "diag_" + CAS + ".png")
    bpy.ops.render.render(write_still=True); carte(); dis("rendu fait, je ferme")
