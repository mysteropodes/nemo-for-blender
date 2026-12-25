"""Les groupes 3D : grouper, tourner, revenir, le cube de la timeline, et le masque dessiné sur un dossier"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import dossier, folders, reperes, tl_colonnes


def deb():
    with vue():
        L = []
        for i, k in enumerate(("RECT", "ELLIPSE", "RECT")):
            bpy.ops.nemo_kit.add_layer(kind=k)
            o = bpy.context.view_layer.objects.active
            o.location.x = 2 * i - 1
            L.append(o)
        bpy.context.view_layer.update()
        R["L"], R["avant"] = [o.name for o in L], [o.matrix_world.translation.copy() for o in L]
        T.pick(bpy.context, L)
        bpy.ops.nemo_kit.group_3d()
    k = R["k"] = bpy.context.object
    R["c"] = dossier.folder(k)


def groupe():
    k = R["k"]
    ok("le groupe est créé et choisi", dossier.is_ctl(k) and k.select_get() and len(list(T.folder_layers(bpy.context, R["c"]))) >= 3)
    ok("il est en 3D, avec une caméra en perspective", reperes.is_3d(k) and S().camera.data.type == "PERSP")
    ok("rien ne bouge à l'image", all((O(n).matrix_world.translation - p).xy.length < 1e-4 for n, p in zip(R["L"], R["avant"])))
    ok("il tourne autour de son milieu", abs(k.matrix_world.translation.x - 1) < .02, k.matrix_world.translation)
    ok("X, Y et Z se règlent", reperes.comps(k, reperes.ROT) == [0, 1, 2] and reperes.comps(k, "location") == [0, 1, 2])
    k.rotation_euler.y = 1.0


def tourne():
    z = [O(n).matrix_world.translation.z for n in R["L"]]
    ok("tout son contenu tourne d'un bloc", z[0] - z[2] > 2 or z[2] - z[0] > 2, z)


def cube(on):
    def clic():
        a = next(a for a in W().screen.areas if a.type == "DOPESHEET_EDITOR")
        r = next(r for r in a.regions if r.type == "CHANNELS")
        with bpy.context.temp_override(window=W(), area=a, region=r):
            _rows, subs, top, _h = T.rows(bpy.context, r)
            s = next(s for s in subs if s[1] == T.ROW_FOLDER)
            y = next(y for y in range(r.height) if T.row_at([s], top, y))
            x = tl_colonnes.cols(r)["cube"]
        for v in ("PRESS", "RELEASE"):
            W().event_simulate("LEFTMOUSE", v, x=int(r.x + x), y=int(r.y + y + 4))
    def vu():
        ok(f"le cube de la timeline {'allume' if on else 'éteint'} la 3D", reperes.is_3d(R["k"]) == on)
    return [clic, rien, rien, vu]


def outil():
    T.pick(bpy.context, [R["k"]])
    with vue():
        ok("l'outil Détourage accepte un dossier", bpy.ops.nemo_kit.tool(tool="ROTO") == {"FINISHED"})


def point(x, y):
    def clic():
        a = next(a for a in W().screen.areas if a.type == "VIEW_3D")
        r = next(r for r in a.regions if r.type == "WINDOW")
        p = location_3d_to_region_2d(r, a.spaces.active.region_3d, R["k"].matrix_world @ Vector((x, y, 0)))
        W().event_simulate("MOUSEMOVE", "NOTHING", x=int(r.x + p.x), y=int(r.y + p.y))
        for v in ("PRESS", "RELEASE"):
            W().event_simulate("LEFTMOUSE", v, x=int(r.x + p.x), y=int(r.y + p.y))
    return clic


def masque():
    k = R["k"]
    ok("la forme dessinée devient le masque du dossier", len(k.ak_mattes) == 1, [o.name for o in S().objects])
    m = k.ak_mattes[0].obj
    ok("elle suit le dossier", m is not None and m.parent == k)
    P = [p.co for p in m.data.splines[0].bezier_points]
    ok("elle est dessinée dans le plan du groupe tourné", len(P) == 3 and abs(P[1].x - P[0].x - 1.0) < .1, P)


deroule([esc, rien, deb, rien, rien, groupe, rien, rien, tourne, *cube(False), *cube(True), outil, rien, lambda: ev(900, 700), rien, rien, rien, point(-.5, -.5), rien, rien, point(.5, -.5), rien, rien, point(0, .6), rien, rien, point(-.5, -.5), rien, rien, rien, masque, shot("masque")])
