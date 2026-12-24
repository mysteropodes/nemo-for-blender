"""« Paires de traits » à l'écran : courber la trajectoire d'un trait par ses poignées, dans le résultat."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import math
from bl_ext.user_default.nemo_kit import anim2d, pairs_tool, tween
D = lambda: next(o for o in S().objects if o.type == "GREASEPENCIL"); K = lambda: anim2d.keys(D()); fr = lambda f: next(q for q in D().data.layers[0].frames if q.frame_number == f).drawing
def init():
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
def calque():
    with vue(): bpy.ops.nemo_kit.frames(do="LAYER")
def trait(dr, P, cyc=False):
    dr.add_strokes([len(P)]); s = dr.strokes[-1]; s.cyclic = cyc
    for p, q in zip(s.points, P): p.position = (*q, 0); p.radius = .04; p.opacity = 1
def seg(a, b, n=14): return [(a[0] + (b[0] - a[0]) * i / (n - 1), a[1] + (b[1] - a[1]) * i / (n - 1)) for i in range(n)]
def rond(x, y, r, s=.8, n=40): return [(x + r * math.cos(i * 2 * math.pi / n), y + r * s * math.sin(i * 2 * math.pi / n)) for i in range(n)]
def tete(dx, dy=0):
    """Tête, deux yeux, nez, trois moustaches de chaque côté, bouche"""
    L = [(rond(dx, dy, 2), True), (rond(dx - .7, dy + .4, .3), True), (rond(dx + .7, dy + .4, .3), True), (rond(dx, dy - .2, .15), True)]
    for c in (-1, 1): L += [(seg((dx + c * .5, dy - .4 + .15 * k), (dx + c * 1.6, dy - .5 + .35 * k)), False) for k in (-1, 0, 1)]
    return L + [(seg((dx - .4, dy - .9), (dx + .4, dy - .9)), False)]
def poser():
    o = D(); bpy.ops.object.mode_set(mode="OBJECT"); lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for k, dx, dy in ((0, -2, 0), (10, 1.5, .4), (20, 2, -.6)):
        dr = lay.frames.new(k).drawing
        for P, c in tete(dx, dy): trait(dr, P, c)
    o.update_tag(); S().frame_set(3)
att = [rien] * 6; OP = []
_inv = pairs_tool.AK_OT_pairs.invoke
def ouvre():
    if not OP:                                              # garder la main sur l'outil ouvert
        old = pairs_tool.AK_OT_pairs.show
        def show(self, *a): OP[:] = [self]; return old(self, *a)
        pairs_tool.AK_OT_pairs.show = show
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW")
    with bpy.context.temp_override(window=W(), area=a, region=r): bpy.ops.nemo_kit.pairs("INVOKE_DEFAULT")
def ecr(side, i, at=.5):
    o = OP[0]; o.board.layout(); P = o.board.place(side, o.board.L[side][0, i]); q = P[int((len(P) - 1) * at)]; r = G("VIEW_3D", "WINDOW"); return r.x + q[0], r.y + q[1]
def cl(side, i, at=.5, **m): return lambda: clic(*ecr(side, i, at), **m)
def tirer(a, b):
    def f(): x, y = ecr(0, a, .3); u, v = ecr(1, b, .3); return tire(x, y, u - x, v - y)
    return geste(f)
def cadre(side, x0, y0, x1, y1):
    """Un cadre, en parts du panneau"""
    def f():
        r, (a, b, c, d) = G("VIEW_3D", "WINDOW"), OP[0].board.R[side]; return tire(r.x + a + (c - a) * x0, r.y + b + (d - b) * y0, (c - a) * (x1 - x0), (d - b) * (y1 - y0))
    return geste(f)
P = lambda n=0: {i: L for i, L in OP[0].span.sheets[0].pairs.items()}
def bouton(n):
    def f(): r, (a, b, c, d) = G("VIEW_3D", "WINDOW"), OP[0].spots[n]; clic(r.x + (a + c) / 2, r.y + (b + d) / 2)
    return f
T_ = lambda k, **m: lambda: touche(k, "VIEW_3D", **m)
ouvert = lambda: units.gesture()
poi = lambda k: OP[0].bow.shape()[1][k + 1]
def pt(k): r, q = G("VIEW_3D", "WINDOW"), poi(k); return r.x + q[0], r.y + q[1]
def tirep(k, dx, dy):
    def f(): x, y = pt(k); return tire(x, y, dx, dy)
    return geste(f)
mar = lambda i: OP[0].span.sheets[0].marks[3][i]; haut = lambda f, i: sum(p.position[1] for p in fr(f).strokes[i].points) / len(fr(f).strokes[i].points)
# Blender ne simule pas les doubles clics : le second appui est donné à l'outil directement
LL = [esc, init, rien, rien, calque, rien, rien, poser, rien, lambda: bpy.ops.ed.undo_push(message="avant"), ouvre, rien, rien, T_("SPACE"), rien,
 lambda: ok("rien de choisi : pas de trajectoire", OP[0].bow.shape() is None), cl(0, 10), rien, rien, lambda: ok("un trait choisi : sa trajectoire et ses deux poignées", OP[0].bow.shape() is not None), shot("1_choisi"),
 lambda: ev(*pt(0)), rien, lambda: ok("la poignée est sous la souris", OP[0].bow.hit(*OP[0].mouse) == 0, (OP[0].mouse, poi(0))),
 lambda: (setattr(OP[0], "x0", tuple(poi(0)))), tirep(0, 0, 60), rien, rien, lambda: ok("tirée vers le haut : la trajectoire monte", mar(10)[0][1] > .2 and abs(mar(10)[0][0]) < .1 and mar(10)[1][1] == 0, mar(10)),
 lambda: ok("la poignée suit la souris", abs(poi(0)[1] - OP[0].x0[1] - 60) < 3 and abs(poi(0)[0] - OP[0].x0[0]) < 3, (OP[0].x0, poi(0))), lambda: ok("le trait reste choisi, et l'aperçu en pause", OP[0].sel[0] == {(0, 10)} and not OP[0].play), shot("2_courbe"),
 T_("Z", oskey=True), rien, lambda: ok("Cmd+Z : droite", not mar(10).any() and OP[0].sel[0] == {(0, 10)}, mar(10)), T_("Z", oskey=True, shift=True), rien, lambda: ok("Maj+Cmd+Z : courbe", mar(10).any()),
 lambda: clic(*pt(0)), rien, lambda: OP[0].grab(bpy.context, *poi(0), True, False), rien, lambda: ok("double-clic : la trajectoire de l'intervalle", not mar(10).any() and OP[0].note != "", (mar(10), OP[0].note)),
 T_("ESC"), rien, cadre(0, .02, .05, .98, .9), rien, rien, lambda: ok("toute la tête choisie : une seule trajectoire", len(OP[0].bow.keys()) == 11, OP[0].sel), tirep(0, 0, 70), rien, tirep(1, 0, 70), rien, rien,
 lambda: ok("toute la tête se courbe d'un bloc", len({tuple(mar(i).round(3).ravel()) for i in range(11)}) == 1 and (mar(0)[:, 1] > .2).all(), mar(0)), shot("3_tete"),
 lambda: ev(*pt(1)), rien, lambda: setattr(OP[0], "x0", mar(0).copy()), lambda: ev(*pt(1), "LEFTMOUSE", "PRESS"), rien, lambda: (lambda x, y: ev(x, y + 40))(*pt(1)), rien, T_("ESC"), rien, lambda: ok("Échap pendant le geste : comme avant", abs(mar(0) - OP[0].x0).max() < 1e-6 and ouvert(), mar(0)),
 lambda: ev(*pt(1), "LEFTMOUSE", "RELEASE"), rien, T_("RET"), rien, rien, rien, lambda: ok("Entrée : les intermédiaires suivent la courbe", not ouvert() and haut(5, 0) > .5, (K(), haut(5, 0))), shot("4_fini"),
 ouvre, rien, rien, cl(0, 0), rien, rien, lambda: ok("rouvert : la courbe est là", mar(0).any() and OP[0].bow.shape() is not None, mar(0)), lambda: ev(*ecr(0, 0), "A", "PRESS"), rien, lambda: ok("A : rendue au calcul, elle aussi", not mar(0).any(), mar(0)), T_("ESC"), rien, T_("ESC"), rien, T_("ESC"), rien,
 T_("Z", oskey=True), *att, lambda: ok("Cmd+Z après : comme avant", "TWEEN" not in K().values(), K())]
deroule(LL, .15)
