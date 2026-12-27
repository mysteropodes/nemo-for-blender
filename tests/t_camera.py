"""Suivi de caméra 3D d'un clic, sur une scène dont la caméra est connue : le monde retrouvé doit retomber sur l'image, un calque posé doit y rester."""
import sys, os, json; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import camera_math as cm, camera_monde, camera_solve, footage, track_points, units
C, T = bpy.context, units.T(); W, H, N = 640, 360, 40; F = 620.0
def film(d):
    """Un sol et un mur texturés, vus d'une caméra qui glisse ; un carré les traverse"""
    os.makedirs(d, exist_ok=True); r = np.random.default_rng(5); t = r.random((512, 512))
    for k in (1, 1, 2):
        for a in (0, 1): t = (np.roll(t, k, a) + t + np.roll(t, -k, a)) / 3
    t = np.clip((t - t.mean()) / t.std() * .22 + .5, 0, 1); yy, xx = np.mgrid[0:H, 0:W]; D = np.stack([(xx + .5 - W / 2) / F, (yy + .5 - H / 2) / F, -np.ones((H, W))], -1); vrai = []
    def lire(u, v):
        u, v = u * 40, v * 40; i, j = np.floor(u).astype(int), np.floor(v).astype(int); a, b = u - i, v - j; g = lambda x, y: t[y % 512, x % 512]
        return g(i, j) * (1 - a) * (1 - b) + g(i + 1, j) * a * (1 - b) + g(i, j + 1) * (1 - a) * b + g(i + 1, j + 1) * a * b
    for f in range(N):
        k = f / (N - 1); p = np.array((-1.1 + 2.2 * k, .15 * np.sin(4 * k), -.5 * k)); a = .10 - .20 * k; R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]]); q = D @ R.T
        zs = np.where(q[..., 1] < -1e-4, (-1.3 - p[1]) / np.where(q[..., 1] < -1e-4, q[..., 1], 1), 1e9); zm = (-9 - p[2]) / q[..., 2]; zb = (-5 - p[2]) / q[..., 2]; bx, by = p[0] + q[..., 0] * zb, p[1] + q[..., 1] * zb
        sol = zs < zm; z = np.where(sol, zs, zm); X = p + q * z[..., None]; im = np.where(sol, lire(X[..., 0], X[..., 2]), lire(X[..., 0] * .8 + 3, X[..., 1] * .8)); boite = (abs(bx) < .7) & (by > -1.3) & (by < .2) & (zb < z); im = np.where(boite, lire(bx * 1.3, by * 1.3 + 7), im)
        cx = 60 + 12 * f; im[150:200, cx:cx + 50] = lire((xx[150:200, cx:cx + 50] - cx) / 40 + 11, yy[150:200, cx:cx + 50] / 40); vrai.append((R, p))
        o = np.ones((H, W, 4), np.float32); o[..., :3] = im[..., None]; g = bpy.data.images.new("t", W, H); g.pixels.foreach_set(o.ravel()); g.filepath_raw = f"{d}/c_{f + 1:03d}.png"; g.file_format = "PNG"; g.save(); bpy.data.images.remove(g)
    return d + "/c_001.png", vrai
