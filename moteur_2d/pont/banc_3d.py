"""Fabrique les compos d'essai qui mêlent une scène 3D et des calques plats : blender -b --python banc_3d.py -- <projet.blend à écrire> [largeur]
Un poteau et des cubes sur un sol, filmés par une caméra qui bouge ; les calques passent derrière le poteau et devant les cubes du fond."""
import importlib
import math
import sys
import bmesh
import bpy
KIT = next(k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit")
comp, decor = (importlib.import_module(f"{KIT}.{n}") for n in ("comp", "decor"))
C, D, N = bpy.context, bpy.data, bpy.ops.nemo_kit
IMAGES = 100
ARGS = sys.argv[sys.argv.index("--") + 1:]
L = int(ARGS[1]) if len(ARGS) > 1 else 1920
H = L * 9 // 16


def boite(s, nom, lieu, taille, couleur):
    me = D.meshes.new(nom)
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1)
    b.to_mesh(me)
    b.free()
    m = D.materials.new(nom)
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*couleur, 1)
    me.materials.append(m)
    o = D.objects.new(nom, me)
    o.location, o.scale = lieu, taille
    s.collection.objects.link(o)
    return o


def cles(o, chemin, a, b):
    for f, v in ((1, a), (IMAGES, b)):
        setattr(o, chemin, v)
        o.keyframe_insert(chemin, frame=f)


def plateau(nom, bouge):
    s = D.scenes.new(nom)
    r = s.render
    r.engine, r.resolution_x, r.resolution_y, r.film_transparent, r.fps = "BLENDER_EEVEE", L, H, False, 25
    s.view_settings.view_transform, s.frame_start, s.frame_end = "Standard", 1, IMAGES
    boite(s, "Sol", (0, 0, -.05), (30, 30, .1), (.4, .45, .5))
    boite(s, "Poteau", (0, 0, 1), (.5, .5, 2), (.8, .05, .05))
    for i in range(-3, 4):
        boite(s, "Cube", (i * 1.3, 4 + abs(i) * .4, .4), (.8, .8, .8 + .2 * abs(i)), (.1, .3 + .08 * i, .7))
    for lieu, sorte, force in (((-3, -4, 5), "AREA", 500), ((1, -1, 5), "SUN", 1.5)):
        l = D.lights.new(sorte, sorte)
        l.energy = force
        o = D.objects.new(sorte, l)
        o.location, o.rotation_euler = lieu, (math.radians(35), math.radians(-25), 0)
        s.collection.objects.link(o)
    c = D.objects.new("Oeil", D.cameras.new("Oeil"))
    s.collection.objects.link(c)
    s.camera, c.data.lens, c.rotation_euler, c.location = c, 40, (1.5, 0, 0), (0, -6, 1.2)
    if bouge:
        cles(c, "location", (-.6, -6, 1.2), (.6, -5.6, 1.3))
        cles(c, "rotation_euler", (1.5, 0, -.08), (1.5, 0, .08))
    w = s.world = D.worlds.new("Air")
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.1, .2, .35, 1)
    return s


def calque(c, sorte, couleur, lieu, taille, mode, bout=None):
    N.add_layer(kind=sorte, color=couleur)
    o = C.object
    o.scale = (*taille, 1)
    for x in c.objects:
        x.select_set(x == o)
    if mode != "NORMAL":
        N.set_mode(mode=mode)
    z = o.location.z
    o.location = (*lieu, z)
    if bout:
        cles(o, "location", (*lieu, z), (*bout, z))
    return o


def compo(nom, s, fondus):
    c = D.scenes.new(nom)
    comp.setup(c, L, H, 25, IMAGES / 25, (.02, .02, .02), "2D")
    C.window.scene = c
    decor.poser(c, s)
    m = (lambda x: x) if fondus else lambda _x: "NORMAL"
    calque(c, "RECT", (1, .8, .1), (-1.2, .4), (.8, .35), "NORMAL", (1.2, .4))
    calque(c, "ELLIPSE", (.1, .9, .6), (1.3, -.1), (.45, .45), m("SCREEN"), (-.4, .1))
    calque(c, "RECT", (.9, .2, .8), (0, -.45), (1.5, .12), m("MULTIPLY"), (.3, -.45))
    calque(c, "ELLIPSE", (1, .5, .2), (-.5, .1), (.3, .5), m("OVERLAY"))
    c.frame_start, c.frame_end = 1, IMAGES
    return c


for nom, bouge, fondus in (("7_scene_3d", True, False), ("8_3d_et_fusion", True, True), ("9_3d_fixe", False, True)):
    compo(nom, plateau("Plateau " + nom, bouge), fondus)
bpy.ops.wm.save_as_mainfile(filepath=ARGS[0])
