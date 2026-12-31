"""Ce qui est déjà tracé ne bouge plus : pour chaque brosse, le même geste arrêté à plusieurs moments, puis fini. Seul le bout, sous la main, attend la suite"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import types, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, brosse_texture as tx, brosse_trait as bt, brosses as br, paint, strokes2d, traits_pose as tp
from bl_ext.user_default.nemo_kit.comp import PX
br.choix.name, br.choix.now, br.FILE = f"essai_brosses_{os.getpid()}.json", None, f"essai_mes_brosses_{os.getpid()}.json"      # un essai lancé à côté lit les vraies : il ne doit pas prendre notre brosse
R, N = 7, 900; u = np.linspace(0, 1, N); rng = np.random.default_rng(2)
P = np.c_[60 + 2600 * u, 400 + 150 * np.sin(u * 40) + 60 * np.sin(u * 97)] + rng.normal(0, .8, (N, 2)); F = .35 + .6 * np.sin(u * 23) ** 2; T = np.cumsum(.004 + .02 * np.sin(u * 31) ** 2)


def pose(b, n):
    """Le trait de n points de souris → tous ses points : (x, y, rayon, opacité), et la place de sa texture"""
    q = bt.calme(P[:n]); L = bt.habille(q, F[:n], bt.vitesses(q, T[:n], R), R, 1, b, 5)
    return L, tx.poses([x[:2] for x in L], b, .25, 5, 1, bt.grosseur(b, R)) if b["image"] else None


def bouge(b, a, z):
    """Ce qui change entre le trait arrêté à a et le trait arrêté à z, loin du bout : (déplacement, rayon, opacité, texture)"""
    (A, ta), (Z, tz) = pose(b, a), pose(b, z); queue = R * (4 + bt.POINTE * b["fin"] / 100) + 40; bout = bt.calme(P[:a])[-1]; m = np.zeros(4)
    s = bt.longueurs(bt.calme(P[:a]))[-1] - queue
    for i, (x, y) in enumerate(zip(A, Z)):
        k = len(x[0])
        if k == 1 and np.linalg.norm(x[0][0] - bout) < queue * 1.6: continue
        n = 1 if k == 1 else int(np.searchsorted(bt.longueurs(x[0]), bt.longueurs(x[0])[-1] - queue * 1.3)); n = min(n, len(y[0]))
        if n < 1: continue
        m[:3] = np.maximum(m[:3], [np.abs(x[j][:n] - y[j][:n]).max() for j in range(3)])
        if ta and k > 1: m[3] = max(m[3], np.abs(np.subtract(ta[i][0], tz[i][0])).max(), abs(ta[i][1] - tz[i][1]))
    return m


for n in bt.MODELES:
    b = bt.modele(n)
    if b["sorte"] != "FILL": m = np.max([bouge(b, a, z) for a, z in ((120, 180), (180, 500), (500, N))], 0); ok(f"{n} : rien ne bouge", m.max() < 1e-6, [round(float(v), 4) for v in m])
b = bt.modele("Encre"); m = bouge({**b, "debut": 0, "fin": 0}, 300, N); L = 1e4; d = bt.chemin(np.c_[np.linspace(0, L, 3000), np.zeros(3000)], 1.0)[2]; d2 = bt.chemin(np.c_[np.linspace(0, L / 2, 1500), np.zeros(1500)], 1.0)[2]
ok("un très long trait : ses premiers points restent, et il en a un nombre raisonnable", np.allclose(d[:len(d2) - 1], d2[:-1]) and len(d) < 5 * bt.MAXI and d[-1] == L, (len(d2), len(d)))
Q = [bt.habille(np.c_[np.linspace(0, l, 40), np.zeros(40)], np.ones(40), np.zeros(40), R, 1, b, 5)[0][1].max() / R for l in (25, 60, 300)]; ok("un petit trait garde du poids", Q[0] > .45 and Q[2] > .95, [round(float(q), 2) for q in Q])

# ---- le vrai geste : lâcher la souris ne redessine rien
compo(1920, 1080, (1, 1, 1)); C = bpy.context; o = paint.new_layer(C); C.view_layer.update(); br.pick("Crayon d'animation"); d = bucket.shown(o.data.layers[0], 1); home = tp.plane(o, sc)[1]
G = type("G", (strokes2d.Geste,), {}); g = G(); g.kind, g.rule, g.fini, g.fr, g.n, g.shade, g.r, g.wide, g.home = "BRUSH", None, False, 1, len(d.strokes), False, R / PX, PX, home
g.P, g.F, g.H = [list(v) for v in (P, F, T)]; g.R = g.A = [1.0] * N; g.look = br.start(types.SimpleNamespace(color=(0, 0, 0), strength=1))
faux = types.SimpleNamespace(object=o, scene=sc, area=types.SimpleNamespace(tag_redraw=lambda: None)); lu = lambda: np.concatenate([[(*p.position, p.radius, p.opacity) for p in s.points] for s in bucket.shown(o.data.layers[0], 1).strokes[g.n:]])
g.write(faux); a = lu(); g.write(faux, True); z = lu(); ok("au relâcher, le trait reste au point près", a.shape == z.shape and np.abs(a - z).max() < 1e-6, a.shape); ok("le geste garde la main telle quelle", np.allclose(g.P, P)); br.pick(br.PLAIN)
print("FIN")
