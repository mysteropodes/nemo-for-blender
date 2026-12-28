"""À la souris et au clavier : cases en groupe, Cmd+D sur un effet, calques empilés au clic droit, calques glissés dans le temps"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import calques_dessous, fx, fx_clip, snap, tl_places as L_
at, M, vus = [rien] * 3, {}, []
r3 = lambda: A("VIEW_3D").spaces.active.region_3d
def pt(x, y): s = S().render; r = G("VIEW_3D", "WINDOW"); r3().update(); q = P2(r, r3(), Vector(((x - s.resolution_x / 2) / 100, (s.resolution_y / 2 - y) / 100, 0))); return r.x + q.x, r.y + q.y
def op(f):
    def g():
        a = A("VIEW_3D")
        with bpy.context.temp_override(window=W(), area=a, region=G("VIEW_3D", "WINDOW")): f()
    return g
def debut():
    S().tool_settings.use_keyframe_insert_auto = False; snap.prefs().snapping = False
    for n, x in (("A", 700), ("B", 760), ("C", 1500)): bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = n; o.ak_x, o.ak_y = x, 500; o.scale = (.4, .4, 1)
    bpy.ops.nemo_kit.viewer(do="zoom", value="40"); o = O("A"); M["i"] = fx.add(bpy.context, o, "blur"); fx.add(bpy.context, o, "shadow"); T.pick(bpy.context, [])
def choix(*N): return op(lambda: (T.pick(bpy.context, [O(n) for n in N]), setattr(bpy.context.view_layer.objects, "active", O(N[0]))))
def case(n, x, **m): return lambda: col(n, x, **m)
vu = lambda k: [getattr(O(n), k) for n in "ABC"]
def espion(cls):
    d = cls.draw
    def f(self, context): vus.append(cls.__name__); d(self, context)
    cls.draw = f
espion(calques_dessous.AK_MT_layer_ici)
V = lambda n: tuple(T.span_of(O(n), S()))
def K(k, ou="VIEW_3D", **m): return lambda: touche(k, ou, **m)
def retient(k, f): return lambda: M.update({k: f()})
Q = [esc, rien, op(debut), *at, choix("A", "B"), *at, case("A", L_.EYE), *at, lambda: ok("œil : les deux calques choisis", vu("ak_visible") == [False, False, True], vu("ak_visible")), shot("oeil"), case("B", L_.EYE), *at, lambda: ok("et ils reviennent", vu("ak_visible") == [True] * 3, vu("ak_visible")),
     case("C", L_.SOLO), *at, case("A", L_.SOLO), *at, lambda: ok("solo en groupe", vu("ak_solo") == [True] * 3, vu("ak_solo")), case("B", L_.SOLO, alt=True), *at, lambda: ok("Alt+clic : lui seul", vu("ak_solo") == [False, True, False], vu("ak_solo")), case("B", L_.SOLO, alt=True), *at, lambda: ok("encore : plus de solo", not any(vu("ak_solo")), vu("ak_solo")),
     choix("A"), *at, lambda: T.show(O("A"), ["location"]), lambda: bpy.ops.nemo_kit.fx_pick(i=M["i"]) if False else fx_clip.pick_fx(O("A"), M["i"]), *at, retient("n", lambda: len(S().objects)), lambda: commande(*[int(v) for v in (lambda r: (r.x + r.width / 2, r.y + r.height / 2))(G("DOPESHEET_EDITOR", "WINDOW"))], "D"), *at,
     lambda: ok("Cmd+D dans la timeline : l'effet", [q[1] for q in fx.stack(O("A"))] == ["blur", "blur", "shadow"] and len(S().objects) == M["n"], fx.stack(O("A"))), lambda: commande(*pt(1200, 900), "D"), *at, lambda: ok("Cmd+D dans la vue : pareil", len(fx.stack(O("A"))) == 4 and len(S().objects) == M["n"], fx.stack(O("A"))), shot("effets"),
     lambda: clic(*pt(700, 500), "RIGHTMOUSE"), *at, lambda: ok("clic droit sur deux calques empilés : le menu propose de choisir", "AK_MT_layer_ici" in vus and sorted(calques_dessous._la) == ["A", "B"], (vus[:1], calques_dessous._la)), shot("empiles"), esc, *at,
     op(lambda: bpy.ops.nemo_kit.layer_under(name="B")), *at, lambda: ok("choisir celui du dessous", [o.name for o in T.picked_layers(bpy.context)] == ["B"]), lambda: clic(*pt(700, 500), "RIGHTMOUSE"), *at, lambda: ok("un nouveau clic droit agit sur lui", [o.name for o in T.picked_layers(bpy.context)] == ["B"]), esc, *at, vus.clear, lambda: clic(*pt(1500, 500), "RIGHTMOUSE"), *at, lambda: ok("un seul calque : le menu d'avant", not vus and calques_dessous._la == ["C"], (vus, calques_dessous._la)), esc, *at,
     choix("B"), op(lambda: (T.give_span(O("B"), S()), T.set_span(O("B"), 10, 40))), *at]
for ou in ("VIEW_3D", "DOPESHEET_EDITOR"):
    Q += [retient("v", lambda: V("B")), K("PAGE_DOWN", ou, alt=True), *at, lambda ou=ou: ok(f"Alt+Page suiv. ({ou})", V("B")[0] == M["v"][0] + 1, (M["v"], V("B"))), K("PAGE_UP", ou, alt=True, shift=True), *at, lambda ou=ou: ok(f"Alt+Maj+Page préc. ({ou})", V("B")[0] == M["v"][0] - 9, (M["v"], V("B"))),
          K("END", ou, alt=True), *at, lambda ou=ou: ok(f"Alt+Fin ({ou})", V("B")[1] == S().frame_end, V("B")), K("HOME", ou, alt=True), *at, lambda ou=ou: ok(f"Alt+Début ({ou})", V("B")[0] == S().frame_start, V("B")),
          K("RIGHT_ARROW", ou, oskey=True, alt=True), *at, lambda ou=ou: ok(f"Cmd+Alt+droite ({ou})", S().frame_current == S().frame_end, S().frame_current), K("LEFT_ARROW", ou, oskey=True, alt=True), *at, lambda ou=ou: ok(f"Cmd+Alt+gauche ({ou})", S().frame_current == S().frame_start, S().frame_current)]
Q += [K("F1", "DOPESHEET_EDITOR"), *at, shot("aide"), esc]
deroule(Q)
