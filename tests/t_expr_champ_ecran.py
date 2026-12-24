"""Champ d'expression dans la timeline : frappe et souris simulées, captures. Le presse-papiers du Mac n'est jamais touché."""
GARDE = "Rond|Carré|Source|Suit|Fond bleu"
import os, sys, time; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import tl_places
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, expr_field as X, expr_dessin, expr_saisie, expr_ui, fx, fx_pile, graph, links, source_text
Q = []; pas = lambda *F: Q.extend(F); D = "DOPESHEET_EDITOR"; P_, A_, R_ = "location", units.OPA, units.ROT
deux, trois = (rien,) * 2, (rien,) * 4
PRESSE = [""]; expr_saisie.clip_get = lambda: PRESSE[0]
def _met(s): PRESSE[0] = s
X.clip_set = expr_saisie.clip_set = _met
UI = os.environ.get("AK_UI")                          # échelle de l'interface ; en grand, moins de lignes tiennent
if UI: bpy.context.preferences.view.ui_scale = float(os.environ["AK_UI"])
B = lambda: (G(D, "WINDOW").x + G(D, "WINDOW").width // 2, G(D, "WINDOW").y + G(D, "WINDOW").height // 2)
def frappe(s):
    """Une vraie frappe : appui et relâchement, le caractère dans l'événement"""
    x, y = B()
    for c in s:
        k = "RET" if c == "\n" else "SPACE" if c == " " else c.upper() if c.isascii() and c.isalpha() else "NUMPAD_1"
        simule(W(), type=k, value="PRESS", x=x, y=y, **({} if c == "\n" else {"unicode": c})); simule(W(), type=k, value="RELEASE", x=x, y=y)
def tch(k, n=1, **m):
    x, y = B()
    def f():
        for _ in range(n): simule(W(), type=k, value="PRESS", x=x, y=y, **m); simule(W(), type=k, value="RELEASE", x=x, y=y, **m)
    return f
def zone(nom, p):
    with bpy.context.temp_override(window=W(), area=A(D), region=G(D, "WINDOW")):
        return next(z for z in expr_saisie.zones(bpy.context, G(D, "WINDOW")) if z.o.name == nom and z.p == p)
def point(nom, p, k, x):
    """Pixel de la case x de la ligne k du champ"""
    z = zone(nom, p); r = G(D, "WINDOW"); return r.x + z.X(x) + 1, r.y + z.base(k) + 2
def cl(nom, p, k, x, **m): return lambda: clic(*point(nom, p, k, x), **m)
def ic(nom, p, k): return lambda: clic(G(D, "CHANNELS").x + T.px(tl_places.VALUE + X.ICONS[k]), icy(nom, p))
def icy(nom, p):
    r = G(D, "CHANNELS")
    with bpy.context.temp_override(window=W(), area=A(D), region=r): q = X.row_of(bpy.context, r, O(nom), p)
    return r.y + q[3] - T.px(17)
def haut(n=0): S().ak_defile = n; T.redraw()
E = lambda n, p: (exprs.rec(O(n), p) or {}).get("t")
L = lambda: expr_saisie.live
def cree():
    with vue():
        bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object; o.name = "Carré"; o.scale = (.3, .3, 1)
        for f, x in ((1, 300), (40, 1500)): S().frame_set(f); o.ak_x = x; o.keyframe_insert("location", frame=f)
        bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); e = bpy.context.object; e.name = "Rond"; e.scale = (.2, .2, 1); bpy.ops.nemo_kit.fx_add(kind="slider"); fx.set_param(e, 1, fx.FX["slider"][3][0], 40)
        T.pick(bpy.context, [o]); T.show(o, {P_, A_}); T.show(e, {A_, '["fx1_curseur"]'} if not UI else {A_}); S().frame_set(20); bpy.ops.ed.undo_push(message="pose")
    R["n"] = len(S().objects); R["f"] = S().frame_current
