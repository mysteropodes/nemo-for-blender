# Calques d'effets et modes : une minute de gestes mêlés (calques ajoutés, supprimés, déplacés, modes, annulations, images) pendant que la vue se refait
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_vue
import random; random.seed(3); N = [0, 0]
def note(*a, vieux=fusion_vue._compose): N[0] += 1; yield from vieux(*a)
fusion_vue._compose = note
def geste():
    N[1] += 1; k = N[1] % 8; L = [o for o in S().objects if o.name.startswith("Passe")]
    if k == 1: o = ajoute("RECT", color=(random.random(), .4, .2)); o.name = f"Passe{N[1]}"; o.active_material.ak_mode = random.choice(["MULTIPLY", "OVERLAY", "HUE", "STENCIL_ALPHA"][:3]); sel(o)
    elif k == 2:
        a = ajoute("ADJUST"); a.name = f"Passe{N[1]}"; sel(a)
        with vue(): bpy.ops.nemo_kit.fx_add(kind=random.choice(["invert", "blur", "glow", "curves"]))
    elif k == 5 and bpy.data.objects.get("Passe%d" % (N[1] - 3)): bpy.data.objects.get("Passe%d" % (N[1] - 3))["ak_opacite"] = random.uniform(0, 100); bpy.data.objects.get("Passe%d" % (N[1] - 3)).update_tag()
    elif k == 3 and len(L) > 4: bpy.data.objects.remove(random.choice(L))
    elif k == 4:
        with vue(): bpy.ops.ed.undo_push(message="a"); O("Dessus").location.x += .1; bpy.ops.ed.undo_push(message="b"); bpy.ops.ed.undo()
    elif k == 6: S().frame_set(random.randrange(1, 60))
    elif k == 7: O("Fondu").active_material.ak_mode = random.choice(["SCREEN", "DIFFERENCE", "NORMAL", "COLOR"])
    elif k == 0: S().camera.rotation_euler.x = random.choice([0, 0, .2])
    else: O("Fondu").location.x = random.uniform(-2, 2)
    W().view_layer.update(); A("VIEW_3D").tag_redraw()
NB = 100 if logiciel() else 400                       # sans carte graphique, 400 gestes dépassent la demi-heure
lance([debut, cadre, *[geste] * NB, lambda: ok(f"{NB} gestes sans tomber", True, f"{N[0]} images fondues")], .06)
