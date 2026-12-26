"""La loupe encadre une zone ; Maj + un chiffre pose un marqueur, le chiffre y retourne"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import loupe_zone as L
from bl_ext.user_default.nemo_kit.vue_prise import libre, on_plane

R = {}
C = bpy.context
R3 = lambda: A("VIEW_3D").spaces.active.region_3d


def centre():
    r = G("VIEW_3D", "WINDOW")
    return r.x + r.width / 2, r.y + r.height / 2


def monde():
    S().frame_end = 100
    S().frame_set(30)
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT")
        bpy.ops.nemo_kit.tool(tool="ZOOM")
    R.update(n=len(S().objects), outil=outil())


def point(x, y):
    """Le point de la compo sous ce pixel de la fenêtre"""
    r = G("VIEW_3D", "WINDOW")
    with vue():
        p = on_plane(bpy.context, x - r.x, y - r.y)
    return p.x, p.y


def encadre(dx, dy, w, h, fin="LEFTMOUSE", **m):
    """Tire la loupe sur une zone de w par h, son coin à (dx, dy) du milieu"""
    def note():
        x, y = centre()
        R.update(z=R3().view_camera_zoom, off=tuple(R3().view_camera_offset), a=(x + dx, y + dy), milieu=point(x + dx + w / 2, y + dy + h / 2), large=point(x + 100, y)[0] - point(x, y)[0])
    a = lambda k: (R["a"][0] + w * k, R["a"][1] + h * k)
    return [note, lambda: ev(*a(0), **m), rien, lambda: ev(*a(0), "LEFTMOUSE", "PRESS", **m), *[lambda k=k: ev(*a(k), **m) for k in (.3, .7, 1)], rien, lambda: R.update(vue=dict(L._zone)),
            shot("zone") if fin == "LEFTMOUSE" and not m else rien, lambda: ev(*a(1), fin, "PRESS" if fin == "ESC" else "RELEASE", **m), rien, *([lambda: ev(*a(1), "LEFTMOUSE", "RELEASE")] if fin == "ESC" else []), rien, rien]


def cadree():
    x, y = centre()
    r, (x0, y0, x1, y1) = G("VIEW_3D", "WINDOW"), libre(A("VIEW_3D"))
    p, large, haut = point(r.x + (x0 + x1) / 2, r.y + (y0 + y1) / 2), x1 - x0, y1 - y0      # ce que les barres ne couvrent pas
    k = R["large"] / (point(x + 100, y)[0] - point(x, y)[0])
    ok("la zone est montrée pendant le geste", "box" in R["vue"] and not L._zone, R["vue"])
    ok("le milieu de la zone vient au milieu de la vue", max(abs(a - b) for a, b in zip(p, R["milieu"])) < .05, (p, R["milieu"]))
    ok("la vue s'en remplit", abs(k / min(large / 200, haut / 100) - 1) < .03, (k, large / 200, haut / 100))


def pareille():
    return abs(R3().view_camera_zoom - R["z"]) < .01 and max(abs(a - b) for a, b in zip(R3().view_camera_offset, R["off"])) < 1e-4


def chiffre(k, ou="DOPESHEET_EDITOR", **m):
    return lambda: touche(k, ou, **m)


def va(f):
    return lambda: S().frame_set(f)


def marques():
    return {m.name: m.frame for m in S().timeline_markers}


def outil():
    with vue():
        return bpy.context.workspace.tools.from_space_view3d_mode("OBJECT").idname


ok("une zone de travers tient entière", L.grow((800, 400), (0, 0, 100, 100)) == 4 and L.grow((800, 400), (0, 0, 400, 20)) == 2)
ok("un glissé raté n'est pas une zone", L.grow((800, 400), (0, 0, 100, 3)) is None)
deroule([esc, monde, rien, rien, rien, *encadre(40, 30, 200, 100), cadree, shot("cadree"),
         lambda: setattr(R3(), "view_camera_zoom", R["z"]), rien, *encadre(40, 30, 200, 100, "ESC"), lambda: ok("Échap : la vue ne bouge pas, la zone s'efface", pareille() and not L._zone, R3().view_camera_zoom),
         *encadre(40, 30, 120, 40, alt=True), lambda: ok("Alt + glisser : zoom continu, sans zone", R3().view_camera_zoom > R["z"] and not R["vue"], (R["z"], R3().view_camera_zoom)),
         chiffre("FOUR", shift=True), rien, rien, lambda: ok("Maj + 4 : un marqueur 4 ici", marques() == {"4": 30}, marques()),
         va(60), rien, chiffre("ONE", "VIEW_3D", shift=True), rien, rien, lambda: ok("Maj + 1 depuis la vue", marques() == {"4": 30, "1": 60}, marques()),
         va(5), rien, chiffre("FOUR", "VIEW_3D"), rien, rien, lambda: ok("4 dans la vue : on y retourne", S().frame_current == 30, S().frame_current),
         chiffre("ONE"), rien, rien, lambda: ok("1 dans la timeline : on y retourne", S().frame_current == 60, S().frame_current),
         va(80), rien, chiffre("FOUR", shift=True), rien, rien, lambda: ok("Maj + 4 ailleurs : le même marqueur se déplace", marques() == {"4": 80, "1": 60}, marques()),
         chiffre("SEVEN"), rien, rien, lambda: ok("un numéro sans marqueur ne fait rien", S().frame_current == 80 and len(S().objects) == R["n"], (S().frame_current, len(S().objects))),
         va(10), rien, chiffre("ONE", "VIEW_3D"), rien, rien, lambda: ok("1 dans la vue reste l'outil de caméra", S().frame_current == 10 and outil() != R["outil"], outil()), shot("marqueurs")])
