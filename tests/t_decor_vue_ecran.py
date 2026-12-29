"""Point de vue sur le décor, à la souris : la contre-plongée d'un clic, l'œil tiré, l'angle réglé dans la barre, Cmd+Z, un trait posé après"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from t_decor2d_ecran import *
r = lambda: S().ak_regard
Q = [debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE, survole("persp"), *PAUSE, sur("pick", "d.kind", "ROOM"), *PAUSE, loin, *PAUSE,
     g((1000, 400), (1300, 420)), *PAUSE, note("a", lambda: px(0)), note("coin", lambda: P("d0")), note("o", lambda: P("oeil")), dit("l'œil est là, à hauteur d'œil", lambda: r().plongee == 0 and n() == 1),
     survole("persp"), *PAUSE, shot("vue_menu"), sur("do", "O_CONTRE"), *PAUSE, loin, *PAUSE, survole("persp"), *PAUSE, shot("vue_oeil"), loin, *PAUSE, dit("contre-plongée d'un clic, le dessin suit", lambda: r().plongee == -14 and dist(px(0)[0], M["a"][0]) > 10, lambda: (r().plongee, px(0)[0], M["a"][0])), shot("vue_contre"),
     g((1100, 500), (1400, 520)), *PAUSE, dit("un trait dessiné en contre-plongée part vers la fuite", lambda: n() == 2 and abs(np.cross(px(1)[-1] - px(1)[0], np.array(F().v1) - px(1)[0])) / dist(F().v1, px(1)[0]) < 1.5, n),
     tirer("oeil", 0, -300), *PAUSE, dit("l'œil tiré vers le haut : plongée", lambda: 18 <= r().plongee <= 26, lambda: r().plongee), dit("la poignée revient à sa place", lambda: dist(P("oeil"), M["o"]) < .5), shot("vue_plongee"),
     note("p", lambda: r().plongee), note("t", lambda: r().tour), note("b", lambda: px(0)), tirer("oeil", 100, 0), *PAUSE, dit("de côté : il tourne", lambda: abs(r().tour - M["t"]) >= 8 and abs(r().plongee - M["p"]) <= 1, lambda: (r().tour, M["t"], r().plongee)),
     annule, *PAUSE, dit("Cmd+Z ramène l'angle et le dessin", lambda: r().tour == M["t"] and dist(px(0)[0], M["b"][0]) < .5, lambda: (r().tour, px(0)[0], M["b"][0])),
     survole("persp"), *PAUSE, sur("do", "O_OEIL"), *PAUSE, loin, *PAUSE, dit("à hauteur d'œil : comme au départ", lambda: r().plongee == 0 and dist(P("d0"), M["coin"]) < 1 and dist(px(0)[0], M["a"][0]) < 1, lambda: (P("d0"), M["coin"], px(0)[0], M["a"][0])),
     survole("persp"), *PAUSE, sur("pick", "d.kind", "BUILD"), *PAUSE, survole("persp"), *PAUSE, sur("do", "O_DESSUS"), *PAUSE, loin, *PAUSE, dit("l'immeuble vu d'en haut", lambda: r().plongee == 62), shot("vue_immeuble"),
     survole("persp"), *PAUSE, sur("pick", "d.kind", "STREET"), *PAUSE, survole("persp"), *PAUSE, sur("do", "O_CONTRE"), *PAUSE, loin, *PAUSE, dit("la rue en contre-plongée", lambda: r().plongee == -14 and gd.lit(S()).n == 1), shot("vue_rue")]
if __name__ == "__main__": deroule(Q)
