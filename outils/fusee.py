"""Refait nemo_kit/fusee.glb, la petite fusée de la leçon « Un modèle 3D » : un dessin à nous, deux animations.
blender -b --factory-startup -P outils/fusee.py"""
import math
import os
import bpy
import bmesh

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "..", "nemo_kit", "fusee.glb")
CREME, ROUGE, ACIER, VERRE, FEU = "Crème", "Rouge", "Acier", "Verre", "Feu"
TOUR = 28


def matiere(nom, c, metal=0.0, grain=.4, lueur=0.0):
    m = bpy.data.materials.new(nom)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = *c, 1
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, grain
    if lueur:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*c, 1), lueur
    return m


def tourne(nom, profil, m, parent):
    """Un profil (rayon, hauteur) tourné autour de l'axe"""
    b = bmesh.new()
    L = [b.verts.new((r, 0, z)) for r, z in profil]
    E = [b.edges.new(q) for q in zip(L, L[1:])]
    bmesh.ops.spin(b, geom=L + E, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau, steps=TOUR)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
    return pose(nom, b, m, parent)


def pose(nom, b, m, parent):
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    d = bpy.data.meshes.new(nom)
    b.to_mesh(d)
    b.free()
    d.materials.append(m)
    d.shade_smooth()
    d.set_sharp_from_angle(angle=math.radians(38))
    o = bpy.data.objects.new(nom, d)
    bpy.context.collection.objects.link(o)
    o.parent = parent
    return o


def aileron(k, m, parent):
    P = [(.40, .95), (.56, .62), (.98, .02), (.98, -.32), (.80, -.18), (.42, .12)]
    b = bmesh.new()
    A, B = ([b.verts.new((x, y, z)) for x, z in P] for y in (-.055, .055))
    b.faces.new(A)
    b.faces.new(B)
    for i in range(len(P)):
        j = (i + 1) % len(P)
        b.faces.new((A[i], A[j], B[j], B[i]))
    bmesh.ops.bevel(b, geom=list(b.edges), offset=.025, segments=2, affect="EDGES")
    o = pose(f"Aileron {k + 1}", b, m, parent)
    o.rotation_euler.z = math.tau * k / 3 - math.pi / 2


def piste(o, nom, chemin, cles, axe):
    ad = o.animation_data or o.animation_data_create()
    a = ad.action = bpy.data.actions.new(f"{nom} {o.name}")
    for f, v in cles:
        getattr(o, chemin)[axe] = v
        o.keyframe_insert(chemin, index=axe, frame=f)
    s, ad.action = ad.action_slot, None
    t = ad.nla_tracks.new()
    t.name = nom
    t.strips.new(nom, 0, a).action_slot = s


def fait():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    s = bpy.context.scene
    s.render.fps = 24
    creme, rouge = matiere(CREME, (.86, .80, .68), grain=.32), matiere(ROUGE, (.78, .06, .035), grain=.25)
    acier, verre, feu = matiere(ACIER, (.62, .64, .68), 1, .22), matiere(VERRE, (.02, .09, .2), 0, .06), matiere(FEU, (1, .32, .03), lueur=4)
    tout = bpy.data.objects.new("Tout", None)
    bpy.context.collection.objects.link(tout)
    tourne("Corps", [(.34, .05), (.44, .3), (.54, .75), (.58, 1.2), (.55, 1.65), (.46, 2.05)], creme, tout)
    tourne("Nez", [(.475, 2.03), (.40, 2.28), (.28, 2.55), (.14, 2.77), (.05, 2.87), (0, 2.89)], rouge, tout)
    tourne("Bague", [(.55, .74), (.575, .74), (.59, .84), (.565, .86)], acier, tout)
    tourne("Tuyère", [(0, .06), (.22, .06), (.24, -.02), (.33, -.2), (.29, -.2), (.2, -.04), (0, -.02)], acier, tout)
    for nom, r, m, z in (("Hublot", [(.17, 0), (.25, 0), (.255, .06), (.21, .09), (.17, .05)], acier, 1.42), ("Vitre", [(0, .06), (.1, .05), (.175, .02)], verre, 1.42)):
        o = tourne(nom, r, m, tout)
        o.rotation_euler.x, o.location = math.pi / 2, (0, -.545, z)
    for k in range(3):
        aileron(k, rouge, tout)
    f = tourne("Flamme", [(.19, -.12), (.25, -.36), (.18, -.72), (.07, -1.02), (0, -1.12)], feu, tout)
    return tout, f


def anime(tout, f):
    onde = lambda n, k, a, m=0: [(i * 3, m + a * math.sin(math.tau * k * i / 16)) for i in range(n)]
    piste(tout, "Vole", "location", onde(17, 1, .14), 2)
    piste(tout, "Tourne", "rotation_euler", [(i * 12, math.tau * i / 4) for i in range(5)], 2)
    for nom in ("Vole", "Tourne"):
        piste(f, nom, "scale", onde(17, 4, .18, 1), 2)
    tout.location, tout.rotation_euler, f.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)


anime(*fait())
bpy.ops.export_scene.gltf(filepath=SORTIE, export_animation_mode="NLA_TRACKS", export_apply=False, export_texcoords=False, export_yup=True)
print("FUSEE", os.path.getsize(SORTIE), "octets")
