# La capture de la fenêtre contre le rendu, au plus court
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
lance([debut, cadre, rien, rien, lambda: modes(["NORMAL", "MULTIPLY"]), rien, shot("capture")], .3)
