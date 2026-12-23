"""Travailler vraiment dans une timeline et une compo détachées : clé et barre tirées, colonne élargie, champ d'expression, menu ; forme dessinée, calque tiré, texte écrit sur place, mode de fusion ; une compo tirée du panneau Projet d'une fenêtre à l'autre ; plein écran du système, changement de disposition"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *; from bl_ext.user_default.nemo_kit import comp_ui, expr_saisie, exprs, tl_places, viewer
import bpy
fin = [calme(), *att]
def FC(): return bpy.context
def FW(k): return F.floating(k) or W()
def reg(k, t="WINDOW"): w = FW(k); a = Zo(k, w); return w, a, next(r for r in a.regions if r.type == t)
def dedans(k, t="WINDOW"): w, a, r = reg(k, t); return bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r)
def e(w, x, y, t="MOUSEMOVE", q="NOTHING", **m): simule(w, type=t, value=q, x=int(x), y=int(y), **m)
def mene(w, x0, y0, x1, y1, **m): return [lambda: (e(w, x0 - 30, y0), e(w, x0 - 2, y0), e(w, x0, y0, **m)), rien, lambda: e(w, x0, y0, "LEFTMOUSE", "PRESS", **m), *[lambda q=q: e(w, x0 + (x1 - x0) * q / 5, y0 + (y1 - y0) * q / 5, **m) for q in range(1, 6)], rien, lambda: e(w, x1, y1, "LEFTMOUSE", "RELEASE", **m), rien]
def ligne(nom, p=None):
    _w, _a, r = reg("TIME")
    with dedans("TIME"): rows, subs, *_ = T.rows(bpy.context, r)
    q = [s[2:4] for s in (subs if p else rows) if (s[0] if p else s[1]).name == nom and (not p or s[1] == p)][0]; return r.y + sum(q) / 2
def X(f): r = reg("TIME")[2]; return r.x + T.x_of(r, f)
def cles(): return sorted(round(k.co.x) for fc in T.curves_of(O("Carré")) for k in fc.keyframe_points)
def P2(x, y):
    """Un point de la compo, en pixels de la compo depuis son centre → sa place dans la fenêtre"""
    from bpy_extras.view3d_utils import location_3d_to_region_2d as l2
    _w, a, r = reg("VIEW"); q = l2(r, a.spaces.active.region_3d, (x, y, 0)); return r.x + q.x, r.y + q.y
def debut():
    with vue():
        bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT") if not S().get("ak_compo") else None; bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "Carré"
        for f, x in ((10, 300), (60, 1500)): S().frame_set(f); o.ak_x = x; o.keyframe_insert("location", frame=f)
        S().frame_set(10); T.pick(bpy.context, [o]); T.show(o, {"location", units.OPA}); bpy.ops.ed.undo_push(message="debut")
def photo(n, k):
    def f():
        w = FW(k)
        with bpy.context.temp_override(window=w):
            for _ in range(2): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2); bpy.ops.screen.screenshot(filepath=OUT + "/" + n + ".png")
    return f
def tapes(k, s): w, a, r = reg(k); x, y = r.x + r.width / 2, r.y + r.height / 2; [(simule(w, type=c.upper(), value="PRESS", x=int(x), y=int(y), unicode=c), simule(w, type=c.upper(), value="RELEASE", x=int(x), y=int(y))) for c in s]
def touche_(k, t, **m):
    def f(): w, a, r = reg(k); x, y = r.x + r.width / 2, r.y + r.height / 3; e(w, x, y); e(w, x, y, t, "PRESS", **m); e(w, x, y, t, "RELEASE", **m)
    return f
def expr():
    """Alt + clic sur le chronomètre de l'opacité"""
    w, a, c = reg("TIME", "CHANNELS")
    with dedans("TIME", "CHANNELS"): y = next(s[2:4] for s in T.rows(bpy.context, c)[1] if s[1] == units.OPA)
    x, y = c.x + T.px(tl_places.WATCH), c.y + sum(y) / 2; e(w, x, y, alt=True); e(w, x, y, "LEFTMOUSE", "PRESS", alt=True); e(w, x, y, "LEFTMOUSE", "RELEASE", alt=True)
def largeur(): return round(reg("TIME", "CHANNELS")[2].width)
def bord(): w, a, c = reg("TIME", "CHANNELS"); return mene(w, c.x + c.width, c.y + c.height / 2, c.x + c.width + 90, c.y + c.height / 2)
def n(): return len(S().objects)
def outil(k, f): w = FW("VIEW"); exec("with dedans('VIEW'): bpy.ops.nemo_kit.shape_tool(kind=f)" if k == "forme" else "pass", globals(), {"f": f})
def modale(k): return [o.bl_idname for o in FW(k).modal_operators]
def plein(k, on):
    def f():
        with bpy.context.temp_override(window=FW(k)): bpy.ops.wm.window_fullscreen_toggle()
    return f
def autre():
    B = bpy.data.scenes.new("Logo"); from bl_ext.user_default.nemo_kit import comp; comp.setup(B, 600, 400, 25, 4, (0, 0, 0), "2D", 1); B.ak_timeline = True; panes.front("L", "Projet")
def pose(k, ou):
    """Tirer « Logo » du panneau Projet, dans la principale, jusque dans une autre fenêtre"""
    def f():
        w, m = FW(k), W(); X_, Y_ = ou(); X_, Y_ = X_ + w.x - m.x, Y_ + w.y - m.y; x, y = 100, 900
        def pars():
            with bpy.context.temp_override(window=m, area=Zo("L"), region=next(r for r in Zo("L").regions if r.type == "UI")): bpy.ops.nemo_kit.comp_drag("INVOKE_DEFAULT", name="Logo")
        return [lambda: e(m, x, y), rien, pars, lambda: e(m, x + 60, y), lambda: e(m, X_, Y_), rien, lambda: e(m, X_ + 1, Y_), rien, lambda: e(m, X_, Y_, "LEFTMOUSE", "RELEASE"), rien]
    return geste(f)
