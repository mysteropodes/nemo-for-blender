"""Des modèles 3D d'essai, faits et exportés par Blender : trois objets de matières différentes, et un tube qui se plie par ses os"""
import bpy, math, os
def _seuls(L):
    for o in bpy.context.scene.objects: o.select_set(o in L)
    bpy.context.view_layer.objects.active = L[0]
def _matiere(nom, c, metal=0.0, image=None):
    m = bpy.data.materials.new(nom); b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = .3
    if image: t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = image; m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    return m
def exporte(d, nom, L):
    _seuls(L); f = lambda e: os.path.join(d, f"{nom}.{e}")
    bpy.ops.export_scene.gltf(filepath=f("glb"), use_selection=True, export_apply=False); bpy.ops.export_scene.fbx(filepath=f("fbx"), use_selection=True, path_mode="ABSOLUTE")
def objets(d):
    O = bpy.ops.mesh; L = []
    img = bpy.data.images.new("moitie", 8, 8); img.pixels = [v for y in range(8) for x in range(8) for v in ((1, 0, 0, 1) if x < 4 else (0, 0, 1, 1))]; img.filepath_raw = os.path.join(d, "moitie.png"); img.file_format = "PNG"; img.save()
    O.primitive_cube_add(location=(-3, 0, 1), size=2); L.append((bpy.context.object, _matiere("Rouge", (.8, .02, .02))))
    O.primitive_uv_sphere_add(location=(0, 0, 1)); L.append((bpy.context.object, _matiere("Or", (.9, .6, .1), 1.0)))
    O.primitive_plane_add(location=(3, 0, 1), rotation=(math.pi / 2, 0, 0), size=2); L.append((bpy.context.object, _matiere("Image", (1, 1, 1), 0, img))); L[-1][0].data.uv_layers[0].name = "depliage"
    for o, m in L: o.data.materials.append(m)
    D = bpy.data; cam, lum = D.objects.new("Camera", D.cameras.new("Camera")), D.objects.new("Point", D.lights.new("Point", "POINT"))
    for o in (cam, lum): bpy.context.scene.collection.objects.link(o)
    L = [o for o, _m in L]; exporte(d, "objets", [*L, cam, lum]); _seuls(L); bpy.ops.wm.obj_export(filepath=os.path.join(d, "objets.obj"), export_selected_objects=True, path_mode="ABSOLUTE")
    for o in (*L, cam, lum): D.objects.remove(o)
def deux_scenes(d):
    """Un .glb de deux scènes : le cube rouge dans la principale, une boule dans l'autre"""
    O, D, s = bpy.ops.mesh, bpy.data, bpy.context.scene; O.primitive_cube_add(size=2); o = bpy.context.object; o.name = "Cube montré"; o.data.materials.append(_matiere("Rouge", (.8, .02, .02)))
    a = D.scenes.new("Autre"); b = D.objects.new("Boule cachée", o.data.copy()); a.collection.objects.link(b)
    bpy.ops.export_scene.gltf(filepath=os.path.join(d, "deux.glb"), use_active_scene=False)
    D.objects.remove(o); D.objects.remove(b); D.scenes.remove(a)
def plie(d):
    """Droit à l'image 0, plié à angle droit à l'image 12, droit à la 24 ; une deuxième animation le fait tourner"""
    C, D = bpy.context, bpy.data
    bpy.ops.mesh.primitive_cylinder_add(radius=.3, depth=4, location=(0, 0, 2)); t = C.object; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.bisect(plane_co=(0, 0, 2), plane_no=(0, 0, 1)); bpy.ops.object.mode_set(mode="OBJECT"); t.data.materials.append(_matiere("Vert", (.05, .6, .1)))
    bpy.ops.object.armature_add(location=(0, 0, 0)); a = C.object; bpy.ops.object.mode_set(mode="EDIT"); e = a.data.edit_bones; b = e[0]; b.name = "bas"; b.head, b.tail = (0, 0, 0), (0, 0, 2); h = e.new("haut"); h.head, h.tail, h.parent = (0, 0, 2), (0, 0, 4), b; bpy.ops.object.mode_set(mode="OBJECT")
    for nom, bas in (("bas", True), ("haut", False)): t.vertex_groups.new(name=nom).add([v.index for v in t.data.vertices if ((t.matrix_world @ v.co).z < 2.01) == bas], 1, "REPLACE")
    t.modifiers.new("Os", "ARMATURE").object = a; t.parent = a; s = C.scene; fps = s.render.fps; s.render.fps = 24
    for nom, os_, K in (("Plie", "haut", ((0, 0), (12, math.pi / 2), (24, 0))), ("Tourne", "bas", ((0, 0), (24, math.pi)))):
        p = a.pose.bones[os_]; p.rotation_mode = "XYZ"; a.animation_data_create(); ac = a.animation_data.action = D.actions.new(nom)
        for f, v in K: p.rotation_euler = (0, 0, v) if nom == "Plie" else (0, v, 0); p.keyframe_insert("rotation_euler", frame=f)
        p.rotation_euler = 0, 0, 0; sl = a.animation_data.action_slot; a.animation_data.action = None; q = a.animation_data.nla_tracks.new(); q.name = nom; q.strips.new(nom, 0, ac).action_slot = sl
    exporte(d, "plie", [a, t]); s.render.fps = fps
    for o in (t, a): D.objects.remove(o)
