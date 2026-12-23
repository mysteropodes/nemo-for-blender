"""Animer l'ordre des calques, dans la vraie fenêtre : clic droit sur le numéro, ligne Index, clés, lecture"""
import sys, os, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import index, index_ui, folders, precomp, layers
C = bpy.context; N = bpy.ops.nemo_kit; X = {}
def scene():
    for o in list(bpy.data.objects):
        if not o.get("ak_camera"): bpy.data.objects.remove(o)
    with vue():
        N.comp_settings(preset="16_9", fps=25, seconds=4, color=(.02, .03, .05), mode="2D")
        for n, k, c, x, s in (("Fond", "SOLID", (.05, .09, .2), 0, 1), ("Lune", "ELLIPSE", (.95, .9, .75), 3, 1.2), ("Planète", "ELLIPSE", (.9, .35, .15), 0, 1.7), ("Anneau", "RECT", (.3, .7, .9), 0, 1), ("Titre", "TEXT", (1, 1, 1), 0, 1.4)):
            N.add_layer(kind=k, color=c); o = C.object or W().view_layer.objects.active; o.name = n; o.ak_scale_free = True; o.scale = (s, s, 1) if n != "Anneau" else (2.4, .18, 1); o.location.x = x
        O("Titre").location.y = -4
        c = folders.new(C, [O("Planète"), O("Anneau")], "Saturne"); c.ak_ouvert = True
        o = O("Lune"); [(setattr(o.location, "x", x), o.keyframe_insert("location", frame=f)) for f, x in ((0, -5), (50, 5), (99, -5))]
        layers.sync_stack(S()); S().frame_set(0); T.pick(C, [O("Lune")])
def droit(): x, y = ligne("Lune"); X["m"] = (x + T.px(tl_places.NUM + 5), y); clic(*X["m"], "RIGHTMOUSE")
def menu_vu(): shot("menu")()
def anim(): ev(X["m"][0] + 30, X["m"][1] - 12); esc()
def ajoute():
    with vue(): N.index("EXEC_DEFAULT", True, do="ANIM")
def fin1():
    with vue():
        S().frame_set(50); N.index("EXEC_DEFAULT", True, do="FRONT"); S().frame_set(99); N.index("EXEC_DEFAULT", True, do="HOME"); S().frame_set(60)
        k = precomp.ctl(bpy.data.collections["Saturne 1"]); T.pick(C, [k]); S().frame_set(75); N.index("EXEC_DEFAULT", True, do="FRONT"); S().frame_set(60); T.pick(C, [O("Lune")])
    ok("clés à 0, 50 et 99", [round(q.co.x) for q in index.curve(O("Lune")).keyframe_points] == [0, 50, 99], [tuple(q.co) for q in index.curve(O("Lune")).keyframe_points])
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with C.temp_override(window=W(), area=a, region=r): subs = T.rows(C, r)[1]
    ok("une ligne Index sous le calque et sous le dossier", sum(q[1] == index.PATH for q in subs) == 2, [q[1] for q in subs])
def losange(): S().frame_set(20); X["n"] = len(index.curve(O("Lune")).keyframe_points); col("Lune", skin.K_KEY, index.PATH)
def losange2(): q = index.curve(O("Lune")).keyframe_points; ok("le losange ajoute une clé maintenue", len(q) == X["n"] + 1 and all(k.interpolation == "CONSTANT" for k in q), len(q)); shot("timeline")()
def tirer(): x, y = ligne("Lune", index.PATH); return tire(x + T.px(tl_places.VALUE + 3), y, -T.px(60))
def tire_vu(): ok("tirer la valeur vers la gauche fait monter le calque", O("Lune")[index.KEY] < 4, O("Lune")[index.KEY]); X["v"] = O("Lune")[index.KEY]
def chrono(): col("Lune", tl_places.WATCH, index.PATH)
def chrono2(): ok("chronomètre coupé d'un clic", not index.keyed(O("Lune")) and index.KEY in O("Lune")); touche("Z", oskey=True)
def rechrono(): ok("annuler rend les clés", index.keyed(O("Lune")), index.keyed(O("Lune")))
def image(f):                                             # par la commande de Blender : la vue se redessine comme pour un vrai déplacement
    def g():
        with vue(): bpy.ops.screen.frame_offset(delta=f - S().frame_current)
    return g
def seul(): T.pick(C, []); S().view_layers[0].objects.active = O("Lune")
def lecture():
    with C.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW")):
        t = time.perf_counter()
        for f in range(0, 60): S().frame_set(f); bpy.ops.wm.redraw_timer(type="DRAW_WIN", iterations=1)
        return (time.perf_counter() - t) * 1000 / 60
def vitesse():
    X["a"] = lecture()
    for o in list(S().objects):
        if index.KEY in o: index_ui.off(o)
    layers.sync_stack(S()); X["b"] = lecture(); vite("lecture dans la fenêtre, avec puis sans Index (ms par image)", X["a"] < X["b"] * 1.4 + 3, (round(X["a"], 1), round(X["b"], 1)))
deroule([scene, rien, rien, droit, rien, rien, menu_vu, anim, rien, ajoute, rien, fin1, rien, losange, rien, rien, losange2, ("G", tirer), rien, tire_vu, seul, image(60), rien, rien, shot("f60"), image(80), rien, rien, shot("f80"), image(10), rien, rien, shot("f10"), chrono, rien, rien, chrono2, rien, rien, rien, rechrono, shot("fin"), vitesse], .25)
