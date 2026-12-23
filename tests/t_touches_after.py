"""Les touches d'After dont seul le code avait été lu : chacune frappée depuis la compo, puis depuis la timeline"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import viewer, tl_keys
at, CMD, R, DO = [rien] * 3, {"oskey": True} if sys.platform == "darwin" else {"ctrl": True}, {}, "DOPESHEET_EDITOR"
def debut():
    S().tool_settings.use_keyframe_insert_auto = False
    for n, x in (("A", 500), ("B", 800), ("C", 1100)):
        with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
        o = bpy.context.object; o.name = n
    remet()
def remet():
    for n, x in (("A", 500), ("B", 800), ("C", 1100)):
        o = O(n); o.animation_data_clear(); o.ak_x, o.ak_y, o.scale = x, 400, (.5, .7, 1); o.keyframe_insert("location", frame=10); o.keyframe_insert("location", frame=50)
    choisit("B"); S().frame_set(30); S().use_preview_range = False
def choisit(*N):
    with vue(): T.pick(bpy.context, [O(n) for n in N])
sel = lambda: sorted(o.name for o in bpy.context.view_layer.objects.selected)
ordre = lambda: [o.name for o in sorted((O(n) for n in "ABC"), key=lambda o: o.ak_ordre)]
cles = lambda n="B": sorted({round(k.co.x) for fc in T.curves_of(O(n)) for k in fc.keyframe_points})
formes = lambda: {(k.interpolation, k.handle_left_type) for fc in T.curves_of(O("B")) for k in fc.keyframe_points}
f = lambda: S().frame_current
Q = [esc, debut, *at]
for ou, lieu in (("VIEW_3D", "compo"), (DO, "timeline")):
    K = lambda k, ou=ou, **m: lambda: (touche(k, ou, **m), [ev(G(ou, "WINDOW").x + G(ou, "WINDOW").width / 2, G(ou, "WINDOW").y + G(ou, "WINDOW").height / 2, q, "RELEASE") for q in ("OSKEY", "LEFT_CTRL", "LEFT_ALT", "LEFT_SHIFT")])
    v = lambda t, c, i, lieu=lieu: lambda: ok(f"{lieu} : {t}", c(), i())
    def note(): R.update(o=ordre(), g=[viewer.guide(S(), k) for k in ("safe", "grid", "thirds")], f=formes())
    Q += [remet, *at, K("PAGE_DOWN"), *at, v("Page suivante : une image", lambda: f() == 31, f), K("PAGE_UP", shift=True), *at, v("Maj+Page précédente : dix", lambda: f() == 21, f), K("HOME"), *at, v("Début", lambda: f() == S().frame_start, f), K("END"), *at, v("Fin", lambda: f() == S().frame_end, f),
          note, K("QUOTE"), *at, v("' : zones sûres", lambda: viewer.guide(S(), "safe") != R["g"][0], lambda: R["g"]), K("QUOTE", **CMD), *at, v("Cmd+' : grille", lambda: viewer.guide(S(), "grid") != R["g"][1], lambda: R["g"]), K("QUOTE", alt=True), *at, v("Alt+' : tiers", lambda: viewer.guide(S(), "thirds") != R["g"][2], lambda: R["g"]),
          K("DOWN_ARROW", **CMD), *at, v("Cmd+bas : le calque du dessous", lambda: sel() == [R["o"][R["o"].index("B") + 1]], lambda: (R["o"], sel())), K("UP_ARROW", shift=True, **CMD), *at, v("Cmd+Maj+haut : l'ajoute", lambda: len(sel()) == 2, sel), remet, *at,
          note, K("DOWN_ARROW", alt=True, **CMD), *at, v("Cmd+Alt+bas : descend d'un rang", lambda: ordre().index("B") == R["o"].index("B") + 1, lambda: (R["o"], ordre())), K("RIGHT_BRACKET", **CMD), *at, v("Cmd+] : remonte", lambda: ordre() == R["o"], lambda: (R["o"], ordre())),
          K("RIGHT_ARROW", alt=True), *at, v("Alt+droite : les clés d'une image", lambda: cles() == [11, 51], cles), K("LEFT_ARROW", alt=True, shift=True), *at, v("Alt+Maj+gauche : de dix", lambda: cles() == [1, 41], cles), remet, *at,
          note, K("F9"), *at, v("F9 : lissage", lambda: formes() != R["f"], lambda: (R["f"], formes())), remet, *at, K("B", alt=True, **CMD), *at, v("Cmd+Alt+B : zone de travail sur le calque", lambda: S().use_preview_range or T.work_span(S()) == T.span_of(O("B"), S()), lambda: (T.work_span(S()), T.span_of(O("B"), S()))),
          remet, *at, K("F", alt=True, **CMD), *at, v("Cmd+Alt+F : remplit la compo sans déformer", lambda: [round(q * 100) for q in O("B").dimensions[:2]] == [1920, 1920], lambda: [round(q * 100) for q in O("B").dimensions[:2]]), remet, *at, K("H", alt=True, shift=True, **CMD), *at, v("Cmd+Alt+Maj+H : à la largeur", lambda: round(O("B").dimensions.x * 100) == 1920, lambda: tuple(O("B").dimensions)),
          remet, *at, K("G", alt=True, shift=True, **CMD), *at, v("Cmd+Alt+Maj+G : à la hauteur", lambda: round(O("B").dimensions.y * 100) == 1080, lambda: tuple(O("B").dimensions)), remet, *at, K("P", alt=True, shift=True), *at, v("Alt+Maj+P : une clé de position", lambda: 30 in cles(), cles)]
def frappe(k, u=""):
    """Dans la petite fenêtre ouverte sous la souris"""
    def g(): x, y = R["xy"]; ev(x, y, k, "PRESS", **({"unicode": u} if u else {})); ev(x, y, k, "RELEASE")
    return g
def ouvre(k, **m):
    def g():
        r = G(DO, "WINDOW"); R["xy"] = r.x + r.width / 2, r.y + r.height / 2; touche(k, DO, **m)
        for q in ("LEFT_ALT", "LEFT_SHIFT"): ev(*R["xy"], q, "RELEASE")
    return g
long = [rien] * 14
Q += [remet, *at, ouvre("RET"), *long, shot("renommer"), frappe("Z", "z"), *at, frappe("RET"), *at, frappe("RET"), *long, lambda: ok("Entrée : renomme le calque", "z" in [o.name for o in S().objects], [o.name for o in S().objects]),
      lambda: S().frame_set(30), *at, ouvre("J", alt=True, shift=True), *long, shot("aller"), frappe("ONE", "1"), *at, frappe("TWO", "2"), *at, frappe("RET"), *at, frappe("RET"), *long, lambda: ok("Alt+Maj+J : va au temps tapé", f() == S().frame_start + 12 or f() == 12, f()), shot("apres")]
cherche = lambda: A(DO).spaces.active.dopesheet.filter_text
for ou, lieu in ((DO, "timeline"), ("VIEW_3D", "compo"), ("NLA_EDITOR", "un volet")):
    def cmdf(ou=ou):
        r = G(ou, "WINDOW"); R["xy"] = r.x + r.width / 2, r.y + 60; ev(R["xy"][0] - 5, R["xy"][1]); ev(*R["xy"]); ev(*R["xy"], "F", "PRESS", **CMD); ev(*R["xy"], "F", "RELEASE", **CMD)
        for q in ("OSKEY", "LEFT_CTRL"): ev(*R["xy"], q, "RELEASE")
    Q += [cmdf, *at, *at, frappe("C", "c"), *at, frappe("RET"), *at, lambda lieu=lieu: ok(f"Cmd+F depuis {lieu} : on écrit dans la recherche", cherche() == "c", cherche()), shot("cherche"), lambda: ok("le volet Projet reste le même", all(not a.spaces.active.dopesheet.filter_text or a.spaces.active.dopesheet.filter_text == "§" for a in W().screen.areas if a.type == "NLA_EDITOR"), [a.spaces.active.dopesheet.filter_text for a in W().screen.areas if a.type == "NLA_EDITOR"]), lambda: setattr(A(DO).spaces.active.dopesheet, "filter_text", ""), *at]
deroule(Q, .07)
