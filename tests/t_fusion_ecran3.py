# Modes de fusion dans la vue : lecture, 3D, caméra penchée
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
lance([debut, cadre, rien, bouge, rien, lambda: compare("bouge"), rien, rien, repos, *[rien] * 4, lambda: repos2("2D"), joue, *[rien] * 10, stop, rien, lambda: compare("apres_lecture"), trois, rien, rien, lambda: compare("3d"), rien, rien, repos, *[rien] * 4, lambda: repos2("3D"), penche, rien, rien, lambda: compare("3d_penche"), rien, rien, repos, *[rien] * 4, lambda: repos2("caméra penchée"), shot("penche")], .4)
