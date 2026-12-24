"""Plusieurs calques choisis : une valeur tirée ou tapée dans la timeline les change tous, comme dans After"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import tl_data, tl_places
M, CMD, at = {}, {"oskey": True} if sys.platform == "darwin" else {"ctrl": True}, [rien] * 2
OPA = tl_data.OPACITY
def prep():
    S().tool_settings.use_keyframe_insert_auto = False
    for n, x in (("A", 300), ("B", 800), ("C", 1300), ("D", 1600)):
        with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
        o = bpy.context.object; o.name = n; o.ak_x, o.ak_y = x, 400; o.scale = (.4, .4, 1)
    montre("location")
def montre(p):
    for n in "ABCD": T.show(O(n), {p})
    T.redraw()
def choix(*L):
    def f():
        with vue(): T.pick(bpy.context, [O(n) for n in L])
    return f
def pt(n, p):
    r = G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=r): s = next(q for q in T.rows(bpy.context, r)[1] if q[0].name == n and q[1] == p)
    return r.x + T.px(tl_places.VALUE + 8), r.y + (s[2] + s[3]) / 2
def tir(n, p, dx, fin=True):
    def bas(): M["p"] = pt(n, p); ev(*M["p"]); ev(*M["p"], "LEFTMOUSE", "PRESS")
    return [bas, lambda: ev(M["p"][0] + dx / 2, M["p"][1]), lambda: ev(M["p"][0] + dx, M["p"][1]), *([lambda: ev(M["p"][0] + dx, M["p"][1], "LEFTMOUSE", "RELEASE")] if fin else []), rien]
X = lambda: [round(O(n).ak_x) for n in "ABCD"]
val = lambda p, i=None: [round(T.read_value(O(n), p, i), 1) for n in "ABCD"]
def v(n, f, w): return lambda: ok(n, f() == w, f())
def cles(p): return lambda: [sorted({round(k.co.x) for fc in T.curves_for(O(n), p) for k in fc.keyframe_points}) for n in "ABCD"]
annule = [lambda: touche("Z", "DOPESHEET_EDITOR", **CMD), lambda: ev(*M["p"], "OSKEY" if "oskey" in CMD else "LEFT_CTRL", "RELEASE"), rien]
def taper(v_):
    def f():
        with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.nemo_kit.value_type("EXEC_DEFAULT", True, name="A", path=M["path"], index=M["i"], value=v_)
    return f
def avant(p, i=-1): return lambda: M.update(path=p, i=i)
Q = [esc, prep, rien, rien, choix("A", "B", "C"), rien, *tir("A", "location", 40, fin=False), shot("tirer"), v("pendant le geste : les trois avancent, le quatrième non", X, [340, 840, 1340, 1600]), lambda: ev(M["p"][0] + 40, M["p"][1], "LEFTMOUSE", "RELEASE"), rien, v("tirer X de A : B et C gardent leur écart", X, [340, 840, 1340, 1600]),
     lambda: ok("les trois restent choisis", sorted(o.name for o in T.picked_layers(bpy.context)) == ["A", "B", "C"]), *annule, v("Cmd+Z : un seul pas pour les trois", X, [300, 800, 1300, 1600]),
     choix("A", "B", "C"), rien, *tir("B", "location", 30, fin=False), lambda: touche("ESC", "DOPESHEET_EDITOR"), rien, v("Échap : tous reviennent", X, [300, 800, 1300, 1600]), lambda: ev(*M["p"], "LEFTMOUSE", "RELEASE"), rien,
     choix("A", "B", "C"), rien, *tir("D", "location", 20), v("tirer un calque pas choisi : lui seul change", X, [300, 800, 1300, 1620]), lambda: ok("et c'est lui qui est choisi", [o.name for o in T.picked_layers(bpy.context)] == ["D"], [o.name for o in T.picked_layers(bpy.context)]),
     lambda: setattr(O("C"), "hide_select", True), choix("A", "B", "C"), rien, *tir("A", "location", 10), v("un calque verrouillé ne bouge pas", X, [310, 810, 1300, 1620]), lambda: setattr(O("C"), "hide_select", False),
     # taper : la même valeur pour tous
     choix("A", "B", "C"), avant("location", 0), taper(500.0), rien, v("taper 500 : les trois y vont", X, [500, 500, 500, 1620]), lambda: ok("Y n'a pas changé", {round(O(n).ak_y) for n in "ABCD"} == {400}),
     # échelle : liée, puis Échap
     lambda: montre("scale"), lambda: setattr(O("B"), "scale", (.8, .8, 1)), choix("A", "B"), rien, rien, *tir("A", "scale", 20), v("échelle : 40 et 80 gagnent 10 tous les deux", lambda: val("scale", 0)[:3], [50.0, 90.0, 40.0]), lambda: M.update(e=[tuple(round(q, 3) for q in O(n).scale) for n in "AB"]),
     *tir("A", "scale", 40, fin=False), lambda: touche("ESC", "DOPESHEET_EDITOR"), rien, lambda: ok("échelle, Échap : tous les axes reviennent", [tuple(round(q, 3) for q in O(n).scale) for n in "AB"] == M["e"], ([tuple(O(n).scale) for n in "AB"], M["e"])), lambda: ev(*M["p"], "LEFTMOUSE", "RELEASE"), rien,
     # clés : chacun pose la sienne s'il est animé
     lambda: montre("location"), lambda: (S().frame_set(1), [tl_data.add_key(O(n), "location", None, 1) for n in "AB"]), lambda: S().frame_set(20), choix("A", "B", "C"), rien, rien, *tir("A", "location", 40), v("animés : une clé chez A et B, aucune chez C", cles("location"), [[1, 20], [1, 20], [], []]), shot("cles"),
     # opacité par la touche T, souris sur la timeline
     choix("A", "B", "C", "D"), rien, lambda: touche("T", "DOPESHEET_EDITOR"), rien, rien, *tir("A", OPA, -40), v("opacité : 100 % moins 20 pour les quatre", lambda: val(OPA), [80.0] * 4), shot("opacite")]
deroule(Q, .15)
