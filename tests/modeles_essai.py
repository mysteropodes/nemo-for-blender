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
def detaille(d, finesse=6):
    """Une pierre sculptée cerclée de métal : 80 000 triangles à la finesse 6, seize fois plus à 8 ; couleur, relief, métal et rugosité en images"""
    import numpy as np
    from mathutils import noise
    n = 512; y, x = np.mgrid[:n, :n] / n; vague = lambda a, b, p: np.sin(2 * np.pi * (a * x + b * y) + p); D = bpy.data
    h = .5 + .18 * vague(7, 3, 0) * vague(2, 9, 1) + .12 * vague(23, 17, 2) + .08 * vague(41, -37, 3); r = (np.sin(2 * np.pi * 6 * y) > .8).astype(float)
    def image(nom, c, droite=False):
        i = D.images.new(nom, n, n); i.colorspace_settings.name = "Non-Color" if droite else "sRGB"; i.pixels.foreach_set(np.dstack([*c, np.ones((n, n))]).astype(np.float32).ravel()); i.pack(); return i
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 2, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 2; l = np.sqrt(dx * dx + dy * dy + 1)
    m = _matiere("Pierre", (1, 1, 1), 0, image("couleur", [np.where(r, a, b * (.5 + h * .7)) for a, b in ((.95, .5), (.75, .36), (.35, .28))])); T = m.node_tree; N, lie = T.nodes.new, T.links.new; b = next(q for q in T.nodes if q.type == "BSDF_PRINCIPLED")
    t = N("ShaderNodeTexImage"); t.image = image("matiere", [np.zeros((n, n)), np.where(r, .3, .45 + .4 * h), r], True); q = N("ShaderNodeSeparateColor"); lie(t.outputs[0], q.inputs[0]); lie(q.outputs[1], b.inputs["Roughness"]); lie(q.outputs[2], b.inputs["Metallic"])
    t = N("ShaderNodeTexImage"); t.image = image("relief", [-dx / l * .5 + .5, -dy / l * .5 + .5, .5 / l + .5], True); q = N("ShaderNodeNormalMap"); lie(t.outputs[0], q.inputs["Color"]); lie(q.outputs[0], b.inputs["Normal"])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=5 * 2 ** finesse, ring_count=2 * 2 ** finesse); o = bpy.context.object; o.name = "Statue"; o.data.materials.append(m)
    for v in o.data.vertices: v.co *= 1 + .22 * noise.fractal(v.co * 1.7, 1, 2, 4)
    bpy.ops.object.shade_smooth(); _seuls([o]); f = os.path.join(d, "detaille.glb"); bpy.ops.export_scene.gltf(filepath=f, use_selection=True); D.objects.remove(o); return f
