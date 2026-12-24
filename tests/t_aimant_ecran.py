"""Aligner (Snapping) : déplacer, redimensionner et bouger l'ancrage accrochent ; Cmd inverse ; Maj, Échap ; 200 calques"""
import sys, os, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import anchor, ancre, snap, tools, viewer, rulers
def pt(v): r = G("VIEW_3D", "WINDOW"); q = P2(r, A("VIEW_3D").spaces.active.region_3d, v); return r.x + q.x, r.y + q.y
def boite(n):
    W().view_layer.update(); o = O(n); C = [o.matrix_world @ v for v in snap.corners(o)]; s = S().render
    return min(c.x for c in C) * 100 + s.resolution_x / 2, max(c.x for c in C) * 100 + s.resolution_x / 2, s.resolution_y / 2 - max(c.y for c in C) * 100, s.resolution_y / 2 - min(c.y for c in C) * 100
def ech():
    with vue(): f = viewer.frame(bpy.context)
    return (f[2] - f[0]) / S().render.resolution_x                                              # pixels d'écran par pixel de compo
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        S().tool_settings.use_keyframe_insert_auto = False; snap.prefs().snapping = True; S().camera.data.show_safe_areas = False
        for n, x, y, e in (("Mur", 1500, 300, .5), ("Carre", 500, 700, .3)): bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = n; o.ak_x, o.ak_y = x, y; o.scale = (e, e, 1)
def seul(*L):
    def f():
        for o in S().objects: o.select_set(o.name in L)
        W().view_layer.objects.active = O(L[0])
    return f
def pose(n, x, y, r=0, e=None):
    def f():
        o = O(n); o.ak_x, o.ak_y, o.ak_r = x, y, r
        if e: o.scale = (e, e, 1)
    return f
def bouge(n, dx, dy, fin=True, **m):
    """Glisser le calque de dx, dy pixels de compo"""
    def f(): k = ech(); W().view_layer.update(); x, y = pt(O(n).matrix_world @ (sum(snap.corners(O(n)), Vector()) / 4)); return tire(x + 12, y + 7, dx * k, -dy * k, fin, **m)
    return f
def lacher(): ev(0, 0, "LEFTMOUSE", "RELEASE")
def v(nom, f): return lambda: ok(nom, *f())
def bords():                                                                                      # à 5 px d'écran du bord gauche de Mur
    a, b = boite("Carre"), boite("Mur"); R["dx"] = b[0] - a[1] - 5 / ech(); return bouge("Carre", R["dx"], 0, False)()
def v_bord(): a, b = boite("Carre"), boite("Mur"); ok("bord contre bord", abs(a[1] - b[0]) < .1, (a, b)); ok("un trait rose pendant l'accroche", any(x0 == x1 or abs(x0 - x1) < .01 for x0, _a, x1, _b in snap.live), snap.live)
def fin(n="Carre"):
    x, y = pt(ancre.world(O(n))); ev(x, y, "LEFTMOUSE", "RELEASE")
def v_fin(): ok("traits partis apres le geste", not snap.live, snap.live)
def libre(**m):
    def f(): a, b = boite("Carre"), boite("Mur"); R["x"] = O("Carre").ak_x; R["dx"] = b[0] - a[1] - 5 / ech(); return bouge("Carre", R["dx"], 0, **m)()
    return f
def v_cmd(): ok("Cmd inverse : pas d'accroche", abs(O("Carre").ak_x - R["x"] - R["dx"]) < 1.2 / ech(), (O("Carre").ak_x - R["x"], R["dx"]))
def centre(): return bouge("Carre", 960 - 500 + 4 / ech(), 540 - 700 - 4 / ech())()
def v_centre(): ok("centre de la compo, en X et en Y", abs(O("Carre").ak_x - 960) < .1 and abs(O("Carre").ak_y - 540) < .1, (O("Carre").ak_x, O("Carre").ak_y))
def maj_(): return bouge("Carre", 300, 25 / ech(), shift=True)()
def v_maj(): ok("Maj : un seul axe", abs(O("Carre").ak_y - 700) < .01 and abs(O("Carre").ak_x - 500) > 100, (O("Carre").ak_x, O("Carre").ak_y))
def repere(): rulers.save(S(), [["x", 700]]); S().ak_show_guides = True; return bouge("Carre", 200 + 4 / ech(), 0)()
def v_repere(): ok("repere des regles", abs(O("Carre").ak_x - 700) < .1, O("Carre").ak_x); rulers.save(S(), [])
def annule():
    with vue(): bpy.ops.ed.undo()