pas(esc, esc, cree, *trois)
# Alt + clic : le champ s'ouvre, tout est choisi ; la frappe remplace
pas(lambda: col("Carré", tl_places.WATCH, A_, alt=True), *trois, lambda: ok("Alt + clic ouvre le champ", L() is not None and L().path == A_ and L().f.picked == "transform.opacity", L() and L().f.text), shot("1_ouvert"))
pas(lambda: frappe("wig"), *deux, lambda: ok("propositions pendant la frappe", L().pop and L().pop[1][0][0] == "wiggle(", L().pop), shot("2_propositions"), tch("TAB"), rien, lambda: frappe("2, 30)"), rien, lambda: ok("Tab accepte, parenthèse passée", L().f.text == "wiggle(2, 30)" and L().f.b == 13, L().f.text))
pas(lambda: R.update(o=L().tried), *([rien] * 8), lambda: ok("aperçu quand on s'arrête", E("Carré", A_) == "wiggle(2, 30)" and abs(O("Carré").ak_opacity - 100) >= 0, E("Carré", A_)))
# aucune touche ne part ailleurs
pas(tch("RET"), lambda: frappe("ps tuea 1"), tch("DEL"), tch("BACK_SPACE", 9), rien, lambda: ok("les touches restent dans le champ", len(S().objects) == R["n"] and S().frame_current == R["f"] and not bpy.context.screen.is_animation_playing and L().f.text == "wiggle(2, 30)\n" and set(T.shown(O("Carré"))) == {P_, A_}, (len(S().objects), S().frame_current, L().f.text, T.shown(O("Carré")))))
pas(tch("A", oskey=True), tch("DEL"), lambda: frappe("// été à l'œil\nconst f = (x, k = 40) => {\nx * k\n"), rien, lambda: ok("retrait, accents", L().f.text == "// été à l'œil\nconst f = (x, k = 40) => {\n  x * k\n  \n}", repr(L().f.text)))
# Option : caractères du clavier français
pas(tch("A", oskey=True), tch("DEL"), lambda: [simule(W(), type="FIVE", value="PRESS", x=B()[0], y=B()[1], unicode="[", alt=True), simule(W(), type="FIVE", value="RELEASE", x=B()[0], y=B()[1], alt=True)], rien, lambda: ok("Option + touche écrit [ ]", L().f.text == "[]" and L().f.b == 1, L().f.text))
# copier, couper, coller, annuler
pas(tch("A", oskey=True), lambda: frappe("abc def"), tch("LEFT_ARROW", shift=True, **({"alt": True} if machine.MAC else {"oskey": True})), tch("X", oskey=True), rien, lambda: ok("couper un mot", L().f.text == "abc " and PRESSE[0] == "def", (L().f.text, PRESSE)), tch("V", 2, oskey=True), rien, lambda: ok("coller", L().f.text == "abc defdef", L().f.text), tch("Z", 2, oskey=True), rien, lambda: ok("annuler dans le champ", L().f.text == "abc ", L().f.text), tch("Z", 1, oskey=True, shift=True), rien, lambda: ok("rétablir", L().f.text == "abc def", L().f.text))
# souris : placer, choisir, double-clic, glisser
pas(tch("A", oskey=True), lambda: frappe("const amp = 40;\nvalue / 2 + amp / 4;"), rien, lambda: clic(*point("Carré", A_, 0, 7)), rien, lambda: ok("clic place le curseur", L() and L().f.b == 7 == L().f.a, L() and (L().f.a, L().f.b)))
pas(*([rien] * 6), lambda: (cl("Carré", A_, 1, 13)(), cl("Carré", A_, 1, 13)()), rien, lambda: ok("double-clic : le mot", L().f.picked == "amp", L().f.picked))
pas(*([rien] * 6), lambda: [R.update(z=zone("Carré", A_)), S().frame_set(S().frame_current)], lambda: ok("viser de part et d'autre de la tête de lecture", all(R["z"].pos(R["z"].X(x) + 1, R["z"].base(1) + 2) == R["z"].f.starts[1] + x for x in range(18)) and R["z"].cut < 14, R["z"].cut))
def glisse(): x, y = point("Carré", A_, 0, 6); return [lambda: ev(x, y), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), lambda: ev(x + 5, y), lambda: ev(*point("Carré", A_, 1, 5)), lambda: ev(*point("Carré", A_, 1, 5), "LEFTMOUSE", "RELEASE"), rien]
pas(*([rien] * 6), geste(glisse), lambda: ok("glisser choisit", L().f.picked == "amp = 40;\nvalue", L().f.picked), shot("3_selection"))
pas(lambda: ev(*point("Carré", A_, 0, 3), "RIGHTMOUSE", "PRESS"), *trois, shot("menu_droit"), lambda: ev(*point("Carré", A_, 0, 3), "ESC", "PRESS"), *deux, lambda: ok("menu fermé, champ toujours là", L() is not None, ""))
# valider
pas(tch("NUMPAD_ENTER"), *trois, lambda: ok("Entrée du pavé numérique valide", L() is None and E("Carré", A_) == "const amp = 40;\nvalue / 2 + amp / 4;" and abs(O("Carré").ak_opacity - 60) < .1, (E("Carré", A_), O("Carré").ak_opacity)), shot("4_valide"))
pas(lambda: touche("Z", D, oskey=True), *trois, lambda: ok("annuler dans Blender enlève l'expression", E("Carré", A_) is None and O("Carré").ak_opacity == 100, (E("Carré", A_), O("Carré").ak_opacity)), lambda: touche("Z", D, oskey=True, shift=True), *trois, lambda: ok("rétablir la remet", E("Carré", A_) is not None and abs(O("Carré").ak_opacity - 60) < .1, E("Carré", A_)))
# faute : ligne marquée, l'image ne saute pas ; Échap
pas(cl("Carré", A_, 0, 2), *deux, lambda: ok("clic dans le champ : on écrit", L() is not None and L().f.picked == L().f.text, ""), tch("RIGHT_ARROW"), lambda: frappe(" + am("), *([rien] * 9), lambda: ok("faute : ligne 2, dernier résultat gardé", L().err and L().err[0] == 2 and abs(O("Carré").ak_opacity - 60) < .1, (L().err, O("Carré").ak_opacity)), shot("5_faute"), tch("ESC"), tch("ESC"), *trois, lambda: ok("Échap rend l'ancienne", L() is None and E("Carré", A_).endswith("amp / 4;") and abs(O("Carré").ak_opacity - 60) < .1, E("Carré", A_)))
# clic dehors : valide, et le clic agit
pas(cl("Carré", A_, 0, 2), *deux, lambda: frappe("55"), rien, haut, rien, lambda: col("Rond", 150), *trois, lambda: ok("clic dehors valide et choisit l'autre calque", L() is None and E("Carré", A_) == "55" and O("Rond").select_get() and not O("Carré").select_get(), (L(), E("Carré", A_), O("Rond").select_get())))
# fluide : pas de calcul pendant la frappe, un seul après ; coût d'un dessin et d'une touche
M = {"put": 0, "dessin": [], "touche": []}; _put, _draw, _key = expr_commandes.put, expr_dessin.draw, X.Edit.key
def put(*a, **k): M["put"] += 1; return _put(*a, **k)
def draw(*a, **k): t = time.perf_counter(); _draw(*a, **k); M["dessin"].append((time.perf_counter() - t) * 1000)
def key(*a, **k): t = time.perf_counter(); r = _key(*a, **k); M["touche"].append((time.perf_counter() - t) * 1000); return r
def mesure(on=True): expr_commandes.put, expr_dessin.draw, X.Edit.key = (put, draw, key) if on else (_put, _draw, _key)
GROS = "\n".join(f"const a{i} = [{i}, 2].map(v => v * 2); // ligne {i}" for i in range(40)) + "\n"
pas(cl("Carré", A_, 0, 2), *deux, lambda: L().f.set(GROS), lambda: L().f.go(len(GROS)), mesure, *[(lambda c=c: frappe(c)) for c in "value / 2 + 7 * 3 - 1 * 5"], lambda: R.update(p=M["put"]), *([rien] * 8), lambda: mesure(False), lambda: vite("aucun calcul pendant la frappe, un seul après", (R["p"], M["put"]) == (0, 1), (R["p"], M["put"])),
    lambda: vite("coût d'une touche et d'un dessin", sum(M["touche"]) / len(M["touche"]) < 4 and sum(M["dessin"]) / len(M["dessin"]) < 6, f'{sum(M["touche"]) / len(M["touche"]):.2f} ms par touche, {sum(M["dessin"]) / len(M["dessin"]):.2f} ms par dessin, 41 lignes'), tch("ESC"), tch("ESC"), *trois)
