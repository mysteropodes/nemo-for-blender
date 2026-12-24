"""Clics, touches et valeurs façon After, dans une vraie fenêtre. AK_OUT = dossier des captures."""
import bpy, os, sys, traceback, math
W = lambda: bpy.context.window_manager.windows[0]
S = lambda: W().scene
OUT = os.environ["AK_OUT"]; R = {}
sys.path.append(os.path.dirname(__file__))
import os, sys; sys.path.append(os.path.dirname(os.path.abspath(__file__))); from ecran import simule
from bl_ext.user_default.nemo_kit import skin, tl_places, units, reperes
T = units.T()
A = lambda k: next(a for a in W().screen.areas if a.type == k)
G = lambda k, r: next(x for x in A(k).regions if x.type == r)
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
def ev(x, y, t="MOUSEMOVE", v="NOTHING", **m): simule(W(), type=t, value=v, x=int(x), y=int(y), **m)
def clic(x, y, t="LEFTMOUSE", **m): ev(x, y, **m); ev(x, y, t, "PRESS", **m); ev(x, y, t, "RELEASE", **m)
def touche(k, ou="VIEW_3D", **m):
    r = G(ou, "WINDOW"); clic(r.x + r.width // 2, r.y + r.height // 2, k, **m)
def ligne(nom, p=None):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r):
        rows, subs, *_ = T.rows(bpy.context, r)
    q = [(y0, y1) for _i, o, y0, y1 in rows if o.name == nom] if p is None else [(s[2], s[3]) for s in subs if s[0].name == nom and s[1] == p]
    return r.x, r.y + sum(q[0]) / 2
def col(nom, x, p=None, **m):
    x0, y = ligne(nom, p); clic(x0 + T.px(x), y, **m)
O = lambda n: bpy.data.objects[n]
def cree():
    r = G("VIEW_3D", "WINDOW")
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=r):
        for k in ("NULL", "RECT", "ELLIPSE", "TEXT"): bpy.ops.nemo_kit.add_layer(kind=k)
    for o in S().objects: o.select_set(o.name == "Rectangle")
    bpy.context.view_layer.objects.active = O("Rectangle"); S().frame_set(10)
