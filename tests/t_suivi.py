"""Suivi : points, application (position, rotation, échelle, coins), stabilisation à la main et automatique. PARTIE point|deux|plan|auto|temps"""
GARDE = "Point"
import sys, os, traceback, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import track, track_poses, track_math as tm, remap, exprs, fx, units
C = bpy.context; W, H = 480, 270; part = os.environ.get("PARTIE", ""); T = units.T
def essai(nom):
    def d(f):
        if part and part != nom: return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
def texture(n=9, k=2):
    r = np.random.default_rng(k); t = np.kron(r.random((n, n)), np.ones((40, 40)))
    for a in (0, 1):
        for _ in range(3): t = (np.roll(t, 1, a) + 2 * t + np.roll(t, -1, a)) / 4
    return t
def lire(t, u, v):
    h, w = t.shape; x, y = np.clip(u * (w - 1), 0, w - 1.001), np.clip(v * (h - 1), 0, h - 1.001); i, j = x.astype(int), y.astype(int); a, b = x - i, y - j
    return t[j, i] * (1 - a) * (1 - b) + t[j, i + 1] * a * (1 - b) + t[j + 1, i] * (1 - a) * b + t[j + 1, i + 1] * a * b
yy, xx = np.mgrid[0:H, 0:W]
def film(nom, n, peint):
    d = os.path.join(OUT, nom); os.makedirs(d, exist_ok=True)
    for f in range(n):
        a = np.ones((H, W, 4), np.float32); a[..., :3] = peint(f)[..., None]
        im = bpy.data.images.new("t", W, H); im.pixels.foreach_set(a.ravel()); im.filepath_raw = f"{d}/a_{f + 1:03d}.png"; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    return d + "/a_001.png"
def carre(M):
    """Une affiche de 90 px, texturée, posée par la matrice M (centre 0,0) sur un fond gris"""
    t = texture(); inv = np.linalg.inv(M); p = tm.go(inv, np.stack((xx.ravel() + .5, yy.ravel() + .5), 1)).reshape(H, W, 2) / 90 + .5
    return np.where(((p > 0) & (p < 1)).all(-1), lire(t, p[..., 0], p[..., 1]), .25)
def video(p, w=W, h=H):
    from bl_ext.user_default.nemo_kit import footage
    sc.frame_set(1 if sc.frame_start else 0); return footage.add_image(C, p, True)
choisir = lambda o: T().pick(C, [o])
def cible(nom="Cible", w=.4):
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); o = C.object; o.name = nom; return o
def suivre(o, P, kind="LOC"):
    sc.ak_suivi.kind = kind; choisir(o); src = track.video(o); L = []
    for uv in P: L.append(track.add(src, sc, uv))
    for t in track.points(src): t.select = True
    t0 = time.time(); r = bpy.ops.nemo_kit.track("EXEC_DEFAULT"); print("temps", round(time.time() - t0, 2)); return src, L
