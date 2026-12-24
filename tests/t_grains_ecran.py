"""Particules dans une vraie fenêtre : le panneau, les groupes repliés, la timeline. AK_OUT = dossier des captures."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx, fx_grains_table as table, fx_grains_ui as gui, fx_groupes, fx_groupes_ui, panes, tl_data
o = lambda: O("Rectangle")
i = lambda: next(n for n, k, _on in fx.stack(o()) if k == table.KIND)
def vue(): return bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW"))
def montrees(): return sum(s[0] == o() for s in T.rows(bpy.context, G("DOPESHEET_EDITOR", "CHANNELS"))[1])
def cree():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.nemo_kit.fx_add(kind=table.KIND); gui.model(o(), i(), "Magie", S())
    S().frame_set(30); panes.show(bpy.context, "Effets"); touche("E")
def v_pose(): ok("l'effet est posé", len(fx.stack(o())) == 1, fx.stack(o())); R["n"] = montrees(); ok("la timeline montre ses lignes", R["n"] > 3, R["n"]); shot("g_ouvert")()
def replie(): fx_groupes_ui.fold(o(), i(), "emet", True); [a.tag_redraw() for a in W().screen.areas]
def v_replie(): ok("replier les groupes raccourcit la timeline", montrees() < R["n"], (montrees(), R["n"])); shot("g_replie")()
def ouvre(): fx_groupes_ui.fold(o(), i(), "grain", False); [a.tag_redraw() for a in W().screen.areas]
def v_ouvre(): ok("un seul groupe ouvert", not fx_groupes.folded(tl_data.plis(o()), i(), "grain") and fx_groupes.folded(tl_data.plis(o()), i(), "emet")); shot("g_grain")()
def change(nom):
    def f(): gui.model(o(), i(), nom, S()); S().frame_set(40)
    return f
def bord(): return A("VIEW_3D").spaces.active.overlay.show_outline_selected
def v_bord(): ok("pas de liseré autour des grains", not bord()); o().select_set(False)
def v_bord2(): ok("le liseré revient quand le calque n'est plus choisi", bord()); A("VIEW_3D").spaces.active.overlay.show_outline_selected = False; o().select_set(True)
def v_bord3(): o().select_set(False)
def v_bord4(): ok("éteint par l'utilisateur, il le reste", not bord()); A("VIEW_3D").spaces.active.overlay.show_outline_selected = True; o().select_set(True)
rien = lambda: None
lance([esc, esc, cree, rien, rien, rien, v_pose, rien, replie, rien, rien, v_replie, ouvre, rien, rien, v_ouvre, change("Feu"), rien, rien, rien, shot("g_feu"), rien, change("Neige"), rien, rien, rien, shot("g_neige"), v_bord, rien, rien, v_bord2, rien, rien, v_bord3, rien, rien, v_bord4])