compo(W, H); sc.frame_end = sc.frame_start + N - 1; p, vrai = film(os.path.join(OUT, "cam")); sc.frame_set(sc.frame_start); o = footage.add_image(C, p, True); T.pick(C, [o]); avant = o.matrix_world.copy(); sc.frame_set(sc.frame_start + N // 2)
r = bpy.ops.nemo_kit.track_camera("EXEC_DEFAULT"); m = o.ak_cam_monde; ok("caméra retrouvée", r == {"FINISHED"} and m is not None, r)
f = track_points.clip_of; c = o.ak_clip3d; e = c.tracking.objects[0].reconstruction.average_error; ok("erreur sous un demi-pixel", e < .5, round(e, 3)); foc = c.tracking.camera.focal_length_pixels; ok("objectif à 5 % près", abs(foc / F - 1) < .05, round(foc))
ok("la vidéo n'a pas bougé", max(abs(a - b) for u, v in zip(avant[:2], o.matrix_world[:2]) for a, b in zip(u, v)) < 1e-5); ok("tout le plan a ses clés", list(m[camera_monde.PLAN]) == [sc.frame_start, sc.frame_end], list(m[camera_monde.PLAN]))
from bpy_extras.object_utils import world_to_camera_view as vu
X = camera_monde.nuage(m); tr = [t for t in c.tracking.tracks if t.has_bundle]; pire = []
for k in range(0, N, 6):
    sc.frame_set(sc.frame_start + k); C.view_layer.update()
    for t, x in zip(tr, X):
        q = next((q for q in t.markers if q.frame == k + 1 and not q.mute), None)
        if q: v = vu(sc, sc.camera, m.matrix_world @ __import__("mathutils").Vector(x)); pire.append(np.hypot((v.x - q.co[0]) * W, (v.y - q.co[1]) * H))
ok("les points du monde tombent sur l'image, à toutes les images", np.percentile(pire, 95) < 1.2 and len(pire) > 100, (round(float(np.percentile(pire, 95)), 2), len(pire)))
sc.frame_set(sc.frame_start + N // 2); C.view_layer.update(); L = {}
for nom, uv in (("mur", (-1.6, 1.2)), ("sol", (1.8, -1.3))): L[nom] = camera_monde.vise(sc, m, X, np.array(uv))
def reel(uv, k):                                         # où ce pixel touche vraiment le décor
    R, q = vrai[k]; d = R @ np.array((uv[0] * 100 / F, uv[1] * 100 / F, -1)); s = (-1.3 - q[1]) / d[1] if d[1] < 0 else 1e9; return q + d * min(s, (-9 - q[2]) / d[2])
for nom, uv in (("mur", (-1.6, 1.2)), ("sol", (1.8, -1.3))):
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="NULL"); n = C.object; n.name = nom; camera_monde.accroche(C, n, m, *L[nom]); P, d = reel(np.array(uv), N // 2), []
    for k in range(0, N, 5):
        sc.frame_set(sc.frame_start + k); C.view_layer.update(); v = vu(sc, sc.camera, n.matrix_world.translation); R, q = vrai[k]; s = R.T @ (P - q); d.append(np.hypot(v.x * W - (W / 2 - s[0] / s[2] * F), v.y * H - (H / 2 - s[1] / s[2] * F)))
    ok(f"posé sur le {nom}, il y reste", max(d) < 3, np.round(d, 2)); sc.frame_set(sc.frame_start + N // 2); C.view_layer.update()
z = [np.array(L[k][0])[:3, 2] for k in ("mur", "sol")]; ok("couché sur la surface : mur et sol sont à angle droit", abs(z[0] @ z[1]) < .12, np.round(z, 2))
o.location.x = 1; C.view_layer.update(); T.pick(C, [o]); r = None
try: r = bpy.ops.nemo_kit.track_camera("EXEC_DEFAULT")
except RuntimeError: r = {"CANCELLED"}
ok("vidéo décalée : refus expliqué", r == {"CANCELLED"} and o.ak_cam_monde == m); o.location.x = 0
bpy.ops.nemo_kit.camera_oublie(); ok("retiré : plus de monde, les calques restent", o.ak_cam_monde is None and "sol" in bpy.data.objects and bpy.data.objects["sol"].parent is None)
# une caméra 3D placée à la main, même sans clés, n'est pas à nous
from bl_ext.user_default.nemo_kit import comp
def suivre():
    T.pick(C, [o]); C.view_layer.update()
    try: return bpy.ops.nemo_kit.track_camera("EXEC_DEFAULT")
    except RuntimeError: return {"CANCELLED"}
cam = comp.comp_camera(sc); cam.location, cam.rotation_euler, cam.data.lens = (1, .5, 7), (.1, .2, 0), 35; etat = lambda: [round(v, 5) for v in (*cam.location, *cam.rotation_euler, cam.data.lens)]; avant = etat(); r = suivre()
ok("caméra placée à la main : gardée telle quelle", r == {"CANCELLED"} and etat() == avant and o.ak_cam_monde is None, (r, etat()))
bpy.data.objects.remove(cam); r = suivre(); ok("caméra supprimée : le suivi repart", r == {"FINISHED"} and o.ak_cam_monde is not None, r)
r = suivre(); ok("refaire un suivi reste possible : la caméra est encore la nôtre", r == {"FINISHED"}, r)
# une petite vidéo agrandie pour remplir une grande compo : ni la compo, ni son cadre ne changent
def cadre(o): C.view_layer.update(); P = [vu(sc, sc.camera, o.matrix_world @ v.co) for v in o.data.vertices]; return min(q.x for q in P), max(q.x for q in P), min(q.y for q in P), max(q.y for q in P)
compo(1920, 1080); sc.frame_end = sc.frame_start + N - 1; sc.frame_set(sc.frame_start); o = footage.add_image(C, p, True); o.scale = (3, 3, 1); avant = cadre(o); sc.frame_set(sc.frame_start + N // 2); r = suivre(); apres = cadre(o)
ok("vidéo agrandie : la compo garde sa taille", r == {"FINISHED"} and (sc.render.resolution_x, sc.render.resolution_y) == (1920, 1080), (r, sc.render.resolution_x, sc.render.resolution_y))
ok("vidéo agrandie : même cadrage après le suivi", max(abs(a - b) for a, b in zip(avant, apres)) < 2e-3 and tuple(o.scale) == (3, 3, 1), (avant, apres))
