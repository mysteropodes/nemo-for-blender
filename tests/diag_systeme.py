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
        os._exit(0)
    bpy.app.timers.register(f, first_interval=4)
else:
    if CAS == "compo":
        bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); bpy.ops.nemo_kit.add_layer(kind="RECT")
    r = bpy.context.scene.render; r.resolution_x, r.resolution_y, r.filepath = 320, 180, os.path.join(OUT, "diag_" + CAS + ".png")
    bpy.ops.render.render(write_still=True); carte(); dis("rendu fait, je ferme")
