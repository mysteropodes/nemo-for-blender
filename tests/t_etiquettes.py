"""Couleurs des images clés et volet Texte, dans la vraie interface."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import fx, keylabels as K, text_range as tr
Q = []; pas = lambda *F: Q.extend(F)
X = lambda f: G("DOPESHEET_EDITOR", "WINDOW").x + T.x_of(G("DOPESHEET_EDITOR", "WINDOW"), f)
C = lambda n="Titre", p="location": [[K.get(k) for k in c.keyframe_points] for c in T.curves_for(O(n), p)]
XS = lambda n="Titre", p="location": [round(k.co.x) for k in T.curves_for(O(n), p)[0].keyframe_points]
def dope():
    return bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW"))
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=(.12, .13, .2)); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = bpy.context.object; o.name = "Titre"; o.data.body = "Nemo Kit"; o.data.size = 1.3; o.data.align_x = "CENTER"
        for f, x in ((5, -1), (25, 0), (45, .5), (65, 1)): o.location.x = x; o.keyframe_insert("location", frame=f)
        S().frame_set(1); T.show(o, {"location"})
def choisir(*L):
    for c in T.curves_for(O("Titre"), "location"):
        for k in c.keyframe_points: k.select_control_point = round(k.co.x) in L
def op(nom, **k):
    with dope(): return getattr(bpy.ops.nemo_kit, nom)("EXEC_DEFAULT", True, **k)
pas(esc, esc, cree, rien, rien, rien, lambda: choisir(5, 45), lambda: op("key_label", n=1), lambda: choisir(25), lambda: op("key_label", n=4), rien, shot("cles"),
    lambda: ok("couleurs posees", C() == [[1, 4, 1, 0]] * 3, C()), lambda: choisir(5), lambda: op("key_pick", do="LABEL"), lambda: ok("selection par couleur", [k.select_control_point for k in T.curves_for(O("Titre"), "location")[0].keyframe_points] == [True, False, True, False]),
    lambda: choisir(25), rien, geste(lambda: tire(X(25), ligne("Titre", "location")[1], X(35) - X(25))), rien, rien, rien, rien, rien, rien, rien, lambda: ok("deplacee, elle garde sa couleur", XS() == [5, 35, 45, 65] and C()[0] == [1, 4, 1, 0], (XS(), C())),
    lambda: choisir(35, 45), lambda: S().frame_set(75), rien, lambda: touche("C", "DOPESHEET_EDITOR", oskey=True), rien, rien, lambda: touche("V", "DOPESHEET_EDITOR", oskey=True), rien, rien, rien, lambda: ok("collee avec sa couleur", XS() == [5, 35, 45, 65, 75, 85] and C()[0] == [1, 4, 1, 0, 4, 1], (XS(), C())),
    lambda: choisir(5, 35, 45, 65, 75, 85), lambda: op("key_pick", do="NTH", n=3), lambda: ok("une sur trois", [k.select_control_point for k in T.curves_for(O("Titre"), "location")[0].keyframe_points] == [True, False, False, True, False, False]),
    lambda: clic(X(5), ligne("Titre", "location")[1], "RIGHTMOUSE"), rien, rien, rien, shot("menu"), esc, rien, lambda: choisir(5), lambda: op("key_label", n=0), lambda: ok("couleur retiree", C()[0][0] == 0))
def sans():
    bpy.data.actions.remove(O("Titre").animation_data.action); T.show(O("Titre"), set()); S().frame_set(1); O("Titre").location.x = 0
def monte():
    with vue(): bpy.ops.nemo_kit.animate_text("EXEC_DEFAULT", True, style="UP", by="0", out="IN")
P = lambda k: fx.path(1, k)
def lignes():
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): return [s[1] for s in T.rows(bpy.context, r)[1] if s[0].name == "Titre"]
def tab():
    from bl_ext.user_default.nemo_kit import panes
    return [r.active_panel_category for a in W().screen.areas if panes.side_of(a) == "R" for r in a.regions if r.type == "UI"]
def ajoute(): 
    with vue(): bpy.ops.nemo_kit.animator("EXEC_DEFAULT", True, do="PROP", i=1, key="t_rot")
def tape(): O("Titre").data.body = "Tout suit"
def sortie():
    with vue(): S().frame_set(50); bpy.ops.nemo_kit.animate_text("EXEC_DEFAULT", True, style="TURN", by="1", out="OUT")
pas(sans, rien, monte, rien, rien, rien, rien, lambda: ok("volet Texte ouvert", tab() == ["Texte"], tab()), lambda: ok("lignes de l'animateur", P("t_decalage") in lignes() and any(p.startswith(skin.FX_ROW) for p in lignes()), lignes()), lambda: S().frame_set(9), rien, rien, rien, shot("texte"),
    lambda: S().frame_set(12), lambda: col("Titre", tl_places.WATCH, P("t_decalage")), rien, rien, rien, lambda: ok("chronometre : enleve les cles", not T.curves_for(O("Titre"), P("t_decalage"))), lambda: touche("Z", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z les remet", len(T.curves_for(O("Titre"), P("t_decalage"))) == 1),
    ajoute, rien, rien, lambda: ok("propriete ajoutee en ligne", P("t_rot") in lignes(), lignes()), tape, rien, rien, rien, lambda: ok("texte retape suivi", tr.inputs(O("Titre").modifiers[tr.FIRST])["Texte"].value == "Tout suit"), shot("texte2"),
    sortie, rien, rien, rien, lambda: S().frame_set(58), rien, rien, rien, shot("texte3"), lambda: ok("deux animateurs", len(tr.animators(O("Titre"))) == 2))
def double():
    with vue(): bpy.ops.nemo_kit.edit_text("INVOKE_DEFAULT")
pas(double, rien, rien, lambda: ok("texte modifiable sur place", O("Titre").mode == "EDIT", O("Titre").mode), shot("edition"), lambda: touche("ESC"), rien, rien, lambda: ok("Echap en sort", O("Titre").mode == "OBJECT", O("Titre").mode))
deroule(Q)
