"""Le soulignement, à l'écran : le bouton du volet Texte, la carte de l'effet, ses boutons, les lettres choisies pendant l'écriture. Les captures se regardent"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import fx_pile, panes, peek, souligne_pose as pose
act = lambda: bpy.context.view_layer.objects.active
P = lambda i, k: act().get(fx_pile.prop(i, k))


def zone(cle):
    """Le volet qui contient ce panneau → (zone, région, place)"""
    for a in W().screen.areas:
        for r in a.regions if a.type == "NLA_EDITOR" else ():
            q = peek.panel(r, cle) if r.type == "UI" else None
            if q: return a, r, q
    return None, None, None


def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.05, .055, .08)); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = bpy.context.object
        o.data.body = "Mon voyage"; o.data.size = 1.6; bpy.ops.ed.undo_push(message="pose")
    panes.show(bpy.context, "Texte")


def dans(cle, f):
    """f() comme si on cliquait dans ce panneau"""
    def g():
        a, r, _q = zone(cle); ok("le volet " + cle + " est là", r is not None)
        with bpy.context.temp_override(window=W(), area=a, region=r): f()
    return g


def edite():
    with vue(): T.pick(bpy.context, [next(o for o in S().objects if o.type == "FONT")]); bpy.ops.object.mode_set(mode="EDIT")
    with vue(): bpy.ops.font.move(type="TEXT_BEGIN")


O = bpy.ops.nemo_kit
LA = quand(lambda: zone("AK_PT_boite")[1] is not None, 1, 200)      # le volet s'ouvre quand Blender le peut
CARTE = quand(lambda: zone("AK_PT_controls")[1] is not None, 1, 200)
trois, dix = (rien,) * 3, (rien,) * 10
deroule([esc, esc, cree, *dix, LA, *dix, shot("volet"), dans("AK_PT_boite", lambda: O.underline("INVOKE_DEFAULT")), *dix, CARTE, *dix,
    lambda: ok("tout le texte souligné", pose.lines(act()) == [1] and P(1, "lesquels") == "", pose.lines(act())), shot("carte"),
    dans("AK_PT_controls", lambda: O.underline_look("INVOKE_DEFAULT", i=1, look="vague")), *dix, lambda: ok("l'allure change", P(1, "style") == 3, P(1, "style")), shot("vague"),
    dans("AK_PT_controls", lambda: O.underline_trace("INVOKE_DEFAULT", i=1)), *trois, lambda: S().frame_set(8), *dix, lambda: ok("il se dessine", 0 < P(1, "fin") < 100, P(1, "fin")), shot("dessine"),
    dans("AK_PT_controls", lambda: O.fx_edit(do="REMOVE", i=1)), *trois, lambda: ok("enlevé", pose.lines(act()) == [], pose.lines(act())), edite, *trois, *[lambda: touche("RIGHT_ARROW", shift=True)] * 3, *trois, lambda: panes.show(bpy.context, "Texte"), *dix, LA, *dix, shot("ecriture"),
    dans("AK_PT_boite", lambda: O.underline("INVOKE_DEFAULT")), *dix, CARTE, *dix, lambda: ok("sur le mot choisi", pose.lines(act()) == [1] and P(1, "lesquels") == "1", (P(1, "par"), P(1, "lesquels"))), shot("mot"),
    lambda: ok("rien de cassé", not skin._error, skin._error)])
