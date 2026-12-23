"""Trajectoire et vitesse séparées : sans fenêtre."""
import os, sys, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import traj, units, motion_path as mp, press, precomp, arrange
from bl_ext.user_default.nemo_kit.units import T as TT
C = bpy.context; T = TT()
def calque(K, courbe=None, interp=None):
    compo(1920, 1080); sc.frame_start, sc.frame_end = 1, 120
    bpy.ops.nemo_kit.add_layer(kind="RECT"); o = C.object
    for f, x, y in K: o.location = (x, y, 0); o.keyframe_insert("location", frame=f)
    if interp:
        for fc in traj.curves(o).values():
            for k in fc.keyframe_points: k.interpolation = interp
    return o
def vu(o, f):
    i = int(f // 1); sc.frame_set(i, subframe=f - i); return np.array(o.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation[:2])
def sel(o, F=None):
    T.pick(C, [o])
    for fc in traj.curves(o).values():
        for k in fc.keyframe_points: k.select_control_point = F is None or any(abs(k.co.x - f) < .05 for f in F)
def forme(o, F, P):
    """Plus grand écart entre le trajet vu et une ligne brisée de référence"""
    return max(min(np.hypot(*(vu(o, f) - q)) for q in P) for f in F)
K3 = ((1, -4, -1), (21, 0, 2), (41, 4, -1))
def base():
    o = calque(K3); avant = [vu(o, f) for f in range(1, 42)]
    traj.set_tangents(o, 21, C=None); traj.adopt(o); ok("passer au nouveau regime ne bouge rien de visible", max(np.hypot(*(vu(o, f) - a)) for f, a in zip(range(1, 42), avant)) < .1, max(np.hypot(*(vu(o, f) - a)) for f, a in zip(range(1, 42), avant)))
    traj.set_tangents(o, 21, (-2, 0), (2, 0)); traj.settle(o); P = [q for s in traj.model(o).segs for q in np.array([s.pos(p) for p in np.linspace(0, 1, 900)])]
    ok("courbe : passe par les cles", all(np.hypot(*(vu(o, f) - (x, y))) < 1e-3 for f, x, y in K3)); ok("courbe : la forme est suivie", forme(o, range(1, 42), P) < .01, forme(o, range(1, 42), P))
    q = vu(o, 11); ok("elle est bien courbe", q[1] - (-1 + (q[0] + 4) * .75) > .3, q)
    sel(o); T.smooth([o], "BOTH", 33.33, 33.33); traj.settle(o); ok("F9 garde la forme", forme(o, range(1, 42), P) < .01, forme(o, range(1, 42), P)); v = [traj.pace(o, f) for f in (1.1, 11, 20.9)]; ok("F9 : depart et arrivee a l'arret", v[0] < v[1] * .1 and v[2] < v[1] * .1, v)
    T.set_shape(T.picked_keys(C) if T.picked_keys(C) else [(fc, k) for fc in traj.curves(o).values() for k in fc.keyframe_points], "LINEAR"); traj.settle(o); d = [np.hypot(*(vu(o, f + 1) - vu(o, f))) for f in range(1, 21)]; ok("lineaire : vitesse constante sur la courbe", max(d) / min(d) < 1.03, (min(d), max(d))); ok("et la forme reste", forme(o, range(1, 42), P) < .01)
    sc.frame_set(11); w = o.delta_location.copy(); a = o.ak_x, o.ak_y; q = vu(o, 11); ok("valeurs affichees = position vue", abs(a[0] - (q[0] * 100 + 960)) < .1 and abs(a[1] - (540 - q[1] * 100)) < .1, (a, q)); 
    o.ak_x = a[0]; traj.settle(o); ok("cle ajoutee au milieu : meme forme", forme(o, range(1, 42), P) < .01 and len(traj.model(o).F) == 4, (forme(o, range(1, 42), P), traj.model(o).F)); d = [np.hypot(*(vu(o, f + 1) - vu(o, f))) for f in range(1, 21)]; ok("et meme allure", max(d) / min(d) < 1.05, (min(d), max(d)))
    sc.frame_set(31); o.ak_y = o.ak_y - 100; traj.settle(o); q = vu(o, 31); ok("cle ajoutee et deplacee", abs(540 - q[1] * 100 - o.ak_y) < .1 and np.hypot(*(vu(o, 41) - (4, -1))) < 1e-3, q)
def types():
    o = calque(K3, interp="LINEAR"); traj.adopt(o); traj.set_tangents(o, 21, (-2, 0), (2, 0)); traj.settle(o); P = [q for s in traj.model(o).segs for q in np.array([s.pos(p) for p in np.linspace(0, 1, 900)])]; sel(o)
    for nom in ("CUBIC:EASE_IN_OUT", "EXPO:EASE_IN_OUT", "BOUNCE:EASE_OUT", "CONSTANT:AUTO", "ELASTIC:EASE_OUT", "BACK:EASE_OUT"):
        T.pick(C, [o]); a, b = nom.split(":")
        for fc in traj.curves(o).values():
            for k in fc.keyframe_points: k.interpolation, k.easing = a, b
        traj.settle(o); e = forme(o, range(1, 42), P); ok(f"{a} suit la forme", e < {"ELASTIC": 3, "BACK": 1.2}.get(a, .01), e)          # rebonds : on dépasse le bout, tout droit
    print("ELASTIC max", max(np.abs(vu(o, f)).max() for f in range(1, 42)))
def boucle():
    o = calque(((1, 0, 0), (41, 0, 0)), interp="LINEAR"); traj.adopt(o); traj.set_tangents(o, 1, (0, 0), (6, 4)); traj.set_tangents(o, 41, (-6, 4), (0, 0)); traj.settle(o)
    d = [np.hypot(*(vu(o, f + 1) - vu(o, f))) for f in range(1, 41)]; ok("chemin qui revient a son depart : il est parcouru", max(np.hypot(*vu(o, f)) for f in range(1, 42)) > 2.5 and max(d) / min(d) < 1.05, (min(d), max(d)))
    sel(o); T.smooth([o], "BOTH", 33.33, 33.33); traj.settle(o); ok("puis F9", traj.pace(o, 1.05) < .2 * traj.pace(o, 21), (traj.pace(o, 1.05), traj.pace(o, 21)))
    for fc in traj.curves(o).values(): fc.modifiers.new("CYCLES").mode_after = "MIRROR"
    traj.settle(o, True); ok("loopOut pingpong", np.hypot(*(vu(o, 51) - vu(o, 31))) < .01 and np.hypot(*(vu(o, 101) - vu(o, 21))) < .01, (vu(o, 51), vu(o, 31)))
    for fc in traj.curves(o).values(): fc.modifiers[0].mode_after = "REPEAT"
    traj.settle(o); ok("loopOut cycle", np.hypot(*(vu(o, 51) - vu(o, 11))) < .01, (vu(o, 51), vu(o, 11)))
def flottante():
    o = calque(((1, -8, 0), (5, -6, 0), (30, 2, 3), (61, 8, 0)), interp="LINEAR"); traj.adopt(o); traj.smooth(o); traj.settle(o); sel(o, (5, 30)); bpy.ops.nemo_kit.trajectory(do="ROVE")
    d = [np.hypot(*(vu(o, f + 1) - vu(o, f))) for f in range(1, 61)]; F = traj.model(o).F; ok("vitesse constante partout", max(d) / min(d) < 1.04, (min(d), max(d), F)); ok("les bouts n'ont pas bouge", F[0] == 1 and F[-1] == 61 and len(F) == 4, F)
    sel(o, (1, 61)); T.smooth([o], "BOTH", 33.33, 33.33); traj.settle(o); d = [np.hypot(*(vu(o, f + 1) - vu(o, f))) for f in range(1, 61)]; G = traj.model(o).F; e = np.diff(d); ok("F9 aux bouts : un seul elan", d[0] < .3 * max(d) and d[-1] < .3 * max(d) and np.argmax(d) in range(20, 40) and abs(e).max() < .03, (d[0], max(d), d[-1], abs(e).max(), G))
    g = [np.array(vu(o, f)) for f in range(1, 62)]; traj.settle(o, True); traj.settle(o, True); ok("recalculer ne derive pas", max(np.hypot(*(vu(o, f) - q)) for f, q in zip(range(1, 62), g)) < .005, max(np.hypot(*(vu(o, f) - q)) for f, q in zip(range(1, 62), g)))
    for fc in traj.curves(o).values():
        k = fc.keyframe_points[-1]; n = 40; k.handle_left.x += n; k.handle_right.x += n; k.co.x += n; fc.update()
    traj.settle(o); F = traj.model(o).F; ok("allonger la fin recale les cles", F[-1] == 101 and abs((F[2] - 1) / 100 - (G[2] - 1) / 60) < .02, (F, G)); sel(o); bpy.ops.nemo_kit.trajectory(do="FIX"); ok("refixer : images entieres", all(f == round(f) for f in traj.model(o).F), traj.model(o).F)
def divers():
    o = calque(K3, interp="LINEAR"); traj.adopt(o); traj.set_tangents(o, 21, (-2, 0), (2, 0)); traj.settle(o); g = [vu(o, f) for f in range(1, 42)]
    sel(o); bpy.ops.nemo_kit.trajectory(do="REVERSE"); ok("a l'envers", max(np.hypot(*(vu(o, 42 - f) - q)) for f, q in zip(range(1, 42), g)) < .02); bpy.ops.nemo_kit.trajectory(do="REVERSE")
    c = o.copy(); c.animation_data.action = o.animation_data.action.copy(); sc.collection.objects.link(c); ok("un double joue pareil", max(np.hypot(*(vu(c, f) - q)) for f, q in zip(range(1, 42), g)) < 1e-3)
    T.move_keys(c, 10) if False else None
    for fc in traj.curves(c).values():
        for k in fc.keyframe_points: k.handle_left.x += 10; k.handle_right.x += 10; k.co.x += 10
        fc.update()
    C.view_layer.update(); ok("cles decalees : le chemin suit tout seul", max(np.hypot(*(vu(c, f + 10) - q)) for f, q in zip(range(1, 42), g)) < 1e-3)
    p = bpy.data.objects.new("p", None); sc.collection.objects.link(p); p.scale = (2, 2, 1); p.location = (1, 1, 0); C.view_layer.update(); h = [vu(o, f) for f in range(1, 42)]
    ok("fichier : pilotes natifs", [d.driver.expression for d in o.animation_data.drivers if d.data_path == "delta_location"] == ["frame"] * 2 and all(d.driver.is_simple_expression for d in o.animation_data.drivers if d.data_path == "delta_location"))
    e = calque(((1, 0, 0), (21, 3, 0)), interp="LINEAR")
    crv = bpy.data.curves.new("t", "CURVE"); s = crv.splines.new("BEZIER"); s.bezier_points.add(3); s.use_cyclic_u = True; k = 1.6569
    for b, (x, y, u, v) in zip(s.bezier_points, ((3, 0, 0, k), (0, 3, -k, 0), (-3, 0, 0, -k), (0, -3, k, 0))): b.handle_left_type = b.handle_right_type = "FREE"; b.co = (x, y, 0); b.handle_right = (x + u, y + v, 0); b.handle_left = (x - u, y - v, 0)
    t = bpy.data.objects.new("t", crv); sc.collection.objects.link(t); C.view_layer.update(); T.pick(C, [e, t]); C.view_layer.objects.active = t; sc.frame_set(5); bpy.ops.nemo_kit.follow_path(seconds=2, orient=True); r = [np.hypot(*vu(e, f)) for f in range(5, 56)]; d = [np.hypot(*(vu(e, f + 1) - vu(e, f))) for f in range(5, 55)]
    ok("suivre un cercle trace", max(r) - min(r) < .01 and max(d) / min(d) < 1.05, (min(r), max(r), min(d), max(d))); sc.frame_set(5); a = e.delta_rotation_euler.z; sc.frame_set(17); ok("orientation le long du trace", abs((e.delta_rotation_euler.z - a) % 6.2832 - 1.5) < .15, (a, e.delta_rotation_euler.z))
    t0 = time.time(); [traj.settle(e, True) for _ in range(10)]; print("COUT ms", (time.time() - t0) * 100); t0 = time.time(); [traj.settle(e) for _ in range(100)]; print("COUT rien ms", (time.time() - t0) * 10)
    from bl_ext.user_default.nemo_kit.mouse import stopwatch
    sc.frame_set(20); q = vu(e, 20); T.pick(C, [e]); stopwatch(C, e, "location"); C.view_layer.update(); ok("chronometre coupe : reste ou il est", np.hypot(*(vu(e, 20) - q)) < 1e-3 and not traj.on(e) and not [d for d in e.animation_data.drivers if d.data_path == "delta_location"], (vu(e, 20), q))
def fichier():
    o = calque(K3, interp="LINEAR"); traj.adopt(o); traj.set_tangents(o, 21, (-2, 0), (2, 0)); traj.settle(o); g = [vu(o, f) for f in range(1, 42)]; n = o.name; p = os.path.join(OUT, "traj.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); import subprocess
    r = subprocess.run([bpy.app.binary_path, "--factory-startup", "--background", p, "--python-expr", f"import bpy\nfor f in (6,11,31):\n bpy.context.scene.frame_set(f); print('POS',*bpy.data.objects['{n}'].matrix_world.translation[:2])"], capture_output=True, text=True).stdout
    q = [tuple(map(float, l.split()[1:3])) for l in r.splitlines() if l.startswith("POS")]; ok("sans Nemo Kit, le fichier joue pareil", len(q) == 3 and all(np.hypot(*(np.array(a) - g[f - 1])) < 1e-3 for a, f in zip(q, (6, 11, 31))), q)
for f in (base, types, boucle, flottante, divers, fichier):
    try: f()
    except Exception:
        import traceback; traceback.print_exc(); ok(f.__name__, False, "exception")
print("FIN")
