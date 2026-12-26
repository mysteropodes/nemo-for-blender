"""Espace : la main tant qu'elle est tenue, la lecture quand elle est tapée ; tous les outils, vue tournée et miroir, timeline, texte, hors du kit"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as P2
from bl_ext.user_default.nemo_kit import canvas, outil_actif, units
M, at = {}, [rien] * 2
r3 = lambda: A("VIEW_3D").spaces.active.region_3d
def pt(x, y): s = S().render; r = G("VIEW_3D", "WINDOW"); r3().update(); q = P2(r, r3(), Vector(((x - s.resolution_x / 2) / 100, (s.resolution_y / 2 - y) / 100, 0))); return r.x + q.x, r.y + q.y
def joue(): return W().screen.is_animation_playing
def outil():
    with vue(): return outil_actif.current(bpy.context)
def prend(k):
    def f():
        with vue(): bpy.ops.nemo_kit.tool(tool=k)
    return f
def op(f):
    def g():
        with vue(): f()
    return g
def debut():
    with vue():
        S().tool_settings.use_keyframe_insert_auto = False
        for n, x, y in (("A", 500, 400), ("B", 1400, 700)): bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = n; o.ak_x, o.ak_y = x, y; o.scale = (.4, .4, 1)
        bpy.ops.nemo_kit.viewer(do="zoom", value="40")
def modes(): return [m.bl_idname for m in W().modal_operators]
def tire_main(nom, dx=90, dy=-60, bout="SPACE"):
    """Espace, glisser, relâcher la souris, relâcher Espace : la compo a suivi la souris, l'outil est resté, rien ne joue"""
    def avant(): x, y = pt(960, 540); M.update(p=(x, y), t=outil(), n=len(S().objects)); ev(x, y); ev(x, y, "SPACE", "PRESS")
    def tenue(): M["m"] = "NEMO_KIT_OT_space_hand" in modes()
    def pas(q): return lambda: ev(M["p"][0] + dx * q / 4, M["p"][1] + dy * q / 4)
    def lache(): ev(M["p"][0] + dx, M["p"][1] + dy, "LEFTMOUSE", "RELEASE")
    def leve(): ev(M["p"][0] + dx, M["p"][1] + dy, "SPACE", "RELEASE")
    def juge():
        x, y = pt(960, 540); e = abs(x - M["p"][0] - dx) + abs(y - M["p"][1] - dy)
        ok(f"{nom} : la vue suit la main", M["m"] and e < 4, (M["m"], round(e, 1))); ok(f"{nom} : l'outil est le même, rien n'est posé, rien ne joue", outil() == M["t"] and len(S().objects) == M["n"] and not joue() and not modes(), (outil(), M["t"], len(S().objects) - M["n"], joue(), modes()))
    return [avant, *at, tenue, lambda: ev(*M["p"], "LEFTMOUSE", "PRESS"), *(pas(q) for q in range(1, 5)), rien, lache, rien, leve, *at, juge, op(lambda: setattr(r3(), "view_camera_offset", (0, 0))), rien]
def tape(nom, ou="VIEW_3D"): return [lambda: touche("SPACE", ou), *at, lambda: ok(f"{nom} : tapée, la lecture part", joue()), rien, lambda: touche("SPACE", ou), *at, lambda: ok(f"{nom} : tapée encore, elle s'arrête", not joue() and not modes(), modes())]
def tourne(a, f):
    def g():
        canvas.straight(bpy.context)
        if f: bpy.ops.nemo_kit.canvas_view(do="FLIP")
        canvas.set_angle(r3(), math.radians(a)); canvas.show(A("VIEW_3D"))
    return op(g)
def pan_joue(): return [lambda: touche("SPACE"), *at, *tire_main("pendant la lecture")[:-3], lambda: ok("pendant la lecture : la vue bouge et la lecture continue", joue() and abs(pt(960, 540)[0] - M["p"][0] - 90) < 4, joue()), lambda: touche("SPACE"), *at, op(lambda: setattr(r3(), "view_camera_offset", (0, 0)))]
# ---- plume : Espace pendant le glissé déplace le point, comme avant ; relâché, elle est la main
def plume():
    x, y = pt(300, 900)
    return [lambda: ev(x, y), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), lambda: ev(x + 30, y), lambda: ev(x + 40, y, "SPACE", "PRESS"), lambda: ev(x + 80, y + 40), rien, lambda: M.update(pl=modes()), lambda: ev(x + 80, y + 40, "SPACE", "RELEASE"), lambda: ev(x + 80, y + 40, "LEFTMOUSE", "RELEASE"), *at,
            lambda: ok("plume : Espace pendant le glissé reste à la plume", "NEMO_KIT_OT_space_hand" not in M["pl"] and not joue(), (M["pl"], joue()))]
# ---- texte
def ecrit(): return bpy.context.object.data.body
def texte():
    bpy.ops.nemo_kit.add_layer(kind="TEXT")
    if bpy.context.mode != "EDIT_TEXT": bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.font.select_all(); bpy.ops.font.delete(type="SELECTION")
