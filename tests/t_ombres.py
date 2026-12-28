"""Une compo sans lampe se rend sans calculer d'ombres : même image, au bit près. Avec une lampe, un ciel ou une compo de lampes posée dedans, rien ne change."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import ombres, renders
C = bpy.context; compo(color=(.2, .1, .05)); e = sc.eevee
bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="ELLIPSE"); C.object.scale = (.4, .4, 1); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); C.object.location.x = 1
def image(nom):
    im = sc.render.image_settings; im.media_type, im.file_format, im.color_mode, im.color_depth = "IMAGE", "OPEN_EXR", "RGBA", "32"; sc.render.filepath = os.path.join(OUT, nom + ".exr")
    bpy.ops.render.render(write_still=True); i = bpy.data.images.load(sc.render.filepath, check_existing=False); a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); return a
ok("sans lampe, les ombres ne servent à rien", e.use_shadows and ombres.inutiles(sc))
a = image("avec"); ombres.coupe(sc); ok("coupées", not e.use_shadows); b = image("sans"); e.use_shadows = True
ok("la même image, au bit près", a.max() > .5 and np.array_equal(a, b), float(np.abs(a - b).max()))
vu = []; note = lambda s, *_a: vu.append(s.eevee.use_shadows); bpy.app.handlers.render_pre.append(note); sc.frame_start, sc.frame_end = 1, 2
def exporte(nom): vu.clear(); f = os.path.join(OUT, nom + ".mp4"); bpy.ops.nemo_kit.export("EXEC_DEFAULT", filepath=f, kind="MP4"); return os.path.exists(f)
ok("l'export les coupe, puis la compo reprend son réglage", exporte("film") and vu == [False] * 2 and e.use_shadows and renders.KEPT not in sc, vu)
with ombres.sans(sc, sc): dedans = e.use_shadows
ok("le temps d'un dessin seulement", not dedans and e.use_shadows)
lampe = bpy.data.objects.new("Lampe", bpy.data.lights.new("Lampe", "SUN")); ailleurs = bpy.data.scenes.new("Ailleurs"); ailleurs.collection.objects.link(lampe)
ok("une lampe dans une autre scène ne compte pas", ombres.inutiles(sc))
k = bpy.data.collections.new("Boîte"); k2 = bpy.data.collections.new("Boîte dedans"); k2.objects.link(lampe); v2 = bpy.data.objects.new("v2", None); v2.instance_type, v2.instance_collection = "COLLECTION", k2; k.objects.link(v2)
v = bpy.data.objects.new("v", None); v.instance_type, v.instance_collection = "COLLECTION", k; sc.collection.objects.link(v)
ok("une lampe posée par référence, deux étages plus bas, garde les ombres", not ombres.inutiles(sc)); bpy.data.objects.remove(v); ok("partie, elles ne servent plus", ombres.inutiles(sc))
sc.collection.objects.link(lampe); ok("une lampe dans la compo garde les ombres", not ombres.inutiles(sc) and exporte("lampe") and vu == [True] * 2 and e.use_shadows, vu); sc.collection.objects.unlink(lampe)
nt = sc.world.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND"); ciel = nt.nodes.new("ShaderNodeTexEnvironment"); nt.links.new(ciel.outputs[0], bg.inputs[0])
ok("un ciel en image les garde", not ombres.inutiles(sc)); nt.nodes.remove(ciel)
sc.background_set = ailleurs; ok("une scène en décor les garde", not ombres.inutiles(sc)); sc.background_set = None
