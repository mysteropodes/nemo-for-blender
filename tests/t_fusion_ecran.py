# Modes de fusion : ce qu'on voit est ce qu'on rend, mode par mode. PARTIE=1/3 : le premier tiers des modes ; sans carte graphique, tous ensemble passent la demi-heure
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
I, N = map(int, os.environ.get("PARTIE", "1/1").split("/")); L = [FM.ORDER[i:i + 4] for i in range(0, len(FM.ORDER), 4)][I - 1::N]
lance([debut, cadre, rien, rien, *[lambda q=q: modes(q) for q in L], rien, rien, shot("modes")], .3)
