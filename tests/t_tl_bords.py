"""Points d'entrée et de sortie : les choisir un par un, à plusieurs, au rectangle, et les tirer ensemble."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import folders, folders_ops, precomp, tl_bords, tlinks
Q = []; pas = lambda *F: Q.extend(F)
L = ("Rectangle", "Ellipse", "Texte")
P = lambda n: T.span_of(O(n), S())
def X(f): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + T.x_of(r, f)
Y = lambda n, p=None: ligne(n, p)[1]
D = lambda d: X(d) - X(0)
def B(n, k, w=5):
    """Pixel au milieu du petit trait"""
    a, b = P(n); return X(a) + T.px(w) if k == "in" else X(b + 1) - T.px(w)
def pris():
    noms = {o.session_uid: o.name for o in S().objects}
    return {(noms.get(u, "?"), s) for u, s in tl_bords.picked}
def calques(): return {o.name for o in S().objects if o.select_get()}
def cles(n): return sorted(round(k.co.x) for f in T.curves_for(O(n), "location")[:1] for k in f.keyframe_points)
def cree():
    with vue():
        for k in ("TEXT", "ELLIPSE", "RECT"): bpy.ops.nemo_kit.add_layer(kind=k)
    remet()
def remet():
    for n, a, b in (("Rectangle", 30, 100), ("Ellipse", 50, 120), ("Texte", 40, 160)):
        o = O(n); tlinks.unlink(o); T.give_span(o, S()); T.set_span(o, a, b)
        if o.animation_data: o.animation_data_clear()
        T.show(o, set())
    tl_bords.drop()
    with vue(): T.pick(bpy.context, [])
def animee():
    o = O("Ellipse")
    for f, x in ((60, 3), (80, 9)): o.location.x = x; o.keyframe_insert("location", frame=f)
    T.show(o, ["location"])
    for fc in T.all_curves([o]):
        for k in fc.keyframe_points: k.select_control_point = False
def c(n, k, **m): return lambda: clic(B(n, k), Y(n), **m)
def g(n, k, d, **m): return geste(lambda: tire(B(n, k), Y(n), D(d), **m))
def spans(): return [P(n) for n in L]
def v(nom, f, info=lambda: (pris(), spans())): return lambda: ok(nom, f(), info())
DEP = [(30, 100), (50, 120), (40, 160)]
pas(esc, esc, cree, rien, rien, shot("bords_aucun"), v("au depart, rien de choisi", lambda: not pris()))
# choisir
pas(c("Rectangle", "out"), rien, rien, v("clic : ce point seul", lambda: pris() == {("Rectangle", "out")}), v("son calque devient selectionne", lambda: calques() == {"Rectangle"}, calques), shot("bords_un"))
pas(c("Ellipse", "in", shift=True), rien, rien, v("Maj+clic ajoute", lambda: pris() == {("Rectangle", "out"), ("Ellipse", "in")}), c("Texte", "out", shift=True), rien, rien, shot("bords_plusieurs"),
    c("Ellipse", "in", shift=True), rien, rien, v("Maj+clic enleve", lambda: pris() == {("Rectangle", "out"), ("Texte", "out")}), v("rien n'a bouge", lambda: spans() == DEP))
pas(lambda: clic(X(200), Y("Ellipse")), rien, rien, v("clic dans le vide : plus rien", lambda: not pris() and not calques()))
pas(c("Texte", "in"), rien, rien, lambda: touche("ESC", "DOPESHEET_EDITOR"), rien, rien, v("Echap : plus rien", lambda: not pris()))
pas(lambda: clic(X(75), Y("Rectangle")), rien, rien, v("choisir le calque ne remplit pas ses points", lambda: not pris() and calques() == {"Rectangle"}), shot("bords_calque"))
# tirer
pas(remet, rien, g("Ellipse", "out", 10), rien, v("tirer un point non choisi le choisit", lambda: pris() == {("Ellipse", "out")} and spans() == [(30, 100), (50, 130), (40, 160)]))
pas(remet, rien, c("Rectangle", "in"), rien, c("Ellipse", "out", shift=True), rien, c("Texte", "in", shift=True), rien, g("Rectangle", "in", 8), rien, v("tous les points choisis avancent ensemble", lambda: spans() == [(38, 100), (50, 128), (48, 160)] and len(pris()) == 3))
pas(lambda: touche("Z", "DOPESHEET_EDITOR", oskey=True), rien, rien, rien, rien, v("Cmd+Z rend les trois d'un coup", lambda: spans() == DEP), v("et garde la selection des points", lambda: len(pris()) == 3))
pas(geste(lambda: tire(B("Rectangle", "in"), Y("Rectangle"), D(12), fin=False)), lambda: touche("ESC", "DOPESHEET_EDITOR"), rien, lambda: ev(5, 5, "LEFTMOUSE", "RELEASE"), rien, rien, v("Echap pendant le glisse : rien n'a bouge", lambda: spans() == DEP))
pas(remet, rien, c("Rectangle", "in"), rien, c("Ellipse", "in", shift=True), rien, g("Rectangle", "in", 95), rien, v("chacun s'arrete a son autre bout", lambda: spans() == [(100, 100), (120, 120), (40, 160)]))
pas(remet, rien, c("Texte", "in"), rien, c("Texte", "out", shift=True), rien, g("Texte", "out", 15), rien, v("les deux points d'un calque : il se deplace sans changer de duree", lambda: P("Texte") == (55, 175)))
# rectangle
pas(remet, rien, geste(lambda: tire(X(20), Y("Rectangle") + T.px(12), D(35), Y("Ellipse") - Y("Rectangle") - T.px(20))), rien, v("le rectangle prend les poignees touchees", lambda: pris() == {("Rectangle", "in"), ("Ellipse", "in")}), shot("bords_rectangle"))
# clés et points
pas(remet, animee, rien, rien, geste(lambda: tire(X(90), Y("Ellipse", "location") - T.px(12), X(72) - X(90), T.px(24))), rien, rien,
    lambda: ok("une cle choisie", [round(k.co.x) for _f, k in T.picked_keys(bpy.context)[:1]] == [80], [k.co.x for _f, k in T.picked_keys(bpy.context)]),
    c("Ellipse", "out", shift=True), rien, rien, v("un point s'ajoute aux cles", lambda: pris() == {("Ellipse", "out")} and T.picked_keys(bpy.context)), shot("bords_cles"),
    g("Ellipse", "out", 10), rien, v("cles et points bougent ensemble", lambda: P("Ellipse") == (50, 130) and cles("Ellipse") == [60, 90], lambda: (P("Ellipse"), cles("Ellipse"))),
    geste(lambda: tire(X(90) + 1, Y("Ellipse", "location"), D(-20))), rien, v("et en tirant la cle", lambda: P("Ellipse") == (50, 110) and cles("Ellipse") == [60, 70], lambda: (P("Ellipse"), cles("Ellipse"))))
# calques liés
def lie():
    remet(); a, b = P("Rectangle"); T.set_span(O("Ellipse"), 100, 140); tlinks.link(S(), O("Ellipse"), O("Rectangle"), "in", "out")
pas(lie, rien, rien, rien, lambda: R.update(e=P("Ellipse")), g("Rectangle", "out", 12), *[rien] * 5, v("un calque lie suit le point tire", lambda: P("Rectangle") == (30, 112) and P("Ellipse")[0] - R["e"][0] == 12))
# dossier
def range_():
    remet()
    with vue(): folders.new(bpy.context, [O("Rectangle"), O("Ellipse")])
    k = O("Dossier 1"); T.give_span(k, S()); T.set_span(k, 30, 120)
def YD():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): return next((b[0] + b[1]) / 2 for b in folders_ops.blocks(bpy.context) if b[2].name == "Dossier 1") + G("DOPESHEET_EDITOR", "WINDOW").y
pas(range_, rien, rien, rien, lambda: clic(B("Dossier 1", "out"), YD()), rien, rien, v("la barre d'un dossier a ses points", lambda: pris() == {("Dossier 1", "out")}), shot("bords_dossier"),
    geste(lambda: tire(B("Dossier 1", "out"), YD(), D(-10))), rien, v("tirer le point du dossier le raccourcit, lui seul", lambda: P("Dossier 1") == (30, 110) and spans()[:2] == DEP[:2], lambda: (P("Dossier 1"), spans())))
# barres courtes
def courtes():
    for n, a, b in (("Rectangle", 40, 42), ("Ellipse", 40, 40), ("Texte", 40, 47)): T.set_span(O(n), a, b)
    tl_bords.drop(); tl_bords.put(O("Ellipse"), "out"); tl_bords.put(O("Texte"), "in"); T.redraw()
pas(courtes, rien, rien, shot("bords_courts"), lambda: tl_bords.drop(), lambda: setattr(bpy.context.preferences.view, "ui_scale", 1.25), rien, rien, rien, rien, remet, rien, c("Rectangle", "in"), rien, c("Texte", "out", shift=True), rien, rien,
    v("echelle 1,25 : memes gestes", lambda: pris() == {("Rectangle", "in"), ("Texte", "out")}), shot("bords_125"), lambda: setattr(bpy.context.preferences.view, "ui_scale", 1), rien)
# l'aspect, sur quatre couleurs de barre dont une claire et une bleue : calques choisis en haut, pas en bas
TEINTES = {"Rectangle": (.49, .78, .70), "Ellipse": (.24, .42, .98), "Texte": (.95, .93, .80), "Nul": (.93, .60, .52)}
def quatre():
    if "Nul" not in bpy.data.objects:
        with vue(): bpy.ops.nemo_kit.add_layer(kind="NULL")
    remet()
    for i, (n, q) in enumerate(TEINTES.items()): o = O(n); T.give_span(o, S()); T.set_span(o, 20 + 5 * i, 120 + 5 * i); o.ak_teinte = q; o.ak_teinte_choisie = True
def pose(P_, S_=()):
    def f():
        with vue(): T.pick(bpy.context, [O(n) for n in S_])
        tl_bords.drop(); [tl_bords.put(O(n), s) for n, s in P_]; T.redraw()
    return f
for e in (1, 1.25):
    pas(lambda e=e: setattr(bpy.context.preferences.view, "ui_scale", e), rien, rien, rien, rien, quatre, rien, rien)
    for nom, P_ in (("aucun", ()), ("un", [("Ellipse", "in")]), ("plusieurs", [(n, s) for n in TEINTES for s in ("in", "out")])):
        pas(pose(P_), rien, shot(f"aspect_{nom}_{e}"), pose(P_, TEINTES), rien, shot(f"aspect_{nom}_{e}_calques"))
pas(lambda: setattr(bpy.context.preferences.view, "ui_scale", 1), rien, rien, quatre, lambda: ev(X(20) + T.px(5), Y("Rectangle")), lambda: ev(X(20) + T.px(6), Y("Rectangle")), rien, rien, lambda: ok("survol", tl_bords.over == (O("Rectangle").session_uid, "in"), tl_bords.over), shot("aspect_survol"))
pas(geste(lambda: tire(X(20) + T.px(14), Y("Rectangle"), D(6))), rien, v("a cote du trait, on tire la barre", lambda: P("Rectangle") == (26, 126) and not pris()))
# défilement, verrou, suppression
pas(remet, rien, c("Texte", "in"), rien, lambda: ev(X(90), Y("Ellipse"), "WHEELDOWNMOUSE", "PRESS"), rien, rien, v("un defilement garde la selection", lambda: pris() == {("Texte", "in")}))
def verrou(): O("Texte").hide_select = True
def sup():
    O("Texte").hide_select = False
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): T.pick(bpy.context, [O("Texte")]); T.erase(None, bpy.context)
def verif_verrou():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=G("DOPESHEET_EDITOR", "WINDOW")): ok("un calque verrouille n'a plus de point choisi", not tl_bords.chosen(bpy.context))
pas(verrou, verif_verrou, sup, rien, rien, v("calque supprime : aucun reste", lambda: not tl_bords.chosen(bpy.context), lambda: pris()))
deroule(Q)
