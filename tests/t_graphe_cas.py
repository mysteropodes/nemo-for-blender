"""Éditeur de graphes : cas particuliers (maintien, clé qui en double une autre, Échap, dossier, effet, texte, verrou, beaucoup de clés)."""
import os, sys, time; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import graph as g, graph_edit as ge, fx
Q = []; pas = lambda *F: Q.extend(F); D = "DOPESHEET_EDITOR"; trois = (rien,) * 3
def dope(): return bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW"))
def L():
    with dope(): return g.lines(bpy.context)
def noms(): return [l.name for l in L()]
def P(nom, f, cote=1):
    r = G(D, "WINDOW")
    with dope():
        v = g.View(bpy.context); l = next(l for l in g.lines(bpy.context) if l.name == nom); q = next(q for q in g.points(l, S()) if abs(q[0] - f) < .1)
        return r.x + v.X(q[0]), r.y + v.Y(q[2 if cote > 0 else 1])
def ppf():
    with dope(): return (T.x_of(G(D, "WINDOW"), 100) - T.x_of(G(D, "WINDOW"), 0)) / 100       # sur 100 images : x_of est arrondi au pixel
def op(nom, **k):
    with dope(): return getattr(bpy.ops.nemo_kit, nom)("EXEC_DEFAULT", True, **k)
def seul(*N):
    for o in S().objects: o.select_set(o.name in N)
    bpy.context.view_layer.objects.active = O(N[0])
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT"); a = bpy.context.object; a.name = "A"
        bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); b = bpy.context.object; b.name = "B"
        bpy.ops.nemo_kit.add_layer(kind="TEXT"); c = bpy.context.object; c.name = "C"
        T.prepare_opacity(a); T.prepare_opacity(b)
        for f, v in ((5, 0), (30, 100), (60, 40)): a["ak_opacite"] = float(v); a.keyframe_insert(units.OPA, frame=f)
        for f, v in ((5, 0), (50, 90)): b.ak_r = v; b.keyframe_insert("rotation_euler", index=2, frame=f)
        seul("A"); S().ak_graph = True
K = lambda o="A", p=None: T.curves_for(O(o), p or units.OPA)[0].keyframe_points
im = lambda *a: [round(k.co.x) for k in K(*a)]; va = lambda *a: [round(k.co.y, 1) for k in K(*a)]
def nues():
    for c in T.all_curves(T.layers(bpy.context)):
        for k in c.keyframe_points: k.select_control_point = False
def hold(): nues(); K()[0].interpolation = "CONSTANT"; T.curves_for(O("A"), units.OPA)[0].update()
pas(esc, esc, cree, *trois, lambda: op("graph_fit"), rien, lambda: ok("opacite", noms() == ["Opacité"], noms()), hold, rien, shot("maintien"),
    geste(lambda: tire(*P("Opacité", 5), 40 * ppf(), 0)), *trois, lambda: ok("une cle en double une autre", im() == [30, 45, 60] and va() == [100, 0, 40] and [k.interpolation for k in K()][1] == "CONSTANT", (im(), va(), [k.interpolation for k in K()])), shot("doublee"),
    geste(lambda: tire(*P("Opacité", 45), -15 * ppf(), 0)), *trois, lambda: ok("posee sur une autre : remplace", im() == [30, 60] and va() == [0, 40], (im(), va())))
def echap(): 
    x, y = P("Opacité", 60); return tire(x, y, 10 * ppf(), 20, fin=False) + [lambda: ev(x + 9, y + 20, "ESC", "PRESS"), rien, lambda: ev(x, y, "LEFTMOUSE", "RELEASE")]
pas(geste(echap), *trois, lambda: ok("Echap : rien ne change", im() == [30, 60] and va() == [0, 40] and not g.hold[0], (im(), va())),
    lambda: seul("A", "B"), rien, lambda: ok("deux calques", sorted(noms()) == ["A · Opacité", "B · Rotation"], noms()), shot("deux"),
    lambda: setattr(O("B"), "hide_select", True), rien, lambda: ok("calque verrouille absent", noms() == ["Opacité"], noms()), lambda: setattr(O("B"), "hide_select", False), rien)
def dossier():
    seul("B")
    with vue(): bpy.ops.nemo_kit.folder("EXEC_DEFAULT", True, do="NEW", name="Precomp")
def anime_dossier():
    from bl_ext.user_default.nemo_kit import precomp, folders
    c = next(c for c in S().collection.children_recursive if c.name.startswith("Precomp")); k = precomp.make(S(), c); R["k"] = k.name; seul(k.name)
    for f, v in ((10, 100), (40, 150)): k.ak_sx = v; k.keyframe_insert("scale", frame=f)
pas(dossier, rien, anime_dossier, *trois, lambda: ok("dossier : ses courbes", noms() == ["Échelle X", "Échelle Y"], noms()), shot("dossier"))
def effet():
    seul("A")
    with vue(): bpy.ops.nemo_kit.fx_add("EXEC_DEFAULT", True, kind="blur")
def cle_effet():
    p = fx.path(1, fx.FX[fx.stack(O("A"))[0][1]][3][0][0]); R["p"] = p
    for f, v in ((5, 0.0), (35, 20.0)):
        S().frame_set(f); h, _s, a = p.rpartition(".")
        q = O("A").path_resolve(h) if h else O("A"); setattr(q, a, v) if a else None; O("A").keyframe_insert(p, frame=f)
def seul_effet(): g.picks[:] = [("A", R["p"], None)]
pas(effet, rien, cle_effet, rien, seul_effet, *trois, lambda: ok("effet : sa courbe", len(L()) == 1 and L()[0].p == R["p"], noms()), shot("effet"), lambda: g.picks.clear())
def lourd():
    seul("C"); o = O("C"); o.keyframe_insert("location", frame=1)
    for c in T.curves_for(o, "location"):
        c.keyframe_points.add(599)
        c.keyframe_points.foreach_set("co", [v for i in range(600) for v in (i + 1, math.sin(i / 9 + c.array_index))]); c.update()
    S().frame_end = 600
def mesure():
    with dope():
        t = time.perf_counter()
        for _i in range(5): bpy.ops.wm.redraw_timer(type="DRAW", iterations=1)
        R["d"] = (time.perf_counter() - t) / 5 * 1000
    vite("600 cles : dessin", R["d"] < 60, f"{R['d']:.0f} ms")
    S().ak_graph_kind = "SPEED"
    with dope():
        t = time.perf_counter(); bpy.ops.wm.redraw_timer(type="DRAW", iterations=1); d = (time.perf_counter() - t) * 1000
    vite("600 cles : vitesse", d < 120, f"{d:.0f} ms"); S().ak_graph_kind = "VALUE"
def glisse():
    with dope():
        t = time.perf_counter(); fc = T.curves_for(O("C"), "location")[0]; r = ge.read(fc)
        for k in r[100:200]: k[0] += 0
        ge.write(fc, r, list(range(600))); d = (time.perf_counter() - t) * 1000
    ok("600 cles : ecriture", d < 40, f"{d:.0f} ms")
pas(lourd, *trois, lambda: op("graph_fit"), *trois, shot("lourd"), mesure, glisse, lambda: setattr(S(), "ak_2d", True), *trois, shot("deux_d"), lambda: setattr(S(), "ak_2d", False), *trois)
deroule(Q)