def v_annule(): ok("Cmd+Z rend la place d'avant le geste", abs(O("Carre").ak_x - 500) < .1, O("Carre").ak_x)
def dossier():
    seul("Carre", "Mur")()
    with vue(): bpy.ops.nemo_kit.folder("EXEC_DEFAULT", True, do="NEW"); k = next(x for x in S().objects if "ak_ctl" in x); R["k"] = k.name; [o.select_set(o == k) for o in S().objects]; W().view_layer.objects.active = k
def g_dossier(): R["b"] = boite("Carre"), boite("Mur"); W().view_layer.update(); x, y = pt(O("Mur").matrix_world.translation); return tire(x + 9, y + 9, -60, -30, oskey=True)
def v_dossier(): a, b = boite("Carre"), boite("Mur"); ok("un dossier se tire par son contenu", abs((R["b"][0][0] - a[0]) * ech() - 60) < 1.5 and abs((R["b"][1][0] - b[0]) * ech() - 60) < 1.5, ((R["b"][0][0] - a[0]) * ech(), R["b"][1][0] - b[0]))
def nul():
    with vue(): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="NULL"); o = bpy.context.object; o.name = "Nul"; o.ak_x, o.ak_y = 900, 900; seul("Nul")()
def g_nul(): W().view_layer.update(); x, y = pt(O("Nul").matrix_world.translation); return tire(x + 3, y + 3, 60 * ech() + 3, 0)
def v_nul(): ok("un nul se tire et accroche au milieu de la compo", abs(O("Nul").ak_x - 960) < .1, O("Nul").ak_x)
def coin():
    """Tire le coin haut droit de Carre jusqu'à 5 px du bas gauche de Mur"""
    a, b, k = boite("Carre"), boite("Mur"), ech(); R["c"] = a; o = O("Carre"); q = max((o.matrix_world @ c for c in snap.corners(o)), key=lambda c: c.x + c.y)
    x, y = pt(q); return tire(x, y, (b[0] - a[1]) * k - 5, (a[2] - b[3]) * k - 4)
def v_coin(): a, b, c = boite("Carre"), boite("Mur"), R["c"]; ok("poignee de coin : accroche, coin oppose fixe", abs(a[1] - b[0]) < .1 and abs(a[2] - b[3]) < .1 and abs(a[0] - c[0]) < .1 and abs(a[3] - c[3]) < .1, (a, b, c))
def cote():
    o = O("Carre"); W().view_layer.update(); C = [o.matrix_world @ c for c in snap.corners(o)]; R["fixe"] = (C[0] + C[1]) / 2; m = (C[2] + C[3]) / 2; x, y = pt(m); d = (m - R["fixe"]).normalized(); return tire(x, y, d.x * 60, d.y * 60)
def v_cote(): W().view_layer.update(); o = O("Carre"); C = [o.matrix_world @ c for c in snap.corners(o)]; ok("poignee de cote, calque tourne : l'autre cote reste", ((C[0] + C[1]) / 2 - R["fixe"]).length * 100 < .1 and o.scale.x > .33 and abs(o.scale.y - .3) < 1e-4, (((C[0] + C[1]) / 2 - R["fixe"]).length * 100, tuple(o.scale)))
def prop(): R["c"] = boite("Carre"); o = O("Carre"); q = max((o.matrix_world @ c for c in snap.corners(o)), key=lambda c: c.x + c.y); return tire(*pt(q), 60, 20, shift=True)
def v_prop(): ok("Maj sur un coin : proportions gardees", abs(O("Carre").scale.x - O("Carre").scale.y) < 1e-4 and O("Carre").scale.x > .32, tuple(O("Carre").scale))
def deux(): R["d"] = O("Mur").ak_x - O("Carre").ak_x; R["x"] = O("Carre").ak_x; return bouge("Carre", 120, 60)()
def v_deux(): ok("deux calques ensemble", abs(O("Mur").ak_x - O("Carre").ak_x - R["d"]) < .02 and O("Carre").ak_x - R["x"] > 80, (O("Mur").ak_x - O("Carre").ak_x, R["d"]))
def tire_ancre():
    """Outil Y : l'ancrage du Carre vers son coin haut gauche"""
    a = boite("Carre"); k = ech(); x, y = pt(ancre.world(O("Carre"))); return tire(x, y, (a[0] - (a[0] + a[1]) / 2) * k + 5, ((a[2] + a[3]) / 2 - a[2]) * k - 5)
