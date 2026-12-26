"""Détourer le sujet : un disque qui traverse l'image est suivi, son masque devient un cache, Échap ne laisse rien. Avec AK_SAM (python:modèle), le même essai passe par SAM 2. Hors du Mac, une doublure (faux_sam2) tient la place du modèle : tout le chemin s'essaie, pas la qualité du détourage"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import footage, roto_auto as r, roto_moteur, track_points

D, N = os.path.join(os.environ["AK_OUT"], "suite"), 12
centre = lambda i: (200 + 20 * i, 140)                  # plus bas que le milieu : une image retournée se verrait


def doublure():
    """Le Python livré avec Blender, et un faux modèle. Sous Windows, son dossier contient aussi python3….dll : seul le .exe se lance"""
    import glob, json, shutil
    L = [q for m in (("bin/python.exe", "python.exe") if os.name == "nt" else ("bin/python3*",)) for q in sorted(glob.glob(os.path.join(sys.prefix, *m.split("/")))) if os.path.isfile(q) and "config" not in q] or [shutil.which("python3")]
    m = os.path.join(os.environ["AK_OUT"], "sam2.1_hiera_tiny.pt"); open(m, "w").close()
    os.environ["PYTHONPATH"] = os.path.join(os.environ["R"], "tests", "faux_sam2"); os.environ["FAUX_SAM2"] = json.dumps({"w": 640, "h": 360, "r": 80, "centres": [(centre(i)[0], 360 - centre(i)[1]) for i in range(1, N + 1)]})
    print("A PART le vrai modèle SAM 2 | absent ici : une doublure tient sa place", flush=True); return L[0], m


def sans_modele():
    """Ni Mac récent, ni SAM 2 : un message, et rien d'autre"""
    if roto_moteur.machine.MAC: return
    p = bpy.context.preferences.addons["bl_ext.user_default.nemo_kit"].preferences; avant, p.roto_python = p.roto_python, OUT + "/absent"
    T.pick(bpy.context, [R["o"]]); n = len(S().objects)
    with vue(): q = bpy.ops.nemo_kit.roto_auto("INVOKE_DEFAULT")
    ok("sans modèle : un message clair, rien ne change", q == {"CANCELLED"} and "SAM 2" in roto_moteur.pret() and not r._etat and len(S().objects) == n, (q, roto_moteur.pret())); p.roto_python = avant


def panne():
    """Le programme s'arrête en route : on le dit, et il ne reste rien"""
    if roto_moteur.machine.MAC or os.environ.get("AK_SAM"): return []
    os.environ["FAUX_SAM2"] = "panne"
    return [lance, prets, rien, *clique, quand(lambda: not r._etat), rien, rien, lambda: ok("SAM 2 mal installé : l'outil se ferme, sans fichier ni calque", not r._etat and len(dossiers()) == R["d"] and len(R["o"].ak_mattes) == 1, (len(dossiers()), R["d"]))]


def suite():
    p = bpy.context.preferences.addons["bl_ext.user_default.nemo_kit"].preferences
    if os.environ.get("AK_SAM"):
        p.roto_python, p.roto_modele = os.environ["AK_SAM"].split(":")
    elif roto_moteur.pret():
        p.roto_python, p.roto_modele = doublure()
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
vrai_pas = r.AK_OT_roto_auto.pas


def pas(self, context, event):
    """Ce que l'outil aurait dit à l'utilisateur, pour que l'échec s'explique"""
    try:
        return vrai_pas(self, context, event)
    except Exception as e:
        R["dit"] = repr(e)
        raise


r.AK_OT_roto_auto.pas = pas


def pose(*a):
    R["modal"].append([m.bl_idname for w in bpy.context.window_manager.windows for m in w.modal_operators])
    return vraie(*a)


r.pose = pose
dossiers = lambda: [d for d in os.listdir(r.rangement.dossier("detourages")) if d.startswith("s_001")]


def fini():
    o = R["o"]
    ok("le masque est le cache de la vidéo", len(o.ak_mattes) == 1 and o.ak_mattes[0].obj.parent == o, (R.get("dit"), roto_moteur.choisi()))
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
if roto_moteur.machine.MAC and not os.environ.get("AK_SAM") and roto_moteur.pret():
    deroule([lambda: print("A PART", roto_moteur.pret())])
else:
    deroule([esc, rien, suite, rien, sans_modele, rien, lance, prets, rien, *clique, quand(lambda: not r._etat), rien, rien, fini, lance, prets, rien, *clique, esc, rien, rien, arrete, geste(panne)])
