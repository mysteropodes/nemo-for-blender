"""Gestes repris de la maquette Nemo : boîtes, escalier, espacement, influence, TimeOffset, pickwhip, expressions, interrupteurs."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import gestures, gestes_cles, links
L = ("Rectangle", "Ellipse", "Texte")
def vue(): return bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=G("VIEW_3D", "WINDOW"))
def X(f): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + T.x_of(r, f)
def Y(n, p=None): return ligne(n, p)[1]
def tire(x0, y0, dx, dy=0, fin=True, **m):
    """Un vrai glissé, étalé sur plusieurs pas de minuterie"""
    P = [lambda: (ev(x0 - 40, y0), ev(x0 - 3, y0), ev(x0, y0, **m)), lambda: ev(x0, y0, "LEFTMOUSE", "PRESS", **m), *[(lambda q=q: ev(x0 + dx * q / 4, y0 + dy * q / 4, **m)) for q in range(1, 5)]]
    return P + ([lambda: ev(x0 + dx, y0 + dy, "LEFTMOUSE", "RELEASE", **m), rien] if fin else [rien])
def D(n): return X(n) - X(0)
rien = lambda: None
def cles(n, p="location"): return sorted({round(k.co.x) for f in T.curves_for(O(n), p) for k in f.keyframe_points})
def select(noms, keys=True, only=None):
    for o in S().objects: o.select_set(o.name in noms)
    for n in L:
        for f in T.all_curves([O(n)]):
            for k in f.keyframe_points: k.select_control_point = keys and n in noms and (only is None or k.co.x in only)
    T.redraw()
def cree():
    with vue():
        for k in ("TEXT", "ELLIPSE", "RECT"): bpy.ops.nemo_kit.add_layer(kind=k)
    remet()
def remet():
    S().frame_set(40)
    for n in L:
        o = O(n)
        if o.animation_data: o.animation_data_clear()
        if "ak_links" in o: del o["ak_links"]
        T.give_span(o, S()); T.set_span(o, 10, 120)
        for f, x in ((20, 200), (40, 900), (60, 1500)): o.ak_x = x; o.keyframe_insert("location", frame=f)
        T.show(o, {"location"})
    select(L)
PART = int(os.environ.get("PART", 0)); COUR = [1]
def pas(*F):
    """Chaque élément est une fonction, ou une fonction qui rend une suite de pas calculée au dernier moment"""
    if not PART or COUR[0] in (0, PART):
        for f in F: Q.append(f)
Q = []
def geste(calc): return ("G", calc)
COUR[0] = 0
pas(esc, esc, cree, rien, rien)
COUR[0] = 1
# boîte de clés
pas(geste(lambda: tire(X(40), Y("Ellipse", "location"), D(5))), lambda: ok("tirer une cle parmi d'autres les bouge toutes", [cles(n) for n in L] == [[25, 45, 65]] * 3, [cles(n) for n in L]), remet, rien)
pas(geste(lambda: tire(X(33), Y("Rectangle", "location") + 12, D(10))), lambda: ok("bord haut : escalier, le haut bouge le plus", [cles(n)[0] for n in L] == [30, 25, 20], [cles(n) for n in L]), remet, rien)
pas(geste(lambda: tire(X(33), Y("Texte", "location") - 12, D(10))), lambda: ok("bord bas : escalier inverse", [cles(n)[0] for n in L] == [20, 25, 30], [cles(n) for n in L]), remet, rien)
pas(geste(lambda: tire(X(60) + 8, Y("Ellipse", "location") + 11, D(20))), lambda: ok("bord droit : espacer", all(abs(a - b) <= 1 for a, b in zip(cles("Ellipse"), (20, 50, 80))), cles("Ellipse")), remet, rien)
pas(geste(lambda: tire(X(30), Y("Ellipse", "location") + 13, D(6))), lambda: ok("remplissage : deplacer", cles("Texte") == [26, 46, 66], cles("Texte")), remet, rien)
pas(geste(lambda: tire(X(30), Y("Ellipse", "location") + 13, D(10), oskey=True)), lambda: ok("Cmd : fluidifier, le proche bouge plus", cles("Texte")[0] - 20 > cles("Texte")[2] - 60, cles("Texte")), remet, rien)
pas(geste(lambda: tire(X(33), Y("Rectangle", "location") + 12, D(10), fin=False) + [shot("m_escalier"), esc, rien]), lambda: ok("Echap annule tout", [cles(n) for n in L] == [[20, 40, 60]] * 3, [cles(n) for n in L]), remet, rien)
pas(lambda: select(["Rectangle"], only=(20,)), geste(lambda: tire(X(20), Y("Rectangle", "location"), D(20))), lambda: ok("une cle posee sur une autre la remplace", cles("Rectangle") == [40, 60] and len(T.curves_for(O("Rectangle"), "location")[0].keyframe_points) == 2, cles("Rectangle")), remet, rien)
pas(lambda: select(["Rectangle"], keys=False), geste(lambda: tire(X(30), Y("Rectangle", "location"), D(5))), lambda: ok("le trait entre deux cles prend les deux", cles("Rectangle") == [25, 45, 60], cles("Rectangle")), remet, rien)
# influence
pas(lambda: select(["Rectangle"], only=(40,)), rien, lambda: (ev(X(40) + 30, Y("Rectangle", "location")), ev(X(40) + 28, Y("Rectangle", "location"))), rien, rien, shot("m_influence"), geste(lambda: tire(X(40) + 28, Y("Rectangle", "location"), 40)),
    lambda: (lambda v: ok("case d'influence : +40 % en tirant 40 px", 60 < v < 85, v))(gestes_cles.influence(*[(f, k) for f in T.curves_for(O("Rectangle"), "location")[:1] for k in f.keyframe_points if k.co.x == 40][0], "OUT")), remet, rien)
# calques
COUR[0] = 2
def spans(): return [(O(n).ak_entree, O(n).ak_sortie) for n in L]
def replie(): [T.show(O(n), set()) for n in L]; [setattr(O(n), "ak_ouvert", False) for n in L if hasattr(O(n), "ak_ouvert")]; select(L, keys=False)
pas(replie, rien, rien, shot("m_calques"), geste(lambda: tire(X(80), Y("Ellipse"), D(7))), lambda: ok("tirer une barre bouge tous les calques choisis", spans() == [(17, 127)] * 3 and cles("Texte") == [27, 47, 67], (spans(), cles("Texte"))), remet, replie, rien)
pas(geste(lambda: tire(X(90), Y("Rectangle") + 13, D(20))), lambda: ok("bord haut : calques en escalier", [a for a, _ in spans()] == [30, 20, 10] and cles("Rectangle") == [40, 60, 80], (spans(), cles("Rectangle"))), remet, replie, rien)
pas(geste(lambda: tire(X(120 + 1), Y("Ellipse"), D(-15))), lambda: ok("rogner la sortie : seulement le point tire", spans() == [(10, 120), (10, 105), (10, 120)] and cles("Texte") == [20, 40, 60], spans()), remet, replie, rien)
pas(geste(lambda: tire(X(60), Y("Ellipse") + 5, D(20))), lambda: ok("bord d'espacement des calques", spans() == [(10, 120)] * 3 and abs(cles("Texte")[2] - 80) <= 1, (spans(), cles("Texte"))), remet, replie, rien)
pas(geste(lambda: tire(X(80), Y("Ellipse"), D(5), alt=True)), lambda: ok("Alt : la barre sans ses cles", spans()[0][0] == 15 and cles("Texte") == [20, 40, 60], (spans(), cles("Texte"))), remet, replie, rien)
pas(lambda: clic(X(80), Y("Ellipse")), rien, rien, lambda: ok("clic simple : ce calque seul", [o.name for o in S().objects if o.select_get()] == ["Ellipse"], [o.name for o in S().objects if o.select_get()]))
pas(geste(lambda: tire(X(150), Y("Texte") - 60, D(-60), 110)), lambda: ok("cadre : prend les calques touches", len([1 for n in L if O(n).select_get()]) >= 2, [n for n in L if O(n).select_get()]), remet, rien)
# TimeOffset
COUR[0] = 3
def tete(): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.y + r.height - 10
pas(lambda: S().frame_set(30), rien, rien, geste(lambda: tire(X(30), tete(), D(12), fin=False, alt=True) + [shot("m_timeoffset"), lambda: ev(X(42), tete(), "LEFTMOUSE", "RELEASE", alt=True), rien]),
    lambda: ok("TimeOffset : +12 a l'image 30", cles("Texte") == [20, 52, 72] and spans()[0] == (10, 132) and S().frame_current == 30, (cles("Texte"), spans(), S().frame_current)), remet, lambda: S().frame_set(50), rien, rien)
pas(geste(lambda: tire(X(50), tete(), -D(15), alt=True)), lambda: ok("TimeOffset : retire 15 images", cles("Texte") == [20, 45] and spans()[0] == (10, 105) and S().frame_current == 35, (cles("Texte"), spans(), S().frame_current)), remet, rien)
# pickwhip et expressions
def libre():
    for n in L[:2]: O(n).animation_data_clear()
    O("Ellipse").ak_x = 700; O("Rectangle").ak_x = 300; O("Rectangle").ak_y = 200
pas(libre, rien, geste(lambda: (lambda x, y0, y1: [lambda: (ev(x - 9, y0), ev(x, y0)), lambda: ev(x, y0, "LEFTMOUSE", "PRESS"), lambda: ev(x - 60, (y0 + y1) / 2), lambda: ev(x - 90, y1), shot("m_pickwhip"), lambda: ev(x - 90, y1, "LEFTMOUSE", "RELEASE"), rien])(ligne("Rectangle")[0] + skin.cols(G("DOPESHEET_EDITOR", "CHANNELS"))["parent"] + T.px(8), Y("Rectangle", "location"), Y("Ellipse", "location"))),
    lambda: ok("pickwhip : la position suit", abs(O("Rectangle").ak_x - 700) < .1 and links.shown(O("Rectangle"), "location").startswith("valeur"), (O("Rectangle").ak_x, links.shown(O("Rectangle"), "location"))))
def tape(t):
    def f():
        bpy.context.view_layer.objects.active = O("Rectangle")
        with vue():
            try: R["r"] = bpy.ops.nemo_kit.expr_text("EXEC_DEFAULT", path="location", text=t)
            except RuntimeError as e: R["r"] = str(e)
        bpy.context.view_layer.update()
    return f
pas(tape("valeur + 50"), rien, lambda: ok("valeur + 50, en pixels", abs(O("Rectangle").ak_x - 750) < .1, O("Rectangle").ak_x), tape("[valeur[1], 540 + Math.sin(time)*100]"), rien,
    lambda: ok("crochets et Math.sin(time)", abs(O("Rectangle").ak_x - O("Ellipse").ak_y) < .1 and abs(O("Rectangle").ak_y - 540 - 100 * math.sin(S().frame_current / S().render.fps)) < .2, (O("Rectangle").ak_x, O("Rectangle").ak_y)), shot("m_expression"),
    tape("os.system(1)"), lambda: ok("un nom inconnu est refuse", "connais pas" in str(R["r"]) or "CANCELLED" in str(R["r"]), R["r"]), tape("wiggle(2, 30)"), rien, lambda: ok("wiggle(2, 30) tape", links.shown(O("Rectangle"), "location") == "wiggle(2, 30)", links.shown(O("Rectangle"), "location")), tape(""), rien,
    lambda: ok("texte vide : plus d'expression", not links.shown(O("Rectangle"), "location") and not links.drivers(O("Rectangle"), "location")))
# interrupteurs peints
def peint():
    x = ligne("Rectangle")[0] + T.px(skin.EYE); a, b = Y("Rectangle"), Y("Texte")
    return [lambda: (ev(x + 9, a), ev(x, a)), lambda: ev(x, a, "LEFTMOUSE", "PRESS"), lambda: ev(x, (a + b) / 2), lambda: ev(x, b), lambda: ev(x, b, "LEFTMOUSE", "RELEASE"), rien]
pas(remet, replie, rien, rien, geste(peint), lambda: ok("glisser sur les yeux les eteint tous", not any(O(n).ak_visible for n in L), [O(n).ak_visible for n in L]), geste(peint), lambda: ok("et les rallume", all(O(n).ak_visible for n in L)))
def menus():
    select(L, keys=False)
    with vue(): bpy.ops.nemo_kit.layers_time(mode="REVERSE"); T.set_span(O("Texte"), 30, 140); bpy.ops.nemo_kit.layers_time(mode="LEFT")
    ok("aligner les debuts", len({a for a, _ in spans()}) == 1, spans()); select(["Rectangle"])
    a = cles("Rectangle")
    with vue(): bpy.ops.nemo_kit.keys_time(mode="SPLIT")
    ok("cle au milieu", len(cles("Rectangle")) == 5, cles("Rectangle"))
    S().ak_frames = True; ok("compter en images", S().ak_timecode == "00039" or S().ak_timecode.isdigit(), S().ak_timecode); S().ak_frames = False
pas(remet, menus)
def deroule():
    out = []
    def run():
        f = out.pop(0) if out else Q.pop(0) if Q else None
        if f is None: print("FIN"); sys.stdout.flush(); os._exit(0)
        try:
            if isinstance(f, tuple): out[:0] = f[1]()
            else: f()
        except Exception: print("ECHEC"); traceback.print_exc()
        return .1 * LENT
    bpy.app.timers.register(run, first_interval=2.2, persistent=True)
deroule()
