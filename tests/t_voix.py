"""Écouter une voix : des voyelles fabriquées dont on connaît la bouche, à plusieurs hauteurs, un silence, un souffle, une fermeture ; puis les images et leur tenue. Se lance sans Blender aussi."""
import importlib.util, os, sys
import numpy as np
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nemo_kit", "voix.py"); s = importlib.util.spec_from_file_location("voix", p); V = importlib.util.module_from_spec(s); s.loader.exec_module(V)
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
R = 22050; rng = np.random.default_rng(3)
def voyelle(E, d=.3, f0=120, fort=.3):
    """Une voix fabriquée : les harmoniques de f0, au niveau relevé dans chaque bande (grave, médium, 1200 à 1900, au-dessus) sur dix vraies voix de synthèse"""
    n = int(d * R); t = np.arange(n) / R; x = np.zeros(n); H = np.arange(f0, 4500, f0); band = np.digitize(H, (500, 1150, 1900))
    for k in range(4):
        for h in H[band == k]: x += np.sin(2 * np.pi * h * t + h) * 10 ** (E[k] / 20) / max((band == k).sum(), 1) ** .5
    return x / abs(x).max() * fort * np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (.012 * R))
SON = {"WIDE": (0, 0, -10, -18), "SMALL": (0, -17, -21, -18), "TEETH": (0, -27, -34, -21), "ROUND": (0, -9, -36, -46), "OO": (0, -21, -35, -44)}
vide = lambda d: rng.normal(0, .0004, int(d * R)); souffle = lambda d: np.diff(rng.normal(0, .07, int(d * R) + 1))
def suite(L): return np.concatenate([q for _n, q in L]), np.concatenate([[n] * round(len(q) / R / V.HOP) for n, q in L])
for qui, f0 in (("grave", 105), ("moyenne", 190), ("aiguë", 240)):
    L = [("CLOSED", vide(.4))]
    for k in ("WIDE", "ROUND", "SMALL", "OO", "TEETH", "WIDE", "SMALL"): L += [(k, voyelle(SON[k], .26, f0))]
    L += [("CLOSED", vide(.4))]; x, vrai = suite(L); M = V.listen(x, R); n = min(len(M), len(vrai)); juste = np.array(V.MOUTHS)[M[:n]] == vrai[:n]
    par = {k: round(float(juste[vrai[:n] == k].mean()), 2) for k in V.MOUTHS}; ok(f"voix {qui} : les bouches", juste.mean() > .8 and min(par.values()) > .6, (round(float(juste.mean()), 2), par))
x, vrai = suite([("CLOSED", vide(.3)), ("WIDE", voyelle(SON["WIDE"], .25)), ("TEETH", souffle(.18)), ("WIDE", voyelle(SON["WIDE"], .25)), ("CLOSED", voyelle((0, -34, -32, -45), .08, fort=.05)), ("WIDE", voyelle(SON["WIDE"], .25)), ("CLOSED", vide(.3))]); M = V.listen(x, R)
nom = lambda t: V.MOUTHS[np.bincount(M[int(t * 100) - 2:int(t * 100) + 3]).argmax()]
ok("un s : les dents", nom(.64) == "TEETH", nom(.64)); ok("un m entre deux a : la bouche se ferme", nom(1.02) == "CLOSED", nom(1.02)); ok("et le a revient", nom(1.2) == "WIDE", nom(1.2))
L = V.frames(M, 25, 45, 0, 2, 0); t = [f for f, _m in L]; ok("chaque bouche tient deux images", min(np.diff(t)) >= 2 and t[0] == 0, L); ok("les bonnes, dans l'ordre", [m for _f, m in L] == ["CLOSED", "WIDE", "TEETH", "WIDE", "CLOSED", "WIDE", "CLOSED"], L)
E_ = V.frames(M, 25, 45, 0, 2, 1); ok("en avance d'une image", 0 <= L[1][0] - E_[1][0] <= 2 and L[1][0] != E_[1][0], (L[1], E_[1])); ok("un silence : une seule bouche fermée", V.frames(V.listen(vide(2), R), 25, 50) == [(0, "CLOSED")], V.frames(V.listen(vide(2), R), 25, 50))
ok("après la fin du son : fermée", V.frames(M, 25, 200)[-1][1] == "CLOSED" and V.frames(M, 25, 5, 99) == [(0, "CLOSED")])
B_ = V.frames(V.listen(x + rng.normal(0, .012, len(x)), R), 25, 45, 0, 2, 0); ok("un micro qui souffle ne change pas la suite", [m for _f, m in B_] == [m for _f, m in L], B_); print("FIN")