def haut(op, **k):
    def f():
        with bpy.context.temp_override(window=W()): getattr(bpy.ops.nemo_kit, op)("INVOKE_DEFAULT", **k)
    return f
def posees(): return [o.name for o in S().objects if o.instance_type == "COLLECTION" or o.name.startswith("Logo")]
Q = [calme(), esc, lambda: [D.supprime(q) for q in list(D._saved)], fais("layout", do="LOAD", name="@standard"), *fin, fais("layout", do="RESET"), *fin, debut, *att,
     fais("pane", pane="TIME", do="FLOAT"), *fin, *att, v("timeline détachée", lambda: (F.floating("TIME") is not None and Zo("TIME") is None,)),
     geste(lambda: mene(FW("TIME"), X(60), ligne("Carré", "location"), X(90), ligne("Carré", "location"))), *att, v("les clés choisies se tirent ensemble, de 30 images", lambda: (set(cles()) == {40, 90}, cles())),
     lambda: R.update(l=largeur()), geste(bord), *att, v("la liste des calques s'élargit au bord", lambda: (largeur() > R["l"] + 40, (R["l"], largeur()))),
     expr, *att, v("Alt + clic : le champ d'expression", lambda: (expr_saisie.live is not None,)), lambda: tapes("TIME", "time"), *att, photo("champ", "TIME"), v("on y écrit", lambda: (expr_saisie.live and expr_saisie.live.f.text == "time", expr_saisie.live and expr_saisie.live.f.text)), touche_("TIME", "ESC"), *att, *att, lambda: exprs.rec(O("Carré"), units.OPA) and exprs.drop(O("Carré"), units.OPA) if hasattr(exprs, "drop") else None,
     # poser une compo d'une fenêtre à l'autre
     autre, *att, lambda: R.update(n=n()), pose("TIME", lambda: (X(30), ligne("Carré"))), *att, v("« Logo » tirée du Projet jusque dans la timeline détachée", lambda: (n() > R["n"], (n(), R["n"]))),
     fais("pane", pane="TIME", do="DOCK"), *fin, fais("pane", pane="VIEW", do="FLOAT"), *fin, *att, v("compo détachée", lambda: (F.floating("VIEW") is not None and Zo("VIEW") is None and Zo("TIME") is not None,)),
     lambda: R.update(n=n()), pose("VIEW", lambda: P2(-2, 1)), *att, v("« Logo » posée dans la compo détachée", lambda: (n() > R["n"], (n(), R["n"]))),
     lambda: R.update(x=O("Carré").location.x, o=T.pick(FC(), [O("Carré")])), rien, geste(lambda: mene(FW("VIEW"), *P2(O("Carré").location.x + .3, O("Carré").location.y + .3), *P2(O("Carré").location.x + 1.3, O("Carré").location.y + .3))), *att, v("un calque se tire dans la compo", lambda: (abs(O("Carré").location.x - R["x"] - 1) < .1, (R["x"], O("Carré").location.x))), photo("compo_tiree", "VIEW"),
     lambda: R.update(n=n()), touche_("VIEW", "Q"), *att, geste(lambda: mene(FW("VIEW"), *P2(-3, -1), *P2(-1.5, -2))), *att, v("Q puis tirer : une forme se dessine", lambda: (n() == R["n"] + 1, (n(), R["n"]))), touche_("VIEW", "V"), *att, photo("forme", "VIEW"),
     # depuis les menus du haut : aucune zone sous la souris
     lambda: R.update(n=n()), haut("add_layer", kind="ELLIPSE"), *att, v("Calque › Nouveau, depuis la barre du haut", lambda: (n() == R["n"] + 1, (n(), R["n"]))), haut("viewer", do="zoom", value="FIT"), *att, haut("viewer", do="zoom", value="50"), *att, v("zoom de la compo depuis les menus : 50 %", lambda: (abs(viewer.percent(FC(), *viewer.window(FC())[1:]) - 50) < 1, viewer.percent(FC(), *viewer.window(FC())[1:]))), touche_("VIEW", "SPACE"), *att, v("lecture", lambda: (W().screen.is_animation_playing,)), touche_("VIEW", "SPACE"), *att,
     # agrandir, plein écran du système
     lambda: R.update(z=forme()), plein("VIEW", 1), quand(lambda: not D.etapes.occupe(), 20), *att, v("plein écran du système : la compo y est", lambda: (F.floating("VIEW") is not None and Zo("VIEW") is None and forme() == R["z"], (len(bpy.context.window_manager.windows), FW("VIEW").width))), plein("VIEW", 0), quand(lambda: not D.etapes.occupe(), 20), *att, v("et en revient", lambda: (F.floating("VIEW") is not None and forme() == R["z"], (FW("VIEW").width, forme()))),
     # changer de disposition, puis revenir
     lambda: R.update(v=viewer.window(bpy.context)[2].view_camera_zoom), fais("layout", do="LOAD", name="@animation"), *fin, *att, v("une autre disposition : la compo rentre dans la principale", lambda: (Zo("VIEW") is not None and not F.nos(), (forme(), D._now["fen"]))), v("et garde son cadrage", lambda: (Zo("VIEW").spaces.active.region_3d.view_perspective == "CAMERA",)), shot("animation"),
     fais("layout", do="LOAD", name="@standard"), *fin, fais("layout", do="RESET"), *fin, v("dessin sans erreur", lambda: (not skin._error, skin._error))]
deroule(Q, .08)
