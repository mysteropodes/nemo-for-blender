"""La timeline comme dans After : zoom sur l'image et retour, toutes les clés, valeur d'une clé au double-clic, maintien, tête de lecture aimantée, petites touches"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import anchor, cle_valeur, fx, gestures, snap, tl_data, tl_zoom
M, CMD, at, DO = {}, {"oskey": True} if sys.platform == "darwin" else {"ctrl": True}, [rien] * 3, "DOPESHEET_EDITOR"
R = lambda: G(DO, "WINDOW")
def debut():
    S().tool_settings.use_keyframe_insert_auto = False; S().frame_start, S().frame_end = 0, 249
    for n in "AB":
        with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
        o = bpy.context.object; o.name = n; o.ak_x, o.ak_y = 400, 400; T.show(o, {"location"})
    for f, x in ((10, 400), (60, 900), (110, 1400)): S().frame_set(f); O("A").ak_x = x; tl_data.add_key(O("A"), "location", None, f)
    S().frame_set(30); choix("A")
def choix(*L):
    with vue(): T.pick(bpy.context, [O(n) for n in L])
def dans(f):
    with bpy.context.temp_override(window=W(), area=A(DO), region=R()): return f(bpy.context)
def X(f): return R().x + T.x_of(R(), f)
def cle(f): s = dans(lambda c: next(q for q in T.rows(c, R())[1] if q[0].name == "A" and q[1] == "location")); return X(f), R().y + (s[2] + s[3]) / 2
regle = lambda f: (X(f), R().y + R().height - T.px(8))
span = lambda: dans(lambda c: (R().view2d.region_to_view(0, 0)[0], R().view2d.region_to_view(R().width, 0)[0]))
lache = lambda: ev(*cle(60), "OSKEY" if "oskey" in CMD else "LEFT_CTRL", "RELEASE")
K = lambda k, ou=DO, **m: lambda: touche(k, ou, **m)
FC = lambda: T.curves_for(O("A"), "location")
def lu(f): return [round(dans(lambda c: (S().frame_set(f), T.read_value(O("A"), "location", i))[1]), 1) for i in (0, 1)]
prises = lambda: sorted({round(k.co.x) for fc in FC() for k in fc.keyframe_points if k.select_control_point})
fr = lambda n, w: lambda: ok(n, S().frame_current == w, S().frame_current)
large = lambda: span()[1] - span()[0]
def double(x, y):
    """Blender ne simule pas les doubles-clics : l'opérateur reçoit le vrai appui, annoncé double"""
    from types import SimpleNamespace as NS
    k = gestures.AK_OT_tl_gesture; f = k.invoke
    def invoke(self, context, e): k.invoke = f; return f(self, context, NS(value="DOUBLE_CLICK", shift=False, oskey=False, ctrl=False, alt=False, mouse_region_x=e.mouse_region_x, mouse_region_y=e.mouse_region_y, type=e.type))
    k.invoke = invoke; ev(x, y, "LEFTMOUSE", "PRESS"); ev(x, y, "LEFTMOUSE", "RELEASE")
_dr = cle_valeur.AK_OT_key_value.draw
def _vu(self, context): M["boite"] = [round(v) for v in self.value[:len(self.cells)]]; _dr(self, context)
cle_valeur.AK_OT_key_value.draw = _vu
def tete(f0, f1, avant=False, pendant=False, dec=0):
    maj = lambda on: lambda: ev(*M["q"], "LEFT_SHIFT", "PRESS" if on else "RELEASE", shift=on)
    def bas(): M["q"] = regle(f0); ev(*M["q"], shift=avant); ev(*M["q"], "LEFTMOUSE", "PRESS", shift=avant)
    def va(k): return lambda: (M.update(q=(M["x0"] + (M["x1"] - M["x0"]) * k + dec, M["q"][1])), ev(*M["q"], shift=avant or pendant and k == 1))
    return [lambda: M.update(x0=regle(f0)[0], x1=regle(f1)[0], q=regle(f0)), *([maj(True)] if avant else []), bas, va(.5), *([maj(True)] if pendant else []), va(1), lambda: M.update(vu=S().frame_current), lambda: ev(*M["q"], "LEFTMOUSE", "RELEASE", shift=avant or pendant), *([maj(False)] if avant or pendant else []), rien]
