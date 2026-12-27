"""Une scène 3D dans la vraie fenêtre : le bouton + du projet, ce que montre le viewer, un objet ajouté après coup, Annuler, Rétablir, le calque effacé, l'aller-retour vers la 3D"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import decor, decor_lumiere, decor_marques, decor_veille
D, N, V = bpy.data, bpy.ops.nemo_kit, {}
def pas(n):
    with vue(): bpy.ops.ed.undo_push(message=n)
def boite(s, nom, lieu, taille, c):
    import bmesh; me = D.meshes.new(nom); b = bmesh.new(); bmesh.ops.create_cube(b, size=1); b.to_mesh(me); b.free(); m = D.materials.new(nom); next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*c, 1); me.materials.append(m)
    o = D.objects.new(nom, me); o.location, o.scale = lieu, taille; s.collection.objects.link(o); return o
def monte():
    s = D.scenes.new("Plateau"); s.eevee.taa_render_samples = 4; s.view_settings.view_transform = "Standard"; s.render.resolution_x, s.render.resolution_y = 960, 540; s.world = D.worlds.new("Air")
    boite(s, "Sol", (0, 0, -.05), (30, 30, .1), (.4, .45, .5)); boite(s, "Poteau", (0, 0, 1), (.8, .8, 3), (.9, .03, .03)); l = D.lights.new("Cle", "SUN"); l.energy = 3; q = D.objects.new("Cle", l); q.rotation_euler = (.6, .3, 0); s.collection.objects.link(q)
    c = D.objects.new("Oeil", D.cameras.new("Oeil")); c.location, c.rotation_euler = (0, -7, 1.2), (1.5, 0, 0); s.collection.objects.link(c); s.camera = c; V["s"], V["c"] = s, S(); S().eevee.taa_samples = 2; pas("scène")
def ajoute():
    from bl_ext.user_default.nemo_kit import projet_lu as P
    with vue(): r = N.project_add(key="C:Plateau")
    pas("ajout"); c = V["c"]; k = decor_marques.du(c); ok("le + du projet pose la scène", r == {"FINISHED"} and k is not None and any(x.kind == "SCENE" for x in P.comps())); V["n"] = len(k.instance_collection.objects) if k else 0
def calque():
    with vue(): N.add_layer(kind="SOLID", color=(0, 1, 0))
    o = bpy.context.object; V["o"] = o.name; pas("solide")
def regarde(nom):
    """Trois points du viewer : sur le poteau, et de part et d'autre"""
    r = G("VIEW_3D", "WINDOW"); from bpy_extras.view3d_utils import location_3d_to_region_2d as ou
    p = OUT + f"/{nom}.png"; i = None
    with bpy.context.temp_override(window=W()): photo(p)
    i = D.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; z = w / W().width
    def lu(x):
        q = ou(r, A("VIEW_3D").spaces.active.region_3d, Vector((x, .5, 0))); a = (int((r.y + q.y) * z) * w + int((r.x + q.x) * z)) * 4; return tuple(round(v * 255) for v in i.pixels[a:a + 3])
    L = [lu(0), lu(-3), lu(3)]; D.images.remove(i); return L
rouge, vert = (lambda c: c[0] > 90 and c[1] < 90), (lambda c: c[1] > 150 and c[0] < 90)
def voit():
    p, g, d = regarde("viewer"); ok("dans le viewer, le poteau cache le calque", rouge(p) and vert(g) and vert(d), (p, g, d)); ok("les traits des lumières sont éteints", not A("VIEW_3D").spaces.active.overlay.show_extras)
def fondu():
    o = D.objects[V["o"]]; [x.select_set(x == o) for x in S().objects]; bpy.context.view_layer.objects.active = o
    with vue(): N.set_mode(mode="MULTIPLY")
    pas("produit")
def voit_fondu():
    p, g, d = regarde("produit"); ok("calque fondu : le poteau reste devant, le fond est multiplié", rouge(p) and all(q[1] < 150 and q[0] < 40 and q[2] < 40 for q in (g, d)), (p, g, d))
def neuf(): boite(V["s"], "Neuf", (1.6, 0, .5), (.5, .5, 1), (.1, .1, .9)); D.objects[V["o"]].location.x = .001; pas("neuf")
suivi = lambda: "Neuf" in decor_marques.du(S()).instance_collection.objects
def recule():
    ok("objet ajouté à la scène : arrivé tout seul", suivi())
    with vue(): bpy.ops.ed.undo()
