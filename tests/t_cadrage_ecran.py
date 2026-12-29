"""Cadres de caméra, à la souris : le bouton de la barre flottante, la feuille, un cadre tiré, le plan filmé"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from flottante import *
from bl_ext.user_default.nemo_kit import cadrage as ca, guides2d as g2
d = lambda: S().ak_cadrage
def P(k): return dict((n_, np.array(q)) for n_, q, _c in g2.handles(F()))[k]
def tirer(k, dx, dy): return geste(lambda: tire(*ecr(*P(k)), ecr(P(k)[0] + dx, 0)[0] - ecr(P(k)[0], 0)[0], ecr(0, P(k)[1] + dy)[1] - ecr(0, P(k)[1])[1]))
Q = [debut, *PAUSE, calque, *PAUSE, note("s", lambda: S().name), outil("BRUSH"), *PAUSE, bouton("cadre"), *PAUSE, dit("le bouton allume les cadres", lambda: F().cadre and tuple(d().image) == (1920, 1080)),
     sur("pick", "c.feuille", "marge"), *PAUSE, loin, *PAUSE, dit("Marge de 25 % : la compo grandit", lambda: S().render.resolution_x == 2400, lambda: S().render.resolution_x), shot("cadre_marge"), dit("les dix points des cadres se prennent, même sous la barre d'outils", lambda: len([q for q in fb._zones["points"] if q[0] == "k"]) == 10, lambda: list(fb._zones["points"])),
     note("b", lambda: tuple(d().b)), tirer("kb", 200, -100), *PAUSE, dit("le cadre de fin suit la main, sans dessiner", lambda: np.allclose(tuple(d().b), (M["b"][0] + 200, M["b"][1] - 100, M["b"][2]), atol=4) and n() == 0, lambda: (M["b"], tuple(d().b), n())),
     tirer("kb0", 200, 112), *PAUSE, dit("un coin le serre", lambda: abs(d().b[2] - M["b"][2] + 200) < 5, lambda: tuple(d().b)), annule, *PAUSE, dit("Cmd+Z", lambda: abs(d().b[2] - M["b"][2]) < 1, lambda: tuple(d().b)),
     g((700, 500), (1500, 800)), *PAUSE, survole("cadre"), *PAUSE, shot("cadre_menu"), sur("do", "C_FILM"), *PAUSE, *PAUSE, dit("le plan filmé s'ouvre", lambda: S().name != M["s"] and S().render.resolution_x == 1920 and len(ca.plans(bpy.data.scenes[M["s"]])) == 1, lambda: S().name), shot("cadre_plan"),
     lambda: S().frame_set(S().frame_end), *PAUSE, shot("cadre_fin")]
if __name__ == "__main__": deroule(Q)
