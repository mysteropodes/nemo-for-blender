# Modes de fusion : les rendus lancés comme par l'utilisateur, avec la fenêtre (F12, animation, file de rendu, deux de suite)
import os, sys, glob; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import renders
def lit(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; q = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(q); bpy.data.images.remove(i); return q.reshape(h, w, 4)[..., :3]
def pret():
    C["B"].active_material.ak_mode = "DIFFERENCE"; b = C["B"]; b.location.x = -1; b.keyframe_insert("location", frame=0); b.location.x = 1; b.keyframe_insert("location", frame=4); S().frame_start, S().frame_end = 0, 4; S().frame_set(2); C["ref"] = rendu("ref")[0]; C["tree"] = S().compositing_node_group
    C["B"].active_material.ak_mode = "NORMAL"; C["sans"] = rendu("sans")[0]; C["B"].active_material.ak_mode = "DIFFERENCE"; ok("l'essai distingue les deux", np.abs(C["ref"] - C["sans"]).max() > .2)
def seul():
    with vue(): bpy.ops.nemo_kit.render_now()
def libre():
    """Provisoire : mémoire libre de la machine, promise libre, prise par Blender, en Mo"""
    if sys.platform != "win32": return ""
    import ctypes as c
    class M(c.Structure): _fields_ = [("n", c.c_ulong), ("pc", c.c_ulong)] + [(k, c.c_ulonglong) for k in ("tp", "ap", "tf", "af", "tv", "av", "e")]
    class P(c.Structure): _fields_ = [("n", c.c_ulong), ("f", c.c_ulong)] + [(k, c.c_size_t) for k in ("pw", "w", "a", "b", "e", "d", "pf", "ppf", "priv")]
    m, q = M(), P(); m.n, q.n = c.sizeof(M), c.sizeof(P); c.windll.kernel32.GlobalMemoryStatusEx(c.byref(m)); c.windll.kernel32.GetCurrentProcess.restype = c.c_void_p; c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(c.windll.kernel32.GetCurrentProcess()), c.byref(q), q.n); return [v >> 20 for v in (m.ap, m.af, q.priv)]
VU = [time.time(), None]
def attend():
    j = bpy.app.is_job_running("RENDER"); v = (j, len(glob.glob(D + "anim_*.png")), len(glob.glob(D + "file*.png")))
    if v != VU[1]: VU[1] = v; print("DIAG", round(time.time() - VU[0]), "s, en route, animation, file :", *v, libre(), flush=True)
    return j
def propre(n): ok("rien ne reste, " + n, not fusion._armed and not [q for q in bpy.data.scenes if q.name.startswith("Nemo Kit – ")] and not [g for g in bpy.data.node_groups if g.name.startswith("Nemo Kit – tranche")] and S().compositing_node_group == C["tree"], (fusion._armed, [q.name for q in bpy.data.scenes]))
def seul2():
    ok("F12 : fini", not attend()); bpy.data.images["Render Result"].save_render(D + "f12.png", scene=S()); d = np.abs(lit(D + "f12.png") - C["ref"]).max() * 255; ok("F12 : l'image fondue", d <= 1.01, d); propre("F12")
def anim():
    r = S().render; r.filepath = D + "anim_####"; [os.remove(f) for f in glob.glob(D + "anim_*.png")]
    with vue(): bpy.ops.nemo_kit.render_now(animation=True)
def anim2():
    L = sorted(glob.glob(D + "anim_*.png")); ok("animation : 5 images", len(L) == 5 and not attend(), L); d = np.abs(lit(L[2]) - C["ref"]).max() * 255; ok("animation : l'image du milieu fondue", d <= 1.01, d); ok("animation : ça bouge", np.abs(lit(L[0]) - lit(L[4])).max() > .2); propre("animation")
LEST = [False, 0]
def leste():
    """Prend la mémoire promise par Windows jusqu'à n'en laisser que 150 Mo, et recommence : ce que fait un gros programme voisin"""
    import ctypes as c
    k = c.windll.kernel32; k.VirtualAlloc.restype = c.c_void_p
    while LEST[0] and libre()[1] > 150:
        if not k.VirtualAlloc(None, c.c_size_t((max(16, min(1024, libre()[1] - 150))) << 20), 0x3000, 4): break
        LEST[1] += 1
    return .01
def lest(): LEST[0] = True; bpy.app.timers.register(leste, first_interval=0); print("DIAG lest posé", libre(), flush=True)
def file():
    C["png"] = D + "file.png"; [os.remove(f) for f in glob.glob(D + "file*")]; renders.add(S(), C["png"], kind=next(k[0] for k in renders.KINDS if "PNG" in k[0]))
    with vue(): bpy.ops.nemo_kit.queue(do="RUN")
def file2():
    L = sorted(glob.glob(D + "file*") + glob.glob(D + "file*/*.png")); L = [f for f in L if f.endswith(".png")]; ok("file de rendu : des images", len(L) >= 5, L[:3]); d = min(np.abs(lit(f) - C["ref"]).max() for f in L) * 255 if L else 255; ok("file de rendu : l'image fondue", d <= 1.01, d); propre("file")
def ferme():
    """L'image de rendu ouverte dans une fenêtre à part ne gêne pas la suite"""
    for w in bpy.context.window_manager.windows[1:]:
        with bpy.context.temp_override(window=w): bpy.ops.wm.window_close()
w = [quand(lambda: not attend(), 6)]                   # rendu fini : plus rien en route pendant six pas (la file enchaîne ses images)
lance([debut, cadre, rien, pret, rien, seul, *w, seul2, ferme, rien, seul, *w, seul2, ferme, rien, anim, *w, anim2, ferme, rien, file, lest, *w, file2, lambda: compare("après")], .4)
