"""À la souris : clic droit sur un marqueur, lignes du tempo, accroche d'une clé, d'un calque et de la tête de lecture sans Maj"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import marques, tl_data

s = S
TL = lambda: G("DOPESHEET_EDITOR", "WINDOW")
X = lambda f: TL().x + T.x_of(TL(), f)
cle = lambda: round(next(iter(T.curves_for(O("Carre"), "location"))).keyframe_points[0].co.x)


def bande(k):
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=TL()):
        a, b = getattr(T, k)(TL())
    return TL().y + (a + b) / 2


def monde():
    s().frame_start, s().frame_end = 1, 120
    s().render.fps = 24
    s().frame_set(1)
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT")
        o = bpy.context.object
        o.name = "Carre"
        for f, x in ((20, 0), (60, 2)):
            o.location.x = x
            o.keyframe_insert("location", frame=f)
        for f, n, c in ((30, "Refrain", 5), (50, "Pont", 9), (70, "Fin", None)):
            m = s().timeline_markers.new(n, frame=f)
            m.select = False
            marques.give(s(), m, None if c is None else tl_data.tint(c))
        bpy.ops.nemo_kit.reveal("EXEC_DEFAULT", prop="P")


def menu():
    ok("clic droit : le marqueur visé est choisi, seul", [m.name for m in marques.picked(s())] == ["Refrain"], [m.name for m in marques.picked(s())])


def regle(**k):
    return lambda: [setattr(s(), a, v) for a, v in k.items()]


def tete(f):
    r = TL()
    return r.y + r.height - T.px(10)


def glisse(a, b):
    return geste(lambda: tire(X(a), ligne("Carre", "location")[1], X(b) - X(a)))


def ouvre():
    """Par le menu du clic droit : sa dernière ligne"""
    x, y = X(90), bande("marker_band")
    return [lambda: clic(x, y, "RIGHTMOUSE"), rien, rien, rien, lambda: ev(x - T.px(110), y - T.px(80)), *presse(x - T.px(110), y - T.px(93))]


def taper():
    R["f"] = s().frame_current
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=TL()):
        bpy.ops.nemo_kit.tempo_tap("INVOKE_DEFAULT")


# à 96 par minute et 24 images par seconde, les temps tombent aux images 1, 16, 31, 46, 61…
deroule([esc, monde, rien, rien, rien, shot("marqueurs"),
         lambda: clic(X(30), bande("marker_band"), "RIGHTMOUSE"), rien, rien, menu, shot("menu"), esc, rien, esc, rien,
         regle(ak_tempo_on=True, ak_tempo=96), rien, shot("tempo"),
         lambda: clic(X(90), TL().y + 60), rien, geste(lambda: tire(X(20), ligne("Carre", "location")[1], X(31) - X(20) + T.px(4))), lambda: ok("une clé tirée près d'un temps s'y pose, sans Maj", cle() == 31, cle()),
         regle(ak_tempo_snap=False), rien, glisse(31, 33), lambda: ok("accroche éteinte : elle va où on la lâche", cle() == 33, cle()),
         regle(ak_tempo_snap=True), rien,
         lambda: ev(X(10), tete(0)), lambda: ev(X(10), tete(0), "LEFTMOUSE", "PRESS"), lambda: ev(X(30), tete(0)), lambda: ev(X(45), tete(0)), rien,
         lambda: ok("la tête de lecture s'accroche au temps", s().frame_current == 46, s().frame_current),
         lambda: ev(X(39), tete(0)), rien, lambda: ok("loin d'un temps, elle suit la souris", s().frame_current in (38, 39), s().frame_current), lambda: ev(X(39), tete(0), "LEFTMOUSE", "RELEASE"), rien,
         lambda: bpy.ops.nemo_kit.tempo_marks("EXEC_DEFAULT", every="BAR"), rien, shot("mesures"),
         taper, rien, *[f for _ in range(7) for f in (lambda: touche("T", "DOPESHEET_EDITOR"), *(rien,) * max(1, round(5 / LENT)))], shot("taper"), lambda: touche("RET", "DOPESHEET_EDITOR"), rien, rien,
         lambda: ok("taper au rythme règle le tempo, la lecture s'arrête, la tête revient", (60 if LENT == 1 else 20) < s().ak_tempo < 110 and s().ak_tempo != 96 and not W().screen.is_animation_playing and s().frame_current == R["f"], (s().ak_tempo, s().ak_tempo_shift, s().frame_current)),
         geste(ouvre), rien, rien, rien, shot("volet"), esc])
