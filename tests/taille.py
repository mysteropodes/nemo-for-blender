"""Remet la fenêtre d'essai à 1800 × 1100 si un rangeur de fenêtres l'a redimensionnée. Lancé avant chaque test."""
import bpy, ctypes
N, L = [0], [1800]
import sys; sys.modules["taille"] = sys.modules.get("taille") or type(sys)("taille"); sys.modules["taille"].L = L
class Rect(ctypes.Structure): _fields_ = [(k, ctypes.c_double) for k in "xywh"]
def taille():
    from bl_ext.user_default.nemo_kit import floating as F
    w = bpy.context.window_manager.windows[0]; N[0] += 1
    for n in F._cocoa_windows():                       # fenêtre non redimensionnable : les rangeurs l'ignorent
        m = F._send(n, "styleMask", ctypes.c_ulong)
        if m & 8: F._send(n, "setStyleMask:", None, ctypes.c_ulong(m & ~8))
    if (w.width, w.height) != (L[0], 1100):
        print("TAILLE", w.width, w.height, flush=True)
        for n in F._cocoa_windows():
            if "Blender" in F._title(n) and not F._send(n, "parentWindow"):
                r, c = F._send(n, "frame", Rect), F._send(F._send(n, "contentView"), "frame", Rect); k = c.w / w.width
                F._send(n, "setFrame:display:", None, Rect(r.x, r.y, L[0] * k, 1100 * k + r.h - c.h), ctypes.c_bool(True))
    return .2 if N[0] < 8 else .5
if sys.platform == "darwin": bpy.app.timers.register(taille, first_interval=.05, persistent=True)
if sys.platform.startswith("linux"):                    # sans carte graphique, Blender ne relit pas sa fenêtre (tout noir) : on photographie l'écran
    import os, subprocess
    def capture(filepath="", **m):
        bpy.context.window_manager.windows[0].screen.areas[0].tag_redraw(); vrai.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1); w = bpy.context.window_manager.windows[0]
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-video_size", f"{w.width}x{w.height}", "-i", os.environ["DISPLAY"] + "+0,0", "-frames:v", "1", filepath], check=True); return {"FINISHED"}
    vrai = bpy.ops; faux = vrai._bpy_ops_submodule("screen"); faux.screenshot = capture; vrai.screen = faux
