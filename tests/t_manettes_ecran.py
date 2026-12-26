"""Manette à la souris : créée depuis le menu, clés choisies au rectangle dans la timeline, bouton « Associer », manche tiré dans la compo ; captures du volet"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
from bl_ext.user_default.nemo_kit import panes, poses, workshop
Q = []; pas = lambda *F: Q.extend(F); att = (rien,) * 4; D = {}
def volet():
    for k in workshop.TOOLS: setattr(bpy.context.window_manager, "ak_open_" + k, k == "poses")
    panes.show(bpy.context, "Outils", "R")
def cree():
    with vue():
        for x in [x for x in S().objects if x.type != "CAMERA"]: bpy.data.objects.remove(x)
        S().frame_end = 120; add = bpy.ops.nemo_kit.add_layer
        for n, x, k in (("Oeil", -3, "ELLIPSE"), ("Bouche", 1, "RECT")):
            add("EXEC_DEFAULT", kind=k, color=(1, .5, .2)); o = bpy.context.object; o.name = n; o.scale = (.4, .4, 1); D[n] = o.name
            for f, (dx, dy) in zip((0, 20, 30, 40, 50, 60, 110), ((3, 3), (0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (3, 3))): o.location = (x + dx, dy, 0); o.keyframe_insert("location", frame=f)
        add("EXEC_DEFAULT", kind="JOY"); D["m"] = bpy.context.object.name; bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="SLIDER"); D["c"] = bpy.context.object.name; T.pick(bpy.context, [O(D["m"])])
    for n in ("Oeil", "Bouche"): T.show(O(n), ["location"])
    volet(); S().frame_set(20)
pas(cree, *att, *att, shot("m_vide"), lambda: ok("la manette vide, seule choisie", [o.name for o in T.picked_layers(bpy.context)] == [D["m"]], [o.name for o in T.picked_layers(bpy.context)]))
def boite():
    """Du vide sous les lignes jusqu'à la première ligne de clés, de l'image 15 à l'image 70"""
    r = G("DOPESHEET_EDITOR", "WINDOW"); a, b = ligne("Oeil", "location")[1], ligne("Bouche", "location")[1]; X = [r.x + T.x_of(r, f) for f in (15, 70)]; lo, hi = min(a, b) - T.px(26), max(a, b) + T.px(6)
    D["av"] = S().ak_defile, round(lo - r.y), round(hi - r.y); return tire(X[1], lo, X[0] - X[1], hi - lo)
pas(geste(boite), *att, lambda: ok("rectangle : cinq instants choisis sur deux calques", ({round(k.co.x) for _f, k in T.picked_keys(bpy.context)}, sorted(o.name for o in T.picked_layers(bpy.context))) == ({20, 30, 40, 50, 60}, sorted(["Bouche", "Oeil"])), ({round(k.co.x) for _f, k in T.picked_keys(bpy.context)}, [o.name for o in T.picked_layers(bpy.context)], (D["av"], S().ak_defile), [round(ligne(n, "location")[1]) for n in ("Oeil", "Bouche")], [(q.y, q.height) for q in (G("DOPESHEET_EDITOR", "WINDOW"),)])), shot("m_cles"))
def bouton():
    """Le bouton « Manette 1 » du volet"""
    with vue(): bpy.ops.nemo_kit.poses("INVOKE_DEFAULT", kind="LINK", hand=D["m"])
pas(bouton, *att, lambda: ok("les deux calques suivent la manette", len(poses.followers(bpy.context, O(D["m"]))) == 2 and bpy.context.object.name == D["m"]), shot("m_liee"))
def manche():
    r = G("VIEW_3D", "WINDOW"); h = O(D["m"]); v = A("VIEW_3D").spaces.active.region_3d; p = [location_3d_to_region_2d(r, v, h.parent.matrix_world @ Vector(q)) for q in ((0, 0, 0), (1, 0, 0))]
    return tire(r.x + p[0].x, r.y + p[0].y, p[1].x - p[0].x)
pas(geste(manche), *att, lambda: ok("tirer le manche à droite : les deux calques vont à leur pose « droite »", abs(O("Oeil").location.x + 2) < .02 and abs(O("Bouche").location.x - 2) < .02, (O(D["m"]).location.x, O("Oeil").location.x, O("Bouche").location.x)), shot("m_tiree"))
def un():
    with vue(): O("Bouche"); bpy.ops.nemo_kit.poses_free(do="KEYS"); T.pick(bpy.context, [O("Bouche")]); T.drop_keys(bpy.context)
pas(un, *att, lambda: ok("retrouver les poses : la manette vide reste là", D["m"] in bpy.data.objects and len(T.curves_for(O("Bouche"), "location")[0].keyframe_points) == 7), shot("m_calque"))
deroule(Q, .18)
