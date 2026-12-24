"""Les deux entrées du menu Fichier, à la souris : vectoriser l'image choisie, reprendre des calques d'un autre projet"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import autre_projet_ops as P, menus
act = lambda: bpy.context.view_layer.objects.active
D = os.environ.get("TMPDIR", "/tmp").rstrip("/") + "/nemo_entrees"; os.makedirs(D, exist_ok=True)


def photo():
    y, x = np.mgrid[0:300, 0:480]; a = np.ones((300, 480, 4), np.float32); a[..., :3] = (.96, .9, .8)
    a[np.hypot(x - 170, y - 150) < 100, :3] = (.9, .3, .2); a[np.hypot(x - 200, y - 170) < 40, :3] = (.15, .2, .35); a[(abs(x - 340) < 60) & (abs(y - 150) < 60), :3] = (.1, .55, .5)
    i = bpy.data.images.new("logo", 480, 300); i.pixels.foreach_set(a.ravel()); i.filepath_raw = D + "/logo.png"; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)


def monde():
    photo()
    with vue():
        for k, n in (("ELLIPSE", "Soleil"), ("RECT", "Mur"), ("TEXT", "Titre")): bpy.ops.nemo_kit.add_layer(kind=k); act().name = n
        bpy.ops.wm.save_as_mainfile(filepath=D + "/autre.blend", copy=True)
        from bl_ext.user_default.nemo_kit.footage import add_image
        for o in [o for o in bpy.context.scene.objects if o.type != "CAMERA"]: bpy.data.objects.remove(o)
        add_image(bpy.context, D + "/logo.png"); bpy.ops.ed.undo_push(message="p")


def lance(op, **k):
    with vue(): getattr(bpy.ops.nemo_kit, op)("INVOKE_DEFAULT" if op == "vectorize" else "EXEC_DEFAULT", **k)


formes = lambda: [o for o in bpy.context.scene.objects if o.type == "CURVE" and o.get("ak_calque")]
noms = lambda: {o.name for o in bpy.context.scene.objects if o.get("ak_calque")}
deroule([esc, monde, rien, rien, rien, lambda: lance("vectorize"), rien, rien, shot("vectoriser"), lambda: touche("RET"), rien, rien, rien, lambda: ok("trois couleurs et le fond : quatre formes", len(formes()) == 4, [o.name for o in formes()]), shot("formes"),
         lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z : l'image seule", not formes() and any(o.ak_visible for o in bpy.context.scene.objects if o.type == "MESH")),
         lambda: lance("other_project", filepath=D + "/autre.blend"), *[rien] * 7, lambda: (lambda g: ev(g.x + 500, g.y + 300))(G("VIEW_3D", "WINDOW")), rien, shot("reprendre"), lambda: ok("les calques de l'autre projet sont lus", [q[1] for q in P._seen["comps"][0][1]] == ["Titre", "Mur", "Soleil"], P._seen["comps"]),
         lambda: touche("RET"), rien, rien, rien, lambda: ok("les trois calques sont là, dans un dossier", {"Titre", "Mur", "Soleil"} <= noms(), noms()), shot("repris"),
         lambda: touche("Z", oskey=True), rien, rien, lambda: ok("Cmd+Z : plus rien d'eux", not {"Titre", "Mur", "Soleil"} & noms(), noms()), shot("fin")])
