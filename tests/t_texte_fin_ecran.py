"""À l'écran : un exposant sur des lettres choisies pendant l'écriture, puis l'écart entre deux lettres et les retraits dans le volet Texte"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import lettres as Y, lettres_fines as F, paragraphes as P
act = lambda: bpy.context.view_layer.objects.active; W_ = lambda: bpy.context.window_manager; trois = (rien,) * 3
def cree():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.12, .13, .2)); bpy.ops.nemo_kit.add_layer(kind="TEXT"); o = bpy.context.object; o.data.body = "12 m2 d'AVA\nUn second paragraphe"; o.data.size = 1.2; o.location.x = -5; o.data.align_x = "LEFT"; bpy.ops.ed.undo_push(message="pose")
def dans(f):
    def g():
        with vue(): f()
    return g
droite = lambda n, **k: [lambda: touche("RIGHT_ARROW", **k)] * n
marque = lambda i: Y.styles(act())[Y.marks(act())[i] - 1][3] if Y.on(act()) and Y.marks(act())[i] else Y.FIN
deroule([esc, esc, cree, *trois, dans(lambda: bpy.ops.object.mode_set(mode="EDIT")), rien, dans(lambda: bpy.ops.font.move(type="TEXT_BEGIN")), *droite(4), rien, *droite(1, shift=True), *trois, dans(lambda: bpy.ops.nemo_kit.letters_fine(do="SUP")), *trois, esc, *trois, *trois,
    lambda: ok("le 2 de m2 monte, lui seul", marque(4)[0] > 33 and not any(marque(i)[0] for i in (0, 1, 3, 6)), Y.marks(act())), shot("exposant"), dans(lambda: setattr(W_(), "ak_fin_ouvert", True)), dans(lambda: setattr(W_(), "ak_paire", 8)), *trois, dans(lambda: setattr(W_(), "ak_ecart", -150)), *trois,
    lambda: ok("l'écart est sur cette lettre", marque(8)[1] == -150 and W_().ak_ecart == -150, (marque(8), W_().ak_ecart)), dans(lambda: setattr(W_(), "ak_par_avant", 40)), dans(lambda: setattr(W_(), "ak_par_premier", 60)), *trois, *trois, *[lambda: ev(1635, 500), lambda: ev(1635, 500, "WHEELDOWNMOUSE", "PRESS"), rien] * 7, *trois, shot("volet"),
    lambda: ok("les retraits sont là", P.on(act()) and P.lit(act(), "avant") == 40 and "AK Texte" in act().modifiers), dans(lambda: bpy.ops.nemo_kit.letters_fine(do="CAPS")), *trois, shot("capitales"), lambda: ok("petites majuscules partout", Y.montre(act()).startswith("12 M2 D'AVA\nUN SECOND"), Y.montre(act())), lambda: touche("Z", oskey=True), *trois, *trois, lambda: ok("Cmd+Z revient", True), lambda: ok("rien de cassé", not skin._error, skin._error)])