def v_ancre(): from bl_ext.user_default.nemo_kit import pivot; ok("l'ancrage accroche au coin de son calque", pivot.nearest(O("Carre")) == "TL", (O("Carre").ak_ax, O("Carre").ak_ay))
def echap(): R["x"] = O("Carre").ak_x; return bouge("Carre", 200, 0, False)()
def v_echap(): ok("Echap rend la place de depart", abs(O("Carre").ak_x - R["x"]) < .01, (O("Carre").ak_x, R["x"]))
def auto(): S().tool_settings.use_keyframe_insert_auto = True; o = O("Carre"); o.keyframe_insert("location", frame=1); S().frame_set(10)
def v_auto(): F = T.curves_for(O("Carre"), "location"); ok("position animee : une cle au relachement", [len(f.keyframe_points) for f in F][:2] == [2, 2], [len(f.keyframe_points) for f in F])
def cent():
    with vue():
        o = O("Mur")
        for i in range(200): c = o.copy(); c.name = f"N{i}"; S().collection.objects.link(c); c.ak_x, c.ak_y = 60 + 90 * (i % 20), 60 + 95 * (i // 20); c.scale = (.04, .04, 1)
        W().view_layer.update(); t = time.perf_counter(); q = snap.targets(bpy.context, [O("Carre")]); t1 = time.perf_counter() - t
        X = snap._screen(bpy.context, O("Carre").matrix_world, snap.corners(O("Carre")))[0]; t = time.perf_counter()
        for i in range(200): d = snap.find(X + i, q[0]); snap.lines(X + i, X + i, q, (0, 0, 9, 9))
        t2 = (time.perf_counter() - t) / 200; ok("200 calques : debut du geste < 60 ms, puis < 1 ms par mouvement", t1 < .06 and t2 < .001, (f"{t1 * 1000:.1f} ms", f"{t2 * 1000:.3f} ms", len(q[0])))
Z = []
def glisse():
    a = pt(ancre.world(O("Carre"))); go = snap.AK_OT_move.go
    def f(self, *b): t = time.perf_counter(); go(self, *b); bpy.context.view_layer.update(); Z.append(time.perf_counter() - t)
    snap.AK_OT_move.go = f; return bouge("Carre", 200, -90, False)()
def v_glisse(): ok("200 calques : un pas de glissement, scene comprise", Z and max(Z[1:] or Z) < .03, [f"{t * 1000:.1f} ms" for t in Z])
def marges(): S().camera.data.show_safe_areas = True; m = S().safe_areas.title[0]; R["m"] = 1920 * m / 2; a = boite("Carre"); return bouge("Carre", R["m"] - a[0] + 4 / ech(), 0)()
def v_marges(): ok("marges de securite", abs(boite("Carre")[0] - R["m"]) < .1, (boite("Carre"), R["m"])); S().camera.data.show_safe_areas = False
Q = [esc, debut, rien, rien, geste(bords), v_bord, shot("aimant"), fin, rien, v_fin, pose("Carre", 500, 700), rien, geste(libre(oskey=True)), rien, v_cmd, pose("Carre", 500, 700), rien, geste(centre), rien, v_centre, pose("Carre", 500, 700), rien, geste(maj_), rien, v_maj,
     pose("Carre", 500, 700), rien, geste(marges), rien, v_marges, pose("Carre", 500, 700), rien, rien, geste(repere), rien, v_repere, pose("Carre", 500, 700), rien, geste(coin), rien, v_coin, shot("coin"), pose("Carre", 500, 700, 30, .3), rien, rien, geste(cote), rien, v_cote, pose("Carre", 500, 700, 0, .3), rien, rien, geste(prop), rien, v_prop,
     pose("Carre", 500, 700, 0, .3), lambda: bpy.ops.ed.undo_push(message="x"), rien, geste(bouge("Carre", 200, 0)), rien, annule, rien, v_annule,
     pose("Carre", 500, 700, 0, .3), seul("Carre", "Mur"), rien, geste(deux), rien, v_deux, seul("Carre"), rien, geste(echap), esc, rien, v_echap, lambda: touche("Y"), rien, rien, geste(tire_ancre), rien, v_ancre, lambda: touche("V"), rien, rien,
     auto, rien, geste(bouge("Carre", 60, 60)), rien, v_auto, lambda: setattr(S().tool_settings, "use_keyframe_insert_auto", False), cent, rien, rien, geste(glisse), v_glisse, shot("foule"), esc, rien, rien, lambda: [bpy.data.objects.remove(o) for o in list(S().objects) if o.name[0] == "N"], pose("Carre", 500, 700), rien, dossier, rien, rien, geste(g_dossier), rien, v_dossier, shot("dossier"), nul, rien, rien, geste(g_nul), rien, v_nul]
deroule(Q, .15)
