"""Suivre une zone d'une image à l'autre : place, rotation et échelle retrouvées, une zone sans détail ou sortie de l'image se dit perdue"""
import bpy, sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, sujet_qui_bouge as v
from bl_ext.user_default.nemo_kit import suivi_zone as z, masque_suit as ms
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
g = [z.gris(v.image(i)) for i in range(v.N)]; B = v.C + np.array([(-90, 0), (90, 0), (0, -60), (0, 60)])
def ecart(M, i, de=0): return float(abs(v.va(M, v.va(v.M(de), B)) - v.va(v.M(i), B)).max())
q = z.Zone(g[0], v.forme(0)); E = [ecart(q.avance(g[i]), i) for i in range(1, v.N)]; ok("le sujet se suit à moins d'un point près", max(E) < 1, round(max(E), 2))
q = z.Zone(g[-1], v.forme(v.N - 1)); E = [ecart(q.avance(g[i]), i, v.N - 1) for i in range(v.N - 2, -1, -1)]; ok("à l'envers aussi", max(E) < 1, round(max(E), 2))
large = z.etend(v.forme(0), 9); q = z.Zone(g[0], large); E = [ecart(q.avance(g[i]), i) for i in range(1, v.N)]; ok("une zone qui déborde sur le fond suit le sujet", max(E) < 1.5, round(max(E), 2))
u = np.full((v.H, v.L), .5, np.float32); q = z.Zone(u, v.forme(0)); ok("une zone unie : perdue, sans erreur", not q.ok and q.avance(u) is None)
q = z.Zone(g[0], v.forme(0)); ok("le sujet disparaît : perdu", q.avance(np.random.default_rng(1).random((v.H, v.L)).astype(np.float32)) is None)
f = z.place(v.M(6), v.forme(0).astype(np.float32)) > .5; ok("une forme déplacée tombe juste", (f ^ v.forme(6)).sum() < 400, int((f ^ v.forme(6)).sum()))
ok("sortie de l'image : rien", not z.place(np.array([[1, 0, 9999], [0, 1, 0], [0, 0, 1.0]]), v.forme(0).astype(np.float32)).any())
s = [[1, *[[1, *p, *p, *p] for p in ((10, 10), (50, 10), (50, 40), (10, 40))]]]; d = ms.dedans(ms.decoupe(s), 64, 64); ok("l'intérieur d'un tracé", d.sum() == 40 * 30 and d[10, 10] and not d[9, 10], int(d.sum()))
b = ms.bouge([[1, [1, 0, 0, -1, 0, 1, 0, 2.0]]], np.array([[2, 0, 5], [0, 2, 7], [0, 0, 1.0]])); ok("poignées et contour progressif suivent", b == [[1, [1, 5, 7, 3, 7, 7, 7, 4.0]]], b)
nuit = lambda i: g[i] * (1 - .045 * i) + .02 * i; q = z.Zone(nuit(0), v.forme(0)); E = [(9e9 if (M := q.avance(nuit(i))) is None else ecart(M, i)) for i in range(1, v.N)]; ok("la lumière baisse pendant le plan : le sujet reste suivi", max(E) < 1, round(max(E), 2))
