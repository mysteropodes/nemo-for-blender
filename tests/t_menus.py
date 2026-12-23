"""Menus, molette, texte, plume, scène 3D et extinction, dans une vraie fenêtre. AK_OUT = dossier des captures."""
import bpy, os, sys, traceback, math
W = lambda: bpy.context.window_manager.windows[0]
S = lambda: W().scene
OUT = os.environ["AK_OUT"]; R = {}
sys.path.append(os.path.dirname(__file__))
import os, sys; sys.path.append(os.path.dirname(os.path.abspath(__file__))); from ecran import simule
from bl_ext.user_default.nemo_kit import columns, skin, tl_places, units; columns.hidden.clear(); columns.hidden.update(columns.TIMES); columns.place()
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
def shot(n): return lambda: bpy.ops.screen.screenshot(filepath=OUT + "/" + n + ".png")
def esc(): touche("ESC")
def m_label(): R["c"] = tuple(O("Rectangle").ak_teinte); col("Rectangle", tl_places.LABEL)
def m_mode(): ok("etiquette inchangee par un simple clic", tuple(O("Rectangle").ak_teinte) == R["c"]); r = G("DOPESHEET_EDITOR", "CHANNELS"); x0, y = ligne("Rectangle"); clic(x0 + skin.cols(r)["mode"] + 20, y)
def m_droit(): ok("mode inchange par un simple clic", O("Rectangle").active_material.ak_mode == "NORMAL"); col("Rectangle", tl_places.NAME + 20, None) or None; x0, y = ligne("Rectangle"); clic(x0 + T.px(tl_places.NAME + 20), y, "RIGHTMOUSE")
def m_vide(): r = G("DOPESHEET_EDITOR", "WINDOW"); clic(r.x + 300, r.y + 90, "RIGHTMOUSE")
def zoomt():
    r = G("DOPESHEET_EDITOR", "WINDOW"); R["fx"] = r.view2d.region_to_view(r.width, 0)[0] - r.view2d.region_to_view(0, 0)[0]; clic(r.x + 300, r.y + 90, "EQUAL")
def v_zoomt(): r = G("DOPESHEET_EDITOR", "WINDOW"); w = r.view2d.region_to_view(r.width, 0)[0] - r.view2d.region_to_view(0, 0)[0]; ok("= zoome le temps", w < R["fx"] * .97, (R["fx"], w)); clic(r.x + 300, r.y + 90, "MINUS")
def molette():
    for o in S().objects: T.show(o, T.base_props(o)) if o.type != "CAMERA" else None
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "WINDOW")
    ev(r.x + 300, r.y + 90); ev(r.x + 300, r.y + 90, "WHEELDOWNMOUSE", "PRESS")