def avance():
    ok("Annuler l'enlève, et rien ne le remet", not suivi())
    with vue(): bpy.ops.ed.redo()
def enregistre():
    ok("Rétablir le rend", suivi())
    boite(V["s"], "Vite", (-1.6, 0, .5), (.5, .5, 1), (.9, .9, .1)); pas("vite")
    with vue(): bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "vite.blend"))
    ok("enregistré aussitôt : le fichier a le nouvel objet", "Vite" in decor_marques.du(S()).instance_collection.objects and decor_veille._dette[0])
def revenu():
    ok("cet accord a son étape", not decor_veille._dette[0])
    with vue(): bpy.ops.ed.undo(); bpy.ops.ed.undo(); bpy.ops.ed.redo(); bpy.ops.ed.redo()
def dans(x, y):
    from bpy_extras.view3d_utils import location_3d_to_region_2d as ou
    r = G("VIEW_3D", "WINDOW"); q = ou(r, A("VIEW_3D").spaces.active.region_3d, Vector((x, y, 0))); return r.x + q.x, r.y + q.y
K = lambda: decor_marques.du(S())
def attrape():
    V["m"] = [tuple(q) for q in K().matrix_world]; [x.select_set(False) for x in S().objects]; return tire(*dans(0, 1), 90, 40)
def tenue():
    ok("cliquée dans la vue : elle se choisit", K().select_get() and bpy.context.view_layer.objects.active == K()); ok("tirée : elle ne bouge pas, sa place vient de sa caméra", all(abs(a - b) < 1e-4 for p, q in zip(V["m"], K().matrix_world) for a, b in zip(p, q)))
def bout():
    r = G("DOPESHEET_EDITOR", "WINDOW"); V["fin"] = T.span_of(K(), S())[1]; return tire(r.x + T.x_of(r, V["fin"] + 1) - 3, ligne(K().name)[1], -200)
def raccourcie(): ok("le bout de sa barre se tire", K().ak_duree and T.span_of(K(), S())[1] < V["fin"] - 5 and T.span_of(K(), S())[0] == S().frame_start, (T.span_of(K(), S()), V["fin"]))
def oeil(): col(K().name, skin.EYE)
def eteinte(): ok("son œil l'éteint", not K().visible_get())
def rallumee(): ok("et la rallume", K().visible_get())
def ouvre():
    ok("Annuler et Rétablir passent dessus sans casse", "Vite" in decor_marques.du(S()).instance_collection.objects); V["nom"] = S().name
    with vue(): N.decor(do="OPEN")
def ouverte():
    ok("la scène 3D s'ouvre dans son espace", S().name == "Plateau" and not units.at_space(W().workspace), (S().name, W().workspace.name))
    with bpy.context.temp_override(window=W()): N.open_space(name="Motion")
def revient(): W().scene = D.scenes[V["nom"]]
def efface():
    k = decor_marques.du(S()); [x.select_set(x == k) for x in S().objects]; bpy.context.view_layer.objects.active = k
    with vue(): bpy.ops.object.delete()
    pas("efface")
def rendu():
    c = S(); ok("calque effacé : la compo retrouve sa caméra", decor_marques.MARQUE not in c and c.camera is not None and c.camera.data.type == "ORTHO"); ok("et ses contours", A("VIEW_3D").spaces.active.overlay.show_extras); ok("aucune copie de lumière ne reste", not [o for o in D.objects if decor_lumiere.DE in o])
    with vue(): bpy.ops.ed.undo(); bpy.ops.ed.undo()
def tout(): ok("deux Annuler : la scène est revenue", decor_marques.du(S()) is not None)
a = [rien] * 5
deroule([esc, monte, rien, ajoute, *a, calque, *a, *a, voit, fondu, *a, *a, *a, voit_fondu, neuf, *a, recule, *a, avance, *a, enregistre, *a, revenu, *a, geste(attrape), *a, tenue, shot("choisie"), geste(bout), *a, raccourcie, oeil, *a, eteinte, oeil, *a, rallumee, ouvre, *a, ouverte, *a, revient, *a, efface, *a, rendu, *a, tout])
