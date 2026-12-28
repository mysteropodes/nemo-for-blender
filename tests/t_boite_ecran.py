"""La boîte derrière un texte, à l'écran : le bouton du volet Texte, sur les mots choisis pendant l'écriture, la carte de l'effet et la grille des modèles. Les captures se regardent"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import boite_pose, cadres, fx, fx_pile, panes, peek
act = lambda: bpy.context.view_layer.objects.active
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.05, .055, .08)); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = bpy.context.object
        o.data.body = "Une boîte sur ces mots"; o.data.size = 1.1; bpy.ops.ed.undo_push(message="pose")
    panes.show(bpy.context, "Texte")
def zone(cle):
    """Le volet qui contient ce panneau → (zone, région, place)"""
    for a in W().screen.areas:
        for r in a.regions if a.type == "NLA_EDITOR" else ():
            q = peek.panel(r, cle) if r.type == "UI" else None
            if q: return a, r, q
    return None, None, None
def dans(f):
    def g():
        with vue(): f()
    return g
def edite():
    o = next(o for o in S().objects if o.type == "FONT"); T.pick(bpy.context, [o]); bpy.ops.object.mode_set(mode="EDIT")
def debut(): bpy.ops.font.move(type="TEXT_BEGIN")
def bouton():
    a, r, _q = zone("AK_PT_boite")
    ok("le volet Texte est là", r is not None)
    with bpy.context.temp_override(window=W(), area=a, region=r): bpy.ops.nemo_kit.box("INVOKE_DEFAULT")
def carte():
    a, r, q = zone("AK_PT_controls"); ok("la carte de l'effet s'affiche", q is not None); return a, r, q
def image():
    """Un clic sur l'image du modèle ouvre la grille"""
    a, r, q = carte(); u = T.px(1); clic(r.x + q[1] + 50 * u, r.y + q[5] - 92 * u)
def anime():
    with vue(): S().frame_set(1); bpy.ops.nemo_kit.box_anim(i=1, out=False, way="6"); S().frame_set(9)
P = lambda k: act().get(f"fx1_{k}")
droite = lambda n: [lambda: touche("RIGHT_ARROW", shift=True)] * n
LA = quand(lambda: zone("AK_PT_boite")[1] is not None, 1, 200)      # le volet s'ouvre quand Blender le peut : sans carte graphique, dix pas ne suffisent pas toujours
trois, dix = (rien,) * 3, (rien,) * 10
deroule([esc, esc, cree, *dix, LA, shot("volet"), bouton, *dix, lambda: ok("une boîte sur tout le texte", [q[1] for q in fx.stack(act())] == ["boite"] and P("par") == 0), shot("carte"), image, *dix, shot("grille"), esc, *trois,
    dans(lambda: [bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=q[0]) for q in fx_pile.stack(act())]), *trois, dans(edite), rien, dans(debut), rien, *droite(3), *trois, lambda: panes.show(bpy.context, "Texte"), *dix, quand(lambda: zone("AK_PT_boite")[1] is not None, 1, 200), shot("ecriture"), bouton, *dix,
    lambda: ok("sur le mot choisi", bpy.context.mode == "OBJECT" and P("par") == 2 and P("lesquels") == "1", (bpy.context.mode, P("par"), P("lesquels"))), shot("mot"),
    lambda: setattr(bpy.context.window_manager, "ak_boite_1", "mots"), lambda: act().__setitem__("fx1_lesquels", ""), lambda: fx.rebuild(act()), *trois, anime, *trois, shot("anime"), lambda: ok("rien de cassé", not skin._error, skin._error)])
