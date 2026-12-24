"""La timeline à l'écran : clés, bandes du haut, liste, touches, double-clics, hauteurs de ligne, dessin de secours (partie 9 du cahier). PARTIE = 1, 2 ou 3"""
import math, os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import folders, precomp, dossier_ouvert, skin, tl_places, tl_bords, tl_dessin, tl_gestes, tl_rows, tl_vue
Q = []; pas = lambda *F: Q.extend(F); PART = os.environ.get("PARTIE", "1"); D = "DOPESHEET_EDITOR"; R = {}
def X(f): r = G(D, "WINDOW"); return r.x + T.x_of(r, f)
def L(n, p=None): return ligne(n, p)[1]
DX = lambda d: X(d) - X(0)
def bande(k): r = G(D, "WINDOW"); return r.y + sum(getattr(T, k)(r)) / 2
def F(n, p="location"): return sorted({round(k.co.x) for f in T.curves_for(O(n), p) for k in f.keyframe_points})
def pris(n, p="location"): return sorted({round(k.co.x) for f in T.curves_for(O(n), p) for k in f.keyframe_points if k.select_control_point})
def choix(*N):
    with vue(): T.pick(bpy.context, [O(n) for n in N])
def sel(): return {o.name for o in S().objects if o.select_get()}
def v(nom, f, info=lambda: ""): return lambda: ok(nom, f(), info())
def zed(): touche("Z", D, oskey=True)
def sur(k, x, y, **m): return lambda: clic(x(), y(), k, **m)
def deux(x, y):                                          # Blender ne simule pas les doubles clics : on change le second appui
    from types import SimpleNamespace as NS
    from bl_ext.user_default.nemo_kit import gestures
    k = gestures.AK_OT_tl_gesture; f = k.invoke
    def faux(self, context, event):
        k.invoke = f; return f(self, context, NS(value="DOUBLE_CLICK", type=event.type, shift=False, oskey=False, ctrl=False, alt=False, mouse_region_x=event.mouse_region_x, mouse_region_y=event.mouse_region_y))
    clic(x, y); bpy.app.timers.register(lambda: (setattr(k, "invoke", faux), clic(x, y))[0], first_interval=.08)
def cree():
    with vue():
        for k in ("TEXT", "ELLIPSE", "RECT"): bpy.ops.nemo_kit.add_layer(kind=k)
    S().frame_end = 200; remet()
def remet():
    for n in ("Rectangle", "Ellipse", "Texte"):
        o = O(n); T.give_span(o, S()); T.set_span(o, 10, 180); o.animation_data_clear(); T.show(o, [])
    for n in ("Rectangle", "Ellipse"):
        for f, x in ((40, 0), (60, 2), (100, 5)): O(n).location.x = x; O(n).keyframe_insert("location", frame=f)
        T.show(O(n), ["location"])
        for f in T.curves_of(O(n)):
            for k in f.keyframe_points: k.select_control_point = False
    for m in list(S().timeline_markers): S().timeline_markers.remove(m)
    S().frame_set(20); choix()
def annule():
    with vue(): bpy.ops.ed.undo_push(message="depart")