# icônes
pas(ic("Carré", A_, "ON"), *deux, lambda: ok("= coupe", not exprs.on(O("Carré"), A_) and O("Carré").ak_opacity == 100, O("Carré").ak_opacity), shot("6_coupee"), ic("Carré", A_, "ON"), *deux, lambda: ok("= rallume", O("Carré").ak_opacity == 55, O("Carré").ak_opacity))
def fouet(vers, p, dx=None):
    def f():
        x, y = G(D, "CHANNELS").x + T.px(tl_places.VALUE + X.ICONS["WHIP"]), icy("Carré", A_); x1, y1 = ligne(vers, p); x1 += T.px(dx or tl_places.PROP + 10); return tire(x, y, x1 - x, y1 - y)
    return geste(f)
CURSEUR = tch("END"), lambda: frappe(" * "), fouet("Rond", '["fx1_curseur"]'), *trois, lambda: ok("fouet pendant qu'on écrit : au curseur", L() and L().f.text == f'thisComp.layer("Rond").transform.opacity * thisComp.layer("Rond").effect("{fx_pile.title(O("Rond"), 1, "slider")}")("{fx.FX["slider"][3][0][1]}")', L() and L().f.text)
pas(haut, *deux, fouet("Rond", A_), *trois, lambda: ok("fouet : remplace et ouvre", L() and L().f.text == 'thisComp.layer("Rond").transform.opacity', L() and L().f.text), *(() if UI else CURSEUR), tch("NUMPAD_ENTER"), *trois, lambda: ok("sans faute", not exprs.rec(O("Carré"), A_).get("err"), exprs.rec(O("Carré"), A_)))
pas(fouet("Rond", None, tl_places.NAME + 20), *trois, lambda: ok("fouet sur un calque", L() and L().f.text == 'thisComp.layer("Rond")', L() and L().f.text), tch("ESC"), *deux)
pas(ic("Carré", A_, "WORDS"), *trois, shot("7_langage"), esc, esc, *deux, lambda: X.aim.__setitem__(slice(None), ["Carré", A_]), lambda: insere("random(0, 100)"), *trois, lambda: ok("menu du langage : remplace et ouvre", L() and L().f.text == "random(0, 100)", L() and L().f.text), tch("ESC"), *deux)
def insere(s):
    with bpy.context.temp_override(window=W(), area=A(D), region=G(D, "CHANNELS")): bpy.ops.nemo_kit.expr_insert(text=s)
