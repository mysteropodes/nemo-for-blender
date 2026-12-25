"""Détourer le sujet : un disque qui traverse l'image est suivi, son masque devient un cache, Échap ne laisse rien. Avec AK_SAM (python:modèle), le même essai passe par SAM 2"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import footage, roto_auto as r, roto_moteur, track_points

D, N = os.path.join(os.environ["AK_OUT"], "suite"), 12
centre = lambda i: (200 + 20 * i, 180)


def suite():
    if os.environ.get("AK_SAM"):
        p = bpy.context.preferences.addons["bl_ext.user_default.nemo_kit"].preferences
        p.roto_python, p.roto_modele = os.environ["AK_SAM"].split(":")
    os.makedirs(D, exist_ok=True)
    Y, X = np.mgrid[0:360, 0:640]
    g = bpy.data.images.new("g", 640, 360)
    for i in range(1, N + 1):
        a = np.ones((360, 640, 4), np.float32)
        a[..., :3] = (.75 + .1 * Y / 360)[..., None]
        x, y = centre(i)
        d = np.hypot(X - x, Y - y)
        a[d < 80, :3] = np.stack([.8 - d / 200, .15 + d / 400, .1 + 0 * d], -1)[d < 80]
        g.pixels.foreach_set(a.ravel())
        g.filepath_raw, g.file_format = os.path.join(D, f"s_{i:03d}.png"), "PNG"
        g.save()
    bpy.data.images.remove(g)
    with vue():
        R["o"] = footage.add_image(bpy.context, os.path.join(D, "s_001.png"), True)
    S().frame_set(S().frame_start + 5)


def lance():
    T.pick(bpy.context, [R["o"]])
    with vue():
        ok("la commande part", bpy.ops.nemo_kit.roto_auto("INVOKE_DEFAULT") == {"RUNNING_MODAL"})


def vise(v):
    def f():
        o, k = R["o"], track_points.here(R["o"], S())
        x, y = centre(k)
        p = track_points.local(o, (x / 640, y / 360))
        g = G("VIEW_3D", "WINDOW")
        q = location_3d_to_region_2d(g, A("VIEW_3D").spaces.active.region_3d, o.matrix_world @ Vector((p[0], p[1], 0)))
        ev(g.x + q.x, g.y + q.y, *v)
    return f


vraie, R["modal"] = r.pose, []


def pose(*a):
    R["modal"].append([m.bl_idname for w in bpy.context.window_manager.windows for m in w.modal_operators])
    return vraie(*a)


r.pose = pose
dossiers = lambda: [d for d in os.listdir(r.rangement.dossier("detourages")) if d.startswith("s_001")]


def fini():
    o = R["o"]
    ok("le masque est le cache de la vidéo", len(o.ak_mattes) == 1 and o.ak_mattes[0].obj.parent == o)
    x = o.ak_mattes[0].obj
    p = os.path.dirname(bpy.path.abspath(r.image_node(x).image.filepath))
    ok("un masque par image", len(os.listdir(p)) == N, os.listdir(p))
    faux = []
    for i in range(1, N + 1):
        m = roto_moteur.relit(os.path.join(p, f"m_{i:05d}.png"))
        Y, X = np.nonzero(m > .5)
        if not len(X) or abs(X.mean() - centre(i)[0]) > 6 or abs(Y.mean() - centre(i)[1]) > 6 or abs(len(X) / (np.pi * 80 ** 2) - 1) > .1:
            faux.append((i, len(X), X.mean() if len(X) else None))
    ok("le masque suit le sujet, dans son contour", not faux, faux)
    ok("la compo change une fois l'outil fermé", len(R["modal"]) == 1 and not any("roto_auto" in n for n in R["modal"][0]), R["modal"])
    R["d"] = len(dossiers())


def arrete():
    ok("Échap : rien de plus, ni fichier, ni calque", not r._etat and len(dossiers()) == R["d"] and len(R["o"].ak_mattes) == 1, (len(dossiers()), R["d"]))
    G_ = [np.zeros((40, 40)) for _ in range(3)]
    G_[0][:20], G_[1][20:], G_[2][:12] = 1, 1, 1
    ok("un sujet se retrouve d'une image à l'autre", roto_moteur.garde(G_, G_[0]) == [0, 2])


prets = quand(lambda: r._etat.get("M") is not None or not r._etat)
clique = [vise(("MOUSEMOVE", "NOTHING")), rien, vise(("LEFTMOUSE", "PRESS")), vise(("LEFTMOUSE", "RELEASE"))]
if not os.environ.get("AK_SAM") and roto_moteur.pret():
    deroule([lambda: print("A PART", roto_moteur.pret())])
else:
    deroule([esc, rien, suite, rien, lance, prets, rien, *clique, quand(lambda: not r._etat), rien, rien, fini, lance, prets, rien, *clique, esc, rien, rien, arrete])
