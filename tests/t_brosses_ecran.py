"""Les brosses, à la souris : le panneau, dessiner avec chacune, voir le trait pendant le geste, annuler, Échap, miroir, plusieurs images"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from flottante import *
from bl_ext.user_default.nemo_kit import brosses as br, brosse_trait as bt
V = {}
def ouvre():
    with vue(): bpy.ops.nemo_kit.brosses_open("INVOKE_DEFAULT")
onde = lambda y, a=300, b=1600: [(x, y + 40 * math.sin((x - a) / 110)) for x in np.linspace(a, b, 26)]
Q = [debut, *PAUSE, calque, *PAUSE, outil("BRUSH"), *PAUSE]
for i, k in enumerate(("Encre", "Calligraphie", "Crayon", "Pinceau sec", "Pointillé", "Éclaboussures")):
    Q += [lambda k=k: (br.pick(k), V.__setitem__("n", n() if dr() else 0)), rien, trace(onde(150 + 130 * i)), *PAUSE, dit(f"{k} : posée", lambda: n() > V["n"], lambda: (V["n"], n()))]
Q += [loin, *PAUSE, shot("traits"), note("n", n), annule, *PAUSE, dit("annuler retire tout le trait d'un coup", lambda: n() < M["n"] - 5, lambda: (M["n"], n())),
      note("n", n), lambda: br.pick("Aplat"), trace([(960 + 200 * math.cos(t), 900 + 90 * math.sin(t)) for t in np.linspace(0, 6, 24)]), *PAUSE, dit("aplat : une forme pleine", lambda: n() == M["n"] + 1 and dr().strokes[n() - 1].cyclic, n),
      lambda: br.pick("Pinceau sec"), note("n", n), geste(lambda: [*tire(*ecr(400, 950), 500, 0, fin=False), lambda: V.__setitem__("cours", n()), lambda: touche("ESC"), rien, lambda: ev(*ecr(700, 950), "LEFTMOUSE", "RELEASE")]), *PAUSE,
      dit("le trait se voit pendant le geste, Échap le retire", lambda: V["cours"] > M["n"] and n() == M["n"], lambda: (M["n"], V["cours"], n())),
      ouvre, *PAUSE, *PAUSE, shot("panneau"), esc, *PAUSE, dit("le panneau ne change pas la brosse", lambda: br.held().nom == "Pinceau sec"), lambda: br.pick(br.PLAIN)]
deroule(Q)
