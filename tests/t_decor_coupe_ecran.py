"""Une scène 3D coupée ou cachée, dans la vraie fenêtre : un seul Annuler défait le geste, et le viewer rend son fond à la compo aussitôt"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import decor, decor_marques
D, N, V = bpy.data, bpy.ops.nemo_kit, {}
K = lambda: decor_marques.du(S())
def pas(n):
    with vue(): bpy.ops.ed.undo_push(message=n)
def defait():
    with vue(): bpy.ops.ed.undo()
def monte():
    """Une scène 3D presque vide : un ciel tout bleu"""
    s = D.scenes.new("Plateau"); s.eevee.taa_render_samples = 4; s.view_settings.view_transform = "Standard"; s.render.resolution_x, s.render.resolution_y = 960, 540; s.world = D.worlds.new("Air")
    next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0, .1, .9, 1); me = D.meshes.new("Bout"); me.from_pydata([(-.2, 0, -.2), (.2, 0, -.2), (0, 0, .2)], [], [(0, 1, 2)]); s.collection.objects.link(D.objects.new("Bout", me))
    c = D.objects.new("Oeil", D.cameras.new("Oeil")); c.location, c.rotation_euler = (0, -7, 0), (1.5708, 0, 0); s.collection.objects.link(c); s.camera = c; S().eevee.taa_samples = 2; pas("scène")
def pose():
    with vue(): N.decor(do="PLACE", scene="Plateau")
    pas("pose")
def bleu():
    """Le viewer montre-t-il le ciel de la scène 3D ?"""
    from bpy_extras.view3d_utils import location_3d_to_region_2d as ou
    r = G("VIEW_3D", "WINDOW"); q = ou(r, A("VIEW_3D").spaces.active.region_3d, Vector((-2, 1, 0))); p = OUT + "/ciel.png"
    with bpy.context.temp_override(window=W()): photo(p)
    i = D.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; w = i.size[0]; z = w / W().width; a = (int((r.y + q.y) * z) * w + int((r.x + q.x) * z)) * 4; V["px"] = c = [round(v * 255) for v in i.pixels[a:a + 3]]; D.images.remove(i); return c[2] > c[0] + 80
fond = lambda t: ok(t, not bleu(), V["px"])
ciel = lambda t: ok(t, bleu(), V["px"])
def bout():
    ciel("le ciel de la scène se voit"); r = G("DOPESHEET_EDITOR", "WINDOW"); V["fin"] = T.span_of(K(), S())[1]; return tire(r.x + T.x_of(r, V["fin"] + 1) - 3, ligne(K().name)[1], -200)
def coupee(): ok("sa barre est coupée", K().ak_duree and T.span_of(K(), S())[1] < V["fin"] - 5, T.span_of(K(), S())); defait()
def entiere(): ok("un seul Annuler rend sa barre entière", K() is not None and T.span_of(K(), S())[1] == V["fin"], T.span_of(K(), S()) if K() else None); refait()
def refait():
    with vue(): bpy.ops.ed.redo()
def apres(): ok("Rétablir la coupe", T.span_of(K(), S())[1] < V["fin"] - 5); S().frame_set(T.span_of(K(), S())[1] + 5)
def dehors(): fond("après sa fin, le viewer montre le fond de la compo"); S().frame_set(S().frame_start)
def oeil(): col(K().name, skin.EYE)
def dedans(): ciel("de retour dans sa durée, le ciel revient"); oeil()
def eteinte(): ok("son œil l'éteint", not K().visible_get()); fond("œil éteint, le viewer montre le fond de la compo"); defait()
def rallumee(): ok("un seul Annuler la rallume", K() is not None and K().visible_get()); ciel("et son ciel revient")
def agx(): D.scenes["Plateau"].view_settings.view_transform = "AgX"; pas("couleurs")
def choisi():
    ok("la compo prend les nouvelles couleurs", S().view_settings.view_transform == "AgX")
    with vue(): N.decor(do="COMP")
    pas("de la compo")
def juste(): ok("les couleurs de la compo, au choix", S().view_settings.view_transform == "Standard")
a = [rien] * 5
deroule([esc, monte, rien, pose, *a, *a, *a, geste(bout), *a, coupee, *a, entiere, *a, apres, *a, *a, dehors, *a, *a, dedans, *a, *a, eteinte, *a, *a, rallumee, agx, *a, choisi, *a, juste, shot("couleurs")])
