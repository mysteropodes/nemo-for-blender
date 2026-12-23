"""Courbes des intervalles à l'écran : bouton, points et poignées à la souris, clic qui ajoute, double-clic qui retire, Suppr, clic droit, hauteur, annulation, captures.
AK_UI : échelle de l'interface. AK_CACHE=1 : bande cachée, une seule capture, pour comparer avec la version d'avant."""
GARDE = "Balle|Ombre|Corps|Traits"
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, cells, flow, tween
D = "DOPESHEET_EDITOR"; UI = float(os.environ.get("AK_UI", 1)); CACHE = os.environ.get("AK_CACHE")
if not CACHE: from bl_ext.user_default.nemo_kit import ease_curve as C, ease_strip as E
bpy.context.preferences.view.ui_scale = UI
Q = []; pas = lambda *F: Q.extend(F); att = [rien] * 6; deux = [rien] * 2
def ctx(r="WINDOW"): return bpy.context.temp_override(window=W(), area=A(D), region=G(D, r))
def init():
    with vue(): bpy.ops.nemo_kit.mode2d(on=True)
def calque(nom, cles, y):
    d = bpy.data.grease_pencils.new(nom); d.layers.new("Traits"); o = bpy.data.objects.new(nom, d); S().collection.objects.link(o); o["ak_calque"] = 1
    for k, x in cles:
        dr = d.layers[0].frames.new(k).drawing
        if x is None: continue
        dr.add_strokes([40] * 3)
        for n, s in enumerate(dr.strokes):
            for i, p in enumerate(s.points): p.position = (-4 + x + (.7 - .2 * n) * math.cos(i * math.tau / 39), y + (.7 - .2 * n) * math.sin(i * math.tau / 39), 0); p.radius = .04; p.opacity = 1
    return o
def poser():
    a = calque("Corps", ((0, 0), (8, 3)), -2); b = calque("Ombre", ((0, 0), (14, 4), (28, 7), (42, 0)), 0); c = calque("Balle", ((0, 0), (14, 3), (28, 6), (34, 6.5), (35, 7), (44, None)), 2)
    if not CACHE:
        tween.apply([(b, 0, 14), (b, 14, 28), (b, 28, 42)], {"curve": flow.FLOW, "pts": None}); tween.apply([(c, 0, 14)], {}); tween.apply([(c, 14, 28)], {"curve": (.34, 0, .5, 1.45), "pts": None})
        q = tween.read(b, 28); tween.write(b, 28, {**q, "step": 0}); anim2d.drop(b, [f for f in anim2d.keys(b) if 28 < f < 42])
    for q in S().objects: q.select_set(q == c)
    bpy.context.view_layer.objects.active = c; S().frame_end = max(S().frame_end, 50); S().frame_set(5)
    with ctx(): bpy.ops.ed.undo_push(message="pose")
def lane(n):
    with ctx():
        q = next(q for q in T.rows(bpy.context, G(D, "WINDOW"))[1] if q[0].name == n and q[1] == E.CV); return E.Lane(q[0], q[2], q[3])
def px(n, k, x, v):
    """Le pixel (temps, valeur) de l'intervalle k"""
    z, r = lane(n), G(D, "WINDOW"); s = next(s for s in z.spans if s.k == k); c = E.middle(r); a, b = T.x_of(r, s.k) + c, T.x_of(r, s.e) + c
    return r.x + a + (b - a) * x, r.y + z.Y(v)
P = lambda n="Balle", k=0: next(s for s in lane(n).spans if s.k == k).P
q = lambda n="Balle", k=0: tween.read(O(n), k)
def pt(n, k, i, j=0): p = P(n, k)[i]; return px(n, k, *p[j:j + 2])
def glisse(f, dx, dy, fin=True, **m): return geste(lambda: tire(*f(), dx, dy, fin, **m))
def cl(f, t="LEFTMOUSE", **m): return lambda: clic(*f(), t, **m)
def dbl(f):
    def g(): x, y = f(); ev(x, y); [ev(x, y, "LEFTMOUSE", v) for v in ("PRESS", "RELEASE", "PRESS", "RELEASE")]
    return g
