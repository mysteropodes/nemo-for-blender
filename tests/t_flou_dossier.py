"""Le flou d'un calque d'effets doit avoir la même largeur partout : tout en haut, dans un dossier, sous un autre calque"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__)); from svg_banc import *
import numpy as np
def largeur(P):
    """Distance entre 10 % et 90 % sur le bord gauche"""
    m = len(P); a, b = P[0], P[-1]; n = (P - a) / (b - a); return float(np.interp(.9, n, range(m)) - np.interp(.1, n, range(m)))
def scene(cas, fond=None, rayon=20):
    compo(480, 270, (0, 0, 0))
    if fond: new("SOLID", "Fond", 0, 0, fond)
    r = new("RECT", "Forme", 0, 0, (1, 1, 1)); r.scale = (1, 1, 1); e = new("ADJUST", "Flou"); eff(e, "blur", rayon=rayon)
    if cas == "dossier":
        bpy.ops.object.select_all(action="DESELECT"); r.select_set(True); e.select_set(True); C.view_layer.objects.active = e; bpy.ops.nemo_kit.folder("EXEC_DEFAULT", do="NEW")
    if cas == "dessous":
        new("RECT", "Devant", 0, 100, (0, 0, 1)).scale = (.1, .1, 1)
for dit, fond, rayon, taille in (("sur noir", None, 20, 100), ("sur gris", (.05, .05, .05), 20, 100), ("petit rayon", None, 5, 100), ("à demi", None, 20, 50)):
    L = {}
    for cas in ("haut", "dossier", "dessous"):
        if fond and cas == "dessous": continue
        scene(cas, fond, rayon); sc.render.resolution_percentage = taille
        p = rendu("flou_" + cas, 1); w = 480 * taille // 100; L[cas] = largeur(np.array([p(x, 135 * taille // 100)[0] for x in range(w)], float)[:w // 2]) * 100 / taille
    sc.render.resolution_percentage = 100; print("MESURE", dit, {k: round(v, 2) for k, v in L.items()}, flush=True)
    for k in L:
        if k != "haut": ok(f"flou {k}, {dit} : même largeur", abs(L[k] / L["haut"] - 1) < .05, (L[k], L["haut"]))
print("FIN")
