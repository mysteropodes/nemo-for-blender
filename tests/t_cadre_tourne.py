"""Tourner un calque par l'extérieur d'un coin de son cadre : autour de l'ancrage, un seul Cmd+Z, Maj par 45 degrés ; le coin lui-même redimensionne toujours"""
import math, os, sys; sys.path.insert(0, os.path.dirname(__file__)); import numpy as np
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import ancre, anchor, cadre_tourne as CT, canvas, snap
M, at = {}, [rien] * 3
def vers(p): g = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, p); return Vector((g.x + q.x, g.y + q.y))
def coins():
    g = G("VIEW_3D", "WINDOW")
    with vue(): return [Vector((g.x + p.x, g.y + p.y)) for p in CT.spots(bpy.context)]
def tourne(deg, coin=2, dehors=20, fin=True, pas=8, autour=None, **m):
    """La souris part de l'extérieur du coin et fait un arc de deg degrés autour du centre de rotation"""
    def f():
        P = coins(); c = autour() if autour else vers(ancre.world(bpy.context.view_layer.objects.active)); mid = sum(P, Vector((0, 0))) / 4; p = P[coin] + (P[coin] - mid).normalized() * T.px(dehors); M["p"], M["c"] = p, c
        def q(k): a = math.radians(deg * k); v = p - c; return c.x + v.x * math.cos(a) - v.y * math.sin(a), c.y + v.x * math.sin(a) + v.y * math.cos(a)
        L = [lambda: ev(p.x - 3, p.y), lambda: ev(p.x, p.y, **m), rien, lambda: ev(p.x, p.y, "LEFTMOUSE", "PRESS", **m), *[lambda k=k: ev(*q(k / pas), **m) for k in range(1, pas + 1)]]
        return L + ([lambda: ev(*q(1), "LEFTMOUSE", "RELEASE", **m), rien] if fin else [rien])
    return geste(f)
def pose(n="A", x=960, y=540, e=.5, r=0):
    def f():
        for o in S().objects:
            if o.get("ak_calque"): o.animation_data_clear()
        o = O(n); o.ak_x, o.ak_y, o.scale, o.ak_r = x, y, (e, e, 1), r
        with vue(): T.pick(bpy.context, [o]); bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="pose")
        M.update(pos=ancre.world(o).copy(), s=tuple(o.scale))
    return f
def debut():
    snap.prefs().snapping = False; S().tool_settings.use_keyframe_insert_auto = False
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        for n, x in (("A", 960), ("B", 1500)): bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = n; o.ak_x = x; o.scale = (.4, .4, 1)
        bpy.ops.nemo_kit.tool(tool="SELECT")
def va(n, w, o="A", tol=1.2): return lambda: ok(n, abs(O(o).ak_r - w) < tol and (ancre.world(O(o)) - M["pos"]).xy.length < .005 and tuple(O(o).scale) == M["s"], (round(O(o).ak_r, 2), w, (ancre.world(O(o)) - M["pos"]).length))
def zed(): touche("Z", oskey=True)
def zones():
    P = [Vector(v) for v in ((0, 0), (100, 0), (100, 100), (0, 100))]; c = lambda x, y, Q=P: CT.corner(Q, Vector((x, y)), 11, 30, 7); R_ = P[::-1]
    ok("zones : dehors seulement, chaque coin le sien", [c(-12, -12), c(112, -12), c(112, 112), c(-12, 112)] == [0, 1, 2, 3])
    ok("zones : sur la poignée, dedans, sur le côté et loin, rien", [c(103, 103), c(85, 85), c(80, 103), c(140, 140)] == [None] * 4, [c(103, 103), c(85, 85), c(80, 103), c(140, 140)])
    ok("zones : pareil quand le calque est retourné", c(-12, -12, R_) == 3 and c(85, 85, R_) is None)
