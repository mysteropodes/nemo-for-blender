# Modes de fusion : ce qu'on voit est ce qu'on rend, mode par mode
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
lance([debut, cadre, rien, rien, *[lambda L=FM.ORDER[i:i + 4]: modes(L) for i in range(0, len(FM.ORDER), 4)], rien, rien, shot("modes")], .3)
