"""À la souris : on ouvre une correction sur quatre dessins, on gomme, on dessine et on déplace un trait sur le premier, puis la correction passe aux autres. Annuler la retire partout"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from flottante import *
from tetes import *
from bl_ext.user_default.nemo_kit import brosses as br, cases, correction_ui as cu, traits_pose as tp
P4 = [(-5, 1, 0, 1.9), (0, 1.5, .5, 1.9), (5, 0, -.4, 2.1), (0, -2.4, .2, 1.5)]; K4 = (1, 5, 9, 13); o = lambda: bpy.context.object
des = lambda f: cu.dessin(o().data.layers[0], f); nb = lambda: [len(des(f).strokes) for f in K4]; ici = lambda P: st.plane(o(), S())[0](va(P, P4[0]))
def pret():
    for f in [q.frame_number for q in o().data.layers[0].frames]: o().data.layers[0].frames.remove(f)
    for f, p in zip(K4, P4): pose(o(), f, p)
    S().frame_end = 20; S().frame_set(1); cu.anim2d.touch(o()); cases.span = ((o().name,), 1, 14)
def fait(do, **k):
    def f():
        with vue(): M["r"] = bpy.ops.nemo_kit.correction("INVOKE_DEFAULT", do=do, **k)
    return f
def main(P): return geste(lambda: [lambda: (ev(*[v - 9 for v in ecr(*ici(P)[0])]), ev(*ecr(*ici(P)[0]))), lambda: ev(*ecr(*ici(P)[0]), "LEFTMOUSE", "PRESS"), *[(lambda q=q: ev(*ecr(*q))) for q in ici(P)[1:]], lambda: ev(*ecr(*ici(P)[-1]), "LEFTMOUSE", "RELEASE"), rien])
bout = lambda f, i: tp.lieux(des(f), i)
def decale(f):
    """Écart entre le nez de ce dessin et celui du premier, amené dans la même pose"""
    (x, y, r, k), L = P4[0], bout(1, len(des(1).strokes) - 1); return float(np.abs(bout(f, len(des(f).strokes) - 1) - va((L - (x, y)) / k, P4[K4.index(f)])).max())
NEZ, GESTE = seg((0, .12), (.02, -.15), 7), seg((-.75, 1.35), (-.5, 1.6), 7)
Q = [debut, *PAUSE, calque, *PAUSE, pret, *PAUSE, fait("APPLY"), dit("rien d'ouvert : rien à reporter", lambda: M["r"] == {"CANCELLED"}), fait("START"), *PAUSE, dit("la correction s'ouvre sur les trois autres", lambda: cu.en_cours(o()) and cu.en_cours(o())["vers"] == [5, 9, 13], lambda: cu._avant),
     shot("ouverte"), fait("APPLY"), dit("rien de changé : elle reste ouverte", lambda: M["r"] == {"CANCELLED"} and cu.en_cours(o())),
     outil("BRUSH"), *PAUSE, lambda: br.pick(br.PLAIN), main(NEZ), *PAUSE, dit("le nez n'est que sur ce dessin", lambda: nb() == [7, 6, 6, 6], nb),
     outil("ERASER"), *PAUSE, lambda: setattr(S().tool_settings.gpencil_paint.brush, "size", 60), main(GESTE), *PAUSE, note("oreille", lambda: [len(s.points) for s in des(1).strokes]), dit("l'oreille est raccourcie", lambda: M["oreille"] != [48, 48, 48, 24, 24, 24, M["oreille"][-1]], lambda: M["oreille"]), shot("corrige"),
     fait("APPLY"), *PAUSE, dit("reportée", lambda: M["r"] == {"FINISHED"} and not cu.en_cours(o()), lambda: M["r"]), dit("le nez est partout", lambda: nb() == [nb()[0]] * 4, nb), note("e", lambda: [decale(f) for f in K4]), dit("à sa place dans chaque pose", lambda: max(M["e"]) < .02, lambda: [round(q, 3) for q in M["e"]]),
     note("l", lambda: [float(np.linalg.norm(np.diff(bout(f, 4), axis=0), axis=1).sum()) / P4[i][3] for i, f in enumerate(K4)]), dit("l'oreille est raccourcie pareil partout", lambda: M["l"][0] < .8 and np.ptp(M["l"]) < .06, lambda: np.round(M["l"], 3)),
     lambda: S().frame_set(9), *PAUSE, shot("reportee"), dit("aucun repère ne reste", lambda: not any(a.name.startswith("ak_corr") for f in K4 for a in des(f).attributes)),
     lambda: S().frame_set(1), annule, *PAUSE, *PAUSE, dit("Cmd+Z la retire partout, et la rouvre", lambda: nb()[1:] == [6] * 3 and bool(cu.en_cours(o())), nb), fait("APPLY", fondu=True), *PAUSE, dit("de nouveau reportée", lambda: nb() == [nb()[0]] * 4, nb),
     lambda: setattr(cases, "span", ((o().name,), 5, 10)), lambda: S().frame_set(5), fait("START"), *PAUSE, dit("deux cases choisies : un seul autre dessin", lambda: cu.en_cours(o())["vers"] == [9]), fait("STOP"), *PAUSE, dit("arrêtée", lambda: not cu.en_cours(o()))]
deroule(Q)
