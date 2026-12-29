"""Le nombre de calculs par image à l'export : 16 pour une compo neuve à plat, 64 dès qu'il en faut, et un ancien projet ne change pas."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import finesse
C = bpy.context; compo(w=128, h=72); e = sc.eevee; e.taa_render_samples = 64; sc.frame_start, sc.frame_end = 1, 1;
bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="ELLIPSE"); vu = []; bpy.app.handlers.render_pre.append(lambda s, *_a: vu.append(s.eevee.taa_render_samples))
def fait(**k): vu.clear(); bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=os.path.join(OUT, "f.mp4"), kind="MP4", **k); return vu[0] if vu and e.taa_render_samples == 64 else ("réglage perdu", vu, e.taa_render_samples)
ok("une compo neuve est marquée", finesse.MARQUE in sc)
ok("à plat : 16, puis la compo reprend ses 64", fait() == 16, vu); ok("soignée : 64", fait(finesse="FIN") == 64, vu)
sc.render.use_motion_blur = True; ok("flou de mouvement : 64", fait() == 64, vu); ok("flou de mouvement, rapide demandé : 16", fait(finesse="VITE") == 16, vu); sc.render.use_motion_blur = False
sc.camera.data.dof.use_dof = True; ok("profondeur de champ : 64", fait() == 64, vu); sc.camera.data.dof.use_dof = False
l = bpy.data.objects.new("l", bpy.data.lights.new("l", "POINT")); sc.collection.objects.link(l); ok("une lampe : 64", fait() == 64, vu); bpy.data.objects.remove(l)
bpy.ops.mesh.primitive_cube_add(); c = C.object; m = bpy.data.materials.new("m"); m.surface_render_method = "DITHERED"; c.data.materials.append(m); ok("un objet 3D : 64", fait() == 64, vu); bpy.data.objects.remove(c)
del sc[finesse.MARQUE]; ok("un ancien projet : 64, comme avant", fait() == 64, vu); ok("un ancien projet, rapide demandé : 16", fait(finesse="VITE") == 16, vu); sc[finesse.MARQUE] = 1
e.taa_render_samples = 32; vu.clear(); bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=os.path.join(OUT, "f.mp4"), kind="MP4"); ok("un nombre choisi par la personne reste", vu == [32] and e.taa_render_samples == 32, vu)
