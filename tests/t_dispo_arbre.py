"""L'arbre des zones : lire, étaler, poser, ôter, remettre, passer d'une disposition à une autre. Des milliers d'arbres au hasard. Sans fenêtre, sans projet."""
import os, sys, random; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import ok
from bl_ext.user_default.nemo_kit import dispo_arbre as A
H = {"d": "c", "n": ["L", "VIEW", "R"], "t": [300, 1173, 308]}; B = {"d": "c", "n": ["TIME", "KEASE"], "t": [1444, 345]}
S = {"d": "r", "n": [H, B], "t": [670, 374]}
R = {"VIEW": (310, 404, 1483, 1074), "TIME": (2, 23, 1446, 397), "L": (2, 404, 303, 1074), "R": (1490, 404, 1798, 1074), "KEASE": (1453, 23, 1798, 397)}
ok("un vrai écran est lu", A.forme(A.lit(R)) == A.forme(S), A.lit(R))
ok("et se retrouve au pixel", all(abs(a - b) < 1.5 for k, q in A.rects(A.lit(R), A.cadre(R), 7).items() for a, b in zip(q, R[k])), A.rects(A.lit(R), A.cadre(R), 7))
G = A.rects(A.lit(R), (2, 23, 2600, 1500), 7); ok("fenêtre agrandie : les colonnes gardent leur largeur, la compo prend le reste", abs(G["L"][2] - G["L"][0] - 301) < 1 and abs(G["R"][2] - G["R"][0] - 308) < 1 and G["VIEW"][2] - G["VIEW"][0] > 1900, G)
G = A.rects(A.lit(R), (2, 23, 640, 700), 7); ok("fenêtre minuscule : la compo garde la moitié au moins de ce qu'il lui faut", G["VIEW"][2] - G["VIEW"][0] >= 290 and all(q[2] > q[0] and q[3] > q[1] for q in G.values()), G)
P = A.pose(S, "G1", ["R"], "bas"); ok("posé sous une colonne : elle se coupe en deux", A.forme(P) == ("r", ("c", "L", "VIEW", ("r", "R", "G1")), ("c", "TIME", "KEASE")), P)
P = A.pose(S, "G1", ["VIEW"], "droite", 280); ok("à droite de la compo : une colonne de plus, à la largeur demandée", P["n"][0]["n"] == ["L", "VIEW", "G1", "R"] and P["n"][0]["t"] == [300, 893, 280, 308], P)
P = A.pose(S, "G1", None, "gauche", 250); ok("au bord : toute la hauteur", P["d"] == "c" and P["n"][0] == "G1" and P["t"][0] == 250, P)
P = A.pose(S, "G1", None, "bas", 200); ok("en bas : une rangée de plus", P["d"] == "r" and P["n"][2] == "G1" and len(P["n"]) == 3, P)
F = A.ote(S, "L"); ok("ôtée puis remise : même place, même taille", A.forme(A.remet(F, S, "L")) == A.forme(S) and abs(A.remet(F, S, "L")["n"][0]["t"][0] - 300) < 1, A.remet(F, S, "L"))
ok("remise sans souvenir : au bord", A.remet(F, None, "L")["n"][0] == "L"); ok("échange", A.forme(A.echange(S, "VIEW", "TIME"))[1] == ("c", "L", "TIME", "R"))
D = A.pose(A.ote(S, "TIME"), "TIME", ["VIEW"], "gauche"); ok("timeline passée à gauche de la compo : tout le reste ne bouge pas", A.restent(S, D, lambda k: {"VIEW": 90, "TIME": 20, "KEASE": 2}.get(k, 1)) == {"VIEW", "L", "R", "KEASE"}, A.restent(S, D, lambda k: 1))
ok("moulinet : pas d'arbre, pas d'erreur", A.lit({k: tuple(100 * v for v in q) for k, q in {"a": (0, 1, 1, 3), "b": (1, 2, 3, 3), "c": (2, 0, 3, 2), "d": (0, 0, 2, 1), "e": (1, 1, 2, 2)}.items()}) is None)
# au hasard
random.seed(4); mal = []
def hasard(K):
    n = None
    for k in K:
        L = [q for q in A.noeuds(n) if q is not None]
        n = A.pose(n, k, A.feuilles(random.choice(L)) if L and random.random() > .1 else None, random.choice(list(A.COTES)), random.choice([None, random.randint(60, 400)]))
    return n
def joue(a, b):
    """Rejoue le plan sur l'arbre lui-même : on doit tomber sur la cible"""
    la = A.restent(a, b, lambda k: 90 if k == "VIEW" else 1); n = A.restreint(a, la) if la else None
    if not la: la = {A.feuilles(b)[0]}; n = A.feuilles(b)[0]
    for k, V, c, part in A.plan(la, b): n = A.pose(n, k, V, c)
    return A.forme(n) == A.forme(b)
for i in range(1500):
    K = ["VIEW", "TIME", "KEASE", "L", "R", "G1", "G2", "G3"][:random.randint(1, 8)]; Ka, Kb = K[:], K[:]; random.shuffle(Ka); random.shuffle(Kb)
    a, b = hasard(Ka), hasard(Kb[:random.randint(1, len(Kb))]); Q = A.rects(a, (0, 0, 2400, 1500), 6)
    if sorted(A.feuilles(a)) != sorted(K): mal.append(("feuilles", a))
    if not A.conforme(a, Q): mal.append(("conforme", a))
    z = A.lit(Q)
    if z is None or not A.conforme(z, Q): mal.append(("lit", a, z))
    if i < 400 and not joue(a, b): mal.append(("plan", a, b))
    k = random.choice(K)
    if len(K) > 1 and A.forme(A.remet(A.ote(a, k), a, k)) != A.forme(a): mal.append(("remet", k, a, A.remet(A.ote(a, k), a, k)))
ok("1500 arbres au hasard : lus, étalés, ôtés, remis, et 400 passages de l'un à l'autre", not mal, (len(mal), mal[:2]))
print("FIN")
