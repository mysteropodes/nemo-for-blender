"""Duplicateur animé dans une vraie fenêtre : le volet, ses groupes, ses modèles, ses lignes dans la timeline. AK_OUT = dossier des captures."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import cloneur_table as table, fx, fx_groupes_ui, panes
o = lambda: O("Rectangle")
i = lambda: next(n for n, k, _on in fx.stack(o()) if k == table.KIND)
def vue(): return bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW"))
def montrees(): return sum(s[0] == o() for s in T.rows(bpy.context, G("DOPESHEET_EDITOR", "CHANNELS"))[1])
def cree():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.nemo_kit.fx_add(kind=table.KIND)
    panes.show(bpy.context, "Effets"); touche("E")
def v_pose(): R["n"] = montrees(); ok("la timeline montre ses réglages", R["n"] > 3, R["n"]); shot("cl_pose")()
def modele(nom):
    def f():
        with vue(): bpy.ops.nemo_kit.cloneur_model("EXEC_DEFAULT", i=i(), name=nom)
        fx.set_param(o(), i(), next(q for q in table.PARAMS if q[0] == "venue"), 0.0); o().keyframe_insert(fx.path(i(), "venue"), frame=1)
        fx.set_param(o(), i(), next(q for q in table.PARAMS if q[0] == "venue"), 100.0); o().keyframe_insert(fx.path(i(), "venue"), frame=60); S().frame_set(34)
    return f
def replie(): fx_groupes_ui.fold(o(), i(), "cldispo"); fx_groupes_ui.fold(o(), i(), "clprog"); [a.tag_redraw() for a in W().screen.areas]
def v_replie(): ok("un groupe replié raccourcit la timeline", montrees() != R["n"], (montrees(), R["n"])); shot("cl_groupes")()
rien = lambda: None
lance([esc, esc, cree, rien, rien, rien, v_pose, rien, modele("Grille qui éclot"), rien, rien, rien, shot("cl_modele"), rien, replie, rien, rien, v_replie,
       modele("Globe"), rien, rien, rien, rien, lambda: ok("un modèle en 3D ouvre la profondeur", o().get("ak_3d") and "gx" in {q[0] for q in fx.params(table.KIND, o(), i())}), shot("cl_globe")])
