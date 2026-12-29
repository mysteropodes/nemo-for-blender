"""Vue tournée en Animation 2D : pinceau, pot, gomme, formes dessinées, Alt+glisser au pinceau, zone cible, fenêtre détachée"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import anim2d, brosses, bucket, canvas, floating, tools, viewer
def r3(): return A("VIEW_3D").spaces.active.region_3d
def deg(): return round(math.degrees(canvas.angle(r3())), 2)
def pt(x, y): r = G("VIEW_3D", "WINDOW"); q = P2(r, r3(), Vector((x, y, 0))); return r.x + q.x, r.y + q.y
def outil(k):
    def f():
        with vue(): bpy.ops.nemo_kit.tool(tool=k)
        b = S().tool_settings.gpencil_paint.brush
        if k in ("BRUSH", "BUCKET") and b: b.color = (1, .25, .1); b.strength = 1
    return f
def debut():
    brosses.pick(brosses.PLAIN)     # un essai d'avant peut avoir laissé une autre brosse en main : son rectangle n'attend pas Entrée, qui lancerait la lecture
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
def calque():
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
def tourne(a, f=False):
    def g():
        with vue():
            canvas.straight(bpy.context)
            if f: bpy.ops.nemo_kit.canvas_view(do="FLIP")
            canvas.set_angle(r3(), math.radians(a)); canvas.show(A("VIEW_3D"))
    return g
def L(): return next(x for x in bpy.context.object.data.layers if len(x.frames))
def traits(): return [[tuple(p.position) for p in s.points] for s in L().frames[0].drawing.strokes]
C = ((-4, 2), (0, 2), (0, -1.5), (-4, -1.5), (-4, 2.05))
def main_levee():
    P = [pt(*c) for c in C]; Q = []
    for a, b in zip(P, P[1:]): Q += [(a[0] + (b[0] - a[0]) * i / 6, a[1] + (b[1] - a[1]) * i / 6) for i in range(6)]
    Q.append(P[-1]); return [lambda: ev(*Q[0]), lambda: ev(*Q[0], "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(*q)) for q in Q[1:]], lambda: ev(*Q[-1], "LEFTMOUSE", "RELEASE"), rien]
def v_trait():
    T_ = traits(); q = T_[-1] if T_ else [(0, 0, 0)]; b = min(p[0] for p in q), max(p[0] for p in q), min(p[1] for p in q), max(p[1] for p in q)
    ok(f"pinceau : le trait sous la plume ({deg():g}°)", all(abs(u - v) < .15 for u, v in zip(b, (-4, 0, -1.5, 2.05))), [round(v, 2) for v in b])
def v_pot(): n = len(bucket.groups(L().frames[0].drawing)); ok("pot : la zone fermée se remplit", n == 1, n)
def boite(): a, b = pt(1.5, 2), pt(5, -1); return tire(*a, b[0] - a[0], b[1] - a[1])
def v_boite():
    q = traits()[-1]; X, Y = [p[0] for p in q], [p[1] for p in q]; R["b"] = [round(v, 2) for v in (min(X), max(X), min(Y), max(Y))]; ok("rectangle dessiné : ses coins opposés sous les deux clics", any(math.dist(p[:2], (1.5, 2)) < .15 for p in q) and any(math.dist(p[:2], (5, -1)) < .15 for p in q), R["b"])
    print("BOITE", R["b"], deg())
def alt(): r = G("VIEW_3D", "WINDOW"); R["d"], R["t"] = deg(), len(traits()); return tire(r.x + r.width * .5, r.y + r.height * .5 + 150, 90, 0, alt=True)
def v_alt(): ok("Alt+glisser au pinceau : la vue tourne, rien n'est dessiné", deg() != R["d"] and len(traits()) == R["t"], (R["d"], deg()))
def zone():
    with vue(): bpy.ops.nemo_kit.viewer("INVOKE_DEFAULT", do="roi")
def tire_zone(): a, b = pt(-5, 3), pt(1, -2); return tire(*a, b[0] - a[0], b[1] - a[1])
def v_zone(): s = S().render; q = [round(v, 2) for v in (s.border_min_x, s.border_max_x, s.border_min_y, s.border_max_y)]; print("ZONE", s.use_border, q, deg()); ok("zone cible : la vue se remet droite, la zone est celle qu'on trace", s.use_border and not canvas.turned(r3()) and all(abs(a - b) < .03 for a, b in zip(q, (.24, .55, .31, .78))), q)
def detache():
    with vue(): bpy.ops.nemo_kit.pane(pane="VIEW", do="FLOAT")
def rattache():
    with vue(): bpy.ops.nemo_kit.pane(pane="VIEW", do="DOCK")
def flottante():
    w = floating.floating("VIEW"); a = next(a for a in w.screen.areas if a.type == "VIEW_3D")
    with bpy.context.temp_override(window=w, area=a, region=next(r for r in a.regions if r.type == "WINDOW")): bpy.ops.nemo_kit.canvas_view(do="RESET"); bpy.ops.nemo_kit.canvas_view(do="RIGHT")
def v_detache():
    w = floating.floating("VIEW"); a = next(a for a in w.screen.areas if a.type == "VIEW_3D"); q = a.spaces.active.region_3d
    with bpy.context.temp_override(window=w, area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
        q.update(); f = viewer.frame(bpy.context, bpy.context.region, q); t = canvas.of(bpy.context, bpy.context.region, q, f)
        cam = S().camera; m = cam.matrix_world @ cam.data.view_frame(scene=S())[0]; p = P2(bpy.context.region, q, m); e = (Vector(t.screen(f[2], f[3])) - p).length
        ok("fenêtre détachée : tourne pour elle seule, cadre à sa place", canvas.turned(q) and e < 1.5, round(e, 2))
Q = [esc, debut, rien, rien, calque, rien, rien]
for i, (a, f) in enumerate(((-30, False), (50, True))):
    Q += [tourne(a, f), outil("BRUSH"), rien, rien, geste(main_levee), rien, v_trait, outil("BUCKET"), rien, lambda: clic(*pt(-2, 0)), rien, rien, rien, v_pot, outil("G_BOX"), rien, geste(boite), rien, lambda: touche("RET"), rien, rien, v_boite, shot(f"dessin{a}"), outil("BRUSH"), rien, geste(alt), rien, v_alt]
    Q += [lambda: L().frames[0].drawing.remove_strokes()]
Q += [outil("SELECT"), tourne(-30), rien, zone, rien, rien, geste(tire_zone), rien, rien, v_zone, tourne(20), rien, rien, shot("zone"), lambda: setattr(S().render, "use_border", False), detache, *[rien] * 12, flottante, rien, rien, rien, v_detache, rattache, *[rien] * 12]
deroule(Q if canvas.READY else [esc])
