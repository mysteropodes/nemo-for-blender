"""Clic droit sur une propriété, dans la timeline et dans Propriétés. AK_OUT = dossier des captures."""
import bpy, os, sys, traceback, math
W = lambda: bpy.context.window_manager.windows[0]
S = lambda: W().scene
OUT = os.environ["AK_OUT"]; R = {}
sys.path.append(os.path.dirname(__file__))
import os, sys; sys.path.append(os.path.dirname(os.path.abspath(__file__))); from ecran import simule
from bl_ext.user_default.nemo_kit import langue, skin, tl_places, units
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
def ouvre():
    o = O("Rectangle"); T.show(o, {"location", "scale", units.ROT}); bpy.ops.nemo_kit.prop(do="WATCH", name=o.name, path="location")
def droit(p): return lambda: (lambda q: clic(q[0] + T.px(tl_places.PROP + 14), q[1], "RIGHTMOUSE"))(ligne("Rectangle", p))
def lignes(p):
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "CHANNELS")): return [s[4] for s in T.rows(bpy.context, G("DOPESHEET_EDITOR", "CHANNELS"))[1] if s[0].name == "Rectangle" and s[1] == p]
def choisit(): x = W(); ev(R["x"], R["y"]); touche_ici("RET")
def premier():
    q = ligne("Rectangle", "location"); x, y = q[0] + T.px(tl_places.PROP + 14), q[1]
    ev(x + 30, y - 4); ev(x + 34, y - 6)
LETTRE = "ONE" if langue.LANGUE == "zh" else "S"        # la lettre soulignée du menu ; en chinois il n'y en a pas, mais 1 choisit la première ligne, où que le menu s'ouvre
def valide(): simule(W(), type=LETTRE, value="PRESS"); simule(W(), type=LETTRE, value="RELEASE")
def v_lignes(): ok("deux lignes, X et Y", lignes("location") == [0, 1], lignes("location")); shot("dims_lignes")()
def x_off():
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): q = next(s for s in T.rows(bpy.context, r)[1] if s[1] == "location" and s[4] == 0)
    clic(r.x + T.px(tl_places.WATCH), r.y + (q[2] + q[3]) / 2)
def v_off(): o = O("Rectangle"); ok("chronomètre de X seul", not T.curves_for(o, "location", 0) and T.curves_for(o, "location", 1))
def champ():
    a = next((a for a in W().screen.areas if a.type == "PROPERTIES"), None) or A("VIEW_3D"); r = next((x for x in a.regions if x.type == ("WINDOW" if a.type == "PROPERTIES" else "UI")), None); R["p"] = (a.type, r and (r.x, r.y, r.width, r.height)); print("PANNEAU", [(a.type, a.x, a.y, a.width, a.height) for a in W().screen.areas])
def seul():
    [bpy.data.objects.remove(o) for o in list(S().objects) if o.name in ("Texte", "Ellipse", "Nul")]
def ecran():
    from bl_ext.user_default.nemo_kit import fx_points as F
    r = G("VIEW_3D", "WINDOW")
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=r):
        o, P = F.shown(bpy.context); q = next(q for q in P if q[4] == "coin"); p = F.on_screen(bpy.context, o, q); return r.x + p.x, r.y + p.y
def tire():
    x, y = ecran(); R["t"] = x, y; ev(x, y); ev(x, y, "LEFTMOUSE", "PRESS")
    for k in range(1, 9): ev(x + 6 * k, y - 6 * k)
def lache(): x, y = R["t"]; ev(x + 48, y - 48, "LEFTMOUSE", "RELEASE")
def v_coin(): o = O("Rectangle"); ok("la poignée arrondit", o.ak_round > 40 and any(k == "corner" for _i, k, _o in __import__("json").loads(o["ak_fx"])), o.ak_round); R["r"] = o.ak_round; shot("coins")()
def z(): touche("Z", oskey=True)
def v_z(): ok("Cmd+Z", O("Rectangle").ak_round < 1, O("Rectangle").ak_round); O("Rectangle").ak_round = 30; ok("champ Coins arrondis", abs(O("Rectangle").ak_round - 30) < .01)
def tout(): o = O("Rectangle"); o.ak_line_on = True; o.ak_line_width = 24; i = next(n for n, k, _x in __import__("json").loads(o["ak_fx"]) if k == "stroke"); o[f"fx{i}_grad"] = 1.0; o[f"fx{i}_onde"] = 40.0; bpy.ops.nemo_kit.fx_add("EXEC_DEFAULT", kind="wave")
L = [esc, esc, cree, ouvre, droit("location"), shot("dims_menu"), premier, valide, lambda: None, v_lignes, x_off, v_off, champ, shot("dims_fin"), seul, tire, lache, v_coin, z, lambda: None, v_z, tout, lambda: None, shot("contour_ui")]
def run():
    if not L: print("FIN"); sys.stdout.flush(); os._exit(0)
    f = L.pop(0)
    try: f()
    except Exception: print("ECHEC", getattr(f, "__name__", f)); traceback.print_exc()
    return .35 * max(1, float(os.environ.get("LENT", 1)) / 3)
bpy.app.timers.register(run, first_interval=2.2, persistent=True)
