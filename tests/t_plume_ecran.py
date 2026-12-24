"""La plume de contour progressif à la souris : tirer le bord d'un masque, tout le tour, bord net, annuler"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy, numpy as np, tempfile
from bl_ext.user_default.nemo_kit import pen, pen_plume as F, plume_masque as P
Z = {}
def cree():
    from bl_ext.user_default.nemo_kit.footage import add_image
    f = os.path.join(tempfile.mkdtemp(), "ciel.png"); i = bpy.data.images.new("ciel", 1280, 720); y, x = np.mgrid[0:720, 0:1280].astype(np.float32); a = np.ones((720, 1280, 4), np.float32)
    a[..., 0] = .3 + .7 * x / 1280; a[..., 1] = .35 + .4 * y / 720; a[..., 2] = .9 - .5 * x / 1280; i.pixels.foreach_set(a.ravel()); i.filepath_raw = f; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
    class R:
        def report(self, *a): pass
    with vue():
        add_image(bpy.context, f); im = bpy.context.object; bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); m = bpy.context.object; bpy.context.view_layer.update(); m.scale = (560 / (m.dimensions.x * 100), 460 / (m.dimensions.y * 100), 1); bpy.context.view_layer.update()
        pen.cut(R(), bpy.context, im, m); Z["m"] = m.name; Z["im"] = im.name; bpy.ops.ed.undo_push(message="masque"); bpy.ops.nemo_kit.tool(tool="FEATHER")
m = lambda: bpy.data.objects[Z["m"]]; W = lambda: [round(w * m().scale.x) for w in P.widths(m().data.splines[0])]
def at(x, y):
    from bpy_extras.view3d_utils import location_3d_to_region_2d as L
    A = next(a for a in W_().screen.areas if a.type == "VIEW_3D"); r = next(r for r in A.regions if r.type == "WINDOW"); p = L(r, A.spaces.active.region_3d, m().matrix_world.translation + __import__("mathutils").Vector((x / 100, y / 100, 0))); return r.x + p.x, r.y + p.y
from ecran import W as W_
from bl_ext.user_default.nemo_kit import fx, fx_pile
def sans():
    """Plus d'effet Masque, plus de largeur : comme une forme neuve"""
    q = P.read(m().data) if hasattr(P, "read") else F.read(m().data); [p_["plume"].__setitem__(i, 0.0) for p_ in q for i in range(len(p_["plume"]))]; F.write(m().data, q)
    L = [k for k in fx_pile.stack(m()) if k[1] == "mask"]; fx.save(m(), [k for k in fx_pile.stack(m()) if k[1] != "mask"]); [fx.drop(m(), k[0]) for k in L]; Z.update(st=[list(k) for k in fx_pile.stack(m())], w0=W(), cles=sorted(m().keys()))
def tire(a, b, fin="LEFTMOUSE", **mod):
    def g():
        p, q = at(*a), at(*b); mid = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in (.3, .6, 1)]
        return [lambda: ev(p[0] - 2, p[1]), lambda: ev(*p), rien, lambda: ev(*p, "LEFTMOUSE", "PRESS", **mod), *[lambda v=v: ev(*v, **mod) for v in mid], rien, shot("tire"), *([lambda: ev(*mid[-1], fin, "PRESS"), rien] if fin != "LEFTMOUSE" else []), lambda: ev(*mid[-1], "LEFTMOUSE", "RELEASE", **mod), rien, rien]
    return g
deroule([esc, cree, *[rien] * 8, lambda: ok("l'outil est pris", pen.__dict__ and F.current(bpy.context) == "FEATHER" if False else bpy.context.workspace.tools.from_space_view3d_mode("OBJECT").idname == "ak.feather"), geste(tire((280, 0), (400, 0))),
    lambda: ok("tirer à droite vers l'extérieur", max(W()) in range(100, 141) and sum(w != 0 for w in W()) == 1, W()), lambda: Z.update(n=len(W())),
    geste(tire((0, 230), (0, 130))), lambda: ok("tirer en haut vers l'intérieur", min(W()) in range(-140, -80), W()), geste(tire((-198, -163), (-270, -222))), lambda: ok("sur le tracé, entre deux points : un point de plus", len(W()) == Z["n"] + 1 and sum(w > 0 for w in W()) == 2, W()), rien, shot("trois"),
    lambda: ev(*at(280, 0), "LEFTMOUSE", "PRESS", oskey=sys.platform == "darwin", ctrl=sys.platform != "darwin"), lambda: ev(*at(280, 0), "LEFTMOUSE", "RELEASE"), rien, rien, lambda: ok("Cmd+clic : bord net à cet endroit", sum(w > 0 for w in W()) == 1, W()),
    geste(tire((280, 0), (340, 0), alt=True)), lambda: ok("Alt : tout le tour", len(set(W())) == 1 and W()[0] > 40, W()), rien, shot("tour"), lambda: ok("la plume reste sur le masque quand l'image est choisie", (bpy.data.objects[Z["im"]].select_set(True), F.shape(bpy.context))[1] is not None),
    lambda: (bpy.context.view_layer.objects.__setattr__("active", m()), bpy.data.objects[Z["im"]].select_set(False), m().select_set(True)) and None, sans, rien, rien, geste(tire((280, 0), (400, 0), fin="ESC")), lambda: ok("Échap pendant le geste : ni largeur, ni effet en plus", [list(k) for k in fx_pile.stack(m())] == Z["st"] and W() == Z["w0"] and sorted(m().keys()) == Z["cles"], (fx_pile.stack(m()), Z["st"], W(), Z["w0"])),
    lambda: touche("ESC"), rien, rien, lambda: ok("Échap rend la sélection", bpy.context.workspace.tools.from_space_view3d_mode("OBJECT").idname != "ak.feather")])
