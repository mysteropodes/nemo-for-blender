"""Passer de la 3D à la 2D et revenir : rien ne se perd. Le cube d'un calque met la compo en perspective"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bpy_extras.object_utils import world_to_camera_view as vers_ecran
from mathutils import Vector
from bl_ext.user_default.nemo_kit import comp, layers, reperes, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
S = lambda: C.scene


def essai(f):
    try:
        compo(480, 270)
        f()
    except Exception:
        ok(f.__name__, False, "exception")
        traceback.print_exc()


def mode(k):
    A.comp_settings(preset="CUSTOM", width=S().render.resolution_x, height=S().render.resolution_y, fps=25, seconds=2, mode=k)


def vu(o):
    """Le cadre du calque à l'écran, de 0 à 1"""
    C.view_layer.update()
    P = [vers_ecran(S(), S().camera, o.matrix_world @ Vector(c)) for c in o.bound_box]
    return tuple(round(v, 4) for v in (min(p.x for p in P), max(p.x for p in P), min(p.y for p in P), max(p.y for p in P)))


def rect():
    A.add_layer(kind="RECT", color=(1, 0, 0))
    return C.object


def film():
    """Un calque 3D et une caméra placée, animée, accrochée à un nul"""
    o = rect()
    layers.set_3d(S(), [o], True)
    o.location.z, o.rotation_euler.y = 1, .8
    c = S().camera
    c.data.lens, c.rotation_euler = 35, (.1, .3, 0)
    for f, x in ((0, 1), (40, -1)):
        c.location.x = x
        c.keyframe_insert("location", frame=f)
    c.data.keyframe_insert("lens", frame=0)
    n = bpy.data.objects.new("Nul", None)
    S().collection.objects.link(n)
    n.location.y = .2
    c.parent = n
    S().frame_set(10)
    return o, c


def aller_retour():
    o, c = film()
    a, nom, avant = vu(o), c.name, len(bpy.data.cameras)
    c.data.show_composition_thirds = True
    mode("2D")
    S().frame_set(11)
    S().frame_set(10)
    d = S().camera
    ok("à plat, la caméra est droite et centrée", d.data.type == "ORTHO" and tuple(d.location)[:2] == (0, 0) and tuple(d.rotation_euler) == (0, 0, 0) and not d.animation_data and d.parent is None, d.location)
    ok("le calque garde sa 3D", reperes.is_3d(o) and o.location.z == 1 and round(o.rotation_euler.y, 3) == .8)
    ok("une seule caméra dans la compo", [q for q in S().objects if q.type == "CAMERA"] == [d])
    ok("les repères du cadre restent", d.data.show_composition_thirds)
    d.data.show_composition_thirds = False
    mode("3D")
    S().frame_set(11)
    S().frame_set(10)
    e = S().camera
    ok("la même caméra revient, avec ses clés, sa focale et son parent", e == c and e.name == nom and e.data.lens == 35 and e.animation_data.action and e.data.animation_data.action and e.parent.name == "Nul", e.name)
    ok("l'image est exactement celle d'avant", vu(o) == a, (a, vu(o)))
    ok("un repère éteint à plat le reste", not e.data.show_composition_thirds)
    ok("rien ne traîne", [q for q in S().objects if q.type == "CAMERA"] == [c] and comp.KEPT not in S() and len(bpy.data.cameras) == avant, [q.name for q in bpy.data.cameras])


def enregistre():
    o, c = film()
    a, n, k = vu(o), o.name, c.name
    mode("2D")
    p = os.path.join(OUT, "vue_plate.blend")
    bpy.ops.wm.save_as_mainfile(filepath=p)
    bpy.ops.wm.open_mainfile(filepath=p)
    mode("3D")
    S().frame_set(10)
    ok("enregistré à plat puis rouvert : la caméra revient", S().camera.name == k and vu(bpy.data.objects[n]) == a, (a, vu(bpy.data.objects[n])))


def copie():
    film()
    mode("2D")
    s = S()
    A.comps(do="COPY")
    n = S()
    ok("une vraie copie", n != s and n.camera != s.camera, (n.name, s.name))
    mode("3D")
    C.window.scene = s
    mode("3D")
    ok("deux compos, deux caméras", n.camera != s.camera and n.camera.data != s.camera.data and n.camera.animation_data.action != s.camera.animation_data.action, (n.camera, s.camera))


def cube():
    o = rect()
    b = rect()
    b.location.x = 1.5
    a, p = vu(o), vu(b)
    ok("au départ, à plat", S().camera.data.type == "ORTHO")
    T.pick(C, [o])
    A.layer_3d()
    ok("le cube met la compo en perspective", S().camera.data.type == "PERSP" and reperes.is_3d(o))
    # le cube garde le rang du calque (un centième par rang) : la perspective ne le grossit que de ce rang, depuis le centre, comme les calques à plat. Rien d'autre ne doit bouger
    D = S().camera.matrix_world.translation.z

    def attendu(q, x):
        return tuple(.5 + (v - .5) * D / (D - x.matrix_world.translation.z) for v in q)
    ok("rien ne bouge à l'image, au rang près", all(abs(x - y) < 2e-4 for q, x_ in ((a, o), (p, b)) for x, y in zip(attendu(q, x_), vu(x_))), (attendu(a, o), vu(o), attendu(p, b), vu(b)))
    ok("chacun à son rang", [round(x.matrix_world.translation.z, 4) for x in (o, b)] == [.01, .02], [x.matrix_world.translation.z for x in (o, b)])
    o.location.z = 1
    ok("plus près, il est plus grand", vu(o)[1] - vu(o)[0] > (a[1] - a[0]) * 1.1, (a, vu(o)))
    A.layer_3d()
    A.layer_3d()
    ok("cube éteint puis rallumé : la profondeur est gardée", reperes.is_3d(o) and o.location.z == 1, o.location.z)


def taille():
    """Une caméra jamais touchée suit la compo qui change de taille pendant qu'elle est à plat"""
    o = rect()
    layers.set_3d(S(), [o], True)
    mode("2D")
    A.comp_settings(preset="CUSTOM", width=960, height=540, fps=25, seconds=2, mode="2D")
    a = vu(o)
    mode("3D")
    ok("le cadre reste exact", all(abs(x - y) < 1e-3 for x, y in zip(a, vu(o))), (a, vu(o)))


for f in (aller_retour, copie, cube, taille, enregistre):       # celui qui rouvre un fichier en dernier
    essai(f)