Q = [esc, debut, rien, rien, K("SEMI_COLON"), *at, lambda: ok("; : de près sur l'image, tête de lecture dans la vue", large() < 80 and span()[0] < 30 < span()[1], span()), shot("pres"), K("SEMI_COLON"), *at, lambda: ok("; encore : toute la compo", span()[0] <= 0 and span()[1] >= 249, span()),
     K("SEMI_COLON", "VIEW_3D"), *at, lambda: ok("; souris sur la compo : pareil", large() < 80, span()), K("SEMI_COLON", "VIEW_3D"), *at, lambda: M.update(l=large(), x=X(30)), K("EQUAL"), *at, lambda: ok("= : plus près, la tête de lecture ne bouge pas à l'écran", large() < M["l"] * .95 and abs(X(30) - M["x"]) < 40, (large(), M["l"], X(30) - M["x"])), K("MINUS"), *at, lambda: ok("- : plus loin", abs(large() / M["l"] - 1) < .1, (large(), M["l"])),
     # tout choisir, bornes
     lambda: choix(), K("A", alt=True, **CMD), *at, lambda: ok("Cmd+Alt+A : toutes les clés visibles", prises() == [10, 60, 110], prises()), lache, lambda: dans(lambda c: T.drop_keys(c)), lambda: (tl_data.set_work(S(), 20, 100)), rien, K("HOME", shift=True), *at, fr("Maj+Début : début de la zone de travail", 20), K("END", "VIEW_3D", shift=True), *at, fr("Maj+Fin, souris sur la compo", 100), K("HOME"), *at, fr("Début : début de la compo", 0),
     # tête de lecture
     *tete(5, 58), lambda: ok("tirer la tête sans Maj : l'image exacte", abs(S().frame_current - 58) <= 1 and S().frame_current != 60, S().frame_current), *tete(5, 58, avant=True), fr("Maj tenue : elle s'accroche à la clé 60", 60), *tete(5, 108, pendant=True), fr("Maj prise en route : clé 110", 110), *tete(5, 99, avant=True), fr("Maj : bout de la zone de travail", 100), *tete(5, 160, avant=True), lambda: ok("Maj, loin de tout : l'image sous la souris", abs(S().frame_current - 160) <= 1, S().frame_current), lambda: ok("plus aucun geste en cours", not W().modal_operators, [m.bl_idname for m in W().modal_operators]),
     lambda: S().frame_set(30), lambda: ev(*cle(200)), rien,
     # double-clic sur une clé
     lambda: ev(*cle(60)), rien, lambda: double(*cle(60)), *at, shot("valeur_cle"), lambda: ok("double-clic sur une clé : la boîte de valeur s'ouvre", M.get("boite") == [900, 400], M.get("boite")), lambda: ok("double-clic : la tête de lecture n'a pas bougé", S().frame_current == 30, S().frame_current), esc, *at, lambda: ok("Échap : rien n'a changé", lu(60) == [900, 400] and S().frame_set(30) is None, lu(60)), lambda: S().frame_set(30),
     lambda: dans(lambda c: bpy.ops.nemo_kit.key_value("EXEC_DEFAULT", True, name="A", path="location", frame=60, value=(700, 250, 0, 0))), rien, lambda: ok("OK : la clé a la nouvelle valeur, les autres non", (lu(60), lu(10), lu(110)) == ([700, 250], [400, 400], [1400, 400]), (lu(60), lu(10), lu(110))), lambda: S().frame_set(30), lambda: ok("aucune clé en plus", sorted({round(k.co.x) for fc in FC() for k in fc.keyframe_points}) == [10, 60, 110]),
     # maintien
     lambda: (lambda p: (ev(*p, alt=True, **CMD), ev(*p, "LEFTMOUSE", "PRESS", alt=True, **CMD), ev(*p, "LEFTMOUSE", "RELEASE", alt=True, **CMD)))(cle(60)), lache, rien, shot("maintien"), lambda: ok("Cmd+Alt+clic : maintien", {k.interpolation for fc in FC() for k in fc.keyframe_points if round(k.co.x) == 60} == {"CONSTANT"}, [k.interpolation for fc in FC() for k in fc.keyframe_points]),
     lambda: (lambda p: (ev(*p, **CMD), ev(*p, "LEFTMOUSE", "PRESS", **CMD), ev(*p, "LEFTMOUSE", "RELEASE", **CMD)))(cle(60)), lache, rien, lambda: ok("Cmd+clic, chemin courbe : linéaire", {k.interpolation for fc in FC() for k in fc.keyframe_points if round(k.co.x) == 60} == {"LINEAR"}),
     # ancrage, aimant, effets
     lambda: choix("A"), K("A", alt=True, shift=True), *at, lambda: ok("Alt+Maj+A : clé d'ancrage", [round(k.co.x) for fc in T.curves_for(O("A"), anchor.PATH) for k in fc.keyframe_points][:1] == [30], [fc.data_path for fc in T.curves_of(O("A"))]), lambda: M.update(s=snap.prefs().snapping), K("SEMI_COLON", "VIEW_3D", shift=True, **CMD), *at, lambda: ok("Cmd+Maj+; : l'aimant change", snap.prefs().snapping != M["s"]), lache, K("SEMI_COLON", shift=True, **CMD), *at, lache,
     lambda: dans(lambda c: bpy.ops.nemo_kit.fx_add(kind=next(iter(fx.FX)))), rien, lambda: ok("un effet posé", len(fx.stack(O("A"))) == 1, fx.stack(O("A"))), K("E", shift=True, **CMD), *at, lambda: ok("Cmd+Maj+E : plus d'effet", not fx.stack(O("A")), fx.stack(O("A"))), lache, shot("fin"), K("F1"), *at, shot("aide"), esc]
deroule(Q, .12)
