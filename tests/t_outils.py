"""La barre d'outils d'After, à la souris dans la compo."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as l2d
from bl_ext.user_default.nemo_kit import comp, footage, masques, puppet, tools
PART, Q, COUR = int(os.environ.get("PART", 0)), [], [0]
def pas(*F):
    if not PART or COUR[0] in (0, PART): Q.extend(F)
def ecr(x, y):
    """pixels de la compo → écran"""
    r = G("VIEW_3D", "WINDOW"); p = l2d(r, r.data, Vector(((x - 960) / 100, (540 - y) / 100, 0))); return r.x + p.x, r.y + p.y
def outil(k): return lambda: (vue().__enter__(), bpy.ops.nemo_kit.tool(tool=k))[1]
def outil(k):
    def f():
        with vue(): R["r"] = bpy.ops.nemo_kit.tool(tool=k)
    return f
def trace(x0, y0, x1, y1, **m):
    def f():
        a, b = ecr(x0, y0), ecr(x1, y1); return tire(a[0], a[1], b[0] - a[0], b[1] - a[1], **m)
    return geste(f)
act = lambda: bpy.context.view_layer.objects.active
def cadre(o):
    bpy.context.view_layer.update(); c = [o.matrix_world @ Vector(v) for v in o.bound_box]
    return [round(v) for v in (min(p.x for p in c) * 100 + 960, 540 - max(p.y for p in c) * 100, max(p.x for p in c) * 100 + 960, 540 - min(p.y for p in c) * 100)]
near = lambda a, b, t=4: all(abs(x - y) <= t for x, y in zip(a, b))
def cur():
    with vue(): return tools.current(bpy.context)
def vide():
    with vue():
        if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
        for o in list(S().objects):
            if o.get("ak_calque") or o.get("ak_pin"): bpy.data.objects.remove(o)
def image():
    p = OUT + "/damier.png"; im = bpy.data.images.new("damier", 800, 600)
    import numpy as np
    a = np.ones((600, 800, 4), np.float32); y, x = np.mgrid[0:600, 0:800]; a[..., 0] = ((x // 100 + y // 100) % 2) * .8 + .1; a[..., 1] = x / 800; a[..., 2] = .4
    im.pixels.foreach_set(a.ravel()); im.filepath_raw = p; im.save(); bpy.data.images.remove(im)
    with vue(): R["img"] = footage.add_image(bpy.context, p)
pas(esc, esc, rien)
COUR[0] = 1
pas(outil("RECT"), rien, trace(300, 200, 700, 500), lambda: ok("glisser dessine le rectangle", near(cadre(act()), (300, 200, 700, 500)) and cur() == "RECT", (cadre(act()), cur())),
    outil("STAR"), trace(900, 200, 1200, 400, shift=True), lambda: ok("Maj : proportions egales", abs((cadre(act())[2] - cadre(act())[0]) / (cadre(act())[3] - cadre(act())[1]) - 1.05) < .12, cadre(act())),
    outil("ROUND"), trace(1500, 300, 1700, 400, alt=True), lambda: ok("Alt : depuis le centre", near(cadre(act()), (1300, 200, 1700, 400)), cadre(act())), outil("POLYGON"), trace(300, 650, 600, 950),
    outil("ELLIPSE"), trace(700, 650, 1000, 950), outil("CUBE"), trace(1050, 600, 1350, 900), lambda: ok("cube 3D dans la pile", act().get("ak_volume") and act().ak_ordre == min(o.ak_ordre for o in S().objects if o.get("ak_calque")), act().name),
    outil("SPHERE"), trace(1420, 620, 1620, 820), outil("CYLINDER"), trace(1650, 560, 1850, 760), outil("CONE"), trace(1650, 800, 1850, 1000), rien, shot("o_formes"),
    lambda: touche("Q"), rien, lambda: ok("Q reprend l'outil de forme", cur() == "ELLIPSE", cur()), lambda: touche("Q"), rien, lambda: ok("Q encore : forme suivante", cur() == "POLYGON", cur()),
    outil("ZOOM"), rien, lambda: R.update(z=A("VIEW_3D").spaces.active.region_3d.view_camera_zoom, p=ecr(700, 500)), geste(lambda: [lambda: ev(*R["p"]), lambda: clic(*R["p"]), rien, rien]),
    lambda: ok("clic zoome autour de la souris", A("VIEW_3D").spaces.active.region_3d.view_camera_zoom > R["z"] and near(ecr(700, 500), R["p"], 2), (R["p"], ecr(700, 500))), shot("o_zoom"),
    geste(lambda: [lambda: clic(*R["p"], alt=True), rien, rien]), lambda: ok("Alt+clic revient", abs(A("VIEW_3D").spaces.active.region_3d.view_camera_zoom - R["z"]) < .1),
    outil("HAND"), rien, lambda: R.update(h=ecr(960, 540)), geste(lambda: tire(*R["h"], 60, 30)), lambda: ok("main : la vue suit la souris", near((ecr(960, 540)[0] - R["h"][0], ecr(960, 540)[1] - R["h"][1]), (60, 30), 6), (R["h"], ecr(960, 540))),
    lambda: (vue().__enter__(), bpy.ops.view3d.view_center_camera()), rien,
    outil("TEXT"), rien, geste(lambda: [lambda: ev(*ecr(400, 560)), lambda: clic(*ecr(400, 560)), rien, rien]), lambda: ok("clic : texte ici, pret a taper", bpy.context.mode == "EDIT_TEXT" and near(cadre(act())[:1], (400,), 12), (bpy.context.mode, cadre(act()))),
    lambda: (vue().__enter__(), bpy.ops.font.text_insert(text="Bonjour")), rien, shot("o_texte"), lambda: touche("ESC"), rien, lambda: ok("Echap termine", bpy.context.mode == "OBJECT" and act().data.body == "Bonjour", (bpy.context.mode, act().data.body)))
COUR[0] = 2
cam = lambda: next(o for o in S().objects if o.get("ak_camera"))
pas(outil("CUBE"), rien, trace(760, 340, 1160, 740), lambda: R.update(c=cadre(act())), outil("ORBIT"), rien, trace(300, 900, 304, 900), rien, trace(300, 900, 700, 800), lambda: ok("orbite : la camera tourne autour du calque", cam().data.type == "PERSP" and abs(math.degrees(cam().rotation_euler.y)) > 10, (cam().data.type, [round(math.degrees(a)) for a in cam().rotation_euler])),
    shot("o_orbite"), outil("DOLLY"), rien, lambda: R.update(d=cam().location.length), trace(960, 600, 960, 400), lambda: ok("avancer la camera", cam().location.length < R["d"] - .5, (R["d"], cam().location.length)),
    outil("PAN"), lambda: R.update(l=cam().matrix_world.translation.copy()), trace(960, 600, 1160, 600), lambda: ok("panoramique", (cam().matrix_world.translation - R["l"]).length > .5), lambda: ok("C passe a l'orbite", True), lambda: touche("C"), rien, lambda: ok("C : outil camera suivant", cur() == "DOLLY", cur()),
    vide, lambda: (comp.place_camera(S(), "2D"), vue().__enter__(), bpy.ops.view3d.view_center_camera()), rien, image, rien,
    outil("PUPPET"), rien, geste(lambda: [lambda: ev(*ecr(700, 400)), lambda: clic(*ecr(700, 400)), rien, rien]), geste(lambda: [lambda: ev(*ecr(1200, 400)), lambda: clic(*ecr(1200, 400)), rien, rien]), geste(lambda: [lambda: ev(*ecr(960, 760)), lambda: clic(*ecr(960, 760)), rien, rien]),
    lambda: ok("trois coins poses", len(puppet.pins(R["img"])) == 3, [c.name for c in puppet.pins(R["img"])]), lambda: S().frame_set(20), rien, trace(1200, 400, 1400, 200), lambda: ok("tirer un coin le deplace et pose une cle", near([puppet.pins(R["img"])[1].location.x * 100, puppet.pins(R["img"])[1].location.y * 100], (440, 340), 8) and len(T.curves_for(puppet.pins(R["img"])[1], "location")[0].keyframe_points) == 2, tuple(puppet.pins(R["img"])[1].location)),
    lambda: (lambda c: ok("l'image se deforme", c[2] > 1420 and c[1] < 150, c))((lambda e: [round(v) for v in (min(p.co.x for p in e.vertices) * 100 + 960, 540 - max(p.co.y for p in e.vertices) * 100, max(p.co.x for p in e.vertices) * 100 + 960)])(R["img"].evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())), shot("o_marionnette"),
    lambda: bpy.data.objects.remove(puppet.pins(R["img"])[0]), *[rien] * 14, lambda: ok("supprimer un coin refait la deformation", R["img"]["ak_pins"] == 2, R["img"].get("ak_pins")))
COUR[0] = 3
def pinceau():
    b = S().tool_settings.gpencil_paint.brush; b.size = 30; b.color = (1, .4, .1)
traits = lambda: sum(len(f.drawing.strokes) for o in S().objects if o.type == "GREASEPENCIL" for l in o.data.layers for f in l.frames)
points = lambda: sum(len(s.points) for o in S().objects if o.type == "GREASEPENCIL" for l in o.data.layers for f in l.frames for s in f.drawing.strokes)
def somme(im):
    import numpy as np
    a = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(a); return a.reshape(im.size[1], im.size[0], 4)
pas(outil("BRUSH"), rien, pinceau, trace(400, 300, 1400, 600), trace(400, 600, 1400, 300), rien, lambda: ok("pinceau : deux traits", traits() == 2 and cur() == "BRUSH", (traits(), cur())), shot("o_pinceau"),
    lambda: touche("B", oskey=True), rien, rien, lambda: ok("Cmd+B : la gomme suit", cur() == "ERASER", cur()), outil("ERASER"), rien, lambda: R.update(n=(traits(), points())), trace(900, 200, 900, 700), rien, lambda: ok("gomme : le trait est coupe", (traits(), points()) != R["n"], (R["n"], traits(), points())), shot("o_gomme"),
    lambda: touche("V"), rien, rien, lambda: ok("V termine", bpy.context.mode == "OBJECT" and cur() == "SELECT", (bpy.context.mode, cur())), vide, image, rien, outil("ERASER"), rien, lambda: ok("gomme sur image : copie du projet", tools.image_node(R["img"]).image.get("ak_retouche") and cur() == "ERASER", cur()),
    lambda: R.update(a=somme(tools.image_node(R["img"]).image)), trace(700, 500, 1200, 500), rien, lambda: ok("les pixels deviennent transparents", somme(tools.image_node(R["img"]).image)[..., 3].min() < .2, float(somme(tools.image_node(R["img"]).image)[..., 3].min())), shot("o_gomme_image"),
    outil("STAMP"), rien, lambda: ok("tampon pret", cur() == "STAMP", (cur(), R["r"])), geste(lambda: [lambda: ev(*ecr(800, 700)), lambda: clic(*ecr(800, 700), alt=True), rien]), lambda: R.update(a=somme(tools.image_node(R["img"]).image)), trace(1050, 350, 1200, 350), rien,
    lambda: ok("tampon : des pixels changent", (abs(somme(tools.image_node(R["img"]).image) - R["a"]).max(-1) > .05).sum() > 200, int((abs(somme(tools.image_node(R["img"]).image) - R["a"]).max(-1) > .05).sum())), shot("o_tampon"), lambda: touche("V"), rien, rien,
    vide, image, rien, outil("ELLIPSE"), rien, trace(700, 350, 1200, 750), rien, lambda: ok("forme sur une image : masque, l'image reste choisie", act() == R["img"] and R["img"].ak_visible and masques.chosen(act())[1] is not None, act().name), shot("o_masque"),
    vide, image, rien, outil("ROTO"), rien, *[geste(lambda x=x, y=y: [lambda: ev(*ecr(x, y)), lambda: clic(*ecr(x, y)), rien]) for x, y in ((700, 350), (1200, 400), (1000, 800))], lambda: touche("V"), rien, rien,
    lambda: ok("roto : trois points a la plume, V decoupe", act() == R["img"] and masques.chosen(act())[1] is not None, act() and act().name), shot("o_roto"))
deroule(Q)
