"""Du suivi de caméra à la compo. Dans une compo, les calques 2D ne suivent pas la caméra : c'est donc le décor retrouvé qui bouge devant une caméra immobile, porté par un objet nul, « le monde ».
La vidéo et les titres 2D restent en place, et tout calque 3D accroché au monde tient dans l'image. Rien que des clés et des parents de Blender : le projet se lit sans Nemo Kit."""
import bpy
import numpy as np
from mathutils import Matrix, Vector
from . import camera_math as cm
from .camera_solve import Echec, clip_of
from .comp import comp_camera, place_camera, size_units
from .empile import add_layer
from .layers import set_3d
from .reperes import T
from .track_points import frame, marks, table

POINTS = "ak_cam_points"                                # sur le monde : les points du décor, dans son repère. Gardés là, ils survivent à une analyse arrêtée en route
PLAN = "ak_cam_plan"                                    # sur le monde : première et dernière image du plan suivi


def monde(src):
    """L'objet nul qui porte le décor de cette vidéo, ou None"""
    o = src.ak_cam_monde if src else None
    return o if o and POINTS in o and o.name in bpy.context.scene.objects else None


def mondes(scene):
    """[(vidéo, monde)] des caméras retrouvées dans cette compo"""
    return [(o, m) for o in scene.objects for m in [getattr(o, "ak_cam_monde", None)] if m and POINTS in m and m.name in scene.objects]


