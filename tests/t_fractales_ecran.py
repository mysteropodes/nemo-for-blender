"""Les fractales dans la fenêtre : on en ajoute une, ses groupes se dessinent, un choix de liste change l'image, Cmd Z revient"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx
act = lambda: bpy.context.view_layer.objects.active
valeur = lambda k: R["o"].get(fx.prop(R["i"], k))


def commence():
    with vue(): bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=1, color=(.02, .02, .03), mode="2D")
    with vue(): bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.3, .3, .35))


def ajoute(kind):
    def g():
        with vue(): bpy.ops.nemo_kit.fx_add(kind=kind)
        o = R["o"] = act(); R["i"] = max(i for i, k, _on in fx.stack(o) if k == kind); bpy.ops.ed.undo_push(message=kind); ok(f"{kind} : ajouté", True)
    return g


def change(key, v):
    def g():
        fx.set_param(R["o"], R["i"], next(q for q in fx.FX[dict((i, k) for i, k, _on in fx.stack(R["o"]))[R["i"]]][3] if q[0] == key), v); bpy.ops.ed.undo_push(message="choix"); ok(f"{key} : changé", valeur(key) == v, valeur(key))
    return g


def annule():
    with vue(): bpy.ops.ed.undo()


def annule_fini(): R["o"] = act(); ok("Cmd Z : le choix d'avant", valeur("lieu") in (0, None), valeur("lieu"))


deroule([commence, rien, ajoute("fractale"), rien, rien, rien, shot("fractale"), change("lieu", 2), rien, rien, annule, rien, annule_fini, ajoute("bruit"), rien, rien, rien, shot("bruit")])