def repos(p, n): return [lambda: M.update(p=p()), lambda: ev(M["p"].x - 5, M["p"].y), lambda: ev(*M["p"]), rien, rien, lambda: ev(M["p"].x + 1, M["p"].y), rien, shot(f"repos_{n}_a"), *[rien] * 25, shot(f"repos_{n}_b"), rien, lambda: pareille(n)]
Q = [esc, debut, *at, zones, pose(), *at, tourne(30), *at, va("30 degrés vers la gauche", -30), zed, *at, lambda: ok("un seul Cmd+Z", abs(O("A").ak_r) < .01, O("A").ak_r),
     pose(), *at, *[q for k in range(4) for q in (pose(), *at, tourne(-25, k), *at, va(f"par le coin {k}", 25))],
     pose(), *at, tourne(400, pas=20), *at, va("plus d'un tour : 400 degrés", -400), pose(), *at, tourne(52, shift=True), *at, va("Maj : 45 degrés", -45, tol=.01), pose(r=10), *at, tourne(-30, shift=True), *at, va("Maj, calque déjà tourné : il tombe sur 45", 45, tol=.01),
     pose(), *at, tourne(40, fin=False), shot("pendant"), esc, rien, lambda: ev(*M["p"], "LEFTMOUSE", "RELEASE"), *at, va("Échap rend l'angle", 0, tol=.01),
     # la souris dessus montre la flèche
     pose(), *at, lambda: M.update(p=coins()[2] + Vector((T.px(14), T.px(14)))), lambda: ev(M["p"].x - 4, M["p"].y), lambda: ev(*M["p"]), *at, shot("fleche"),
     # le coin redimensionne toujours
     pose(), *at, geste(lambda: tire(*coins()[2], 60, 40)), *at, lambda: ok("le coin redimensionne toujours", O("A").scale.x > .52 and abs(O("A").ak_r) < .01, (tuple(O("A").scale), O("A").ak_r)),
     # clés
     pose(), lambda: (S().frame_set(10), O("A").keyframe_insert("rotation_euler", frame=10), S().frame_set(40)), *at, tourne(30), *at, va("rotation animée : une clé à la tête de lecture", -30), lambda: ok("deux clés", sorted({round(k.co.x) for f in T.curves_for(O("A"), "rotation_euler") for k in f.keyframe_points}) == [10, 40]), lambda: S().frame_set(1),
     # ancrage hors du centre
     pose(), lambda: (anchor.place(O("A"), Vector((-1, -1, 0))), bpy.context.view_layer.update(), M.update(pos=ancre.world(O("A")).copy())), *at, tourne(35), *at, va("autour de l'ancrage déplacé", -35), lambda: anchor.place(O("A"), Vector()),
     # parent en miroir
     pose(), lambda: (setattr(O("A"), "parent", O("B")), setattr(O("B"), "scale", (-1, 1, 1)), bpy.context.view_layer.update(), M.update(pos=ancre.world(O("A")).copy())), *at, tourne(30), *at, va("parent en miroir : il suit la souris", 30), lambda: (setattr(O("A"), "parent", None), setattr(O("B"), "scale", (.4, .4, 1))), *at,
     # deux calques, chacun autour du sien
     pose(), lambda: (O("B").__setattr__("ak_r", 0), T.pick(bpy.context, [O("A"), O("B")])), *at, tourne(30, autour=lambda: sum(coins(), Vector((0, 0))) / 4), *at, va("deux calques : le premier", -30), lambda: ok("deux calques : le second, chacun à sa place", abs(O("B").ak_r + 30) < 1.2 and abs(O("B").ak_x - 1500) < .1, (O("B").ak_r, O("B").ak_x)), shot("deux"), lambda: ok("deux calques tournés : le cadre reste droit", S().transform_orientation_slots[0].type == "GLOBAL", S().transform_orientation_slots[0].type),
     geste(lambda: tire(*coins()[2], 50, 50)), *at, lambda: ok("et son coin redimensionne les deux", O("A").scale.x > .52 and O("B").scale.x > .42, (O("A").scale.x, O("B").scale.x)), shot("deux_grandis"), lambda: setattr(O("B"), "scale", (.4, .4, 1)),
     # vue tournée : à partir de Blender 5.3
     pose(), *at, lambda: ok("un seul calque : le cadre tourne avec lui", S().transform_orientation_slots[0].type == "LOCAL", S().transform_orientation_slots[0].type), *([lambda: vue_tourne(20), *at, *at, tourne(30), *at, va("vue tournée", -30), shot("vue_tournee"), lambda: vue_tourne(0), *at] if canvas.READY else []),
     # la souris posée sur le calque : aucune bulle d'aide ne vient couvrir l'image
     pose(), *at, *repos(lambda: sum(coins(), Vector((0, 0))) / 4 + Vector((T.px(60), T.px(40))), "calque"), *repos(lambda: coins()[2] + Vector((T.px(14), T.px(14))), "coin")]
def lue(n):
    im = bpy.data.images.load(f"{OUT}/{n}.png", check_existing=False); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); r = G("VIEW_3D", "WINDOW"); k = w / W().width
    return a.reshape(h, w, 4)[int(r.y * k):int((r.y + r.height) * k), int(r.x * k):int((r.x + r.width) * k), :3]
def pareille(n):
    d = int((np.abs(lue(f"repos_{n}_a") - lue(f"repos_{n}_b")).max(2) > .08).sum()); ok(f"souris posée ({n}) : pas de bulle sur l'image", d < 200, d)
def vue_tourne(a):
    with vue(): bpy.ops.nemo_kit.canvas_view("EXEC_DEFAULT", do="SET", value=math.radians(a))
deroule(Q, .1)
