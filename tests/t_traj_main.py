"""Trajectoire dessinée à la main : du geste aux clés, sans fenêtre."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
import json, math
import numpy as np
from bl_ext.user_default.nemo_kit import traj, traj_cles, traj_main as H, units
C, NK, T = bpy.context, bpy.ops.nemo_kit, units.T()
def calque(n=120):
    compo(1920, 1080); s = C.scene; s.frame_start, s.frame_end = 1, n
    NK.add_layer(kind="RECT"); return C.object
def vu(o, f): C.scene.frame_set(f); return np.array(o.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation[:2])
def geste(n=60, bruit=0.0):
    """Une boucle dessinée en ralentissant à la fin, prise 120 fois par seconde"""
    r = np.random.default_rng(3); t = np.arange(0, n / 25, 1 / 120); u = np.minimum(1, t / t[-1]); u = 1 - (1 - u) ** 2
    x, y = 6 * u, 2 * np.sin(u * 2 * np.pi)
    return np.stack([t, x, y], 1) + np.stack([0 * t, *(r.normal(0, bruit, (2, len(t))))], 1)
F = lambda o: sorted(round(k.co.x) for k in traj_cles.curves(o)[0].keyframe_points)
fps = lambda: C.scene.render.fps / C.scene.render.fps_base

o = calque(); S = geste(); P = H.per_frame(S, fps())
ok("une position par image, du premier au dernier instant", abs(len(P) - 1 - S[-1, 0] * fps()) <= 1 and np.allclose(P[0], S[0, 1:]) and np.allclose(P[-1], S[-1, 1:]), len(P))
n = H.write(o, 5, P, .04, 0); e = max(np.hypot(*(vu(o, 5 + i) - q)) for i, q in enumerate(P))
ok("peu de clés, et le calque passe où la main est passée, à la même image", n <= 8 and e < .05, (n, len(P), round(e, 4)))
ok("départ et arrivée exacts", np.hypot(*(vu(o, 5) - P[0])) < 1e-4 and np.hypot(*(vu(o, 5 + len(P) - 1) - P[-1])) < 1e-4)
v = [np.hypot(*(vu(o, 5 + i + 1) - vu(o, 5 + i))) for i in range(len(P) - 1)]; w = np.hypot(*np.diff(P, axis=0).T)
ok("le rythme est celui de la main", np.abs(np.array(v) - w).max() < .08, round(float(np.abs(np.array(v) - w).max()), 4))
a = [vu(o, f) for f in range(5, 5 + len(P))]; traj.adopt(o); b = [vu(o, f) for f in range(5, 5 + len(P))]; loin = lambda b, a: max(min(np.hypot(*(p - q)) for q in np.array([u + (v - u) * t for u, v in zip(a, a[1:]) for t in np.linspace(0, 1, 12)])) for p in b)
ok("mettre l'allure à part ne change pas le chemin", loin(b, a) < .04 and max(np.hypot(*(x - y)) for x, y in zip(a, b)) < .25, (round(loin(b, a), 4), round(max(np.hypot(*(x - y)) for x, y in zip(a, b)), 4)))

o = calque(); S = geste(bruit=.02); P = H.per_frame(S, fps()); K0 = len(H.fit(P, .04)[0]); K1 = len(H.fit(H.calm(P, 1.5), .04)[0]); K2 = len(H.fit(H.calm(P, 1.5), .15)[0])
ok("lisser et simplifier : de moins en moins de clés", K0 > K1 > K2 >= 2, (K0, K1, K2)); Q = H.calm(P, 3)
ok("lisser garde les deux bouts", np.hypot(*(Q[0] - P[0])) < .05 and np.hypot(*(Q[-1] - P[-1])) < .05)
n = H.write(o, 1, P, 0, 0); ok("à 0, une clé par image", n == len(P) == len(F(o)) and np.hypot(*(vu(o, 20) - P[19])) < 1e-4, n)

# des clés avant et après : elles restent, celles du geste laissent la place
o = calque(); o.location = (-5, 0, 0)
for f, x in ((1, -8), (30, 0), (110, 8)): o.location = (x, 0, 0); o.keyframe_insert("location", frame=f)
P = H.per_frame(geste(30), fps()); H.write(o, 20, P, .04, 0); f1 = 20 + len(P) - 1
ok("clés d'avant et d'après gardées, celle du milieu remplacée", F(o)[0] == 1 and F(o)[-1] == 110 and 30 not in F(o) or 30 in F(o) and abs(vu(o, 30)[0] - P[10][0]) < .05, F(o)); ok("et elles n'ont pas bougé", abs(vu(o, 1)[0] + 8) < 1e-3 and abs(vu(o, 110)[0] - 8) < 1e-3)
e = max(np.hypot(*(vu(o, 20 + i) - q)) for i, q in enumerate(P)); ok("le geste entre les deux", e < .05, round(e, 4))

# le même sur un chemin déjà courbe
o = calque()
for f, x, y in ((1, -8, 0), (40, -4, 3), (80, 4, 0), (110, 8, 2)): o.location = (x, y, 0); o.keyframe_insert("location", frame=f)
traj.adopt(o); traj.set_tangents(o, 40, (-1, 0), (1, 0)); traj.settle(o, True); q0 = [vu(o, f) for f in range(1, 38, 6)]
P = H.per_frame(geste(20), fps()) + [-4, 3]; H.write(o, 41, P, .04, 0); W = [vu(o, 41 + i) for i in range(len(P))]; e = max(np.hypot(*(x - y)) for x, y in zip(W, P))
ok("sur un chemin courbe : le geste est suivi", traj_cles.on(o) and loin(W, P) < .08 and e < .25, (round(loin(W, P), 4), round(e, 4), F(o))); d = max(np.hypot(*(vu(o, f) - q)) for f, q in zip(range(1, 38, 6), q0)); ok("et le reste du chemin ne bouge pas", d < .02, round(d, 4))

# la commande, rejouée avec d'autres réglages
o = calque(); S = geste(); said = json.dumps({"f": 10, "o": {o.name: [1, 1, 0]}, "s": S.tolist()})
NK.traj_hand(said=said, simple=4, calm=0); a = F(o); ok("la commande pose les clés depuis l'image du geste", a[0] == 10 and np.hypot(*(vu(o, 10) - [1, 1])) < 1e-3 and C.scene.frame_current == 10, a)
o.animation_data_clear(); NK.traj_hand(said=said, simple=4, calm=0, pace=50); b = F(o); ok("à 50 %, deux fois plus court", abs((b[-1] - 10) * 2 - (a[-1] - 10)) <= 2, (a, b))
p = calque_ = None; NK.add_layer(kind="RECT"); r = C.object; r.rotation_euler.z = math.radians(90); r.location = (2, 0, 0); C.view_layer.update(); o = bpy.data.objects[json.loads(said)["o"].copy().popitem()[0]]
o.parent = r; o.matrix_parent_inverse = r.matrix_world.inverted(); r.location = (4, 1, 0); r.rotation_euler.z = 0; C.view_layer.update(); w0 = o.parent.matrix_world @ o.matrix_parent_inverse
NK.traj_hand(said=said, simple=4, calm=0); d = vu(o, 30) - vu(o, 10); P = H.per_frame(S, fps()); ok("calque attaché à un parent tourné : le geste reste celui vu à l'écran", np.hypot(*(d - (P[20] - P[0]))) < .06, d)
o.hide_select = True; ok("calque verrouillé : refusé", bool(H.ready(o))); o.hide_select = False
import time; r = np.random.default_rng(1); L = [np.cumsum(np.convolve(r.normal(0, .3, 770), np.ones(21) / 21, "valid")) for _i in (0, 1)]; t = time.time(); K = H.fit(np.stack(L, 1), .04)[0]; ok("trente secondes de geste : moins de deux secondes de calcul", time.time() - t < 2, (len(K), round(time.time() - t, 2)))
print("FIN")