def la(f): return lambda: ev(*f())
def juste(n, k):
    s = next(s for s in lane(n).spans if s.k == k); L = np.array(s.shape[0]); X = lambda f: next(d.drawing for d in O(n).data.layers[0].frames if d.frame_number == f).strokes[0].points[9].position[0]
    return max(abs(X(f) - X(s.k) - (X(s.e) - X(s.k)) * np.interp((f - s.k) / (s.e - s.k), L[:, 0], L[:, 1])) for f in s.mid) < .003
def montre(n): return lambda: (setattr(S(), "ak_defile", n if UI > 1.1 or W().height < 1090 else 0), T.redraw())      # en grand, ou sur un petit écran, la troisième bande est sous le bord
def annule(): touche("Z", D, oskey=True)
def note(n): return lambda: R.__setitem__(n, (q(), sorted(anim2d.keys(O("Balle")))))
meme = lambda n: (q()["curve"], q()["pts"], sorted(anim2d.keys(O("Balle")))) == (R[n][0]["curve"], R[n][0]["pts"], R[n][1])
pas(esc, init, *deux, poser, *att)
DEBUT = [*Q, shot("cachee")]
pas(lambda: ok("cachée au départ", not S().ak_courbes2d), shot("0_cachee"), lambda: touche("F3", D, shift=True), *att, lambda: ok("Maj+F3 la montre", S().ak_courbes2d), shot("1_bande"))
pas(lambda: ok("enchaîné : allure cherchée", ("Ombre", 0) in E.pace, E.pace))
# un point ajouté au clic, tiré, annulé
pas(note("a"), glisse(lambda: px("Balle", 0, .5, .5), 0, 25), *att, lambda: ok("clic sur la courbe puis tirer : point ajouté", len(P()) == 3 and P()[1][1] > .6 and juste("Balle", 0), P()[1]), shot("2_point"),
    note("b"), glisse(lambda: pt("Balle", 0, 1), 30, 10), *att, lambda: ok("point tiré", P()[1][0] > R["b"][0]["pts"][1][0] + .05 and juste("Balle", 0), P()[1]),
    annule, *att, lambda: ok("une annulation : le geste d'avant", meme("b"), q()), annule, *att, lambda: ok("deux : le départ", meme("a"), q()))
# Échap, Maj
pas(glisse(lambda: pt("Balle", 0, 0, 4), 40, 30, False), shot("3_geste"), lambda: ok("en cours : dessins déjà refaits", bool(E.now)), lambda: ev(*px("Balle", 0, .5, .5), "ESC", "PRESS"), lambda: ev(*px("Balle", 0, .5, .5), "LEFTMOUSE", "RELEASE"), *att, lambda: ok("Échap : rien n'a changé", meme("a") and juste("Balle", 0) and not E.now, q()))
pas(glisse(lambda: pt("Balle", 0, 0, 4), -20, 30, shift=True), *att, lambda: ok("Maj : poignée tenue à plat", q()["curve"][0] < .64 and q()["curve"][1] == 0 and q()["pts"] is None, q()), annule, *att)
pas(glisse(lambda: pt("Balle", 0, 1), -30, 20), *att, lambda: ok("bout de courbe : tire sa poignée", q()["pts"] is None and q()["curve"][3] > 1 and P()[1][:2] == [1, 1], q()), annule, *att, lambda: ok("revenu", meme("a"), q()))
# double-clic, Suppr
pas(glisse(lambda: px("Balle", 0, .3, .13), 0, 20), *att, lambda: ok("trois points", len(P()) == 3), lambda: ev(*px("Balle", 0, .9, .2)), rien, dbl(lambda: pt("Balle", 0, 1)), *att, lambda: ok("double-clic : point retiré", len(P()) == 2, P()),
    glisse(lambda: px("Balle", 0, .6, P()[0][1] + .72), 0, 10), *att, la(lambda: px("Balle", 0, .5, .1)), lambda: R.__setitem__("n", (len(P()), len(S().objects))), lambda: clic(*px("Balle", 0, .5, -.2), "DEL"), *att, lambda: ok("Suppr : le point, pas le calque", R["n"][0] == 3 and len(P()) == 2 and len(S().objects) == R["n"][1], (R["n"], P())))