def v_molette(): ok("molette : descend dans les calques", S().ak_defile > 0, S().ak_defile); r = G("DOPESHEET_EDITOR", "WINDOW"); [ev(r.x + 300, r.y + 90, "WHEELUPMOUSE", "PRESS") for _ in range(3)]
def v_molette2(): ok("molette : remonte et s'arrete en haut", S().ak_defile == 0, S().ak_defile)
def bornes(): S().frame_set(25); clic(*(lambda r: (r.x + r.width // 2, r.y + r.height // 2))(G("VIEW_3D", "WINDOW")), "RIGHT_BRACKET", alt=True)
def v_bornes(): ok("Alt+] coupe la sortie ici", T.span_of(O("Rectangle"), S())[1] in (24, 25), T.span_of(O("Rectangle"), S())); touche("I")
def v_i(): ok("I : point d'entree", S().frame_current == T.span_of(O("Rectangle"), S())[0], S().frame_current); touche("O")
def v_o(): ok("O : point de sortie", S().frame_current == T.span_of(O("Rectangle"), S())[1], S().frame_current)
def dbl(): [o.select_set(o.name == "Texte") for o in S().objects]; setattr(bpy.context.view_layer.objects, "active", O("Texte")); bpy.ops.nemo_kit.edit_text("INVOKE_DEFAULT")
def v_dbl(): ok("texte en edition", bpy.context.mode == "EDIT_TEXT", bpy.context.mode); esc()
def v_esc(): ok("Echap sort du texte", bpy.context.mode == "OBJECT", bpy.context.mode); touche("G")
def plume():
    r = G("VIEW_3D", "WINDOW"); ok("G : plume", bpy.context.workspace.tools.from_space_view3d_mode("OBJECT").idname == "ak.pen", bpy.context.mode); [clic(r.x + r.width // 2 + dx, r.y + r.height // 2 + dy) for dx, dy in ((-200, -100), (0, 150), (200, -100))]
def v_plume(): n = sum(len(s.bezier_points) for s in bpy.context.object.data.splines); ok("plume : 3 points", n == 3, n); touche("V")
def v_finie(): ok("V termine la forme", bpy.context.mode == "OBJECT", bpy.context.mode); R["n"] = len(S().objects); touche("BACK_SPACE")
def v_back(): ok("Retour arriere efface", len(S().objects) == R["n"] - 1)
def annule(): touche("Z", oskey=True)
def v_annule(): ok("Cmd+Z ramene le calque efface", len(S().objects) == R["n"], (len(S().objects), R["n"]))
def dialogue(): touche("K", oskey=True)
def aligne():
    esc(); o = O("Rectangle"); [x.select_set(x == o) for x in S().objects]; bpy.context.view_layer.objects.active = o
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW")): bpy.ops.nemo_kit.align(side="L"); bpy.ops.nemo_kit.align(side="T")
def v_aligne(): o = O("Rectangle"); ok("aligner en haut a gauche", abs(o.ak_x - 200) < 1 and abs(o.ak_y - 200) < 1, (o.ak_x, o.ak_y, tuple(o.dimensions)))
def trois(): W().workspace = bpy.data.workspaces["Layout"]
def v_trois(): ok("Layout garde la scene 3D", not S().get("ak_compo"), S().name); shot("menus_3d")(); o = bpy.context.view_layer.objects.active; R["m"] = bpy.context.mode; touche("G")
def v_g3d(): ok("3D : G ne lance pas la plume", bpy.context.mode == "OBJECT", bpy.context.mode); esc()
def sans():
    W().workspace = bpy.data.workspaces["Motion"]
def coupe(): bpy.ops.preferences.addon_disable(module="bl_ext.user_default.nemo_kit"); ok("Nemo Kit s'eteint proprement", not hasattr(bpy.types, "NEMO_KIT_OT_tl_gesture") and not hasattr(bpy.types.Object, "ak_duree"))
def v_coupe(): shot("menus_sans")()
def remet(): bpy.ops.preferences.addon_enable(module="bl_ext.user_default.nemo_kit")
def v_remet(): ok("et se rallume", hasattr(bpy.types.Object, "ak_duree")); shot("menus_retour")(); col("Texte", 47)
def v_remet2(): ok("clics toujours actifs", O("Texte").hide_select)
L = [esc, esc, cree, m_label, shot("menu_label"), esc, m_mode, shot("menu_mode"), esc, m_droit, shot("menu_droit"), esc, m_vide, shot("menu_vide"), esc, zoomt, v_zoomt, molette, v_molette, v_molette2,
     bornes, v_bornes, v_i, v_o, dbl, v_dbl, v_esc, plume, v_plume, v_finie, v_back, annule, lambda: None, v_annule, dialogue, shot("menu_dialogue"), esc, aligne, v_aligne, trois, v_trois, v_g3d, sans, coupe, v_coupe, remet, lambda: None, v_remet, v_remet2]
def run():
    if not L: print("FIN"); sys.stdout.flush(); os._exit(0)
    f = L.pop(0)
    try: f()
    except Exception: print("ECHEC", getattr(f, "__name__", f)); traceback.print_exc()
    return .35
bpy.app.timers.register(run, first_interval=2.2, persistent=True)