RL = lambda: L("Rectangle", "location")
pas(esc, esc, cree, rien, annule, rien)
if PART == "1":
    pas(lambda: clic(X(60), RL()), rien, rien, v("20 clic : cette clé et son calque", lambda: pris("Rectangle") == [60] and sel() == {"Rectangle"}, lambda: (pris("Rectangle"), sel())),
        lambda: clic(X(60), L("Ellipse", "location"), shift=True), rien, rien, v("20 Maj ajoute", lambda: pris("Rectangle") == pris("Ellipse") == [60] and sel() == {"Rectangle", "Ellipse"}),
        geste(lambda: tire(X(60), RL(), DX(10))), rien, v("20 glisser les deux", lambda: F("Rectangle") == F("Ellipse") == [40, 70, 100], lambda: (F("Rectangle"), F("Ellipse"))), zed, rien, rien, rien, v("42 un seul Cmd+Z", lambda: F("Rectangle") == F("Ellipse") == [40, 60, 100], lambda: F("Rectangle")))
    pas(remet, rien, geste(lambda: tire(X(60), RL(), DX(20), fin=False)), lambda: touche("ESC", D), rien, lambda: ev(5, 5, "LEFTMOUSE", "RELEASE"), rien, v("20 Échap : tout revient", lambda: F("Rectangle") == [40, 60, 100], lambda: F("Rectangle")),
        geste(lambda: tire(X(60), RL(), DX(40))), rien, v("20 une clé sur une autre : il n'en reste qu'une", lambda: F("Rectangle") == [40, 100] and all(len(f.keyframe_points) == 2 for f in T.curves_for(O("Rectangle"), "location")), lambda: F("Rectangle")))
    pas(remet, rien, lambda: S().frame_set(83), geste(lambda: tire(X(60), RL(), DX(21.5), shift=True)), rien, v("20 Maj : aimanté à la tête", lambda: 83 in F("Rectangle"), lambda: F("Rectangle")))
    pas(remet, rien, lambda: clic(X(40), RL()), rien, lambda: clic(X(60), RL(), shift=True), rien, lambda: clic(X(100), RL(), shift=True), rien, geste(lambda: tire(X(100), RL(), DX(60), alt=True)), rien, v("21 Alt : étirer par la droite", lambda: F("Rectangle") == [40, 80, 160], lambda: F("Rectangle")),
        geste(lambda: tire(X(40), RL(), DX(60), alt=True)), rien, v("21 par la gauche", lambda: F("Rectangle") == [100, 120, 160], lambda: F("Rectangle")), geste(lambda: tire(X(100), RL(), DX(90), alt=True)), rien, v("21 s'arrête à une image du pivot", lambda: F("Rectangle")[-1] == 160 and F("Rectangle")[0] == 159, lambda: F("Rectangle")),
        remet, rien, lambda: clic(X(60), RL()), rien, geste(lambda: tire(X(60), RL(), DX(20), alt=True)), rien, v("21 une seule image choisie : pas d'étirement", lambda: len(F("Rectangle")) == 3, lambda: F("Rectangle")))
    pas(remet, rien, lambda: clic(X(60), RL(), oskey=True), rien, rien, v("22 Cmd+clic : linéaire et auto", lambda: {k.interpolation for f in T.curves_for(O("Rectangle"), "location") for k in f.keyframe_points if round(k.co.x) == 60} == {"LINEAR"} and not pris("Rectangle")), lambda: clic(X(60), RL(), oskey=True), rien, rien, v("22 et retour", lambda: T.key_shapes(O("Rectangle"), "location")[60][1] == "AUTO", lambda: T.key_shapes(O("Rectangle"), "location")[60]))
    pas(remet, rien, geste(lambda: tire(X(50), RL() + T.px(12), DX(20), -T.px(20))), rien, v("22 rectangle : les clés touchées", lambda: pris("Rectangle") == [60], lambda: pris("Rectangle")), geste(lambda: tire(X(90), L("Ellipse", "location") + T.px(11), DX(20), -T.px(18), shift=True)), rien, v("22 avec Maj : il ajoute", lambda: pris("Rectangle") == [60] and pris("Ellipse") == [100], lambda: (pris("Rectangle"), pris("Ellipse"))), shot("rectangle"),
        lambda: clic(X(140), RL()), rien, rien, v("22 ligne de propriété : clés lâchées, calque choisi", lambda: not pris("Rectangle") and not pris("Ellipse") and sel() == {"Rectangle"}, sel), lambda: clic(X(140), G(D, "WINDOW").y + T.px(60)), rien, rien, v("22 clic dans le vide : plus rien", lambda: not sel()))
    # clic droit
    pas(remet, rien, lambda: clic(X(60), RL(), "RIGHTMOUSE"), rien, rien, v("37 clic droit : la clé d'abord choisie", lambda: pris("Rectangle") == [60]), shot("menu_cle"), esc, rien, lambda: clic(X(140), L("Ellipse"), "RIGHTMOUSE"), rien, rien, v("37 sur une barre : ce calque", lambda: sel() == {"Ellipse"}, sel), shot("menu_barre"), esc, rien, lambda: clic(X(140), G(D, "WINDOW").y + T.px(60), "RIGHTMOUSE"), rien, rien, shot("menu_vide"), esc, rien)
    # hors durée
    pas(remet, rien, lambda: (T.set_span(O("Ellipse"), 100, 150), choix("Ellipse"), S().frame_set(20)), rien, v("13 choisi hors de sa durée : fil de fer, absent du rendu", lambda: O("Ellipse").display_type == "WIRE" and not O("Ellipse").hide_viewport and O("Ellipse").hide_render), lambda: choix("Rectangle"), rien, rien, v("13 plus choisi : disparaît", lambda: O("Ellipse").hide_viewport), lambda: S().frame_set(120), rien, v("13 dans sa durée : affichage d'avant", lambda: O("Ellipse").display_type == "TEXTURED" and not O("Ellipse").hide_viewport and not O("Ellipse").hide_render))
