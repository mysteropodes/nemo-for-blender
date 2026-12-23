"""Le menu des expressions, vu : captures du menu et des prêtes, puis insertion dans la timeline"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import exprs, expr_field
D = "DOPESHEET_EDITOR"; Q = []; pas = lambda *F: Q.extend(F); att = (rien,) * 5
def cree():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.context.object.name = "Carré"; T.show(O("Carré"), {units.ROT})
def menu(n):
    def f():
        expr_field.aim[:] = "Carré", units.ROT; W().cursor_warp(700, 700)
        with bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW")): bpy.ops.wm.call_menu(name=n)
    return f
def prend():
    from bl_ext.user_default.nemo_kit.expr_words import MODELS, commented
    with bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW")): bpy.ops.nemo_kit.expr_insert(text=commented(list(MODELS.values())[4][1][2]), whole=True)
pas(esc, cree, *att, *att, menu("AK_MT_words"), *att, *att, shot("menu"), esc, *att, menu("AK_MT_ready4"), *att, *att, shot("famille"), esc, *att, menu("AK_MT_words3"), *att, *att, shot("mots"), esc, *att, prend, *att)
pas(lambda: ok("insérée depuis la timeline", (exprs.rec(O("Carré"), units.ROT) or {}).get("t", "").startswith("amp = 15;  // "), exprs.recs(O("Carré"))), shot("champ"))
deroule(Q)
