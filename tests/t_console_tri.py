"""Le tri de la console, la cadence affichée, les touches de Resolve et les calculs du suivi de caméra : sans fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import camera_math as cm, console, console_tri as ct, ips, touches_resolve as tr, touches_base
L = [(k, ct.nu(k), [ct.nu(w) for w in a], 0) for k, a in (("Flou gaussien", ["Gaussian Blur"]), ("Flou directionnel", ["Directional Blur"]), ("Ombre portée", ["Drop Shadow"]), ("Teinte et saturation", ["Hue/Saturation"]), ("Déplacement turbulent", ["Turbulent Displace"]))]
haut = lambda q, u={}: [L[i][0] for i in ct.tri(q, L, u)]
ok("début de mot", haut("flou")[:2] == ["Flou gaussien", "Flou directionnel"], haut("flou")); ok("nom anglais", haut("drop")[0] == "Ombre portée"); ok("sans accent", haut("deplacement")[0] == "Déplacement turbulent")
ok("initiales", haut("gb")[0] == "Flou gaussien", haut("gb")); ok("deux mots, dans le désordre", haut("blur dir") == ["Flou directionnel"], haut("blur dir")); ok("lettres sautées", "Flou gaussien" in haut("gssn"), haut("gssn")); ok("rien", haut("zzzz") == [])
ok("ce qui sert remonte", haut("flou", {"Flou directionnel": 9})[0] == "Flou directionnel"); ok("rien tapé : les habitudes", haut("", {"Ombre portée": 3}) == ["Ombre portée"])
def lit(cad, n=60, saut=1):
    c = ips.Compteur()
    for i in range(n): c.note(i * saut, i / cad); c.note(i * saut, i / cad + .001)
    return c
ok("cadence : 25", abs(lit(25).ips() - 25) < .01 and lit(25).sautees == 0, lit(25).ips()); ok("cadence : 12,5 affichées, une image sur deux sautée", abs(lit(12.5, saut=2).ips() - 12.5) < .01 and lit(12.5, saut=2).sautees == 59, lit(12.5, saut=2).sautees)
K = [(k, tuple(sorted(m))) for k, m, *_ in tr.TOUCHES]; ok("touches de Resolve : aucune en double", len(K) == len(set(K)), sorted(k for k in K if K.count(k) > 1))
def connue(op):
    return op.split(".")[1] in dir(bpy.ops.nemo_kit)
ok("chaque touche a sa commande", all(connue(q[2]) for q in tr.TOUCHES), [q[2] for q in tr.TOUCHES if not connue(q[2])])
def regle(q):
    import json; P = getattr(bpy.ops.nemo_kit, q[2].split(".")[1]).get_rna_type().properties
    return all(k in P and (P[k].type != "ENUM" or v in P[k].enum_items or P[k].enum_items_static is not None and v in P[k].enum_items_static) for k, v in q[3].items())
ok("chaque réglage existe", all(regle(q) for q in tr.TOUCHES if q[2] != "nemo_kit.tool"), [q for q in tr.TOUCHES if q[2] != "nemo_kit.tool" and not regle(q)])
# le suivi : une scène fixe vue de deux endroits, et trois passants
r = np.random.default_rng(1); X = np.c_[r.uniform(-4, 4, (60, 2)), r.uniform(5, 14, 60)]; P = 900 * X[:, :2] / X[:, 2:]; Y = X - (.8, .1, .3); Q = 900 * Y[:, :2] / Y[:, 2:]
Q[:6] += r.uniform(15, 40, (6, 2)) * (1, -1); M, bon = cm.accord(P, Q, 1.0); ok("les passants sont écartés, le décor gardé", bon[6:].mean() > .98 and bon[:6].sum() <= 1, bon.astype(int))
R = np.array([[np.cos(.1), 0, np.sin(.1)], [0, 1, 0], [-np.sin(.1), 0, np.cos(.1)]]); Z = X @ R.T; H, b = cm.accord(P, 900 * Z[:, :2] / Z[:, 2:], 1.0, "H"); ok("une rotation seule : tout suit", b.all())
c, n, t = cm.plan(np.c_[r.uniform(-1, 1, (9, 2)), r.normal(0, .002, 9)]); ok("plan sous un clic", t and abs(n[2]) > .99, (n, t)); A = cm.repere(n, (0, .3, 1), (0, 1, 0)); ok("repère droit, tourné vers la caméra", abs(np.linalg.det(A) - 1) < 1e-6 and A[2, 2] > 0 and A[1, 1] > 0)
M = [{f: (10., 10.) for f in range(30)}] + [{f: (f * 3. + i, 50.) for f in range(30)} for i in range(8)]; ok("un logo incrusté est reconnu", cm.colles(M, list(range(30))) == [True] + [False] * 8)