if PART == "2":
    W0 = lambda: bande("work_band"); M0 = lambda: bande("marker_band"); WS = lambda: T.work_span(S()); MK = lambda: sorted(m.frame for m in S().timeline_markers)
    pas(geste(lambda: tire(X(WS()[0]) + 1, W0(), DX(30))), rien, v("35 tirer le début", lambda: abs(WS()[0] - 31) <= 1, WS), geste(lambda: tire(X(WS()[1] + 1) - 1, W0(), DX(-60))), rien, v("35 tirer la fin", lambda: abs(WS()[1] - 140) <= 1, WS), geste(lambda: tire(X(80), W0(), DX(20))), rien, v("35 tirer le milieu", lambda: abs(WS()[0] - 51) <= 1 and abs(WS()[1] - 160) <= 1, WS),
        lambda: R.update(w=WS()), geste(lambda: tire(X(80), W0(), DX(20), fin=False)), lambda: touche("ESC", D), rien, lambda: ev(5, 5, "LEFTMOUSE", "RELEASE"), rien, v("35 Échap", lambda: WS() == R["w"], WS), geste(lambda: tire(X(WS()[0]) + 1, W0(), DX(140))), rien, v("35 jamais croisées", lambda: WS()[0] <= WS()[1], WS), shot("zone"),
        lambda: deux(X(WS()[0]), W0()), rien, rien, v("35 double-clic : toute la compo", lambda: WS() == (S().frame_start, 200), WS))
    pas(annule, rien, lambda: S().frame_set(30), lambda: touche("NUMPAD_ASTERIX", D), rien, rien, v("36 * ajoute à la tête", lambda: MK() == [30], MK), lambda: deux(X(90), M0()), rien, rien, v("36 double-clic dans le vide : un marqueur", lambda: MK() == [30, 90], MK),
        lambda: clic(X(30), M0(), shift=True), rien, geste(lambda: tire(X(90), M0(), DX(20))), rien, v("36 en déplacer deux à la fois", lambda: MK() == [50, 110], MK), shot("marqueurs"), zed, rien, rien, rien, v("42 un seul Cmd+Z", lambda: MK() == [30, 90], MK), lambda: clic(X(90), M0(), oskey=True), rien, rien, v("36 Cmd+clic supprime", lambda: MK() == [30], MK), zed, rien, rien, rien, v("36 et s'annule", lambda: MK() == [30, 90], MK),
        lambda: clic(X(150), M0()), rien, rien, v("36 clic dans le vide : aucun choisi", lambda: not any(m.select for m in S().timeline_markers)), v("35-36 la tête n'a pas bougé", lambda: S().frame_current == 30, lambda: S().frame_current))
    # double-clics
    def ouvre():
        with vue(): choix("Rectangle"); bpy.ops.nemo_kit.folder("EXEC_DEFAULT", True, do="NEW", name="Boite")
    dbl = lambda n, f=140: (lambda: deux(X(f), L(n)), rien, rien)
    pas(remet, rien, *dbl("Ellipse"), v("double-clic sur une forme : rien", lambda: bpy.context.mode == "OBJECT" and not S().ak_dans), *dbl("Texte"), v("double-clic sur un texte : il se modifie", lambda: O("Texte").mode == "EDIT", lambda: O("Texte").mode), shot("texte"), esc, rien, rien, lambda: O("Texte").mode == "EDIT" and bpy.ops.object.mode_set(mode="OBJECT"), rien, ouvre, rien, rien)
    def dossier(): c = next(c for c in bpy.data.collections if c.name.startswith("Boite")); return c
    pas(lambda: deux(X(140), L(dossier().name, T.ROW_FOLDER)), rien, rien, v("double-clic sur la barre d'un dossier : il s'ouvre seul", lambda: S().ak_dans == dossier().name, lambda: S().ak_dans), shot("dossier_ouvert"), lambda: dossier_ouvert.enter(bpy.context, None), rien)
    # hauteurs de ligne et couche du dessus
    def haut():
        remet(); tl_rows.below.append(lambda c, o, p: [("\x00EX:" + p, T.px(90))] if o.name == "Ellipse" and p == "location" else [("\x00EN:", T.px(40))] if o.name == "Texte" and p is None else []); tl_rows.over.append(lambda c, s: R.__setitem__("over", [q[1] for q in s if q[1].startswith("\x00EX:")])); T.redraw()
    def mes():
        with bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW")): m, s, *_ = T.rows(bpy.context, G(D, "WINDOW"))
        return m, s
    def test_haut():
        m, s = mes(); q = next(q for q in s if q[1].startswith("\x00EX:")); e = next(q for q in s if q[0].name == "Ellipse" and q[1] == "location"); t = next(r for r in m if r[1].name == "Texte"); R["q"] = q; n = next(q for q in s if q[1] == "\x00EN:"); ok("ligne haute juste sous un calque", n[0] == t[1] and n[3] == t[2] and abs(n[3] - n[2] - T.px(40)) <= 1, (n[2:4], t[2:4]))
        ok("ligne haute : à sa place, sous la propriété", abs(q[3] - q[2] - T.px(90)) <= 1 and q[3] == e[2], (q[2:4], e[2:4])); ok("ligne haute : dessin par-dessus appelé", R.get("over") == ["\x00EX:location"], R.get("over")); ok("ligne haute : le milieu et le bas la visent", all(T.row_at(s, 9999, y) == q for y in (q[2] + 2, (q[2] + q[3]) / 2, q[3] - 2))); ok("le calque d'après est décalé d'autant", t[3] == q[2], (t[3], q[2]))
    pas(haut, rien, rien, shot("ligne_haute"), test_haut, lambda: glisse_a("Texte"), rien, rien, lambda: clic(X(140), L("Texte")), quand(lambda: sel() == {"Texte"}, 1, 20), v("clic sous une ligne haute : le bon calque", lambda: sel() == {"Texte"}, sel), lambda: glisse_a(), rien, lambda: choix(), geste(lambda: tire(X(30), G(D, "WINDOW").y + R["q"][3] - T.px(20), DX(30), -T.px(30))), rien, v("tirer dans le champ d'expression : il choisit au plus son calque, aucune clé", lambda: sel() <= {"Ellipse"} and not pris("Ellipse") and not getattr(T, "frame_box", None), sel))
    def glisse_a(nom=None):
        """Fait défiler la liste jusqu'à ce calque s'il est sous le bas : sous Windows, la fenêtre d'essai est moins haute. Sans nom : revient en haut"""
        g = G(D, "WINDOW")
        with bpy.context.temp_override(window=W(), area=A(D), region=g):
            manque = g.y + T.foot(g)[1] + T.px(40) - L(nom) if nom else 0; print("DIAG", nom, "sous le bas de", round(manque), "| timeline", g.y, g.height, "| fenêtre", W().width, W().height, flush=True) if manque > 0 else None
            T.scroll(bpy.context, g, max(0, manque)); T.redraw()
    def defile():
        with bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW")): c = bpy.context; T.scroll(c, c.region, 99999); m, s, *_ = T.rows(c, c.region); b = min(r[2] for r in m + s); R["bas"] = (b, T.foot(c.region)[1], S().ak_defile); T.scroll(c, c.region, 0)
        ok("défilement : la dernière ligne s'arrête au bas, ligne haute comprise", S().ak_defile == 0 and (R["bas"][2] == 0 or 0 <= R["bas"][0] - R["bas"][1] <= T.px(40)), R["bas"]); tl_rows.below.clear(); tl_rows.over.clear()
    pas(defile, rien)
    # secours
    def casse(): R["d"] = tl_rows.rows; T.rows, R["r"] = (lambda *a: 1 / 0), T.rows; T.redraw()
    def casse2(): T.rows = R["r"]; R["b"] = tl_bords.draw; tl_bords.draw = lambda *a: 1 / 0; T.redraw()
    pas(remet, rien, casse, rien, rien, shot("secours_total"), rien, casse2, rien, rien, T.redraw, rien, shot("secours"), rien, T.redraw, rien, shot("secours"), v("41 dessin en panne : une seule erreur par cause", lambda: 1 <= len(tl_dessin.error) <= 4 and len(set(tl_dessin.error)) == len(tl_dessin.error), lambda: len(tl_dessin.error)), lambda: (setattr(tl_bords, "draw", R["b"]), T.redraw()), rien, rien, shot("secours_fini"))
