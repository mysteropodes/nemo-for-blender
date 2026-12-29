"""Trois boutons de la barre des clés, à la souris : créer la sortie, décaler en cascade, coller l'accélération ou les valeurs"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_keys
N = ("Rectangle", "Ellipse", "Texte"); att = (rien,) * 4
def cree():
    with vue():
        for k in ("TEXT", "ELLIPSE", "RECT"): bpy.ops.nemo_kit.add_layer(kind=k)
    for i, n in enumerate(N):
        o = O(n)
        for f, x in ((10, 200), (40, 1500)): S().frame_set(f); o.ak_x = x; o.keyframe_insert("location", frame=f)
        T.show(o, {"location"})
    choisit(*N); S().frame_set(100); T.redraw()
def choisit(*L, si=lambda k: True):
    T.pick(bpy.context, [O(n) for n in L]); T.drop_keys(bpy.context)
    for n in L:
        for fc in T.curves_of(O(n)):
            for k in fc.keyframe_points: tl_keys.pick_key(k, si(k))
    T.redraw()
X = lambda n: T.curves_for(O(n), "location")[0]
F = lambda: [[round(k.co.x) for k in X(n).keyframe_points] for n in N]
def ou(i):
    """Milieu d'un des boutons, compté depuis le bord droit de la barre"""
    r, u = G("DOPESHEET_EDITOR", "HEADER"), bpy.context.preferences.system.ui_scale; return r.x + r.width - i * u, r.y + r.height / 2
TOUCHE = {"shift": "LEFT_SHIFT", "alt": "LEFT_ALT"}
def clique(i, tenue):
    m = {tenue: True}
    def pas():
        x, y = ou(i)
        return [lambda: ev(x + 2, y), lambda: ev(x, y, TOUCHE[tenue], "PRESS", **m), lambda: ev(x, y, **m), lambda: ev(x, y, "LEFTMOUSE", "PRESS", **m), lambda: ev(x, y, "LEFTMOUSE", "RELEASE", **m), rien, lambda: ev(x, y, TOUCHE[tenue], "RELEASE")]
    return geste(pas)
def note():
    """Ce que l'essai a changé par script devient une étape d'annulation, comme un geste"""
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D")): bpy.ops.ed.undo_push(message="essai")
def larg(n):
    """Tant d'images, en pixels"""
    return n / T.frames_per_pixel(G("DOPESHEET_EDITOR", "WINDOW"))
def bouge(n, *touches, fin="LEFTMOUSE", photo=None):
    """La souris étale les clés de n images ; des touches en route ; un clic ou Échap"""
    def pas():
        x, y = ou(WAVE); L = [lambda i=i: ev(x + larg(n) * i / 4, y) for i in range(1, 5)]
        for t in touches: L += [lambda t=t: ev(x + larg(n), y, t, "PRESS"), lambda t=t: ev(x + larg(n), y, t, "RELEASE") if not t.startswith("WHEEL") else None, rien]
        return L + ([rien, shot(photo)] if photo else []) + [lambda: ev(x + larg(n), y, fin, "PRESS"), lambda: ev(x + larg(n), y, fin, "RELEASE"), rien]
    return geste(pas)
def annule(n=1):
    def f():
        with bpy.context.temp_override(window=W(), area=A("VIEW_3D")):
            for _ in range(n): bpy.ops.ed.undo()
    return f
EXIT, WAVE, PASTE = 347, 327, 177
pas = [cree, rien, note, *att, shot("cs_0"), geste(lambda: presse(*ou(EXIT))), *att, lambda: ok("un clic : la sortie part de la tête de lecture", F() == [[10, 40, 100, 130]] * 3, F()), shot("cs_1")]
pas += [annule(), *att, lambda: ok("annuler l'enlève", F() == [[10, 40]] * 3, F()), clique(EXIT, "shift"), *att, lambda: ok("avec Maj : elle y finit", F() == [[10, 40, 70, 100]] * 3, F())]
pas += [annule(), *att, lambda: choisit(*N), rien, note, *att, geste(lambda: presse(*ou(WAVE))), *att, bouge(20, photo="cs_2"), *att, lambda: ok("cascade : la souris étale les calques, de haut en bas", F() == [[10, 40], [20, 50], [30, 60]], F())]
pas += [annule(), *att, lambda: ok("annuler remet tout ensemble", F() == [[10, 40]] * 3, F()), lambda: choisit(*N), rien, note, *att]
pas += [geste(lambda: presse(*ou(WAVE))), *att, bouge(20, "O", "O"), *att, lambda: ok("deux fois O : depuis le centre", F() == [[30, 60], [10, 40], [30, 60]], F())]
pas += [annule(), *att, lambda: choisit(*N), rien, note, *att, geste(lambda: presse(*ou(WAVE))), *att, bouge(20, "O", "O", "O", "O"), *att, lambda: ok("l'ordre reste d'une fois sur l'autre", sorted(F())[0] == [10, 40] and F()[0] != F()[1], F())]
pas += [annule(), *att, lambda: choisit(*N), rien, note, *att, geste(lambda: presse(*ou(WAVE))), *att, bouge(20, fin="ESC"), *att, lambda: ok("Échap : rien n'a bougé", F() == [[10, 40]] * 3, F())]
def modele():
    fc = X("Rectangle"); tl_keys.ease(fc, fc.keyframe_points[0], "OUT", 80); fc.update(); choisit("Rectangle")
def copie():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR")): bpy.ops.nemo_kit.keys_copy()
    choisit("Ellipse", "Texte"); fc = X("Texte"); fc.keyframe_points[0].co.y -= 1; fc.keyframe_points[0].handle_left.y -= 1; fc.keyframe_points[0].handle_right.y -= 1; fc.update()
H = lambda n: round((X(n).keyframe_points[0].handle_right.x - 10) / 30, 2); Y = lambda n: round(X(n).keyframe_points[0].co.y, 2)
pas += [modele, *att, copie, rien, note, *att, geste(lambda: presse(*ou(PASTE))), *att, lambda: ok("coller l'accélération : les départs sont pareils, pas les valeurs", H("Ellipse") == H("Texte") == H("Rectangle") == .8 and Y("Texte") != Y("Rectangle"), (H("Ellipse"), H("Texte"), Y("Texte"))), shot("cs_3")]
pas += [clique(PASTE, "alt"), *att, lambda: ok("avec Alt : les valeurs", Y("Texte") == Y("Rectangle"), (Y("Texte"), Y("Rectangle")))]
deroule(pas, .15)