def largeur(scene, src):
    """Largeur de la vidéo dans la compo. Le calcul suppose une vidéo centrée, droite et immobile : sinon, on le dit"""
    lo, hi = frame(src)
    was, seen = scene.frame_current, []
    a, b = scene.frame_start, scene.frame_end
    try:
        for f in (a, (a + b) // 2, b):
            scene.frame_set(f)
            m = src.matrix_world
            seen.append([*(m @ Vector((*lo, 0)))[:2], *(m @ Vector((*hi, 0)))[:2]])
    finally:
        scene.frame_set(was)
    S = np.array(seen)
    x0, y0, x1, y1 = S[0]
    k = (x1 - x0) / max(hi[0] - lo[0], 1e-9), (y1 - y0) / max(hi[1] - lo[1], 1e-9)
    if np.ptp(S, axis=0).max() > 1e-3 or max(abs(x0 + x1), abs(y0 + y1)) > .02 * (x1 - x0) or abs(k[0] - k[1]) > 1e-3 * abs(k[0]) or k[0] <= 0:
        raise Echec("Laisser d'abord la vidéo au centre, sans rotation, sans clés et sans stabilisation : le suivi de caméra lit l'image entière")
    return float(x1 - x0)


def camera_libre(scene):
    """Le suivi règle la caméra de la compo : celle que quelqu'un a animée ou placée ne lui appartient pas"""
    c = comp_camera(scene)
    if c and (c.animation_data and (c.animation_data.action or c.animation_data.drivers) or c.data.animation_data and c.data.animation_data.action):
        raise Echec("La caméra de cette compo a déjà des clés. Les retirer, ou suivre la vidéo dans une autre compo")
    if c and c.data.type != "ORTHO" and not _de_face(scene, c):
        raise Echec("La caméra 3D de cette compo a été placée à la main. La supprimer, ou suivre la vidéo dans une autre compo")


def _de_face(scene, c):
    """La caméra cadre-t-elle encore juste la compo, de face ? C'est ainsi que la posent la compo et le suivi"""
    d, loin = c.data, max(size_units(scene)) * c.data.lens / c.data.sensor_width
    libre = c.parent is None and not c.constraints and d.type == "PERSP" and not d.shift_x and not d.shift_y
    return libre and (c.matrix_basis.to_quaternion().angle < 1e-4) and (c.matrix_basis.translation - Vector((0, 0, loin))).length < 1e-3 * loin


def pose(context, src, K, ici):
    """Construit la caméra et le monde d'après le calcul. K : images de la vidéo suivies ; ici : celle qu'on regarde. Rend le monde"""
    s, clip = context.scene, clip_of(src)
    camera_libre(s)
    large = largeur(s, src)
    cam, ob = clip.tracking.camera, clip.tracking.objects[0]
    D = cam.focal_length_pixels / clip.size[0] * large  # à cette distance, la vidéo remplit juste ce que voit l'objectif
    R = {}
    for q in ob.reconstruction.cameras:
        m = np.array(q.matrix)
        R[q.frame] = m[:3, :3] / np.cbrt(np.linalg.det(m[:3, :3])), m[:3, 3]
    tab = {f: k for f, k in table(src, s).items() if k in R and k in set(K)}
    B = [(np.array(t.bundle), marks(t)) for t in clip.tracking.tracks if t.has_bundle]
    if not tab or len(B) < 8:
        raise Echec("La caméra bouge trop peu, ou l'image change trop : rien à calculer sur ce plan")
    if min(abs(q - ici) for q in tab.values()) > 5:     # la tête de lecture resterait hors de ce qui a été retrouvé
        raise Echec("La caméra ne se retrouve que sur une partie du plan : choisir un moment où le décor se voit bien, puis relancer")
    X = np.array([b for b, _m in B])
    Z = np.concatenate([[-((x - R[k][1]) @ R[k][0][:, 2]) for x, m in B if k in m] for k in sorted(set(tab.values()))[::3]])
    Z = Z[Z > 0]
    if not len(Z):
        raise Echec("Le calcul ne tombe pas juste sur ce plan : trop de choses bougent, ou l'image est trop floue")
    k = .92 * D / np.percentile(Z, 97)                  # tout le décor tient devant la vidéo : ce qu'on y pose passe devant elle
    r0, c0 = R[min(R, key=lambda q: abs(q - ici))]
    loc = (X - c0) @ r0
    devant = loc[:, 2] < 0
    au_centre = np.linalg.norm(loc[:, :2] / np.minimum(loc[:, 2:], -1e-6), axis=1)
    o = X[np.argsort(np.where(devant, au_centre, 1e9))[:7]]
    o = np.median(o, 0)

    c = place_camera(s, "3D")
    d = c.data
    c.location, c.rotation_euler = (0, 0, D), (0, 0, 0)
    d.type, d.sensor_fit, d.sensor_width, d.lens, d.shift_x, d.shift_y = "PERSP", "AUTO", 36.0, D / max(size_units(s)) * 36, 0, 0
    d.clip_start = min(.5, max(.01, .3 * k * float(np.percentile(Z, 1))))

    m = monde(src)
    if m is None:
        actif = context.view_layer.objects.active
        m = add_layer(context, bpy.data.objects.new("Monde 3D · " + src.name, None))
        T().pick(context, [actif] if actif else [])
        src.ak_cam_monde = m
    m.animation_data_clear()
    m.empty_display_type, m.empty_display_size = "PLAIN_AXES", D * .03
    set_3d(s, [m], True)
    m.rotation_mode, m.scale = "XYZ", (1, 1, 1)
    m[POINTS] = [float(v) for v in (k * (X - o) @ r0).ravel()]
    m[PLAN] = [min(tab), max(tab)]
    e = None
    for f, n in sorted(tab.items()):
        r, t = R[n]
        e = Matrix((r.T @ r0).tolist()).to_euler("XYZ", *([e] if e else []))
        m.rotation_euler, m.location = e, k * r.T @ (o - t) + np.array((0, 0, D))
        m.keyframe_insert("rotation_euler", frame=f)
        m.keyframe_insert("location", frame=f)
    for fc in T().curves_of(m):
        for q in fc.keyframe_points:
            q.interpolation = "LINEAR"
        fc.update()
    s.frame_set(s.frame_current)
    return m


# ---------------------------------------------------------------- les points du décor, et ce qu'il y a sous un clic
def nuage(m):
    """Les points retrouvés, dans le repère du monde"""
    return np.array(m[POINTS], float).reshape(-1, 3)


def vise(scene, m, X, uv, a_plat=True):
    """L'endroit du décor sous ce point de la compo. uv : place dans la compo, en unités, depuis son centre. Rend (matrice dans la compo, agrandissement), ou None.
    a_plat : couché sur la surface ; sinon, face à la caméra"""
    if len(X) < 3:
        return None
    D = scene.camera.matrix_world.translation.z
    W = np.array(m.matrix_world)
    P = X @ W[:3, :3].T + W[:3, 3]
    prof = D - P[:, 2]
    P, prof = P[prof > 1e-3], prof[prof > 1e-3]
    if len(P) < 3:
        return None
    ecran = P[:, :2] * (D / prof)[:, None]
    d = np.linalg.norm(ecran - uv, axis=1)
    i = np.argsort(d)[:9]
    if d[i[0]] > .25 * max(size_units(scene)):
        return None
    i = i[(prof[i] > .7 * prof[i[0]]) & (prof[i] < 1.4 * prof[i[0]])]      # le mur derrière le poteau n'est pas le poteau
    rayon = np.array((*uv, -D)) / D                     # avance d'une unité en profondeur
    oeil, z, rot = np.array((0, 0, D)), float(np.median(prof[i])), np.eye(3)
    c, n, tient = cm.plan(P[i])
    face = abs(n @ rayon) / np.linalg.norm(rayon)
    if tient and face > .12:                            # rasante, la surface partirait à l'infini
        q = float((c - oeil) @ n / (rayon @ n))
        if .5 * z < q < 2 * z:
            z = q
            if a_plat:
                rot = cm.repere(n, -rayon, (0, 1, 0))
    M = Matrix(rot.tolist()).to_4x4()
    M.translation = oeil + rayon * z
    return M, z / D


def accroche(context, o, m, M, k, neuf=True):
    """Pose un calque à cet endroit du décor : il y reste. neuf : il ne dure que le temps du plan suivi"""
    s = context.scene
    set_3d(s, [o], True)
    T().attach(o, m)
    context.view_layer.update()
    if any(fc.data_path in ("location", "scale", "rotation_euler", "rotation_quaternion") for fc in T().curves_of(o)):      # ses clés rejoueraient leur place : tout son mouvement va sur le décor
        o.matrix_parent_inverse = m.matrix_world.inverted_safe() @ M @ Matrix.Scale(k, 4) @ o.matrix_basis.inverted_safe()
    else:
        o.matrix_world = M @ Matrix.Scale(k, 4)
    if neuf and m.get(PLAN):
        T().give_span(o, s)
        T().set_span(o, *(int(v) for v in m[PLAN]))
    context.view_layer.update()
