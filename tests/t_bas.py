"""Le bas de la timeline est vide ; la lecture et les outils de clés sont en haut."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
def ok(n, c, i=""): print("RESULTAT", "ok" if c else "ECHEC", n, i, flush=True)
def vue(): return bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW"))
N = ("Rectangle", "Ellipse", "Texte")
def cree():
    with vue():
        for k in ("TEXT", "ELLIPSE", "RECT"): bpy.ops.nemo_kit.add_layer(kind=k)
    for n in N:
        o = O(n); T.give_span(o, S()); T.set_span(o, 10, 200)
        for f, x in ((20, 200), (60, 900), (120, 1500)): o.ak_x = x; o.keyframe_insert("location", frame=f)
        T.show(o, {"location"})
        for fc in T.curves_of(o):
            for k in fc.keyframe_points: k.select_control_point = False
    T.redraw()
def sans(): ok("barre de lecture de Blender cachée", G("DOPESHEET_EDITOR", "FOOTER") is None or G("DOPESHEET_EDITOR", "FOOTER").height <= 1); from bl_ext.user_default.nemo_kit import keybar; ok("aucune clé choisie : pas d'outils", not keybar.chosen(bpy.context))
def choisit():
    for n in N:
        for fc in T.curves_of(O(n)):
            for k in fc.keyframe_points: k.select_control_point = True
    T.pick(bpy.context, [O(n) for n in N]); T.redraw()
def outil():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")):
        bpy.ops.nemo_kit.key_tool("EXEC_DEFAULT", True, kind="HOLD"); a = {k.interpolation for fc in T.curves_of(O("Texte")) for k in fc.keyframe_points}
        bpy.ops.nemo_kit.key_tool("EXEC_DEFAULT", True, kind="EASE"); b = {k.interpolation for fc in T.curves_of(O("Texte")) for k in fc.keyframe_points}
    ok("maintien puis lissage", a == {"CONSTANT"} and b == {"BEZIER"}, (a, b))
def deux(): bpy.ops.nemo_kit.mode2d(on=True)
def un(): bpy.ops.nemo_kit.mode2d(on=False)
def graphe(): 
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.nemo_kit.graph_switch()
rien = lambda: None
lance([cree, rien, rien, sans, shot("repos"), choisit, rien, shot("cles"), outil, graphe, rien, rien, shot("graphe"), graphe, deux, rien, rien, shot("deux"), un])
