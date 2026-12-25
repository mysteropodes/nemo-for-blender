"""Le suivi de caméra à l'écran : avancement, points, pose d'un texte d'un clic. Vraie fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import camera_monde, camera_vue, comp, footage
import numpy as np
F = os.path.join(os.path.dirname(OUT), "cam_film")
def film():
    """Un sol et un mur tachetés, la caméra glisse"""
    import bpy; os.makedirs(F, exist_ok=True); W_, H_, N = 640, 360, 40
    if os.path.exists(F + "/c_040.png"): return
    r = np.random.default_rng(5); t = r.random((512, 512))
    for k in (1, 1, 2):
        for a in (0, 1): t = (np.roll(t, k, a) + t + np.roll(t, -k, a)) / 3
    t = np.clip((t - t.mean()) / t.std() * .16 + .45, 0, 1); yy, xx = np.mgrid[0:H_, 0:W_]; D = np.stack([(xx + .5 - W_ / 2) / 620, (yy + .5 - H_ / 2) / 620, -np.ones((H_, W_))], -1)
    def lire(u, v): i, j = np.floor(u * 40).astype(int), np.floor(v * 40).astype(int); a, b = u * 40 - i, v * 40 - j; g = lambda x, y: t[y % 512, x % 512]; return g(i, j) * (1 - a) * (1 - b) + g(i + 1, j) * a * (1 - b) + g(i, j + 1) * (1 - a) * b + g(i + 1, j + 1) * a * b
    for f in range(N):
        k = f / (N - 1); p = np.array((-1.1 + 2.2 * k, .1, -.5 * k)); bas = D[..., 1] < -1e-4; zs = np.where(bas, (-1.3 - p[1]) / np.where(bas, D[..., 1], 1), 1e9); zm = 9 + p[2]; z = np.minimum(zs, zm); X = p + D * z[..., None]; im = np.where(zs < zm, lire(X[..., 0], X[..., 2]), lire(X[..., 0] * .8 + 3, X[..., 1] * .8) * .7)
        o = np.ones((H_, W_, 4), np.float32); o[..., :3] = im[..., None]; g = bpy.data.images.new("t", W_, H_); g.pixels.foreach_set(o.ravel()); g.filepath_raw = f"{F}/c_{f + 1:03d}.png"; g.file_format = "PNG"; g.save(); bpy.data.images.remove(g)
def debut():
    film(); S().frame_end = S().frame_start + 39; S().render.resolution_x, S().render.resolution_y = 640, 360
    with vue(): R["o"] = footage.add_image(bpy.context, F + "/c_001.png", True).name
    T.pick(bpy.context, [O(R["o"])]); S().frame_set(S().frame_start + 20)
pose_vraie, R["modal"] = camera_monde.pose, []
def pose_vue(*a):
    R["modal"].append([m.bl_idname for w in bpy.context.window_manager.windows for m in w.modal_operators]); return pose_vraie(*a)
camera_monde.pose = pose_vue
def lance_suivi():
    with vue(): R["r"] = bpy.ops.nemo_kit.track_camera("INVOKE_DEFAULT")
def pose(k):
    def f():
        with vue(): bpy.ops.nemo_kit.camera_pose("INVOKE_DEFAULT", kind=k)
    return f
def au(u, v):
    r = G("VIEW_3D", "WINDOW")
    with vue(): x0, y0, x1, y1 = comp.frame(bpy.context)[:4]
    return r.x + x0 + (x1 - x0) * u, r.y + y0 + (y1 - y0) * v
def volet():
    r = next((x for x in W().screen.areas if x.type == "VIEW_3D"), None); return r
nb = lambda: len(S().objects)
Q = [esc, rien, debut, rien, rien, rien, lance_suivi, quand(lambda: camera_vue._etat.get("part", 1) > .1), shot("suivi_cours"), quand(lambda: not camera_vue._etat, max=150), rien, rien, lambda: ok("un clic suffit : monde posé", O(R["o"]).ak_cam_monde is not None, R["r"]), lambda: ok("les clés s'écrivent une fois l'analyse finie", len(R["modal"]) == 1 and not any("track_camera" in n for n in R["modal"][0]), R["modal"]), lambda: bpy.ops.nemo_kit.show_track(), rien, rien, shot("suivi_points"),
     lambda: R.update(n=nb()), pose("SOLID"), rien, lambda: ev(*au(.72, .1)), rien, lambda: ev(*au(.7, .1)), rien, rien, lambda: ok("la cible se couche sur le sol", camera_vue._cible.get("M") is not None and abs(np.array(camera_vue._cible["M"])[1, 2]) > .8, camera_vue._cible.get("M")), shot("suivi_cible"),
     lambda: ev(*au(.7, .1), "LEFTMOUSE", "PRESS"), lambda: ev(*au(.7, .1), "LEFTMOUSE", "RELEASE"), rien, rien, lambda: ok("un solide posé, accroché au monde", nb() == R["n"] + 1 and bpy.context.view_layer.objects.active.parent == O(R["o"]).ak_cam_monde), rien, shot("suivi_solide"),
     lambda: S().frame_set(S().frame_start + 2), rien, rien, shot("suivi_solide_debut"), lambda: R.update(n=nb()), pose("TEXT"), rien, lambda: ev(*au(.4, .7)), rien, esc, rien, lambda: ok("Échap renonce", nb() == R["n"] and not camera_vue._cible),
     lambda: T.pick(bpy.context, [O(R["o"])]), lance_suivi, rien, rien, esc, rien, rien, lambda: ok("Échap arrête l'analyse, l'ancien suivi reste", not camera_vue._etat and O(R["o"]).ak_cam_monde is not None and len(camera_vue._nuage(O(R["o"]).ak_cam_monde)) > 20)]
deroule(Q)
