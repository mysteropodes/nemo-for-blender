# Modes de fusion dans la vue : zoom, dessin 2D, effets, transparence, annulation, calque d'effets
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
lance([debut, cadre, rien, surcouches, zoom, rien, lambda: compare("zoom60", bords=.05), cadre, rien, rien, shot("selection"), dessin, lambda: compare("dessin"), lueur, rien, lambda: compare("lueur"), shot("lueur"), transp, rien, transp2, annule, annule2, regle, rien, lambda: compare("calque_effets", 4), shot("effets"), normal, rien, normal2], .4)
