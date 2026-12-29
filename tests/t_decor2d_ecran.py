"""Décor en perspective, à la souris : choisi dans la barre flottante, réglé par ses coins, l'horizon et ses fuites, dessiné dessus"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from flottante import *
from bl_ext.user_default.nemo_kit import guides2d as g2, guides_decor as gd, perspective as pp
d = lambda: S().ak_perspective
def P(k): return dict((n_, np.array(q)) for n_, q, _c in g2.handles(F()))[k]
def tirer(k, dx, dy, **m): return geste(lambda: tire(*ecr(*P(k)), ecr(P(k)[0] + dx, 0)[0] - ecr(P(k)[0], 0)[0], ecr(0, P(k)[1] + dy)[1] - ecr(0, P(k)[1])[1], **m))
def mesure():
    import time
    with vue():
        D = gd.lit(S()); T = []
        for k in range(5): t = time.perf_counter(); D.bas[0] -= .001; gd._vu.clear(); gd._calcule(D, True); T.append(time.perf_counter() - t)
    vite("le quadrillage se calcule en moins de 8 ms", np.median(T) < .008, f"{np.median(T) * 1000:.1f} ms")
dist = lambda a, b: float(np.linalg.norm(np.asarray(a) - np.asarray(b)))
Q = [debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE, survole("persp"), *PAUSE, shot("decor_menu"), sur("pick", "d.kind", "ROOM"), *PAUSE, loin, *PAUSE,
     dit("Pièce, d'un clic", lambda: gd.allume(S()) and F().persp and F().force == 100), shot("decor_piece"), mesure,
     g((1000, 400), (1300, 420)), *PAUSE, dit("sur le mur : le trait part droit vers la fuite", lambda: n() == 1 and abs(np.cross(px(0)[-1] - px(0)[0], np.array(F().v1) - px(0)[0])) / dist(F().v1, px(0)[0]) < 1.5, lambda: (n(), px(0)[[0, -1]] if n() else "")),
     g((1010, 400), (1016, 640)), *PAUSE, dit("il descend tout droit", lambda: n() == 2 and abs(px(1)[-1][0] - px(1)[0][0]) < 1.5, lambda: n()),
     trace([(700, 860), (760, 800), (840, 900), (900, 840)]), *PAUSE, note("n", n), note("a", lambda: px(0)), note("coin", lambda: P("d0")),
     geste(lambda: tire(*ecr(500, 900), 60, 90, shift=True)), *PAUSE, dit("Maj : à main levée", lambda: n() == M["n"] + 1 and len(dr().strokes[-1].points) > 2, n),
     tirer("d0", -90, 40), *PAUSE, dit("le coin suit la main", lambda: dist(P("d0"), M["coin"] + (-90, 40)) < 3, lambda: (M["coin"], P("d0"))), dit("le dessin suit le mur", lambda: dist(px(0)[0], M["a"][0]) > 20 and n() == M["n"] + 1, lambda: (px(0)[0], M["a"][0])), shot("decor_coin"),
     annule, *PAUSE, dit("Cmd+Z ramène le décor et le dessin", lambda: dist(P("d0"), M["coin"]) < .5 and dist(px(0)[0], M["a"][0]) < .5, lambda: (P("d0"), px(0)[0])),
     tirer("horizon", 0, 90), *PAUSE, dit("l'horizon descend, le coin reste", lambda: dist(P("d0"), M["coin"]) < 1 and P("horizon")[1] > 580, lambda: (P("d0"), P("horizon"))), shot("decor_horizon"),
     survole("persp"), *PAUSE, sur("do", "D_MAN"), *PAUSE, loin, *PAUSE, dit("un personnage", lambda: len(d().gens) == 1), survole("persp"), *PAUSE, sur("pick", "d.kind", "STREET"), *PAUSE, loin, *PAUSE, shot("decor_rue"),
     tirer("d1", 80, 30), *PAUSE, dit("la rue s'élargit", lambda: gd.lit(S()).n == 1 and P("d1")[0] > P("d0")[0] + 500, lambda: (P("d0"), P("d1"))), survole("persp"), *PAUSE, sur("pick", "d.kind", "BUILD"), *PAUSE, loin, *PAUSE, shot("decor_immeuble"),
     lambda: setattr(d(), "cale", True), *PAUSE, shot("decor_cale"), note("v", lambda: tuple(F().v1)), tirer("f1", 0, 30), *PAUSE, dit("une ligne tirée change la fuite", lambda: dist(F().v1, M["v"]) > 5, lambda: (M["v"], tuple(F().v1))),
     survole("persp"), *PAUSE, sur("pick", "d.kind", "OFF"), *PAUSE, loin, *PAUSE, dit("sans décor : le guide d'avant", lambda: not gd.allume(S()) and [h[0] for h in g2.handles(F())][:2] == ["v1", "v2"]), shot("decor_off")]
if __name__ == "__main__": deroule(Q)
