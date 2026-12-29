"""Quitter Blender pendant que les bords d'un mode de fusion se lissent encore : rien de la carte graphique ne doit survivre au kit, sinon Blender tombe en se fermant. L'essai va jusqu'au bout si Blender sort sans erreur"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import fusion_tranches, fusion_vue
def monte():
    AG.reglages().apercu = False; compo(n=10); ajoute("GRADIENT", "Fond", color=(.1, .2, .6))
    for i in range(3): o = ajoute("ELLIPSE", f"L{i}", color=(.9, .3 * i, .2), x=i * 2 - 2, s=.4); o.active_material.ak_mode = "SCREEN"
    recadre()
def suspendu():
    """Un lissage commencé, pas fini : ses toiles ne sont pas dans la réserve"""
    j = fusion_vue._view.get("job"); return not fusion_vue.LIVE or bool(getattr(j, "gi_frame", None) and j.gi_frame.f_locals.get("mine"))
def quitte():
    ok("un lissage est en suspens", suspendu()); fusion_vue.COUVERTE[:] = [True]; print("FIN", flush=True)
    sys.unraisablehook = lambda e: print("ECHEC", e.exc_value, flush=True); bpy.ops.wm.quit_blender()
lance([monte, rien, quand(suspendu, 1, 200), quitte, rien], .1)
