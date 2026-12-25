"""Provisoire : Blender s'ouvre dans une petite fenêtre, qu'on agrandit d secondes après. Les colonnes reprennent-elles la largeur de la disposition gardée ?"""
import os, shutil, subprocess, sys; sys.path.insert(0, os.path.dirname(__file__))
if "--second" not in sys.argv:
    from ecran import *
    def lance_(d, petite, chez):
        env = {**os.environ, "BLENDER_USER_RESOURCES": chez}
        x = subprocess.run([bpy.app.binary_path, "--window-geometry", "0", "0", *(("1024", "700") if petite else ("1800", "1100")), "--python", __file__, "--", "--second", str(d)], env=env, capture_output=True, text=True, timeout=200)
        print("\n".join(l for l in (x.stdout + x.stderr).splitlines() if "DIAG" in l or "Error" in l or "Trace" in l), flush=True)
    def tout():
        base = os.environ["AK_OUT"] + "/chez"; shutil.copytree(os.environ["BLENDER_USER_RESOURCES"], base, ignore=shutil.ignore_patterns("disposition.json*", "*.pyc*")); lance_(-1, False, base)
        for d in (0, .1, .2, .3, .4, .5, .6, .7, .85, 1, 1.25, 1.5, 2, 3, 6):
            c = os.environ["AK_OUT"] + "/essai"; shutil.rmtree(c, ignore_errors=True); shutil.copytree(base, c); lance_(d, True, c)
        shutil.rmtree(base, ignore_errors=True); shutil.rmtree(c, ignore_errors=True)
    deroule([esc, tout])
else:
    import bpy, ctypes, ctypes.util, json, time
    from bl_ext.user_default.nemo_kit import docking, dispo_arbre as arbre, etapes, zones
    d, T0, R = float(sys.argv[-1]), time.monotonic(), {"fait": False, "L": []}
    W = lambda: bpy.context.window_manager.windows[0]
    def larges(): return {k: a.width for k, a in zones.zones(W().screen).items() if k in ("L", "VIEW", "R")}
    def voulu(): n = docking._now.get("arbre"); return n and [round(v) for v in n["n"][0]["t"]] if n and not isinstance(n["n"][0], str) else n
    def agrandit():
        X = ctypes.CDLL(ctypes.util.find_library("X11")); X.XOpenDisplay.restype = ctypes.c_void_p; D = ctypes.c_void_p(X.XOpenDisplay(None)); X.XDefaultRootWindow.restype = ctypes.c_ulong
        F, n, q = ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint(), [ctypes.c_ulong() for _ in "ab"]
        X.XQueryTree(D, ctypes.c_ulong(X.XDefaultRootWindow(D)), ctypes.byref(q[0]), ctypes.byref(q[1]), ctypes.byref(F), ctypes.byref(n)); X.XResizeWindow(D, ctypes.c_ulong(F[n.value - 1]), 1800, 1100); X.XSync(D, 0)
    def pas():
        t = time.monotonic() - T0; v = (W().width, larges(), voulu(), etapes.occupe())
        if not R["L"] or R["L"][-1][1:] != v: R["L"].append((round(t, 2), *v))
        if d >= 0 and t >= d and not R["fait"]: R["fait"] = True; agrandit()
        if t < max(d, 0) + 9: return .05
        f = docking._path(); docking.keep() if d < 0 else None; print("DIAG agrandie après", d, "s :", R["L"][-1][1:3], "| voulu", voulu(), "| fichier", os.path.isfile(f), "| suite", [(q[0], q[1], *q[2].values(), "voulu", q[3], q[4]) for q in R["L"]][:12], flush=True); os._exit(0)
    bpy.app.timers.register(pas, first_interval=0)
