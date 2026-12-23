"""Pendant un rendu avec la fenêtre, Blender appelle le kit depuis un autre fil. Il y cache et montre les mêmes calques au rendu, sans toucher à la sélection ni à la vue"""
import os, sys, threading; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import tl_vue
compo(); L = []
for k in range(6):
    bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT"); o = bpy.context.object; o.name = f"C{k}"; o.ak_entree, o.ak_sortie = 1 + k, 4 + 2 * k; o.ak_duree = True; L.append(o)
L[1].ak_guide = True; L[2].ak_visible = False; L[3].ak_duree = False; bpy.context.view_layer.update()
rendu_, vue_ = lambda: [o.hide_render for o in L], lambda: [(o.hide_viewport, o.display_type, o.select_get()) for o in L]
def vrai(f): sc.frame_set(f); return rendu_(), vue_()
ref = {f: vrai(f) for f in range(1, 16)}
ok("l'essai voit des calques entrer et sortir", len({tuple(r) for r, _v in ref.values()}) > 4)
H = bpy.app.handlers.frame_change_pre; faux, touche, err = [], [], []
def fil():
    try: tl_vue.refresh_visibility(sc)
    except Exception as e: err.append(repr(e))
for depart in (1, 7, 14):
    vrai(depart); v0 = vue_(); H.remove(tl_vue._frame)
    for f in [*range(1, 16), 3, 12, 1]:
        sc.frame_set(f); t = threading.Thread(target=fil); t.start(); t.join()
        if rendu_() != ref[f][0]: faux.append((depart, f, rendu_(), ref[f][0]))
        v = vue_()
        if v != v0: touche.append((depart, f, [(L[i].name, a, b) for i, (a, b) in enumerate(zip(v0, v)) if a != b]))
    H.insert(0, tl_vue._frame); sc.frame_set(f); tl_vue.refresh_visibility(sc)
    ok(f"partie de {depart} : après le rendu, tout est comme avant", (rendu_(), vue_()) == ref[f], (rendu_(), vue_(), ref[f]))
ok("dans le fil du rendu : aucune erreur", not err, err[:2]); ok("mêmes calques au rendu", not faux, faux[:2]); ok("ni la vue ni la sélection ne bougent", not touche, touche[:4])
tl_vue.show_all(); ok("kit éteint : tout revient, sauf l'œil coupé par le kit", not any(tl_vue.HID in o for o in L) and not any(o.hide_render for o in L), rendu_())
