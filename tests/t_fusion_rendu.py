# Modes de fusion : les rendus lancés comme par l'utilisateur, avec la fenêtre (F12, animation, file de rendu, deux de suite)
import os, sys, glob; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import renders
def lit(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; q = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(q); bpy.data.images.remove(i); return q.reshape(h, w, 4)[..., :3]
def pret():
    bpy.context.preferences.addons[renders.__package__].preferences.rendu_fond = False      # ici, le rendu dans ce Blender ; l'autre est dans t_rendu_fond_ecran
    C["B"].active_material.ak_mode = "DIFFERENCE"; b = C["B"]; b.location.x = -1; b.keyframe_insert("location", frame=0); b.location.x = 1; b.keyframe_insert("location", frame=4); S().frame_start, S().frame_end = 0, 4; S().frame_set(2); C["ref"] = rendu("ref")[0]; C["tree"] = S().compositing_node_group
    C["B"].active_material.ak_mode = "NORMAL"; C["sans"] = rendu("sans")[0]; C["B"].active_material.ak_mode = "DIFFERENCE"; ok("l'essai distingue les deux", np.abs(C["ref"] - C["sans"]).max() > .2)
def seul():
    with vue(): bpy.ops.nemo_kit.render_now()
def attend(): return bpy.app.is_job_running("RENDER")
def propre(n): ok("rien ne reste, " + n, not fusion._armed and not [q for q in bpy.data.scenes if q.name.startswith("Nemo Kit – ")] and not [g for g in bpy.data.node_groups if g.name.startswith("Nemo Kit – tranche")] and S().compositing_node_group == C["tree"], (fusion._armed, [q.name for q in bpy.data.scenes]))
def seul2():
    ok("F12 : fini", not attend()); bpy.data.images["Render Result"].save_render(D + "f12.png", scene=S()); d = np.abs(lit(D + "f12.png") - C["ref"]).max() * 255; ok("F12 : l'image fondue", d <= 1.01, d); propre("F12")
def anim():
    r = S().render; r.filepath = D + "anim_####"; [os.remove(f) for f in glob.glob(D + "anim_*.png")]
    with vue(): bpy.ops.nemo_kit.render_now(animation=True)
def anim2():
    L = sorted(glob.glob(D + "anim_*.png")); ok("animation : 5 images", len(L) == 5 and not attend(), L); d = np.abs(lit(L[2]) - C["ref"]).max() * 255; ok("animation : l'image du milieu fondue", d <= 1.01, d); ok("animation : ça bouge", np.abs(lit(L[0]) - lit(L[4])).max() > .2); propre("animation")
def file():
    C["png"] = D + "file.png"; [os.remove(f) for f in glob.glob(D + "file*")]; renders.add(S(), C["png"], kind=next(k[0] for k in renders.KINDS if "PNG" in k[0]))
    with vue(): bpy.ops.nemo_kit.queue(do="RUN")
def file2():
    L = sorted(glob.glob(D + "file*") + glob.glob(D + "file*/*.png")); L = [f for f in L if f.endswith(".png")]; ok("file de rendu : des images", len(L) >= 5, L[:3]); d = min((np.abs(lit(f) - C["ref"]).max(-1) * 255 for f in L), key=np.max) if L else np.array([255.]); ok("file de rendu : l'image fondue", d.max() <= 3.01 and (d > 1.01).mean() < .005, (d.max(), (d > 1.01).mean()))      # la file rend dans un Blender sans fenêtre : ses bords s'arrondissent un peu autrement, avec ou sans le kit
    propre("file")
def ferme():
    """L'image de rendu ouverte dans une fenêtre à part ne gêne pas la suite"""
    for w in bpy.context.window_manager.windows[1:]:
        with bpy.context.temp_override(window=w): bpy.ops.wm.window_close()
w = [quand(lambda: not attend(), 6)]                   # rendu fini : plus rien en route pendant six pas (la file enchaîne ses images)
lance([debut, cadre, rien, pret, rien, seul, *w, seul2, ferme, rien, seul, *w, seul2, ferme, rien, anim, *w, anim2, ferme, rien, file, *w, file2, lambda: compare("après")], .4)
