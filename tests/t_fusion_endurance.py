# Modes de fusion : une minute de gestes mêlés (calques ajoutés, supprimés, déplacés, modes, annulations, images) pendant que la vue se refait
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_vue
import random, time; random.seed(3); N, T0 = [0, 0], time.time()
def note(*a, vieux=fusion_vue._compose): N[0] += 1; yield from vieux(*a)
fusion_vue._compose = note
def geste():
    if N[1] % 100 == 0: print(f"DIAG {N[1]} gestes, {N[0]} images fondues, {time.time() - T0:.0f} s", flush=True)      # lent ou bloqué : le journal le dit
    N[1] += 1; k = N[1] % 8; L = [o for o in S().objects if o.name.startswith("Passe")]
    if k == 1: o = ajoute("RECT", color=(random.random(), .4, .2)); o.name = f"Passe{N[1]}"; o.active_material.ak_mode = random.choice(["MULTIPLY", "OVERLAY", "HUE", "STENCIL_ALPHA"][:3]); sel(o)
    elif k == 3 and len(L) > 4: bpy.data.objects.remove(random.choice(L))
    elif k == 4:
        with vue(): bpy.ops.ed.undo_push(message="a"); O("Dessus").location.x += .1; bpy.ops.ed.undo_push(message="b"); bpy.ops.ed.undo()
    elif k == 6: S().frame_set(random.randrange(1, 60))
    elif k == 7: O("Fondu").active_material.ak_mode = random.choice(["SCREEN", "DIFFERENCE", "NORMAL", "COLOR"])
    elif k == 0: S().camera.rotation_euler.x = random.choice([0, 0, .2])
    else: O("Fondu").location.x = random.uniform(-2, 2)
    W().view_layer.update(); A("VIEW_3D").tag_redraw()
lance([debut, cadre, *[geste] * 600, lambda: ok("600 gestes sans tomber", True, f"{N[0]} images fondues")], .06)
