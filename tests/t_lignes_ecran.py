"""Avec fenêtre : dépliée, une compo posée plus tard montre ses barres et ses clés au temps de la timeline, là où on les tire."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, comp_lien, folder_time as ft, temps_lecture, folders, gestures, graph, layers, precomp, tl_gestes, tl_rows
Q = []; pas = lambda *F: Q.extend(F); D = bpy.data; K = {}
def lay(k, n, color, x, y, s):
    with vue(): bpy.ops.nemo_kit.add_layer(kind=k, color=color)
    o = bpy.context.view_layer.objects.active; o.name = n; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def cree():
    H = S(); H.name = "Film"; H.frame_start, H.frame_end = 1, 125; lay("SOLID", "Fond", (.03, .05, .12), 0, 0, 1); K["H"] = H
    B = D.scenes.new("Logo"); comp.setup(B, 1100, 700, 25, 4, (0, 0, 0), "2D", 1); B.ak_timeline = True; W().scene = B
    a = lay("RECT", "Carré", (1, .25, .2), -2.6, .6, .5); b = lay("ELLIPSE", "Rond", (.15, .5, 1), 2.4, .6, .5)
    for f, v in ((1, -4), (40, 1)): a.location.x = v; a.keyframe_insert("location", index=0, frame=f)
    T.give_span(b, B); T.set_span(b, 15, 60); layers.sync_stack(B); W().scene = H
    with vue(): k = K["k"] = cl.place(bpy.context, B, frame=21); T.show(next(o for o in cl.every(cl.scan(H, k)) if comp_lien.title(o) == "Carré"), ["location"])
    precomp.folder(k, H).ak_ouvert = True; H.frame_set(41); T.drop_keys(bpy.context); T.redraw()
HH = lambda: D.scenes["Film"]
KK = lambda: cl.uses(HH())[0]
def dedans(n): return next(o for o in cl.every(cl.scan(HH(), KK())) if comp_lien.title(o) == n)
def R(): return G("DOPESHEET_EDITOR", "WINDOW")
def ligne(o, p=None):
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=R()): rows, subs, *_ = T.rows(bpy.context, R())
    q = next((r[2], r[3]) for r in rows if r[1] == o) if p is None else next((s[2], s[3]) for s in subs if s[0] == o and s[1] == p); return R().y + sum(q) / 2
X = lambda f: R().x + T.x_of(R(), f)
def sous(f, y):
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=R()): return gestures.hit(bpy.context, X(f) - R().x, y - R().y)
def cles(): return sorted(round(k.co.x) for fc in T.curves_of(D.objects["Carré"]) for k in fc.keyframe_points)
def rep():
    c, r = dedans("Carré"), dedans("Rond"); ok("décalage de 20 images", T.late(c) == 20 and T.late(r) == 20 and T.late(KK(), T.BAR) == 0 and T.late(D.objects["Fond"]) == 0, (T.late(c), tl_rows.late_)); z = sous(21, ligne(c, "location")), sous(60, ligne(c, "location")), sous(1, ligne(c, "location")); ok("les clés 1 et 40 se prennent à 21 et 60", all(q and q[0] == "KEY" for q in z[:2]) and (z[0][1][3], z[1][1][3]) == (1, 40) and not (z[2] and z[2][0] == "KEY"), z)
    ok("le bord de Rond est à 35", (sous(35, ligne(r)) or (0,))[0] == "EDGE" and (sous(15, ligne(r)) or (0,))[0] != "EDGE", (sous(35, ligne(r)), sous(15, ligne(r)))); p = []; temps_lecture.heads(bpy.context, type("P", (), {"rect": lambda s, *a: p.append(a), "dot": lambda s, *a: p.append(a)})(), X, *(lambda q: q[:2])(T.rows(bpy.context, R())), lambda a, b: True, T.px, (1, 1, 1, 1)); ok("plus de seconde tête de lecture", not p, p)
def aim():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=R()): r = tl_gestes.magnet(bpy.context, [61 + 1], -1); ok("l'aimant vise la clé là où elle se voit", r == (-2, 60) or r[1] in (60, 61), r)
pas(esc, esc, cree, rien, rien, rien, shot("lignes"), rep, aim)
pas(geste(lambda: tire(X(60), ligne(dedans("Carré"), "location"), X(70) - X(60))), rien, rien, rien, lambda: ok("clé tirée de 60 à 70 : 50 dans la compo", cles() == [1, 50], cles()), shot("lignes_cle"))
pas(lambda: touche("Z", oskey=True), rien, rien, rien, rien, lambda: ok("Cmd+Z la remet", cles() == [1, 40], cles()))
pas(geste(lambda: tire(X(55), ligne(dedans("Rond")), X(60) - X(55))), rien, rien, rien, lambda: ok("barre tirée de 5 images", T.span_of(D.objects["Rond"], D.scenes["Logo"]) == (20, 65), T.span_of(D.objects["Rond"], D.scenes["Logo"])))
def pose():
    with vue(): T.pick(bpy.context, [dedans("Rond")]); bpy.ops.nemo_kit.key_here(prop="P")
pas(pose, rien, rien, lambda: ok("clé posée à la tête (41) : 21 dans la compo", {round(k.co.x) for fc in T.curves_of(D.objects["Rond"]) for k in fc.keyframe_points} == {21}, [k.co.x for fc in T.curves_of(D.objects["Rond"]) for k in fc.keyframe_points]))
def saute():
    with vue(): T.pick(bpy.context, [dedans("Carré")]); bpy.ops.nemo_kit.keys_jump(next=True)
pas(saute, rien, lambda: ok("clé suivante : la tête va à 60", S().frame_current == 60, S().frame_current))
def courbes():
    S().ak_graph = True; T.redraw()
pas(courbes, rien, rien, rien, lambda: ok("courbes au temps de la timeline", graph.late(bpy.context) == 20), shot("lignes_courbes"), lambda: setattr(S(), "ak_graph", False), rien)
def coupe():
    S().frame_set(50)
    with vue(): T.pick(bpy.context, [dedans("Rond")]); bpy.ops.nemo_kit.layer_edge(mode="TRIM_IN")
pas(coupe, rien, rien, lambda: ok("coupé avant 50 : 30 dans la compo", T.span_of(D.objects["Rond"], D.scenes["Logo"])[0] == 30, T.span_of(D.objects["Rond"], D.scenes["Logo"])))
def ouvre(): W().scene = D.scenes["Logo"]
pas(ouvre, rien, rien, lambda: ok("ouverte seule : son propre temps", not any(tl_rows.late_.values()), tl_rows.late_))
deroule(Q)
