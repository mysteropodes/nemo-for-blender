"""Les intervalles automatiques à l'écran : touche T, recalcul tout seul après une retouche, volet, paires de traits."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anim2d, cells, pairs_tool, tween, viewer
D = lambda: O("Dessin")
K = lambda: anim2d.keys(D())
TW = lambda: [k for k, v in K().items() if v == "TWEEN"]
def init():
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
def calque():
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
def trait(dr, P):
    dr.add_strokes([len(P)]); s = dr.strokes[-1]
    for p, q in zip(s.points, P): p.position = (*q, 0); p.radius = .06; p.opacity = 1
def seg(a, b, n=14): return [(a[0] + (b[0] - a[0]) * i / (n - 1), a[1] + (b[1] - a[1]) * i / (n - 1)) for i in range(n)]
def poser():
    o = D(); bpy.ops.object.mode_set(mode="OBJECT"); lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for k, dx, dy in ((0, 0, 0), (10, 3, .5)):
        dr = lay.frames.new(k).drawing; trait(dr, seg((-3 + dx, 1 + dy), (-1 + dx, 1 + dy))); trait(dr, seg((-3 + dx, -1 + dy), (-1 + dx, -1 + dy)))
    o.update_tag(); S().frame_set(3)
fr = lambda f: next(q for q in D().data.layers[0].frames if q.frame_number == f).drawing
y = lambda f, i=0: sum(p.position[1] for p in fr(f).strokes[i].points) / 14
def monte():
    k = max(K())
    for p in fr(k).strokes[0].points: p.position = (p.position[0], p.position[1] + 1, 0)
    fr(k).tag_positions_changed(); D().data.update_tag()
att = [rien] * 6
def cl(cote, i):
    """Clic sur un trait dans le tableau des paires : 0 le départ, 1 l'arrivée"""
    def f(): b, r = OP[0].board, G("VIEW_3D", "WINDOW"); b.layout(); q = b.place(cote, b.L[cote][0, i]); clic(r.x + q[len(q) // 2][0], r.y + q[len(q) // 2][1])
    return f
OP = []; _montre = pairs_tool.AK_OT_pairs.show
def montre(self, *a): OP[:] = [self]; return _montre(self, *a)
pairs_tool.AK_OT_pairs.show = montre
def paires():
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW")
    with bpy.context.temp_override(window=W(), area=a, region=r): bpy.ops.nemo_kit.pairs("INVOKE_DEFAULT")
def regle(n, v): return lambda: (setattr(S(), n, v), None)[1]
Q = lambda: tween.read(D(), 0)
LL = [esc, init, rien, rien, calque, rien, rien, poser, rien, lambda: touche("T", "VIEW_3D"), *att,
 lambda: ok("T : intervalle direct", TW() == list(range(1, 10)) and Q()["live"], (K(), Q())), shot("cases"),
 monte, *att, lambda: ok("arrivee retouchee : tout se refait seul", y(9) > 2.2, y(9)), lambda: ok("et se calme", not tween._todo),
 regle("ak_iv_step", 2), *att, lambda: ok("un dessin sur deux", TW() == [2, 4, 6, 8], TW()),
 regle("ak_iv_arc", 40.0), *att, lambda: ok("arc", y(4) > 2.2 and abs(S().ak_iv_arc - 40) < .1, y(4)), regle("ak_iv_arc", 0.0), *att,
 regle("ak_iv_out", 90.0), *att, lambda: ok("lent au depart", abs(Q()["curve"][0] - .9) < .01 and y(2) < 1.05, (Q(), y(2))),
 lambda: anim2d.remap(D(), {10: 14}), lambda: D().data.update_tag(), *att, lambda: ok("cle deplacee : suit", TW() == [2, 4, 6, 8, 10, 12], TW()),
 regle("ak_iv_live", False), *att, monte, *att, lambda: ok("direct eteint : ne bouge pas", TW() == [2, 4, 6, 8, 10, 12] and not Q()["live"], (TW(), Q())), regle("ak_iv_live", True), *att,
 lambda: setattr(S(), "frame_current", 5), lambda: bpy.ops.ed.undo_push(message="avant"), paires, rien, rien, shot("paires"), cl(0, 0), rien, shot("paire1"), cl(1, 1), rien, rien, shot("paire2"), lambda: touche("RET", "VIEW_3D"), *att,
 lambda: ok("paires croisees a la main", y(12, 0) < 0 < y(12, 1), (y(12, 0), y(12, 1))),
 lambda: touche("Z", oskey=True), *att, lambda: ok("Cmd+Z : comme avant", y(12, 0) > 1, y(12, 0)), shot("fin")]
deroule(LL, .1)
