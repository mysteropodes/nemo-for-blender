"""« Paires de traits » à l'écran : tirer d'un trait à l'autre, cadre de sélection, touches, aperçu, intervalle suivant, annuler, abandonner."""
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
Lm = lambda side: [i for i in (4, 5, 6)] if side == 0 else [7, 8, 9]
LL = [esc, init, rien, rien, calque, rien, rien, poser, rien, lambda: bpy.ops.ed.undo_push(message="avant"), ouvre, rien, rien, rien, lambda: ok("ouvert, onze paires justes", ouvert() and P() == {i: [i] for i in range(11)}, P()), shot("1_ouvert"),
 lambda: ev(*ecr(0, 5)), rien, rien, lambda: ok("survol : la paire s'allume", OP[0].lit() == {(0, (0, 5)), (1, (0, 5))}, OP[0].lit()), shot("2_survol"),
 lambda: (lambda x, y: (ev(x, y), ev(x, y, "LEFTMOUSE", "PRESS")))(*ecr(0, 5)), rien, lambda: ev(*ecr(1, 6, .7)), lambda: ev(*ecr(1, 8, .7)), rien, shot("3_tirer"), lambda: ev(*ecr(1, 8, .7), "LEFTMOUSE", "RELEASE"), rien, rien,
 lambda: ok("tiré d'un trait à l'autre : apparié", P()[5] == [8] and (0, (0, 5)) in OP[0].manual, P()), T_("Z", oskey=True), rien, lambda: ok("Cmd+Z dans l'outil", P()[5] == [5], P()),
 cl(0, 4), rien, cl(1, 7), rien, rien, lambda: ok("clic puis clic : apparié", P()[4] == [7], P()), T_("Z", oskey=True), rien,
 cl(0, 4), rien, cl(0, 5, shift=True), rien, cl(0, 6, shift=True), rien, lambda: ok("Maj : trois traits choisis", OP[0].sel[0] == {(0, i) for i in (4, 5, 6)}, OP[0].sel), shot("4_choisis"),
 cl(1, 7, shift=True), rien, cl(1, 8, shift=True), rien, cl(1, 9), rien, rien, lambda: ok("groupe à groupe", [P()[i] for i in (4, 5, 6)] == [[7], [8], [9]] or sorted(P()[i][0] for i in (4, 5, 6)) == [7, 8, 9], P()), shot("5_groupe"),
 lambda: ev(*ecr(0, 10)), rien, lambda: ev(*ecr(0, 10), "R", "PRESS"), rien, lambda: ok("R sous la souris : sens inversé", OP[0].span.sheets[0].back[10], OP[0].span.sheets[0].back), shot("6_sens"),
 lambda: ev(*ecr(0, 3), "X", "PRESS"), rien, lambda: ok("X : laissé seul", 3 not in P(), P()), lambda: ev(*ecr(0, 3), "A", "PRESS"), rien, lambda: ok("A : rendu au calcul", P().get(3) == [3], P()),
 cadre(0, .02, .05, .98, .9), rien, lambda: ok("cadre : tout le départ", len(OP[0].sel[0]) == 11, OP[0].sel), T_("ESC"), rien, lambda: ok("Échap : le choix d'abord", ouvert() and not any(OP[0].sel)),
 lambda: ev(*ecr(0, 1), "WHEELUPMOUSE", "PRESS"), lambda: ev(*ecr(0, 1), "WHEELUPMOUSE", "PRESS"), rien, lambda: ok("molette : zoom", OP[0].board.zoom > 1.2, OP[0].board.zoom), shot("7_zoom"),
 bouton("AFTER"), rien, rien, lambda: ok("intervalle d'après", OP[0].now == (10, 20) and P()[5] == [5], (OP[0].now, P())), cl(0, 1), rien, cl(1, 2), rien, lambda: ok("corrigé aussi", P()[1] == [2], P()), shot("8_suivant"),
 T_("ESC"), rien, T_("TAB"), rien, lambda: ok("Tab : une paire à vérifier, ou plus rien à vérifier", bool(OP[0].lens) == bool(OP[0].doubts or OP[0].single) and OP[0].note != "", (OP[0].lens, OP[0].note)), T_("ESC"), rien,
 lambda: ok("poignées masquées pendant l'outil", not A("VIEW_3D").spaces.active.show_gizmo), bouton("BEFORE"), rien, lambda: ok("retour : les corrections sont là", OP[0].now == (0, 10) and P()[4] != [4], P()), lambda: ok("rien n'est encore écrit", "TWEEN" not in K().values(), K()), T_("RET"), *att,
 lambda: ok("Entrée : les deux intervalles calculés", not ouvert() and sum(v == "TWEEN" for v in K().values()) == 18, K()), shot("9_fini"),
 ouvre, rien, rien, lambda: ok("rouvert : tout est gardé", P()[4] != [4] and OP[0].span.sheets[0].back[10], P()), T_("SPACE"), rien, lambda: ok("Espace : pause", not OP[0].play),
 cl(0, 0), rien, cl(1, 3), rien, T_("ESC"), rien, lambda: ok("Échap demande avant d'abandonner", ouvert() and OP[0].asked, OP[0].note), shot("10_abandon"), T_("ESC"), rien, rien, lambda: ok("abandonné, poignées revenues", not ouvert() and A("VIEW_3D").spaces.active.show_gizmo),
 ouvre, rien, rien, lambda: ok("rien n'a été gardé", P()[0] == [0], P()), T_("ESC"), rien, lambda: ok("sans correction, Échap ferme", not ouvert()),
 T_("Z", oskey=True), *att, lambda: ok("Cmd+Z après : comme avant", "TWEEN" not in K().values(), K())]
deroule(LL, .15)