# clic dans le vide d'un intervalle déjà réglé : ajoute un point là
pas(cl(lambda: px("Balle", 14, .5, -.2)), *att, lambda: ok("premier clic : choisit l'intervalle", len(P("Balle", 14)) == 2 and E.act == ("Balle", 14), (E.act, S().frame_current)), *att, cl(lambda: px("Balle", 14, .3, 1.1)), *att, lambda: ok("clic dans le vide : point ajouté là", len(P("Balle", 14)) == 3 and abs(P("Balle", 14)[1][1] - 1.1) < .03, P("Balle", 14)), shot("4_vide"), annule, *att)
# plusieurs intervalles
pas(cl(lambda: px("Balle", 0, .2, .9)), *att, cl(lambda: px("Balle", 14, .2, .9), shift=True), *att, lambda: ok("Maj+clic : deux intervalles choisis", len(E.tween.chosen(bpy.context)) == 2, [(o.name, k) for o, k, _e in tween.chosen(bpy.context)]),
    glisse(lambda: px("Balle", 0, .5, tween.ease_of(q())(.5)), 0, -25), *att, lambda: ok("réglés ensemble", q()["pts"] and q()["pts"] == q("Balle", 14)["pts"] and juste("Balle", 14), (q(), q("Balle", 14))), shot("5_deux"), annule, *att, lambda: ok("une annulation pour les deux", not q()["pts"] and not q("Balle", 14)["pts"]))
# enchaîné
pas(montre(130), rien, la(lambda: px("Ombre", 0, .5, .2)), *deux, shot("6_enchaine"), glisse(lambda: pt("Ombre", 0, 0, 4), 10, -20), *att, lambda: ok("enchaîné touché : courbe ordinaire", not flow.is_flow(q("Ombre", 0)) and juste("Ombre", 0), q("Ombre", 0)), annule, *att, lambda: ok("annulé : enchaîné", flow.is_flow(q("Ombre", 0))), montre(0), rien)
# copier, coller, clic droit
pas(cl(lambda: px("Balle", 14, .2, .9)), *att, lambda: clic(*px("Balle", 14, .2, .9), "C", oskey=True), *deux, cl(lambda: px("Balle", 0, .2, .9)), *att, lambda: clic(*px("Balle", 0, .2, .9), "V", oskey=True), *att, lambda: ok("Cmd+C, Cmd+V sur la courbe", q()["curve"] == q("Balle", 14)["curve"], (E.kept, q())), annule, *att,
    cl(lambda: px("Balle", 0, .2, .9), "RIGHTMOUSE"), *deux, shot("7_menu"), lambda: touche("ESC", D), rien, esc)
# hauteur
bas = lambda: (G(D, "WINDOW").x + 300, G(D, "WINDOW").y + lane("Balle").y0 + 2)
pas(geste(lambda: tire(*bas(), 0, -60)), *att, lambda: ok("bas tiré : plus haute", O("Balle").ak_courbe_h == round(E.TALL + 60 / T.px(1)) and lane("Balle").y1 - lane("Balle").y0 > T.px(E.TALL) + 50, (O("Balle").ak_courbe_h, lane("Balle").y0, lane("Balle").y1, len(E.now), O("Balle").session_uid)), shot("8_haute"), annule, *att, lambda: ok("hauteur annulée", O("Balle").ak_courbe_h == E.TALL, O("Balle").ak_courbe_h))
# colonne de gauche, volet, tête de lecture
pas(montre(130), *deux, lambda: clic(G(D, "CHANNELS").x + 60, G(D, "CHANNELS").y + lane("Ombre").y0 + 40), *deux, lambda: ok("colonne : choisit le calque", bpy.context.view_layer.objects.active == O("Ombre")), montre(0), *deux, cl(lambda: px("Balle", 14, .5, -.2)), *att, lambda: ok("tête de lecture dans l'intervalle", 14 <= S().frame_current < 28 and bpy.context.view_layer.objects.active == O("Balle")), shot("9_fin"),
    lambda: touche("F3", D, shift=True), *att, lambda: ok("Maj+F3 la cache", not S().ak_courbes2d), shot("10_cachee"))
deroule(DEBUT if CACHE else Q)
