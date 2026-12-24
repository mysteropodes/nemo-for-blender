"""Un geste tient des clés par la main : rien d'autre ne doit en ajouter ni en trier pendant ce temps, sinon Blender plante.
CAS=1 à 5 : un seul cas. AK_SANS=1 : sans la garde du kit, pour vérifier que le test voit bien le défaut."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import autokey, floating, gestures, gestes_zones, source_text, tlinks, traj, units as U, reperes
CAS, TL = os.environ.get("CAS", ""), "DOPESHEET_EDITOR"
if "AK_SANS" in os.environ:
    for m in (autokey, tlinks, traj, source_text): m.gesture = lambda *_a: False
Q, trois = [], (rien,) * 3
def cas(n, *f): Q.extend(f if CAS in ("", str(n)) else ())
def pt(): r = G(TL, "WINDOW"); return bpy.context.temp_override(window=W(), area=A(TL), region=r), r
def lignes():
    c, r = pt()
    with c: return r, *T.rows(bpy.context, r)
def F(o, p=None): return [fc for fc in T.curves_of(o) if p is None or fc.data_path == p]
def cles(L): return {(o.name, fc.data_path, fc.array_index): [round(k.co.x, 1) for k in fc.keyframe_points] for o in L for fc in F(o)}
def nb(d): return sum(map(len, d.values()))
def vide(kinds):
    with vue():
        for o in list(S().objects):
            if o.type != "CAMERA": bpy.data.objects.remove(o)
        for i, k in enumerate(kinds): bpy.ops.nemo_kit.add_layer(kind=k); o = bpy.context.object; o.name = "K%d" % i; o.scale = (.3, .3, 1)
    return [O("K%d" % i) for i in range(len(kinds))]
def pose(o, p, i, V, interp="BEZIER"):
    for f, v in V: getattr(o, p)[i] = v; o.keyframe_insert(p, index=i, frame=f)
    for fc in F(o, p):
        for k in fc.keyframe_points: k.interpolation = interp
def lent(calc, note, n=30, tient=0):
    """Glissé lent : (x, y, dx, dy) ; aller en n pas, retour à mi-chemin, puis on lâche. note() est lu à chaque pas"""
    def f():
        x, y, dx, dy = calc(); R["vu"] = []
        def va(q): return lambda: (R["vu"].append(note()), ev(x + dx * q, y + dy * q))
        return [lambda: (ev(x - 30, y), ev(x - 2, y), ev(x, y)), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), *[va(q / n) for q in range(1, n + 1)], *[rien] * tient, *[va(1 - q / n) for q in range(1, n // 2 + 1)],
                lambda: R.update(modal=[m.bl_idname for m in W().modal_operators]), lambda: ev(x + dx / 2, y + dy / 2, "LEFTMOUSE", "RELEASE"), rien]
    return ("G", f)
def bord():
    r, _rows, subs, *_ = lignes(); b = gestes_zones.key_box(r, subs); return r.x + b[2] - 2, r.y + (b[1] + b[3]) / 2, 150, 0

Q += [esc, esc]
# 1. la boîte de clés s'étire : X, Y et Z ont leurs clés à des instants différents, tête de lecture au milieu
def un():
    L = vide(("RECT", "ELLIPSE", "SOLID", "RECT"))
    for n, o in enumerate(L):
        o["ak_3d"] = True; o.select_set(True)
        for i, d in ((0, 0), (1, 0), (2, 5)): pose(o, "location", i, [(f + d + n, (f % 7) / 3) for f in range(6, 86, 8)])
        T.show(o, {"location"})
    S().frame_set(48); R["L"] = L
def cadre():
    def f():
        r, rows, subs, *_ = lignes(); x1, x0 = r.x + T.x_of(r, 97), r.x + T.x_of(r, 1); y1, y0 = r.y + max(s[3] for s in subs) - 3, r.y + min(s[2] for s in subs) + 2
        return tire(x1, y0, x0 - x1, y1 - y0)
    return geste(f)
cas(1, un, *trois, cadre(), *trois, lambda: ok("le rectangle prend toutes les clés", all(k.select_control_point for o in R["L"] for fc in F(o) for k in fc.keyframe_points)), shot("boite"), lambda: R.update(n=cles(R["L"])),
    lent(bord, lambda: (nb(cles(R["L"])), len(W().modal_operators)), tient=6), shot("etiree"), *trois,
    lambda: ok("la boîte s'est étirée", cles(R["L"]) != R["n"] and max(x for v in cles(R["L"]).values() for x in v) > 94, max(x for v in cles(R["L"]).values() for x in v)),
    lambda: ok("aucune clé ajoutée pendant le geste", {v for v, _m in R["vu"]} == {nb(R["n"])}, (nb(R["n"]), sorted({v for v, _m in R["vu"]}))), lambda: ok("un geste était en cours", max(m for _v, m in R["vu"]) == 1, R["modal"]))

# 2. des clés flottantes dans la boîte : leur instant se recale à chaque changement
def deux():
    L = vide(("RECT", "ELLIPSE"))
    for n, o in enumerate(L):
        for i in (0, 1): pose(o, "location", i, [(f, v * (1 + n)) for f, v in ((4, -8), (12, -2 + i), (30, 3 * i), (44, 5), (70, 7 - i))], "LINEAR")
        traj.adopt(o); traj.smooth(o)
        for fc in F(o):
            for k in fc.keyframe_points: k.select_control_point = True; traj.set_roving(k, 5 < k.co.x < 60)
        T.show(o, {"location"}); o.select_set(True); traj.settle(o, True)
    S().frame_set(37); R["L"] = L; R["n"] = cles(L)
cas(2, deux, *trois, lent(bord, lambda: nb(cles(R["L"]))), *trois, shot("flottantes"), lambda: ok("clés flottantes : la boîte s'étire sans rien perdre", nb(cles(R["L"])) == nb(R["n"]) and cles(R["L"]) != R["n"], cles(R["L"])),
    lambda: ok("les chemins sont réglés après le geste", not traj._held and all(not traj.settle(o) for o in R["L"])))

# 3. escalier de calques, dont un lié à un autre dans le temps
def trois_():
    L = vide(("RECT", "ELLIPSE", "SOLID"))
    for n, o in enumerate(L):
        T.give_span(o, S()); T.set_span(o, 5, 60)
        for i in (0, 1): pose(o, "location", i, [(f, f / 20) for f in (10, 20, 30, 40, 50)])
        o.select_set(True)
        for fc in F(o):
            for k in fc.keyframe_points: k.select_control_point = False
        T.show(o, set())
    r, rows, *_ = lignes(); R["o"] = [q[1] for q in sorted(rows, key=lambda q: -q[3])]
    tlinks.link(S(), R["o"][2], R["o"][1], "whole"); S().frame_set(33); R["L"] = L; R["n"] = cles(L)
def bas():
    r, rows, *_ = lignes(); b = gestes_zones.layer_box(r, rows); return r.x + T.x_of(r, 35), r.y + b[1] + 2, 150, 0
def sortie():
    r, rows, *_ = lignes(); q = next(q for q in rows if q[1] == R["o"][1]); return r.x + T.x_of(r, 61) - 1, r.y + (q[2] + q[3]) / 2, 150, 0
def ecarts(): return [(round(T.span_of(o, S())[0]) - 5, {round(k.co.x) - x for fc in F(o) for k, x in zip(fc.keyframe_points, (10, 20, 30, 40, 50))}) for o in R["o"]]
tous = lambda: [o.select_set(True) for o in R["L"]]       # le calque tout juste créé se choisit seul au dessin suivant
cas(3, trois_, *trois, tous, *trois, lent(bas, lambda: (nb(cles(R["L"])), ecarts())), *trois, shot("escalier"),
    lambda: ok("escalier : le calque du milieu se décale avec ses clés", ecarts()[1][0] > 2 and ecarts()[1][1] == {ecarts()[1][0]}, ecarts()),
    lambda: ok("le calque lié va où l'escalier le met, avec ses clés", ecarts()[2][1] == {ecarts()[2][0]} and abs(ecarts()[2][0] - 2 * ecarts()[1][0]) <= 1, ecarts()), lambda: ok("aucune clé ajoutée ni perdue", {v[0] for v in R["vu"]} == {nb(R["n"])}, R["vu"][-1]),
    # la fin de l'un entraîne tout l'autre, et les deux sont choisis : les clés tenues glissent sans se cumuler
    lambda: (trois_(), tlinks.unlink(R["o"][2]), tlinks.link(S(), R["o"][2], R["o"][1], "whole", "out"), T.refresh_visibility(S())), *trois, tous, *trois, lent(sortie, lambda: ecarts()), *trois, shot("sortie"),
    lambda: ok("tirer la sortie emporte le calque lié, une seule fois", ecarts()[1] == (0, {0}) and ecarts()[2][0] > 5 and ecarts()[2][1] == {ecarts()[2][0]} == {T.span_of(R["o"][1], S())[1] - 60}, (ecarts(), T.span_of(R["o"][1], S()))))

# 4. des clés de texte passent sous la tête de lecture : le texte affiché suit, aucune clé n'apparaît
def quatre():
    o, p = vide(("TEXT", "RECT"))
    for f, t in ((10, "un"), (30, "deux"), (50, "trois")): source_text.key(o, f, t)
    pose(p, "location", 0, [(f, f / 20) for f in (10, 30, 50)])
    for q in (o, p):
        q.select_set(True); T.show(q, {source_text.PATH} if q == o else {"location"})
        for fc in F(q):
            for k in fc.keyframe_points: k.select_control_point = True
    S().frame_set(33); R["L"] = [o, p]; R["n"] = cles([o, p])
cas(4, quatre, *trois, lambda: ok("texte de départ", O("K0").data.body == "deux", O("K0").data.body), lent(lambda: (bord()[0], bord()[1], 240, 0), lambda: nb(cles(R["L"]))), *trois, shot("texte"),
    lambda: ok("clés de texte : aucune clé ajoutée", nb(cles(R["L"])) == nb(R["n"]) and {*R["vu"]} == {nb(R["n"])}, cles(R["L"])),
    lambda: ok("le texte affiché est celui de ses clés", O("K0").data.body == source_text.at(O("K0"), 33), (O("K0").data.body, source_text.keys(O("K0")))),
    lambda: setattr(O("K0").data, "body", "retouche"), *trois, lambda: ok("retoucher le texte pose toujours une clé", source_text.at(O("K0"), 33) == "retouche" and nb(cles(R["L"])) == nb(R["n"]) + 1, source_text.keys(O("K0"))))

# 5. au repos, la garde ne retient rien : volets flottants, lecture, animation 2D ; et la clé manquante finit par venir
def repos(n): return lambda: ok("rien ne retient la garde : " + n, not reperes.gesture(), [m.bl_idname for w in bpy.context.window_manager.windows for m in w.modal_operators])
def volet(k, d):
    def f():
        with vue(): bpy.ops.nemo_kit.pane(pane=k, do=d)
    return f
def deux_d(on):
    def f():
        with vue(): bpy.ops.nemo_kit.mode2d(on=on)
    return f
def seul():
    o, = vide(("RECT",)); o["ak_3d"] = True; o.select_set(True)
    for i in (0, 1, 2): pose(o, "location", i, [(10, 0), (50, 3)])
    S().frame_set(30); F(o)[0].keyframe_points.insert(30, 1); o.location.x = 1; o.update_tag()
def script():
    p = OUT + "/repos.jsx"; open(p, "w").write("var w=new Window('palette','Outil');w.add('button',undefined,'Ok');w.show();")
    with vue(): bpy.ops.nemo_kit.script_run("EXEC_DEFAULT", True, path=p)
cas(5, seul, repos("compo"), *trois, *trois, lambda: ok("X, Y et Z reçoivent leur clé ensemble", all(any(abs(k.co.x - 30) < .1 for k in fc.keyframe_points) for fc in F(O("K0"))), cles([O("K0")])),
    volet("KEASE", "FLOAT"), *trois, *trois, repos("volet flottant"), volet("KEASE", "DOCK"), *trois, *trois, script, *trois, *trois, *trois, repos("script ouvert"),
    lambda: bpy.ops.screen.animation_play(), *trois, repos("lecture"), lambda: bpy.ops.screen.animation_cancel(), *trois, deux_d(True), *trois, *trois, repos("animation 2D"), lambda: bpy.ops.nemo_kit.frames(do="LAYER") if False else None,
    deux_d(False), *trois, repos("retour"))
deroule(Q, .06)
