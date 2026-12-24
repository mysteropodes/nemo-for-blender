"""Un geste commencé au bord de la liste ne la fait pas filer : elle attend qu'on quitte la bande, ou qu'on pousse vers le bord"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from types import SimpleNamespace as NS
from bl_ext.user_default.nemo_kit import tl_defile as D
u = lambda v: v
def suite(*Y, low=0, high=400):
    o = NS(); return [bool(D.awake(o, y, D.speed(low, high, y, u), u) and D.speed(low, high, y, u)) for y in Y]
ok("commencé en bas, tiré vers le haut : rien ne défile", suite(10, 14, 22, 60, 200) == [False] * 5, suite(10, 14, 22, 60, 200))
ok("commencé en bas, sans bouger : rien ne défile", suite(10, 10, 9) == [False] * 3, suite(10, 10, 9))
ok("commencé en bas, poussé vers le bord : la liste défile", suite(10, 8, 2) == [False, False, True], suite(10, 8, 2))
ok("sorti de la bande puis revenu : elle défile", suite(10, 100, 10) == [False, False, True], suite(10, 100, 10))
ok("commencé au milieu : comme avant", suite(200, 20, 380) == [False, True, True], suite(200, 20, 380))
ok("commencé en haut : pareil", suite(390, 300, 395) == [False, False, True] and suite(390, 385, 398) == [False, False, True], (suite(390, 300, 395), suite(390, 385, 398)))