pos = lambda o, f: tuple(exprs.matrix(o, f).translation[:2])
@essai("point")
def _():
    compo(W, H); X = lambda f: 120 + 9 * f + 12 * np.sin(f / 3); Y = lambda f: 90 + 4 * f
    o = video(film("point", 24, lambda f: carre(tm.build(1 + 0j, (X(f), Y(f)))))); sc.frame_set(o.ak_entree); f0 = sc.frame_current
    src, L = suivre(o, [((X(0)) / W, (Y(0)) / H)]); M = track.marks(L[0]); ok("vingt-quatre images suivies", len(M) == 24, len(M)); e = max(np.hypot(m.co[0] * W - X(k - 1), m.co[1] * H - Y(k - 1)) for k, m in M.items()); ok("au dixième de pixel", e < .15, round(e, 3)); ok("la compo n'a pas bougé", sc.frame_end - sc.frame_start == 49, (sc.frame_start, sc.frame_end))
    c = cible(); choisir(o); sc.ak_suivi.target = c; bpy.ops.nemo_kit.track_do(do="APPLY"); e = max(np.hypot(pos(c, f0 + k)[0] * 100 + W / 2 - X(k), pos(c, f0 + k)[1] * 100 + H / 2 - Y(k)) for k in range(24)); ok("la cible suit", e < .2, round(e, 3))
    ok("une clé par image", all(len(fc.keyframe_points) == 24 for fc in T().curves_for(c, "location") if fc.array_index < 2), [len(fc.keyframe_points) for fc in T().curves_for(c, "location")])
    o.location = (.7, -.3, 0); o.scale = (.5, .5, 1); C.view_layer.update(); bpy.ops.nemo_kit.track_do(do="APPLY"); q = pos(c, f0 + 10); ok("vidéo déplacée et réduite : toujours dessus", np.hypot(q[0] - (.7 + (X(10) - W / 2) / 200), q[1] - (-.3 + (Y(10) - H / 2) / 200)) < .003, q)
    o.location = (0, 0, 0); o.scale = (1, 1, 1); C.view_layer.update(); sc.ak_suivi.result = "STILL"; sc.ak_suivi.crop = False; bpy.ops.nemo_kit.track_do(do="STEADY"); w = [np.array((exprs.matrix(o, f0 + k) @ __import__("mathutils").Vector(((X(k) - W / 2) / 100, (Y(k) - H / 2) / 100, 0)))[:2]) for k in range(24)]; ok("stabilisée : le point reste en place", np.ptp(np.array(w), 0).max() < .003, np.ptp(np.array(w), 0)); rendu("stable", f0 + 20)
    bpy.ops.nemo_kit.track_do(do="BACK"); ok("retirée : comme avant", not T().curves_for(o, "location") and o.location[:] == (0, 0, 0), o.location[:])
    # un point posé plus loin, jamais analysé, ne part pas avec les autres : il n'a pas de place à l'image de départ
    sc.frame_set(f0 + 9); n = track.add(src, sc, (X(9) / W, Y(9) / H)); here_ = sorted(track.marks(n)); sc.frame_set(f0)
    for t in track.points(src): t.select = t.name != n.name
    choisir(o); bpy.ops.nemo_kit.track("EXEC_DEFAULT"); ok("un point posé à une autre image attend son tour", sorted(track.marks(n)) == here_, (here_, sorted(track.marks(n))))
    sc.frame_set(f0 + 9); choisir(o); [setattr(t, "select", t.name == n.name) for t in track.points(src)]; bpy.ops.nemo_kit.track("EXEC_DEFAULT"); ok("analysé depuis son image, il va jusqu'au bout", len(track.marks(n)) == 15, sorted(track.marks(n))[:3]); track.drop(src, [n.name])
    # après une touche Échap, Blender n'avance que d'une image par appel : le suivi va quand même au bout, et refait un ancien suivi sans s'y arrêter
    from contextlib import contextmanager; from bl_ext.user_default.nemo_kit import track_points; vrai, tours = track_points.moment, []
    @contextmanager
    def une(c, clip, f):
        for t in clip.tracking.tracks: t.frames_limit = 1
        tours.append(f)
        with vrai(c, clip, f): yield
    track_points.moment = une; t1 = next(t for t in track.points(src) if t.name == "Point 1"); [setattr(t, "select", t.name == t1.name) for t in track.points(src)]; clip = o.ak_clip
    for k in (5, 6, 7): t1.markers.find_frame(k).co[0] += .2
    for m in [m.frame for m in t1.markers if m.frame > 12]: t1.markers.delete_frame(m)
    track_points.run(C, clip, 1, 40); M = track.marks(t1); e = max(np.hypot(m.co[0] * W - X(k - 1), m.co[1] * H - Y(k - 1)) for k, m in M.items()); ok("image par image, il va jusqu'au bout", len(M) == 24 and len(tours) == 23, (len(M), tours)); ok("et l'ancien suivi est refait, pas gardé", e < .15, round(e, 3)); track_points.moment = vrai
    sc.frame_set(f0 + 12); choisir(o); n = track.drop(src, ["Point 1"]); ok("point supprimé", not track.points(src))
    src, L = suivre(o, [(X(12) / W, Y(12) / H)]); bpy.ops.nemo_kit.track("EXEC_DEFAULT", back=True) if sc.frame_set(f0 + 12) is None else 0; print("DBG", sorted(track.marks(L[0]))); ok("dans les deux sens depuis le milieu", len(track.marks(L[0])) == 24, len(track.marks(L[0])))
