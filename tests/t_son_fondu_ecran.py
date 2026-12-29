"""À la souris : poser ou retirer des clés en glissant sur plusieurs losanges, et tirer les fondus d'un son dans sa barre"""
import os, sys, wave; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import folders, footage, marques, son_fondu, son_fondu_barre, sound, source_text, tl_places as L_
def pousse():
    with vue(): bpy.ops.ed.undo_push(message="Départ")
M, at = {}, [rien] * 3
P = os.path.join(OUT, "onde.wav")
def debut():
    t = np.arange(48000 * 4) / 48000
    with wave.open(P, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes((np.sin(t * 1400) * (.6 + .3 * np.sin(t * 9)) * 32767).astype("<i2").tobytes())
    for o in list(bpy.data.objects):
        if not o.get("ak_camera"): bpy.data.objects.remove(o)
    with vue():
        N = bpy.ops.nemo_kit; N.comp_settings(preset="16_9", fps=25, seconds=4, color=(.02, .03, .05), mode="2D"); S().tool_settings.use_keyframe_insert_auto = False
        for n in ("A", "B"): N.add_layer(kind="RECT"); bpy.context.object.name = n
        S().frame_set(0); footage.add_sound(bpy.context, P).name = "Son"
        for n in ("A", "B"):
            for p in ("location", "scale", "rotation_euler"): O(n).keyframe_insert(p, frame=0); O(n).keyframe_insert(p, frame=60)
        T.pick(bpy.context, []); [T.show(O(n), ["location", "scale", "rotation_euler", '["ak_opacite"]']) for n in "AB"]; S().frame_set(30); bpy.ops.ed.undo_push(message="Départ")
def cles(n, p): return sorted({round(k.co.x) for c in T.curves_for(O(n), p) for k in c.keyframe_points})
def toutes(f): return {(n, p) for n in "AB" for p in ("location", "scale", "rotation_euler", '["ak_opacite"]') if f in cles(n, p)}
def descend(a, b, lache=True):
    """Appuie sur le losange a, glisse jusqu'à celui de b"""
    def f(q):
        x, y = ligne(*a); X, Y = ligne(*b); x += T.px(L_.K_KEY); return x, y + (Y - y) * q
    return [lambda: ev(*f(0)), lambda: ev(*f(0), "LEFTMOUSE", "PRESS"), *[lambda q=q: ev(*f(q / 8)) for q in range(1, 9)], *([lambda: ev(*f(1), "LEFTMOUSE", "RELEASE")] if lache else [])]
LOC, SCA, ROT = "location", "scale", "rotation_euler"
def haut(): return "A" if ligne("A")[1] > ligne("B")[1] else "B"
def bas(): return "AB".replace(haut(), "")
def suite(f): return lambda: Q.__setitem__(slice(0, 0), f())
def fondu(cote):
    """Le point du fondu, en pixels de la fenêtre"""
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "WINDOW")
    with bpy.context.temp_override(window=W(), area=a, region=r):
        _i, o, y0, y1 = next(q for q in T.rows(bpy.context, r)[0] if q[1] == O("Son")); P = son_fondu_barre.points(r, o, S())
        return (r.x + P[cote], r.y + y1 - T.px(6), (T.x_of(r, 100) - T.x_of(r, 0)) / 100) if P else None
def tirer(cote, images, fin="RELEASE"):
    def g():
        x, y, k = fondu(cote); d = images * k
        return [lambda: ev(x - 20, y), lambda: ev(x, y), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), *[lambda q=q: ev(x + d * q / 4, y) for q in range(1, 5)], (lambda: ev(x + d, y, "LEFTMOUSE", "RELEASE")) if fin == "RELEASE" else (lambda: (ev(x + d, y, "ESC", "PRESS"), ev(x + d, y, "ESC", "RELEASE"), ev(x + d, y, "LEFTMOUSE", "RELEASE")))]
    return suite(g)
lon = lambda: (O("Son").ak_fondu_debut, O("Son").ak_fondu_fin)
tout = {(n, p) for n in "AB" for p in (LOC, SCA, ROT)}
Q = [esc, rien, debut, *at, shot("losanges_avant"),
     suite(lambda: descend((haut(), LOC), (haut(), ROT))), *at, lambda: ok("glisser sur trois losanges pose trois clés", toutes(30) == {(haut(), p) for p in (LOC, SCA, ROT)}, toutes(30)), shot("losanges"),
     lambda: touche("Z", "DOPESHEET_EDITOR", oskey=True), *at, *at, lambda: ok("une seule annulation", not toutes(30) and len(toutes(0)) == 6, toutes(30)),
     suite(lambda: descend((haut(), LOC), (bas(), ROT))), *at, lambda: ok("d'un calque à l'autre, sans toucher à l'opacité qui n'est pas animée", toutes(30) == tout, toutes(30)),
     lambda: col(haut(), L_.K_KEY, SCA), *at, lambda: ok("un simple clic ne touche que sa ligne", toutes(30) == tout - {(haut(), SCA)}, toutes(30)),
     suite(lambda: descend((haut(), LOC), (bas(), ROT))), *at, lambda: ok("le premier retire : tous retirent, et celui qui n'en avait pas reste sans clé", not toutes(30) and len(toutes(0)) == 6, (toutes(30), S().frame_current, ligne(haut(), LOC), ligne(haut(), SCA), [m.bl_idname for m in W().modal_operators])), shot("retires"),
     lambda: setattr(O(bas()), "hide_select", True), suite(lambda: descend((haut(), LOC), (bas(), ROT))), *at, lambda: ok("un calque verrouillé garde ses clés", toutes(30) == {(haut(), p) for p in (LOC, SCA, ROT)}, toutes(30)), lambda: setattr(O(bas()), "hide_select", False),
     suite(lambda: descend((bas(), ROT), (haut(), LOC))), *at, lambda: ok("de bas en haut aussi", toutes(30) == tout, toutes(30)),
     lambda: ok("sans rien choisir, pas de point sur la barre du son", fondu("in") is None), lambda: ([T.show(O(n), []) for n in "AB"], setattr(S(), "ak_defile", 0), T.pick(bpy.context, [O("Son")]), pousse()), lambda: S().frame_set(0), *at, shot("son_choisi"),
     tirer("in", 20), *at, *at, lambda: ok("tirer le point du début", 10 <= lon()[0] <= 21 and lon()[1] == 0, lon()), lambda: M.update(a=lon()), tirer("out", -30), *at, *at, lambda: ok("et celui de la fin, vers la gauche", lon()[0] == M["a"][0] and 20 <= lon()[1] <= 31, lon()), shot("fondus"),
     lambda: M.update(a=lon(), b=T.span_of(O("Son"), S())), tirer("in", 15, "ESC"), *at, *at, lambda: ok("Échap rend la longueur d'avant", lon() == M["a"], (lon(), M["a"])),
     tirer("in", 12), *at, *at, lambda: ok("la barre, elle, n'a pas bougé", abs(lon()[0] - M["a"][0] - 12) <= 1 and T.span_of(O("Son"), S()) == M["b"], (lon(), M["a"], T.span_of(O("Son"), S()))),
     lambda: touche("Z", "DOPESHEET_EDITOR", oskey=True), *at, *at, lambda: ok("annuler", lon() == M["a"], lon()), tirer("in", -60), *at, *at, lambda: ok("ramené au bord : plus de fondu", lon()[0] == 0 and son_fondu.DEBUT not in O("Son"), lon())]
deroule(Q)
