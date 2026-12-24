"""Remappage temporel comme on le fait à la main : Cmd+Alt+T sur un dossier et sur une suite d'images, la ligne dans la timeline, la valeur tirée à la souris, le graphe, le menu."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
import numpy as np
from bl_ext.user_default.nemo_kit import folder_time as ft, folders, footage, precomp, remap
C = bpy.context
act = lambda: C.view_layer.objects.active
def suite():
    D = OUT + "/suite"; os.makedirs(D, exist_ok=True)
    for f in range(1, 41):
        im = bpy.data.images.new("t", 64, 64); a = np.ones((64, 64, 4), np.float32); a[..., :3] = .15; a[:, :int(64 * f / 40), 0] = 1; im.pixels.foreach_set(a.ravel()); im.filepath_raw = f"{D}/v_{f:03d}.png"; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    return D + "/v_001.png"
def monde():
    S().frame_end = 100; S().frame_set(0)
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT", color=(1, .4, .1)); a = act(); a.name = "Carre"; a.scale = (.12, .12, 1); a.ak_scale_free = True
        for f, x in ((0, -6), (99, 6)): a.location.x = x; a.keyframe_insert("location", index=0, frame=f)
        bpy.ops.nemo_kit.add_layer(kind="ELLIPSE", color=(.1, .6, 1)); b = act(); b.name = "Rond"; b.scale = (.12, .12, 1); b.location.y = -2
        T.give_span(b, S()); T.set_span(b, 20, 60)
        c = folders.new(C, [a, b], "Scene 1"); R["c"], R["k"] = c, precomp.ctl(c)
        v = footage.add_image(C, suite(), True); v.name = "Suite"; v.location.y = 2; v.scale *= .3; R["v"] = v; remap.bind(v, S()); remap.fit(v, S())
        T.pick(C, [R["k"]]); C.view_layer.objects.active = R["k"]
def lu(n): S().frame_set(S().frame_current); return bpy.data.objects[n].evaluated_get(C.evaluated_depsgraph_get()).location.x
fc = lambda o: next(iter(T.curves_for(o, remap.PATH)), None)
def v_t(): f = fc(R["k"]); ok("Cmd+Alt+T sur un dossier : deux clés aux bords", f and [q.co.x for q in f.keyframe_points] == [0, 100], f and [q.co.x for q in f.keyframe_points]); ok("la ligne s'ouvre", remap.PATH in T.shown(R["k"]))
def tire_valeur():
    def g():
        x0, y = ligne(R["k"].name, remap.PATH); R["avant"] = R["k"]["ak_remap"]; return tire(x0 + T.px(tl_places.VALUE + 12), y, -60)
    return geste(g)
def v_tire(): f = fc(R["k"]); ok("valeur tirée à la souris : une clé de plus", len(f.keyframe_points) == 3 and abs(R["k"]["ak_remap"] - R["avant"]) > .05, ([(q.co.x, round(q.co.y, 2)) for q in f.keyframe_points], R["avant"]))
def droit(n):
    def f(): x0, y = ligne(n, T.ROW_FOLDER); clic(x0 + T.px(tl_places.NAME + 60), y, "RIGHTMOUSE")
    return f
def choisir(o):
    def f(): T.pick(C, [R[o]]); C.view_layer.objects.active = R[o]
    return f
def graphe():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.nemo_kit.graph_switch()
def menu_temps():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.wm.call_menu(name="AK_MT_remap")
Q = [esc, monde, rien, rien, lambda: touche("T", oskey=True, alt=True), rien, rien, v_t, lambda: S().frame_set(50), rien, shot("dossier"), tire_valeur(), rien, rien, v_tire, shot("dossier_tire"),
     lambda: ok("le contenu suit", abs(lu("Carre") - next(q for q in T.curves_for(O("Carre"), "location")).evaluate(ft.image(R["k"], 50))) < .01 and abs(ft.image(R["k"], 50) - 50) > 1, (lu("Carre"), ft.image(R["k"], 50))),
     lambda: droit(R["c"].name)(), rien, rien, shot("menu_dossier"), esc, menu_temps, rien, rien, shot("menu_temps"), esc, graphe, rien, rien, shot("graphe"), graphe, rien,
     choisir("v"), lambda: touche("T", oskey=True, alt=True), rien, rien, lambda: ok("Cmd+Alt+T sur une suite d'images", fc(R["v"]) is not None and remap.PATH in T.shown(R["v"]), fc(R["v"])), shot("suite"), rien]
deroule(Q, .15)
