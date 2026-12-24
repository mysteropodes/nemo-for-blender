"""Marqueurs de calque à la souris : la touche *, tirer, allonger, annuler, déplacer la barre, clic droit"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import marques_calque as Q
D = "DOPESHEET_EDITOR"; o = lambda: bpy.data.objects["Balle"]; M = lambda: [(m["f"], m["d"]) for m in Q.of(o())]
def monte():
    s = S(); s.frame_start, s.frame_end = 1, 100
    with vue():
        for n in ("Fond", "Balle"): bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.context.object.name = n
    T.set_span(o(), 1, 90); s.frame_set(20)
def xy(f, h=.8):
    r = G(D, "WINDOW"); y0, y1 = next((a, b) for x, a, b in Q_lanes() if x.name == "Balle"); return r.x + T.x_of_(r, f), r.y + y0 + (y1 - y0) * h
def Q_lanes():
    a, r = A(D), G(D, "WINDOW")
    with bpy.context.temp_override(window=W(), area=a, region=r): return [(o, y0, y1) for _i, o, y0, y1 in T.rows(bpy.context, r)[0]]
from bl_ext.user_default.nemo_kit import tl_rows; T.x_of_ = lambda r, f: tl_rows.x_of(r, f)
def etoile(): r = G(D, "WINDOW"); x, y = xy(60, .5); ev(x, y); ev(x, y, "NUMPAD_ASTERIX", "PRESS"); ev(x, y, "NUMPAD_ASTERIX", "RELEASE")
def pris(f, **m): return lambda: (ev(*xy(f)), ev(*xy(f), "LEFTMOUSE", "PRESS", **m))
def tire(f): return lambda: ev(*xy(f))
def lache(f, h=.8): return lambda: ev(*xy(f, h), "LEFTMOUSE", "RELEASE")
def nomme(): Q.change(o(), 20, t="Impact", c=1); Q.add(o(), 60, "Le ballon repart", 12, 7); Q.add(bpy.data.objects["Fond"], 35, "Fond"); T.redraw(); [a.tag_redraw() for a in W().screen.areas]
def barre(): x, y = xy(45, .4); ev(x, y); ev(x, y, "LEFTMOUSE", "PRESS")
deroule([esc, monte, rien, rien, etoile, rien, rien, lambda: ok("la touche * : sur le calque choisi", M() == [(20, 0)] and not S().timeline_markers, M()),
         nomme, rien, rien, rien, rien, shot("un"), pris(20), tire(24), tire(30), rien, lache(30), rien, lambda: ok("tirer", M() == [(30, 0), (60, 12)], M()),
         pris(72), tire(76), tire(80), rien, lache(80), rien, lambda: ok("tirer sa fin : il dure", M() == [(30, 0), (60, 20)], M()),
         pris(30), tire(34), tire(40), rien, esc_ := (lambda: ev(*xy(40), "ESC", "PRESS")), rien, lache(40), rien, lambda: ok("Échap le remet", M() == [(30, 0), (60, 20)], M()),
         barre, lambda: ev(*xy(48, .4)), lambda: ev(*xy(50, .4)), rien, lache(50, .4), rien, lambda: ok("tirer la barre : ils suivent", M() == [(35, 0), (65, 20)], (M(), T.span_of(o(), S()))),
         lambda: clic(*xy(35)), rien, rien, shot("deux"), lambda: clic(*xy(65), t="RIGHTMOUSE"), rien, rien, shot("trois"), esc, rien, lambda: clic(*xy(35)), rien,
         lambda: (ev(*xy(35)), ev(*xy(35), "DEL", "PRESS"), ev(*xy(35), "DEL", "RELEASE")), rien, rien, lambda: ok("Suppr : lui seul", M() == [(65, 20)], M())])
