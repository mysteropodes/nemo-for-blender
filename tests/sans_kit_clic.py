"""Dans un Blender nu, sans rien autoriser d'avance : l'avertissement s'affiche, on clique vraiment « Allow Execution », et la vue fond comme le kit. Blender recharge le fichier au clic"""
import bpy, os, sys
D, n = os.environ["AK_SK"] + "/", os.environ["CAS"].split(",")[0]; W = lambda: bpy.context.window_manager.windows[0]; rien = lambda: None; X, Y = W().width // 2, W().height // 2
def souris(t, v): W().event_simulate(type=t, value=v, x=X + 26, y=Y - 38)
def photo(q):
    with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=3); bpy.ops.screen.screenshot(filepath=f"{D}{n}_clic_{q}.png")
    print("CLIC", q, "refusé" if bpy.app.autoexec_fail else "permis", "lecteur en route" if "nemo_kit_lecteur" in bpy.app.driver_namespace else "pas de lecteur", "réglage du poste :", bpy.context.preferences.filepaths.use_scripts_auto_execute, flush=True)
Q = [lambda: bpy.ops.wm.open_mainfile(filepath=D + n + ".blend", use_scripts=False), rien, rien, rien, lambda: photo("avant"), lambda: souris("MOUSEMOVE", "NOTHING"), rien, lambda: souris("LEFTMOUSE", "PRESS"), lambda: souris("LEFTMOUSE", "RELEASE"), *[rien] * 12, lambda: photo("apres"), lambda: tourne("PERSP"), rien, rien, rien, lambda: photo("hors_camera"), lambda: tourne("CAMERA"), rien, rien, rien, lambda: photo("retour")]
def tourne(v): next(a for a in W().screen.areas if a.type == "VIEW_3D").spaces.active.region_3d.view_perspective = v
def run():
    if not Q: sys.stdout.flush(); os._exit(0)
    Q.pop(0)(); return .25
bpy.app.timers.register(run, first_interval=1.5, persistent=True)