# plusieurs lignes, défilement, hauteur
LONG = "\n".join(f"const a{i} = {i} * 2; // ligne {i + 1}" for i in range(14)) + "\nvalue + a3"
pas(lambda: (expr_commandes.put(O("Carré"), R_, LONG), X.fold(O("Carré"), R_), T.show(O("Carré"), {R_}), T.show(O("Rond"), set()), haut(110 if UI else 0)), *trois, lambda: ok("huit lignes montrées", zone("Carré", R_).rows == 8 and zone("Carré", R_).thumb() is not None, zone("Carré", R_).rows))
def bord(): r, z = G(D, "WINDOW"), zone("Carré", R_); return tire(r.x + 400, r.y + z.bottom + 2, 0, -T.px(16) * 3)
pas(geste(bord), *deux, lambda: ok("tirer le bord : onze lignes", zone("Carré", R_).rows == 11, zone("Carré", R_).rows), shot("8_long"), cl("Carré", R_, 2, 3), *deux, tch("DOWN_ARROW", oskey=True), rien, lambda: ok("le curseur reste visible", X._scroll["Carré", R_][0] == 4, X._scroll["Carré", R_]), tch("ESC"), tch("ESC"), *deux)
# triangle, étiquette, EE
pas(haut, *deux, lambda: col("Carré", tl_places.WATCH - 13, R_), *deux, lambda: ok("triangle replie", not X.is_open(O("Carré"), R_)), shot("9_replie"), lambda: T.pick(bpy.context, [O("Carré")]), rien, lambda: [touche("E", D), touche("E", D)], *trois, lambda: ok("EE montre et déplie", X.is_open(O("Carré"), R_) and set(T.shown(O("Carré"))) == {A_, R_}, T.shown(O("Carré"))))
# graphe après expression
pas(lambda: (expr_commandes.put(O("Carré"), P_, "value + [0, Math.sin(time * 9) * 200]"), T.show(O("Carré"), {P_}), X.fold(O("Carré"), P_, True, post=True), T.redraw()), *trois, lambda: setattr(S(), "ak_graph", True), *trois, shot("10_graphe"), lambda: setattr(S(), "ak_graph", False), *trois)
# un champ ouvert, l'autre calque effacé ; Alt + clic enlève
pas(haut, *deux, lambda: col("Carré", tl_places.WATCH, P_, alt=True), *trois, lambda: ok("Alt + clic sur une expression l'enlève", E("Carré", P_) is None and L() is None, E("Carré", P_)))
# le même texte dans le grand éditeur
pas(lambda: T.show(O("Carré"), {A_}), *deux, ic("Carré", A_, "BIG"), *([rien] * 14), lambda: ok("petite icône : grand éditeur", expr_ui.window() is not None and expr_ui.window().screen.areas[0].spaces.active.text.as_string().strip() == E("Carré", A_), E("Carré", A_)))
def gros(): return expr_ui.window().screen.areas[0].spaces.active.text
pas(lambda: (gros().clear(), gros().write("42")), *([rien] * 9), lambda: ok("grand éditeur → timeline", E("Carré", A_) == "42" and zone("Carré", A_).f.text == "42", E("Carré", A_)), lambda: expr_commandes.put(O("Carré"), A_, "43 + 1"), *([rien] * 9), lambda: ok("timeline → grand éditeur", gros().as_string().strip() == "43 + 1" and E("Carré", A_) == "43 + 1", gros().as_string()))
def ferme():
    with bpy.context.temp_override(window=expr_ui.window()): bpy.ops.wm.window_close()
pas(ferme, *trois)
# lettres doublées tapées vite : Blender en fait des doubles-clics
pas(lambda: T.show(O("Rond"), {P_}), haut, *deux, lambda: col("Rond", tl_places.WATCH, P_, alt=True), *trois, lambda: [simule(W(), type="L", value=v, x=B()[0], y=B()[1], unicode="l" if v != "RELEASE" else None) if v != "RELEASE" else simule(W(), type="L", value=v, x=B()[0], y=B()[1]) for v in ("PRESS", "RELEASE", "PRESS", "RELEASE")], *deux, lambda: ok("lettres doublées", L() and L().f.text == "ll", L() and L().f.text), lambda: bpy.data.objects.remove(O("Rond")), *trois, lambda: ok("calque supprimé pendant qu'on écrit", L() is None), lambda: ok("dessin sans erreur", not skin._error, skin._error))
deroule(Q)