def v_unites():
    o = O("Rectangle"); w, h = S().render.resolution_x, S().render.resolution_y
    ok("centre en pixels", (round(o.ak_x), round(o.ak_y)) == (w // 2, h // 2), (o.ak_x, o.ak_y))
    o.ak_x, o.ak_y = 0, 0; ok("0,0 = coin haut gauche", o.location.x < 0 and o.location.y > 0, tuple(o.location))
    o.ak_sx = 50; ok("echelle liee", abs(o.scale.y - o.scale.x) < 1e-6 and abs(o.ak_sy - 50) < 1e-3, tuple(o.scale))
    o.ak_scale_free = True; o.ak_sx = 80; ok("echelle deliee", abs(o.ak_sy - 50) < 1e-3); o.ak_scale_free = False
    o.ak_r = 450; ok("rotation horaire + tours", abs(o.rotation_euler.z + math.radians(450)) < 1e-5 and reperes.show(units.ROT, 450) == "1x" + reperes.point("+90.0°"), reperes.show(units.ROT, 450))
    o.ak_x, o.ak_y, o.ak_r, o.ak_sx = 960, 540, 0, 100
    s = S(); s.ak_timecode = "110"; ok("temps tape 110 = 1 s 10", s.frame_current == round(s.render.fps) + 10, (s.frame_current, s.ak_timecode))
    s.ak_timecode = "+5"; ok("temps +5", s.frame_current == round(s.render.fps) + 15); s.frame_set(10)
def c_oeil(): col("Texte", skin.EYE)
def v_oeil(): ok("oeil cache le calque", not O("Texte").ak_visible and O("Texte").hide_render); col("Texte", skin.EYE)
def c_solo(): col("Ellipse", skin.SOLO)
def v_solo(): ok("solo cache les autres", O("Ellipse").ak_solo and O("Rectangle").hide_render and not O("Ellipse").hide_render); col("Ellipse", skin.SOLO)
def c_lock(): ok("solo retire", not O("Rectangle").hide_render); col("Ellipse", skin.LOCK)
def v_lock(): ok("verrou", O("Ellipse").hide_select); col("Ellipse", tl_places.NAME + 10)
def v_lock2(): ok("calque verrouille non selectionnable", not O("Ellipse").select_get()); col("Ellipse", skin.LOCK)
def c_sel(): col("Rectangle", tl_places.NAME + 10)
def v_sel(): ok("clic = selection", O("Rectangle").select_get() and bpy.context.view_layer.objects.active == O("Rectangle"))
def c_p(): touche("P")
def v_p(): ok("P affiche Position (souris sur la compo)", T.shown(O("Rectangle")) == ["location"], T.shown(O("Rectangle")))
def c_watch(): col("Rectangle", tl_places.WATCH, "location")
def v_watch():
    bpy.ops.screen.screenshot(filepath=OUT + "/gestes0.png")
    n = {f for f, _ in T.key_marks(O("Rectangle"), "location", None)}; ok("chronometre pose une cle", n == {10}, n)
    S().frame_set(40); O("Rectangle").ak_x = 1500
def v_auto(): n = {f for f, _ in T.key_marks(O("Rectangle"), "location", None)}; ok("changer la valeur pose une cle", n == {10, 40}, n); S().frame_set(20)
def c_prev(): col("Rectangle", skin.K_PREV, "location")
def v_prev(): ok("fleche : cle precedente", S().frame_current == 10, S().frame_current); col("Rectangle", skin.K_NEXT, "location")
def v_next(): ok("fleche : cle suivante", S().frame_current == 40, S().frame_current); touche("F9")
def v_f9(): bpy.ops.screen.screenshot(filepath=OUT + "/gestes1.png"); S().frame_set(20); R["v"] = O("Rectangle").ak_x; col("Rectangle", tl_places.WATCH, "location")
def v_watch2(): ok("chronometre efface en gardant la valeur", not T.curves_for(O("Rectangle"), "location") and abs(O("Rectangle").ak_x - R["v"]) < .01, (R["v"], O("Rectangle").ak_x))
def c_s(): touche("S")
def v_s(): ok("S affiche Echelle", T.shown(O("Rectangle")) == ["scale"], T.shown(O("Rectangle"))); touche("T")
def v_t(): ok("T affiche Opacite", len(T.shown(O("Rectangle"))) == 1 and "opacit" in T.shown(O("Rectangle"))[0], T.shown(O("Rectangle"))); R["x"] = O("Rectangle").ak_x; touche("RIGHT_ARROW", shift=True)
def v_fl(): ok("fleches : 10 px", abs(O("Rectangle").ak_x - R["x"] - 10) < .01, O("Rectangle").ak_x - R["x"]); R["n"] = len(S().objects); touche("D", oskey=True)
def v_dup():
    n = [o for o in S().objects if o.name.startswith("Rectangle")]; ok("Cmd+D duplique", len(S().objects) == R["n"] + 1 and len(n) == 2, [o.name for o in n])
    ok("couleurs independantes", len({o.active_material for o in n}) == 2); touche("DEL")
def v_del(): ok("Suppr efface le calque", len(S().objects) == R["n"], len(S().objects)); col("Rectangle", tl_places.NAME + 10)
def c_y(): touche("Y")
def v_y(): ok("Y : point d'ancrage", bpy.context.workspace.tools.from_space_view3d_mode("OBJECT").idname == "ak.anchor"); touche("V")
def v_v(): ok("V : selection", not S().tool_settings.use_transform_data_origin and bpy.context.workspace.tools.from_space_view3d_mode("OBJECT").idname == "builtin.scale_cage"); R["z"] = A("VIEW_3D").spaces.active.region_3d.view_camera_zoom; touche("PERIOD")
def v_zoom(): ok(". zoome la compo", A("VIEW_3D").spaces.active.region_3d.view_camera_zoom > R["z"]); touche("SLASH", shift=True)
def v_fit(): col("Rectangle", tl_places.LABEL)
def v_menu(): bpy.ops.screen.screenshot(filepath=OUT + "/gestes2.png"); touche("ESC")
def c_3d(): r = G("DOPESHEET_EDITOR", "CHANNELS"); x0, y = ligne("Rectangle"); clic(x0 + skin.cols(r)["cube"], y)
def v_3d(): ok("cube = calque 3D", reperes.is_3d(O("Rectangle"))); r = G("DOPESHEET_EDITOR", "CHANNELS"); x0, y = ligne("Rectangle"); clic(x0 + skin.cols(r)["cube"], y)
def v_2d(): ok("cube : retour 2D", not reperes.is_3d(O("Rectangle"))); bpy.context.window_manager.ak_native = True
def v_nat(): bpy.ops.screen.screenshot(filepath=OUT + "/gestes3.png"); bpy.context.window_manager.ak_native = False; ok("dessin sans erreur", not skin._error, skin._error)
L = [lambda: touche("ESC")] * 2 + [cree, v_unites, c_oeil, v_oeil, c_solo, v_solo, c_lock, v_lock, v_lock2, c_sel, v_sel, c_p, v_p, c_watch, v_watch, v_auto, c_prev, v_prev, v_next, v_f9, v_watch2, c_s, v_s, v_t, v_fl, v_dup, v_del, c_y, v_y, v_v, v_zoom, v_fit, v_menu, c_3d, v_3d, v_2d, v_nat]
def run():
    if not L: print("FIN"); sys.stdout.flush(); os._exit(0)
    f = L.pop(0)
    try: f()
    except Exception: print("ECHEC", getattr(f, "__name__", f)); traceback.print_exc()
    return .35
bpy.app.timers.register(run, first_interval=2.2, persistent=True)
