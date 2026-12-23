"""Point d'ancrage : touche A, chronomètre, outil Y tiré à la souris, rotation, panneau Propriétés"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import anchor, panes, pivot, snap, tools
P = anchor.PATH
def pt(v): r = G("VIEW_3D", "WINDOW"); q = P2(r, r.data if hasattr(r, "data") and r.data else A("VIEW_3D").spaces.active.region_3d, v); return r.x + q.x, r.y + q.y
def coins(n):
    W().view_layer.update(); o = O(n); return [o.matrix_world @ v for v in snap.corners(o)]
def loin(a, b): return max((x - y).length for x, y in zip(a, b)) * 100
def debut():
    with vue():
        if not S().get("ak_compo"): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
        S().tool_settings.use_keyframe_insert_auto = False; snap.prefs().snapping = False
        for n, x in (("Autre", 1500), ("Carre", 800)): bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = n; o.ak_x = x; o.scale = (.4, .4, 1)
        o.ak_r = 20; panes.show(bpy.context, "Propriétés", "R")
def lignes(n):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): return [s[1] for s in T.rows(bpy.context, r)[1] if s[0].name == n]
def v_a(): ok("touche A : la ligne Point d'ancrage seule", lignes("Carre") == [P], lignes("Carre"))
def v_a2(): ok("Maj+A : ajoute la ligne aux autres", set(lignes("Carre")) == {P, "location"}, lignes("Carre"))
def chrono():
    with vue(): R["c"] = coins("Carre"); bpy.ops.nemo_kit.stopwatch("EXEC_DEFAULT", True, path=P) if False else __import__("bl_ext.user_default.nemo_kit.mouse", fromlist=["x"]).stopwatch(bpy.context, O("Carre"), P)
def v_chrono(): ok("chronometre : une cle, rien ne bouge", anchor.on(O("Carre")) and len(T.curves_for(O("Carre"), P)[0].keyframe_points) == 1 and loin(R["c"], coins("Carre")) < .02, loin(R["c"], coins("Carre")))
def outil(): R["c"], R["a"] = coins("Carre"), anchor.world(O("Carre"))
def tirer(dx, dy, **m): return lambda: tire(*pt(anchor.world(O("Carre"))), dx, dy, **m)
def v_y(n):
    def f():
        a = anchor.world(O("Carre")); ok(f"outil Y, {n} : l'ancrage suit la souris, le calque ne bouge pas", (a - R["a"]).length * 100 > 20 and loin(R["c"], coins("Carre")) < .05, ((a - R["a"]).length * 100, loin(R["c"], coins("Carre")), O("Carre").ak_ax))
        ok(f"outil Y, {n} : la position est bien sur l'ancrage", (O("Carre").matrix_basis.translation.xy - a.xy).length * 100 < .05)
    return f
def image(n): return lambda: S().frame_set(n)
def v_cles(): ok("outil Y au milieu : une cle d'ancrage de plus", len(T.curves_for(O("Carre"), P)[0].keyframe_points) == 2, [len(f.keyframe_points) for f in T.curves_of(O("Carre"))])
def rot(): R["a"], R["r"] = anchor.world(O("Carre")), O("Carre").ak_r
def tour():
    r = A("VIEW_3D").spaces.active.region_3d; x, y = pt(anchor.world(O("Carre"))); g = next((g for g in ()), None); return tire(x + T.px(R.get("rayon", 75)), y, -40, 60)
def v_rot(): a = anchor.world(O("Carre")); ok("outil Rotation : tourne autour de l'ancrage", abs(O("Carre").ak_r - R["r"]) > 3 and (a - R["a"]).length * 100 < .1, (O("Carre").ak_r - R["r"], (a - R["a"]).length * 100))
def retour(): O("Carre").ak_r = 0
def defaire(): R["n"] = len(T.curves_for(O("Carre"), P)[0].keyframe_points)
def autre(): x, y = pt(anchor.world(O("Autre"))); clic(x + 30, y + 30)
def v_autre(): ok("outil Y : un clic sur un autre calque le choisit", [o.name for o in S().objects if o.select_get()] == ["Autre"], [o.name for o in S().objects if o.select_get()])
def fixe(): R["c"], R["a"] = coins("Autre"), anchor.world(O("Autre"))
def v_fixe(): o = O("Autre"); ok("outil Y sans chronometre : aucun mecanisme pose, le calque ne bouge pas", not anchor.on(o) and not len(o.constraints) and loin(R["c"], coins("Autre")) < .05 and (anchor.world(o) - R["a"]).length * 100 > 20, (loin(R["c"], coins("Autre")), (anchor.world(o) - R["a"]).length * 100))
Q = [esc, debut, rien, rien, lambda: touche("A"), rien, rien, v_a, lambda: touche("P"), rien, lambda: touche("A", shift=True), rien, rien, v_a2, shot("ligne"), image(1), chrono, rien, v_chrono, lambda: touche("Y"), rien, rien,
     lambda: ok("Y : l'outil est actif", tools.current(bpy.context) == "ANCHOR"), outil, geste(tirer(60, 40, fin=False)), lambda: ok("la cible suit la souris pendant le geste", snap.mark and (snap.mark[0] - R["a"]).length * 100 > 20, snap.mark), shot("tire"), rien, rien, shot("tire2"), lambda: ev(*[int(a + b) for a, b in zip(pt(R["a"]), (60, 40))], "LEFTMOUSE", "RELEASE"), rien, rien, v_y("premiere cle"),
     image(20), rien, outil, geste(tirer(-70, 20)), rien, rien, v_y("plus tard"), v_cles, shot("cible"), autre, rien, rien, v_autre, fixe, geste(lambda: tire(*pt(R["a"]), 50, -30)), rien, v_fixe,
     lambda: touche("V"), rien, lambda: [o.select_set(o.name == "Carre") for o in S().objects], lambda: setattr(W().view_layer.objects, "active", O("Carre")), lambda: touche("W"), rien, rien, shot("tourner"), rot, geste(tour), rien, rien, v_rot, shot("tourne"), lambda: touche("V"), rien, rien, shot("fin")]
deroule(Q, .18)