def lettre(c, k): return lambda: (simule(W(), type=k, value="PRESS", unicode=c, x=int(M["t0"][0]), y=int(M["t0"][1])), simule(W(), type=k, value="RELEASE", x=int(M["t0"][0]), y=int(M["t0"][1])))
def v_texte(): ok("texte : Espace écrit une espace", ecrit() == "a b" and not joue() and not modes(), (repr(ecrit()), joue(), modes()))
# ---- timeline
def vt(): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.view2d.region_to_view(0, 0)[0], S().ak_defile
def tl():
    r = G("DOPESHEET_EDITOR", "WINDOW"); x, y = r.x + r.width / 2, r.y + 60; M["v"], M["i"] = vt(), S().frame_current
    return [lambda: ev(x, y), lambda: ev(x, y, "SPACE", "PRESS"), *at, lambda: ev(x, y, "LEFTMOUSE", "PRESS"), *((lambda q=q: ev(x - 30 * q, y)) for q in range(1, 5)), rien, shot("timeline"), lambda: ev(x - 120, y, "LEFTMOUSE", "RELEASE"), lambda: ev(x - 120, y, "SPACE", "RELEASE"), *at,
            lambda: ok("timeline : Espace et glisser font défiler le temps", vt()[0] > M["v"][0] + 1 and S().frame_current == M["i"] and not joue() and not modes(), (M["v"], vt(), S().frame_current, joue()))]
def tl_zoom():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): bpy.ops.view2d.zoom_in("EXEC_REGION_WIN", zoomfacx=.4, zoomfacy=0)
# ---- sorties de secours
def echap(): return [lambda: ev(*pt(960, 540)), lambda: ev(*pt(960, 540), "SPACE", "PRESS"), *at, lambda: touche("ESC"), *at, lambda: ok("Échap rend la main sans lancer la lecture", not modes() and not joue(), modes()), lambda: ev(*pt(960, 540), "SPACE", "RELEASE"), *at, lambda: ok("puis relâcher Espace ne lance rien", not joue())]
def milieu(): x, y = pt(960, 540); M["p"] = x, y; return [lambda: ev(x, y), lambda: ev(x, y, "MIDDLEMOUSE", "PRESS"), lambda: ev(x + 30, y), lambda: ev(x + 60, y), rien, lambda: ev(x + 60, y, "MIDDLEMOUSE", "RELEASE"), *at, lambda: ok("bouton du milieu : la vue bouge toujours", abs(pt(960, 540)[0] - x) > 30, round(pt(960, 540)[0] - x))]
def hors():
    w = next(w for w in bpy.data.workspaces if not units.at_space(w)); M["ws"] = W().workspace; W().workspace = w
def v_hors(): ok("hors de l'espace du kit : Espace garde son rôle dans Blender", M["h"] == [] and joue(), (M["h"], joue(), W().workspace.name)); joue() and bpy.ops.screen.animation_cancel(restore_frame=False)
Q = [esc, rien, op(debut), rien, *tape("vue"), *tire_main("sélection")]
for k, n in (("HAND", "main"), ("ZOOM", "zoom"), ("ROTATE", "rotation"), ("ANCHOR", "ancrage"), ("RECT", "rectangle"), ("STAR", "étoile"), ("TEXT", "outil texte"), ("PEN", "plume"), ("POINTS", "modifier les lignes"), ("PUPPET", "marionnette"), ("BRUSH", "pinceau"), ("BUCKET", "pot"), ("ERASER", "gomme")):
    Q += [prend(k), rien, *tire_main(n)]
    if k in ("PEN", "BRUSH", "RECT"): Q += tape(n)
    if k == "PEN": Q += [geste(plume), prend("SELECT"), rien, prend("PEN"), rien]
Q += [prend("SELECT"), rien]
for a, f, n in ((30, False, "vue à 30°"), (-75, True, "vue à -75° en miroir"), (180, False, "vue à 180°")) if canvas.READY else (): Q += [tourne(a, f), rien, *tire_main(n)]
def tenue_image(): x, y = pt(960, 540); M["p"] = x, y; ev(x, y); ev(x, y, "SPACE", "PRESS")
Q += [op(lambda: canvas.straight(bpy.context)), rien, *pan_joue(), geste(echap), geste(milieu), op(lambda: setattr(r3(), "view_camera_offset", (0, 0))),
      tenue_image, rien, lambda: ev(*M["p"], "LEFTMOUSE", "PRESS"), lambda: ev(M["p"][0] - 200, M["p"][1] - 80), rien, shot("main"), lambda: ev(*M["p"], "LEFTMOUSE", "RELEASE"), lambda: ev(*M["p"], "SPACE", "RELEASE"), rien, op(lambda: setattr(r3(), "view_camera_offset", (0, 0))),
      op(texte), lambda: M.update(t0=pt(960, 300)), rien, lettre("a", "A"), lettre(" ", "SPACE"), lettre("b", "B"), *at, op(lambda: bpy.ops.object.mode_set(mode="OBJECT")), rien, v_texte,      # le texte ne se lit qu'une fois sorti
     
      tl_zoom, rien, geste(tl), *tape("timeline", "DOPESHEET_EDITOR"),
      lambda: setattr(S(), "ak_2d", True), *at, *tape("Animation 2D"), prend("BRUSH"), rien, *tire_main("Animation 2D, pinceau"), *tape("cases", "DOPESHEET_EDITOR"), prend("SELECT"), lambda: setattr(S(), "ak_2d", False), rien,
      hors, rien, rien, rien, lambda: ev(*(lambda r: (r.x + r.width / 2, r.y + r.height / 2))(G("VIEW_3D", "WINDOW"))), lambda: touche("SPACE"), lambda: M.update(h=modes()), *at, v_hors, lambda: setattr(W(), "workspace", M["ws"]), rien]
deroule(Q)