@essai("deux")
def _():
    compo(W, H); A = lambda f: .03 * f; K = lambda f: 1 + .025 * f; ma = lambda f: tm.join((60 + 6 * f, 120 + 1.5 * f, A(f), np.log(K(f))), (0, 0))
    o = video(film("deux", 20, lambda f: carre(ma(f)))); f0 = o.ak_entree; sc.frame_set(f0); P = [(-22, -22), (20, 18)]
    src, L = suivre(o, [tuple(tm.go(ma(0), [p])[0] / (W, H)) for p in P], "FULL"); ok("deux points jusqu'au bout", all(len(track.marks(t)) == 20 for t in L), [len(track.marks(t)) for t in L])
    track.drop(src, [t.name for t in L]); sc.frame_set(f0); L = [track.add(src, sc, tuple(tm.go(ma(0), [p])[0] / (W, H))) for p in P]
    for t in L: t.select = t == L[-1]
    bpy.ops.nemo_kit.track("EXEC_DEFAULT"); ok("un point jamais analysé part avec le point choisi", all(len(track.marks(t)) == 20 for t in track.points(src)), [len(track.marks(t)) for t in track.points(src)]); L = track.points(src)
    c = cible(); choisir(o); s = sc.ak_suivi; s.target, s.rot, s.size = c, True, True; bpy.ops.nemo_kit.track_do(do="APPLY"); m = exprs.matrix(c, f0 + 19); a = m.to_euler().z; ok("rotation", abs(a - A(19)) < .01, (a, A(19))); ok("échelle", abs(m.to_scale().x - K(19)) < .02, (m.to_scale().x, K(19)))
    for t in L: t.select = t == L[0]
    bpy.ops.nemo_kit.track_do(do="APPLY"); m = exprs.matrix(c, f0 + 19); ok("un seul point qui tourne et grandit", abs(m.to_euler().z - A(19)) < .03 and abs(m.to_scale().x - K(19)) < .05, (m.to_euler().z, m.to_scale().x)); rendu("deux", f0 + 19)
    for t in L: t.select = True
    s.result, s.crop = "STILL", False; bpy.ops.nemo_kit.track_do(do="STEADY"); V = __import__("mathutils").Vector; q = np.array([[(exprs.matrix(o, f0 + k) @ V((*((tm.go(ma(k), [p])[0] - (W / 2, H / 2)) / 100), 0)))[:2] for p in P] for k in range(20)]); ok("stabilisée en rotation et échelle", np.ptp(q, 0).max() < .01, np.ptp(q, 0).max())
@essai("plan")
def _():
    compo(W, H); Q0 = np.array([(150, 80), (300, 80), (300, 190), (150, 190)], float); D = np.array([(3, 1), (2.4, 1.6), (1.8, .4), (3.2, .9)])
    def homo(Q):
        A = []; U = [(0, 0), (1, 0), (1, 1), (0, 1)]
        for (x, y), (u, v) in zip(Q, U): A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        return np.append(np.linalg.solve(np.array(A), np.array(U, float).ravel()), 1).reshape(3, 3)
    def peint(f):
        q = np.stack((xx + .5, yy + .5, np.ones_like(xx)), -1) @ homo(Q0 + D * f).T; u, v = q[..., 0] / q[..., 2], q[..., 1] / q[..., 2]; return np.where((u > 0) & (u < 1) & (v > 0) & (v < 1), lire(texture(8, 5), u, v), .25)
    o = video(film("plan", 20, peint)); f0 = o.ak_entree; sc.frame_set(f0); sc.ak_suivi.kind = "PLANE"; choisir(o); src = track.video(o); t = track.add(src, sc); q = Q0 / (W, H); c = q.mean(0); t.markers[0].co = c; track.shape(t.markers[0], q - c); t0 = time.time(); bpy.ops.nemo_kit.track("EXEC_DEFAULT"); print("temps", time.time() - t0)
    M = track.marks(t); e = max(np.linalg.norm((track.corners(m) * (W, H) - Q0 - D * (k - 1)), axis=1).max() for k, m in M.items()); ok("les quatre coins d'une surface", len(M) == 20 and e < 1, (len(M), round(e, 2)))
    c = cible("Écran"); choisir(o); sc.ak_suivi.target = c; bpy.ops.nemo_kit.track_do(do="PIN"); ok("effet Quatre coins posé avec ses clés", any(k == "pin" for _i, k, _o in fx.stack(c)) and len(T().curves_for(c, fx.path(1, "hgx"))[0].keyframe_points) == 20)
    p = rendu("incruste", f0 + 19); Q = Q0 + D * 19; m = Q.mean(0); inn = [m + (x - m) * .93 for x in Q]; out = [m + (x - m) * 1.08 for x in Q]; base = p(int(m[0]), int(m[1])); ok("elle couvre la surface, coin par coin", all(proche(p(int(x), int(y)), base, 6) for x, y in inn) and not any(proche(p(int(x), int(y)), base, 6) for x, y in out), (base, [p(int(x), int(y)) for x, y in inn], [p(int(x), int(y)) for x, y in out]))
