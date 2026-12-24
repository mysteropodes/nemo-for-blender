"""Ne rendre qu'une zone ne change pas la force d'un flou, même quand la zone a les proportions du cadre"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__)); from svg_banc import *
import numpy as np
def bord(nom, w, y):
    p = rendu(nom, 1); P = np.array([p(x, y)[0] for x in range(w)], float); n = (P - P[0]) / (P[-1] - P[0]); return float(np.interp(.9, n, range(w)) - np.interp(.1, n, range(w)))
compo(480, 270, (0, 0, 0)); new("RECT", "Forme", 0, 0, (1, 1, 1)).scale = (1, 1, 1); eff(new("ADJUST", "Flou"), "blur", rayon=20)
R = sc.render; plein = bord("zone_plein", 240, 135)
for dit, zone in (("mêmes proportions", (0, .5, 0, .5)), ("en bandeau", (0, .5, .4, .6)), ("en hauteur", (0, .4, 0, 1))):
    R.use_border = R.use_crop_to_border = True; R.border_min_x, R.border_max_x, R.border_min_y, R.border_max_y = zone
    v = bord("zone", int(480 * zone[1]), int(270 * (zone[3] - zone[2]) / 2)); ok(f"zone {dit} : même flou", abs(v / plein - 1) < .05, (round(v, 2), round(plein, 2)))
    R.use_border = R.use_crop_to_border = False
v = bord("zone_apres", 240, 135); ok("cadre entier après une zone : même flou", abs(v / plein - 1) < .05, (round(v, 2), round(plein, 2)))
print("FIN")
