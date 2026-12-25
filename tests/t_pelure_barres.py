"""Les barres de la pelure : ce qu'elles règlent, sans écran. Le dégradé d'origine ne change pas tant qu'on n'y touche pas"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import anim2d, pelure, pelure_pleine as pleine, pelure_volet as volet
A, S = bpy.ops.nemo_kit, lambda: bpy.context.scene
A8 = pelure.fade(.5)
proche = lambda a, b: len(a) == len(b) and all(abs(x - y) < 1e-4 for x, y in zip(a, b))
KS = {0: "FULL", 6: "FULL", 12: "FULL", 18: "FULL"}


def calcul():
    ok("le dégradé de Blender", proche(A8, [.5, .25, 1 / 6, .125, .1, .1, .1, .1]), A8)
    L = pelure.weights(KS, 12, 2, 2, [.9, .4] + A8[2:], [.7] * 8)
    ok("un dessin, une hauteur", L == [(6, "IN", .9), (0, "IN", .4), (18, "OUT", .7)], L)
    L = pelure.weights(KS, 12, 2, 2, [0, .4] + A8[2:], [.7] * 8)
    ok("une barre à zéro ne montre rien", [q[0] for q in L] == [0, 18], L)
    L = pelure.weights({f: "FULL" for f in range(20)}, 12, 11, 0, [.9] * 7 + [.3], A8)
    ok("au-delà de huit, la dernière barre compte", len(L) == 11 and [q[2] for q in L][-4:] == [.3] * 4, L)
    L = pelure.weights(KS, 13, 8, 8, [i / 10 for i in range(1, 9)], A8, "FRAME")
    ok("en images, la barre compte la distance", (12, "IN", .1) in L and (6, "IN", .7) in L, L)
    ok("lever une barre plus loin n'allume pas ceux d'entre les deux", pelure.raised(A8, 2, 4, .8) == ([.5, .25, 0, 0, .8, .1, .1, .1], 5), pelure.raised(A8, 2, 4, .8))
    ok("éteindre la dernière raccourcit", pelure.raised(A8, 3, 2, 0)[1] == 2 and pelure.raised([.5, 0, .2] + A8[3:], 3, 2, 0)[1] == 1)
    ok("éteindre une barre du milieu garde les suivantes", pelure.raised(A8, 3, 1, 0) == ([.5, 0, A8[2], *A8[3:]], 3))
    ok("tout éteindre", pelure.raised([.5] + A8[1:], 1, 0, 0)[1] == 0)


def reglages():
    compo()
    s = S()
    ok("au départ, le dégradé", not s.ak_onion_hand and proche(volet.bars(s, "IN"), A8))
    s.ak_onion_opacity = .8
    ok("les barres montrent l'opacité générale", proche(volet.bars(s, "OUT"), pelure.fade(.8)))
    volet.put(s, "IN", 1, .9)
    ok("la première barre touchée garde les autres telles qu'on les voyait", s.ak_onion_hand and proche(volet.bars(s, "IN"), [.8, .9, *pelure.fade(.8)[2:]]) and proche(volet.bars(s, "OUT"), pelure.fade(.8)), volet.bars(s, "IN"))
    volet.flip(s, "IN", 1)
    ok("un clic éteint", volet.value(s, "IN", 1) == 0 and s.ak_onion_in == 1, s.ak_onion_in)
    volet.flip(s, "IN", 1)
    ok("un autre rallume à la même hauteur", abs(volet.value(s, "IN", 1) - .9) < 1e-4 and s.ak_onion_in == 2, volet.value(s, "IN", 1))
    volet.put(s, "OUT", 4, .6)
    ok("aller plus loin montre plus de dessins", s.ak_onion_out == 5 and volet.value(s, "OUT", 3) == 0, s.ak_onion_out)
    A.pelure_do(do="EVEN")
    ok("retour au dégradé", not s.ak_onion_hand and proche(volet.bars(s, "IN"), pelure.fade(.8)))


def dessins():
    compo()
    s = S()
    A.mode2d(on=True)
    o = next(o for o in s.objects if o.type == "GREASEPENCIL")
    g, m = o.data.layers[0], o.data
    for f in [q.frame_number for q in g.frames]:
        g.frames.remove(f)
    for f, x in ((0, -1), (6, 0), (12, 1)):
        d = g.frames.new(f).drawing
        d.add_strokes([2, 2])
        for t, P in zip(d.strokes, (((x, -1), (x, 1)), ((x - 1, 0), (x + 1, 0)))):
            for q, p in zip(t.points, P):
                q.position, q.radius, q.opacity = (*p, 0), .05, 1
    s.frame_set(6)
    P, V = pleine.shape(o, 0)
    ok("un dessin en triangles", len(P) % 3 == 0 and len(P) == len(V) and abs(P[:, 0].min() + 2.05) < .01 and abs(P[:, 0].max() - .05) < .01, (len(P), P[:, 0].min(), P[:, 0].max()))
    volet.put(s, "IN", 0, .7)
    L = pleine.around(s, o)
    ok("les fantômes suivent les barres", [(f, w) for f, w, _a in L] == [(0, "IN"), (12, "OUT")] and abs(L[0][2] - .7) < 1e-4, L)
    ok("Blender ne montre pas les siens", anim2d.lined(s, o))
    n = [q.frame_number for q in g.frames]
    p = os.path.join(OUT, "barres.blend")
    bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    with bpy.data.libraries.load(p) as (a, b):
        b.grease_pencils = [m.name]
    q = b.grease_pencils[0]
    ok("le projet garde une pelure simple pour un Blender sans le kit", q.layers[0].use_onion_skinning and (q.ghost_before_range, q.ghost_after_range) == (s.ak_onion_in, s.ak_onion_out), (q.ghost_before_range, q.ghost_after_range))
    ok("aucun dessin n'a été ajouté", n == [q.frame_number for q in g.frames] == [0, 6, 12], n)


for f in (calcul, reglages, dessins):
    try:
        f()
    except Exception:
        ok(f.__name__, False, "exception")
        traceback.print_exc()
