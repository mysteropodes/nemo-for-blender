"""Provisoire : après une vraie touche Échap, le suivi s'arrête-t-il encore après une image ? Un second Blender, sans gestes simulés : avec eux, Blender ignore les vraies touches"""
import os, subprocess, sys; sys.path.insert(0, os.path.dirname(__file__))
SEQ = os.environ["S"] + "/vid/seq/a_0001.png"
if "--second" not in sys.argv:
    from ecran import *
    def lance():
        x = subprocess.run([bpy.app.binary_path, "--window-geometry", "0", "0", "1800", "1100", "--python", __file__, "--", "--second"], capture_output=True, text=True, timeout=400)
        print("\n".join(l for l in (x.stdout + x.stderr).splitlines() if "DIAG" in l or "Error" in l or "Trace" in l), flush=True)
    deroule([esc, lance])
else:
    import bpy, ctypes, ctypes.util, traceback
    from bl_ext.user_default.nemo_kit import footage, track, track_points, units
    W = lambda: bpy.context.window_manager.windows[0]
    recu = []
    class AK_OT_oreille(bpy.types.Operator):
        "Note les touches reçues"
        bl_idname, bl_label = "nemo_kit.oreille", "Oreille"
        def modal(self, context, e): recu.append((e.type, e.value)) if e.type == "ESC" else None; return {"PASS_THROUGH"}
        def invoke(self, context, e): context.window_manager.modal_handler_add(self); return {"RUNNING_MODAL"}
    bpy.utils.register_class(AK_OT_oreille)
    def vue():
        a = next(a for a in W().screen.areas if a.type == "VIEW_3D"); return bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW"))
    def pose():
        with vue():
            bpy.ops.nemo_kit.oreille("INVOKE_DEFAULT"); o = footage.add_image(bpy.context, SEQ, True); o.name = "Vidéo"; bpy.context.scene.frame_set(o.ak_entree); units.T().pick(bpy.context, [o])
    def point():
        with vue(): bpy.ops.nemo_kit.track_do(do="ADD")
    def suit(q):
        def f():
            o = bpy.data.objects["Vidéo"]; t = track.points(o)[0]
            for m in [m.frame for m in t.markers if m.frame != 1]: t.markers.delete_frame(m)
            t.select = True; f1 = track_points.run(bpy.context, o.ak_clip, 1, 10); print("DIAG suivi", q, ": demandé 10 images, rendu", f1, ", images suivies", sorted(track.marks(t)), "| Échap reçues", recu, flush=True)
        return f
    def echap():
        X, T_ = ctypes.CDLL(ctypes.util.find_library("X11")), ctypes.CDLL(ctypes.util.find_library("Xtst")); X.XOpenDisplay.restype = ctypes.c_void_p; d = ctypes.c_void_p(X.XOpenDisplay(None))
        X.XDefaultRootWindow.restype = ctypes.c_ulong; racine, F, n = X.XDefaultRootWindow(d), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint(); q = [ctypes.c_ulong() for _ in "ab"]
        X.XQueryTree(d, ctypes.c_ulong(racine), ctypes.byref(q[0]), ctypes.byref(q[1]), ctypes.byref(F), ctypes.byref(n))
        for w in [F[i] for i in range(n.value)][-1:]: X.XSetInputFocus(d, ctypes.c_ulong(w), 1, 0)      # la fenêtre du dessus : celle de ce Blender
        T_.XTestFakeMotionEvent(d, -1, 900, 500, 0); X.XSync(d, 0); k = X.XKeysymToKeycode(d, ctypes.c_ulong(0xff1b)); T_.XTestFakeKeyEvent(d, k, 1, 0); T_.XTestFakeKeyEvent(d, k, 0, 0); X.XSync(d, 0)
    Q = [lambda: None] * 6 + [pose, *[lambda: None] * 4, point, *[lambda: None] * 4, suit("avant Échap"), echap, *[lambda: None] * 8, suit("après Échap"), suit("encore après"), bpy.ops.wm.quit_blender]
    def pas():
        if not Q: return None
        try: Q.pop(0)()
        except Exception: print("DIAG", traceback.format_exc().replace("\n", "\nDIAG "), flush=True)
        return .4
    bpy.app.timers.register(pas, first_interval=2)