if PART == "3":
    B = lambda n, p, i=0: next(b for b in T.value_boxes(O(n), p) if b[0] in (i, None)) if T.value_boxes(O(n), p) else None
    VX = lambda: G(D, "CHANNELS").x + T.px(tl_places.VALUE + 14)
    pas(remet, rien, lambda: S().frame_set(75), geste(lambda: tire(VX(), RL(), 30)), rien, lambda: R.update(x=T.read_value(O("Rectangle"), "location", 0)), v("33 tirer X : clé posée, la propriété étant animée", lambda: 75 in F("Rectangle"), lambda: (F("Rectangle"), R["x"])), shot("valeur"), zed, rien, rien, rien, v("42 un seul Cmd+Z", lambda: F("Rectangle") == [40, 60, 100], lambda: F("Rectangle")))
    pas(lambda: (O("Texte").animation_data_clear(), T.show(O("Texte"), ["location"])), rien, rien, lambda: R.update(x=T.read_value(O("Texte"), "location", 0)), geste(lambda: tire(VX(), L("Texte", "location"), 30)), rien, lambda: R.update(d=T.read_value(O("Texte"), "location", 0) - R["x"]), v("33 sans animation : pas de clé", lambda: abs(R["d"]) > 5 and not F("Texte"), lambda: R["d"]),
        lambda: R.update(x=T.read_value(O("Texte"), "location", 0)), geste(lambda: tire(VX(), L("Texte", "location"), 30, shift=True)), rien, v("33 Maj : dix fois plus", lambda: 8 < (T.read_value(O("Texte"), "location", 0) - R["x"]) / R["d"] < 12, lambda: (T.read_value(O("Texte"), "location", 0) - R["x"]) / R["d"]),
        lambda: R.update(x=T.read_value(O("Texte"), "location", 0)), geste(lambda: tire(VX(), L("Texte", "location"), 30, fin=False)), lambda: touche("ESC", D), rien, lambda: ev(5, 5, "LEFTMOUSE", "RELEASE"), rien, v("33 Échap remet", lambda: abs(T.read_value(O("Texte"), "location", 0) - R["x"]) < .01))
    pas(remet, rien, lambda: S().frame_set(75), lambda: col("Rectangle", skin.K_KEY, "location"), rien, rien, v("34 losange : ajoute", lambda: F("Rectangle") == [40, 60, 75, 100], lambda: F("Rectangle")), lambda: col("Rectangle", skin.K_KEY, "location"), rien, rien, v("34 puis retire", lambda: F("Rectangle") == [40, 60, 100], lambda: F("Rectangle")))
    # touches, souris sur les barres, la liste, les bandes, la compo
    ou = {"barres": lambda: (X(140), L("Rectangle")), "liste": lambda: (G(D, "CHANNELS").x + T.px(150), L("Rectangle")), "marqueurs": lambda: (X(140), bande("marker_band")), "compo": lambda: (G("VIEW_3D", "WINDOW").x + 300, G("VIEW_3D", "WINDOW").y + 300)}
    def t(nom, k, f, avant=lambda: None, info=lambda: "", ou_=ou, **m):
        for lieu, xy in ou_.items(): pas(lambda a=avant: (remet(), choix("Rectangle"), a()), rien, lambda xy=xy: clic(*xy(), k, **m), rien, rien, v(f"38 {nom} ({lieu})", f, info))
    t("F9 lisse", "F9", lambda: T.key_shapes(O("Rectangle"), "location")[60][1:] == ("EASE", "EASE"), info=lambda: T.key_shapes(O("Rectangle"), "location")[60])
    t("K : clé suivante", "K", lambda: S().frame_current == 40, info=lambda: S().frame_current); t("J : précédente", "J", lambda: S().frame_current == 10, info=lambda: S().frame_current)
    t("[ amène l'entrée", "LEFT_BRACKET", lambda: T.span_of(O("Rectangle"), S())[0] == 20, info=lambda: T.span_of(O("Rectangle"), S())); t("Alt+] coupe", "RIGHT_BRACKET", lambda: T.span_of(O("Rectangle"), S()) == (10, 20), alt=True)
    t("Cmd+Maj+D scinde", "D", lambda: len([o for o in S().objects if o.name.startswith("Rectangle")]) == 2, oskey=True, shift=True, ou_={"barres": ou["barres"]}); pas(lambda: [bpy.data.objects.remove(o) for o in list(S().objects) if o.name.startswith("Rectangle.")])
    t("P : position", "P", lambda: list(T.shown(O("Rectangle"))) == ["location"], lambda: T.show(O("Rectangle"), [])); t("Maj+S ajoute l'échelle", "S", lambda: set(T.shown(O("Rectangle"))) == {"location", "scale"}, shift=True); t("U : l'animé", "U", lambda: list(T.shown(O("Rectangle"))) == ["location"], lambda: T.show(O("Rectangle"), []))
    t("B : début de zone", "B", lambda: T.work_span(S())[0] == 20, lambda: bpy.ops.nemo_kit.work_area(side="FULL")); t("N : fin de zone", "N", lambda: T.work_span(S())[1] == 20, lambda: bpy.ops.nemo_kit.work_area(side="FULL")); pas(lambda: bpy.ops.nemo_kit.work_area(side="FULL"))
    t("Alt+Maj+S : clé d'échelle", "S", lambda: F("Rectangle", "scale") == [20], alt=True, shift=True, info=lambda: F("Rectangle", "scale")); t("Alt+droite décale les clés", "RIGHT_ARROW", lambda: F("Rectangle") == [41, 61, 101], alt=True, info=lambda: F("Rectangle"))
    t("Fin", "END", lambda: S().frame_current == 200, info=lambda: S().frame_current); t("Page suivante", "PAGE_DOWN", lambda: S().frame_current == 21, info=lambda: S().frame_current)
    def nk(): return bpy.context.window_manager.keyconfigs.addon
    def option(on):
        from bl_ext.user_default.nemo_kit import shortcuts, keymap
        p = bpy.context.preferences.addons["bl_ext.user_default.nemo_kit"].preferences; n = next(k for k in p.bl_rna.properties.keys() if "after" in k.lower() or k in ("keys", "shortcuts")); setattr(p, n, on); keymap.refresh() if shortcuts.wanted() == on else None; R["opt"] = shortcuts.wanted()
    b1 = {"barres": ou["barres"]}
    pas(lambda: option(False), rien, v("option After éteinte", lambda: R.get("opt") is False)); t("éteinte : F9 ne lisse plus", "F9", lambda: T.key_shapes(O("Rectangle"), "location")[60][1:] != ("EASE", "EASE"), ou_=b1); t("éteinte : B laissé à Blender", "B", lambda: T.work_span(S())[0] == S().frame_start, ou_=b1); pas(esc, rien)
    pas(remet, rien, lambda: clic(X(60), RL()), rien, rien, v("éteinte : la souris marche", lambda: pris("Rectangle") == [60]), lambda: clic(X(140), RL(), "DEL"), rien, rien, v("éteinte : Suppr marche", lambda: F("Rectangle") == [40, 100], lambda: F("Rectangle")), lambda: option(True), rien); t("rallumée : F9", "F9", lambda: T.key_shapes(O("Rectangle"), "location")[60][1:] == ("EASE", "EASE"), ou_=b1)
    # une scène ordinaire
    pas(remet, rien, lambda: (setattr(S(), "ak_timeline", False), T.redraw()), rien, rien, shot("ordinaire"), v("scène ordinaire : le Dope Sheet de Blender", lambda: not T.is_open(type("C", (), dict(space_data=A(D).spaces.active, scene=S())))), lambda: clic(X(140), RL(), "P"), rien, rien, v("scène ordinaire : P n'affiche rien", lambda: list(T.shown(O("Texte"))) == [] ), esc, rien, lambda: (setattr(S(), "ak_timeline", True), T.redraw()), rien, shot("rouverte"))
pas(v("41 aucune erreur de dessin en route" if PART != "2" else "fin", lambda: PART == "2" or not tl_dessin.error, lambda: tl_dessin.error[:1] if PART != "2" else len(tl_dessin.error)))
deroule(Q)