@essai("auto")
def _():
    compo(W, H, (1, 0, 0)); r = np.random.default_rng(3); n = 45; k = np.cumsum(r.normal(0, 1, (n, 2)), 0); J = np.stack((4 * r.normal(0, 1, n), 4 * r.normal(0, 1, n), .012 * r.normal(0, 1, n), np.zeros(n)), 1); J[0] = 0; pan = np.stack((-1.5 * np.arange(n), np.zeros(n), np.zeros(n), np.zeros(n)), 1); big = texture(30, 9); bc = (W / 2, H / 2)
    B = [tm.join(J[f] + pan[f], bc) for f in range(n)]
    def peint(f):
        p = tm.go(np.linalg.inv(B[f]), np.stack((xx.ravel() + .5, yy.ravel() + .5), 1)).reshape(H, W, 2) + 150; a = lire(big, p[..., 0] / 1200, p[..., 1] / 1200)
        x = 60 + 7 * f; a[90:150, max(0, x):x + 50] = .9 * (((xx[90:150, max(0, x):x + 50] - x) // 10) % 2); return a      # quelque chose traverse l'image
    o = video(film("auto", n, peint)); f0 = o.ak_entree; sc.frame_set(f0); choisir(o); s = sc.ak_suivi; s.result, s.soft, s.crop = "STILL", 50, False; t0 = time.time(); bpy.ops.nemo_kit.track_do(do="AUTO"); print("temps", round(time.time() - t0, 2), len(track.points(track.video(o))), len(o.ak_clip.tracking.tracks))
    hh, good = track_poses.journey(o, sc); print("DBG accord", good, len(hh))
    for k in (2, 3, 10, 24, 25, 26, 45):
        M = [{q: track.local(o, m.co) for q, m in track.marks(t).items()} for t in o.ak_clip.tracking.tracks]; print("DBG", k, sum(k in m and k - 1 in m for m in M), np.round(tm.split(hh[k], (0, 0)), 3), np.round(tm.split(tm.join((*(J[k - 1] + pan[k - 1])[:2] / 100, J[k - 1][2], 0), (0, 0)), (0, 0)), 3))
    V = __import__("mathutils").Vector; ref = np.array([(100, 80), (380, 200), (240, 60)]); w = lambda: np.array([[np.array((exprs.matrix(o, f0 + f) @ V((*((tm.go(B[f], [p])[0] - bc) / 100), 0)))[:2]) * 100 for p in ref] for f in range(n)])
    q = w(); e = np.abs(q - q[0]).max(); ok("aucun mouvement : le décor ne bouge plus", e < 2, round(e, 2)); ok("aucun point visible", not track.points(track.video(o)))
    s.result, s.crop = "SMOOTH", True; bpy.ops.nemo_kit.track_do(do="AUTO"); q = w(); j = lambda q: np.abs(np.diff(q, 2, axis=0)).mean(); brut = np.array([[tm.go(B[f], [p])[0] for p in ref] for f in range(n)]); ok("fluide : dix fois moins de secousses", j(q) < j(brut) / 10, (round(j(q), 3), round(j(brut), 3))); ok("le panoramique reste", 40 < -(q[-1] - q[0])[0, 0] < 90, (q[-1] - q[0])[0]); P = [rendu(f"auto{f}", f0 + f) for f in (0, 20, 44)]; ok("pas de bord noir", all(max(p(x, y)[:3]) - min(p(x, y)[:3]) < 12 for p in P for x, y in ((1, 1), (W - 2, 1), (1, H - 2), (W - 2, H - 2))), [p(1, 1) for p in P])
    bpy.ops.nemo_kit.track_do(do="BACK"); ok("retirer remet tout", not T().curves_for(o, "location") and o.scale[0] == 1)
@essai("temps")
def _():
    compo(W, H); X = lambda k: 120 + 9 * k; o = video(film("temps", 24, lambda f: carre(tm.build(1 + 0j, (X(f), 120))))); f0 = o.ak_entree; o["ak_stretch"] = 200.0; remap.bind(o, sc); o.ak_sortie = f0 + 47; sc.frame_end = f0 + 49; sc.frame_set(f0)
    src, L = suivre(o, [(X(0) / W, 120 / H)]); c = cible(); choisir(o); sc.ak_suivi.target = c; sc.ak_suivi.rot = sc.ak_suivi.size = False; bpy.ops.nemo_kit.track_do(do="APPLY"); q = [pos(c, f0 + k)[0] * 100 + W / 2 for k in (0, 20, 40)]; ok("vidéo étirée à 200 % : le suivi tient compte du temps", all(abs(a - X(k // 2)) < .3 for a, k in zip(q, (0, 20, 40))), q)
print("FIN")
