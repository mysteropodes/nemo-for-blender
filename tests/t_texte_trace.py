"""Texte sur un tracé : pose, marges, sens, perpendiculaire, forcer, tracé fermé, animé, animateurs, copie, projet relu. Les lettres sont mesurées dans la géométrie évaluée"""
import math, os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from mathutils import Matrix, Vector
from bl_ext.user_default.nemo_kit import fx, fx_pile, text_path, text_range, text_suivi, text_prets, exprs, expr_commandes, units, cadres, pen, presets
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
def essai(f):
    try: compo(480, 270); f()
    except Exception: print("RESULTAT ECHEC", f.__name__); traceback.print_exc()
def texte(s="NEMOKIT", cote="LEFT", taille=.4):
    A.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body, o.data.size, o.data.align_x = s, taille, cote; return o
def forme(P, ferme=False, nom="Trace"):
    A.add_layer(kind="RECT", color=(1, 0, 0)); x = C.object; x.name = nom; pen.write(x.data, [{"closed": ferme, "pts": [[Vector((*q, 0)) for q in ((a, b, c) if isinstance(p[0], tuple) else (p, p, p))] + [False] for p in P for a, b, c in [(p if isinstance(p[0], tuple) else (p, p, p))]]}]); return x
def cercle(r=1.0, horaire=True, nom="Cercle"):
    k = .5522847 * r; P = [((-k, r), (0, r), (k, r)), ((r, k), (r, 0), (r, -k)), ((k, -r), (0, -r), (-k, -r)), ((-r, -k), (-r, 0), (-r, k))]
    P = P if horaire else [tuple(reversed(q)) for q in [P[0], P[3], P[2], P[1]]]; return forme([(b, a, c) for a, b, c in P], True, nom)
def lettres(o):
    """[(milieu x, milieu y, angle)] de chaque lettre, dans la compo"""
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); n = len(me.vertices); co = np.zeros(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); q = me.attributes["ak_l0"]; w = np.zeros(len(q.data)); q.data.foreach_get("value", w)
    if "ak_ta" in me.attributes: a = np.zeros(len(me.attributes["ak_ta"].data)); me.attributes["ak_ta"].data.foreach_get("value", a)
    else: a = np.zeros(n)
    out = []
    for i in sorted(set(w.astype(int))):
        k = w == i; lo, hi = co[k].min(0), co[k].max(0); p = o.matrix_world @ Vector((lo + hi) / 2); out.append((p.x, p.y, float(a[k][0]), hi[0] - lo[0], p.z))
    e.to_mesh_clear(); return out
def pris(o, x, **k):
    assert text_suivi.attach(C, o, x); i = text_path.mine(o)[0]
    for n, v in k.items(): fx.set_param(o, i, text_path.SPEC[n], float(v))
    return i
R = lambda L: [tuple(round(v, 2) for v in q[:3]) for q in L]
def droit():
    o = texte(); x = forme([(-2, 1), (2, 1)]); o.location = (.7, -.9, 0); a_ = fx.add(C, o, 'texte'); fx.rebuild(o); avant = lettres(o); fx.drop(o, a_); fx.save(o, []); fx.rebuild(o); i = pris(o, x); L = lettres(o); ok("pose sur une ligne : au bout gauche, au-dessus", abs(L[0][0] - L[0][3] / 2 + 2) < .06 and all(1 < q[1] < 1.4 for q in L) and all(abs(q[2]) < 1e-4 for q in L), R(L)); e = [b[0] - a[0] for a, b in zip(L, L[1:])]; f = [b[0] - a[0] for a, b in zip(avant, avant[1:])]; ok("ecart des lettres inchange", max(abs(p - q) for p, q in zip(e, f)) < .002, (e, f))
    fx.set_param(o, i, text_path.SPEC["c_debut"], 50); M = lettres(o); ok("premiere marge : 50 px", all(abs(b[0] - a[0] - .5) < 1e-3 for a, b in zip(L, M)), R(M)); fx.set_param(o, i, text_path.SPEC["c_debut"], 0)
    o.data.align_x = "RIGHT"; text_range.follow(o); M = lettres(o); ok("aligne a droite : finit au bout", abs(M[-1][0] + M[-1][3] / 2 - 2) < .06, R(M)); fx.set_param(o, i, text_path.SPEC["c_fin"], -50); M2 = lettres(o); ok("derniere marge : -50 px", abs(M2[-1][0] - M[-1][0] + .5) < 1e-3); fx.set_param(o, i, text_path.SPEC["c_fin"], 0); o.data.align_x = "CENTER"; text_range.follow(o); M = lettres(o); ok("centre : au milieu du trace", abs((M[0][0] - M[0][3] / 2 + M[-1][0] + M[-1][3] / 2) / 2) < .04, R(M))
    fx.set_param(o, i, text_path.SPEC["c_force"], 1); M = lettres(o); e = [b[0] - b[3] / 2 - a[0] - a[3] / 2 for a, b in zip(M, M[1:])]; ok("forcer : d'un bout a l'autre", abs(M[0][0] - M[0][3] / 2 + 2) < .06 and abs(M[-1][0] + M[-1][3] / 2 - 2) < .06 and max(e) - min(e) < .08, (R(M), [round(v, 2) for v in e])); fx.set_param(o, i, text_path.SPEC["c_force"], 0)
    o.data.align_x = "LEFT"; text_range.follow(o); fx.set_param(o, i, text_path.SPEC["c_inverse"], 1); M = lettres(o); ok("inverser : depuis l'autre bout, dessous", M[0][0] > 1.7 and M[-1][0] < M[0][0] and all(.6 < q[1] < 1 for q in M) and abs(abs(M[0][2]) - math.pi) < 1e-3, R(M)); fx.set_param(o, i, text_path.SPEC["c_inverse"], 0)
    x.location = (0, -1, 0); x.rotation_euler.z = math.pi / 2; M = lettres(o); ok("le trace bouge et tourne : le texte suit", abs(M[0][2] - math.pi / 2) < 1e-3 and M[-1][1] > M[0][1], R(M)); z = o.matrix_world.translation.z; ok("la place dans la pile reste celle du texte", all(abs(q[4] - z) < 1e-4 for q in M), (z, M[0][4]))
    text_suivi.attach(C, o, None); ok("Aucun : le texte redevient droit", R(lettres(o)) == R(avant) if FIRST_ON(o) else not any(m.name.startswith("AK") for m in o.modifiers), [m.name for m in o.modifiers])
def FIRST_ON(o): return text_range.FIRST in o.modifiers
def coin():
    o = texte("ABCDEFGH"); x = forme([(-1.5, 0), (0, 0), (0, 1.2)]); i = pris(o, x); L = lettres(o); ok("un angle vif : les lettres tournent apres", abs(L[0][2]) < 1e-3 and abs(L[-1][2] - math.pi / 2) < 1e-3, R(L)); fx.set_param(o, i, text_path.SPEC["c_perp"], 0); M = lettres(o); ok("pas perpendiculaire : lettres droites, meme chemin", all(abs(q[2]) < 1e-4 for q in M) and M[-1][1] > .3, R(M))
    fx.set_param(o, i, text_path.SPEC["c_perp"], 1); fx.set_param(o, i, text_path.SPEC["c_debut"], 200); M = lettres(o); ok("au-dela du bout : tout droit", M[-1][1] > 2 and all(b[1] > a[1] for a, b in zip(M[-4:], M[-3:])) and abs(M[-1][0] - M[-2][0]) < .1, R(M))
def rond():
    for h in (True, False):
        compo(480, 270); o = texte("ABCDEFGHIJ", taille=.3); x = cercle(1, h); i = pris(o, x, c_inverse=0 if h else 1); L = lettres(o); d = [math.hypot(q[0], q[1]) for q in L]; tour = sum(((math.atan2(b[1], b[0]) - math.atan2(a[1], a[0]) + math.pi) % (2 * math.pi)) - math.pi for a, b in zip(L, L[1:]))
        ok(f"cercle {'horaire : dehors' if h else 'antihoraire, inverse : dedans'}", (min(d) > 1 if h else max(d) < 1) and (tour < 0) == h and abs(L[0][0]) < .25 and abs(L[0][1]) > .8, (round(tour, 2), R(L)[:2], [round(v, 2) for v in d][:3])); L1 = R(L) if h else L1
    compo(480, 270); o = texte("ABCDEFGHIJ", taille=.3); x = cercle(1, False); i = pris(o, x); K = lettres(o); ok("cercle dessine a l'envers : dehors aussi, meme depart", R(K)[1:] == L1[1:] or max(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(K, L1)) < .01, (R(K)[:2], L1[:2])); fx.set_param(o, i, text_path.SPEC["c_inverse"], 1); L = lettres(o)
    n = 2 * math.pi * 100; fx.set_param(o, i, text_path.SPEC["c_debut"], n); M = lettres(o); ok("un tour complet revient au depart", max(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(L, M)) < .02, R(M)[:2]); fx.set_param(o, i, text_path.SPEC["c_debut"], -100); M = lettres(o); e = [math.remainder(b[2] - a[2], 2 * math.pi) for a, b in zip(L, M)]; ok("marge negative sur un trace ferme : recule de 100 px, soit 1 radian", all(abs(v + 1) < .004 for v in e), [round(v, 3) for v in e])
def stylee():
    """Une grande lettre au milieu : les suivantes reculent d'autant le long du tracé, toutes au même écart du cercle"""
    from bl_ext.user_default.nemo_kit import lettres as Y
    o = texte("ABCDEFGHIJ", taille=.3); x = cercle(1); pris(o, x); L = lettres(o); Y.dress(o, (2,), size=200, color=(1, 0, 0)); fx.rebuild(o); M = lettres(o); ang = lambda q: math.atan2(q[0], q[1])
    ok("styles sur un tracé : avant la grande lettre rien ne bouge, après tout recule du même pas", len(M) == 10 and all(abs(ang(M[i]) - ang(L[i])) < .02 for i in (0, 1)) and M[2][3] > 1.8 * L[2][3] * .9 and (d := [math.remainder(ang(M[i]) - ang(L[i]), 2 * math.pi) for i in range(3, 10)]) and min(d) > .1 and max(d) - min(d) < .03, ([round(ang(b) - ang(a), 3) for a, b in zip(L, M)], R(M)[:4]))
    ok("et chacune reste posée dessus", all(abs(math.hypot(*M[i][:2]) - math.hypot(*L[i][:2])) < .02 for i in range(10) if i != 2), [round(math.hypot(*q[:2]), 3) for q in M]); rendu("tr_stylee")
def trous():
    o = texte("ABCDEFGHIJ", taille=.3); x = cercle(1); pris(o, x); L = R(lettres(o)); s = x.data.splines.new("BEZIER"); s.bezier_points.add(2); s.use_cyclic_u, s.resolution_u = True, 24
    for p, q in zip(s.bezier_points, ((-.3, -.3), (.3, -.3), (0, .3))): p.handle_left_type = p.handle_right_type = "FREE"; p.co = p.handle_left = p.handle_right = (*q, 0)
    x.data.update_tag(); C.view_layer.update(); text_suivi._tick(sc); ok("forme a deux traces : seul le premier sert", R(lettres(o)) == L, R(lettres(o))[:2]); A.add_layer(kind="RECT"); r = C.object; pris(o, r); M = lettres(o); P = [p.co for p in r.data.splines[0].bezier_points]; ok("rectangle de l'outil", all(min(abs(abs(q[0]) - abs(P[0].x)), abs(abs(q[1]) - abs(P[0].y))) < .3 for q in M) and all(min(abs(math.remainder(q[2], math.pi / 2)), 9) < .02 for q in M[1:4]), R(M)[:4])
def anime():
    o = texte(); x = forme([(-2, 0), (2, 0)]); i = pris(o, x)
    for f, y in ((0, 0), (20, 2)):
        x.data.splines[0].bezier_points[1].co.y = y
        for a in ("co", "handle_left", "handle_right"): x.data.splines[0].bezier_points[1].keyframe_insert(a, frame=f) if a == "co" else None
    p = fx.path(i, "c_debut"); o[fx.prop(i, "c_debut")] = 0.0; o.keyframe_insert(p, frame=0); o[fx.prop(i, "c_debut")] = 100.0; o.keyframe_insert(p, frame=20); sc.frame_set(0); a = lettres(o); sc.frame_set(20); b = lettres(o); ok("trace anime par des cles : le texte suit", abs(a[0][2]) < 1e-3 and b[-1][2] > .2, (R(a)[-1], R(b)[-1])); ok("marge animee", b[0][0] - a[0][0] > .7, (a[0][0], b[0][0])); u, v = rendu("anime_0", 0), rendu("anime_20", 20); ok("au rendu aussi", sum(u(x_, y_) != v(x_, y_) for x_ in range(0, 480, 6) for y_ in range(0, 270, 6)) > 30)
    ok("la marge a sa ligne dans la timeline", p in fx_pile.paths(o) and fx_pile.label(o, p) == "Première marge", fx_pile.paths(o)); expr_commandes.put(o, p, "time * 100"); sc.frame_set(25); c = lettres(o); ok("une expression sur la marge", abs(c[0][0] - a[0][0]) > .5, R(c)[0])
def animateurs():
    o = texte(); x = forme([(0, -1.2), (0, 1.2)]); pris(o, x); L = lettres(o); i = fx.add(C, o, "texte"); text_prets.set_use(o, i, ["t_y"]); fx.set_param(o, i, text_range.SPEC["t_y"], -50.0); fx.rebuild(o); M = lettres(o); ok("animateur Position Y : s'eloigne du trace", all(abs(b[0] - a[0] + .5) < .01 and abs(a[1] - b[1]) < .01 for a, b in zip(L, M)), (R(L)[:2], R(M)[:2]))
    text_prets.set_use(o, i, ["t_rot"]); fx.set_param(o, i, text_range.SPEC["t_rot"], 180.0); fx.rebuild(o); M = lettres(o); ok("animateur Rotation : chaque lettre sur elle-meme, a sa place", all(math.hypot(a[0] - b[0], a[1] - b[1]) < .02 for a, b in zip(L, M)), (R(L)[-1], R(M)[-1])); fx.set_param(o, i, text_range.SPEC["t_rot"], 0.0)
    text_prets.set_use(o, i, ["t_approche"]); fx.set_param(o, i, text_range.SPEC["t_approche"], 20.0); fx.rebuild(o); M = lettres(o); ok("animateur Approche : le long du trace", all(abs(a[0] - b[0]) < .01 for a, b in zip(L, M)) and abs((M[-1][1] - M[0][1]) - (L[-1][1] - L[0][1]) - .2 * 6) < .02, (R(L)[-1], R(M)[-1]))
    text_prets.set_use(o, i, ["t_opacite"]); fx.set_param(o, i, text_range.SPEC["t_opacite"], 0.0); fx.set_param(o, i, text_range.SPEC["t_debut"], 50.0); fx.rebuild(o); f = rendu("anim_op", 0); K = [f(int(240 + q[0] * 100), int(135 + q[1] * 100)) for q in L]; bas = max(f(x_, y_)[0] for x_ in range(190, 240, 2) for y_ in range(15, 70, 2)); haut = max(f(x_, y_)[0] for x_ in range(190, 240, 2) for y_ in range(185, 260, 2)); ok("animateur Opacite, lettre par lettre", bas > 200 and haut < 30, (bas, haut))
def mots():
    o = texte("un deux\ntrois"); x = forme([(-2, 0), (2, 0)]); i = pris(o, x, c_force=1); L = lettres(o); ok("deux lignes : la seconde sous la premiere", len(L) == 11 and L[-1][1] < L[0][1] - .2 and abs(L[-1][0] + L[-1][3] / 2 - 2) < .08, R(L)); o.data.body = "retape"; text_range.follow(o); ok("retaper le texte", len(lettres(o)) == 6)
def masque():
    from bl_ext.user_default.nemo_kit import tools, mattes, footage
    class Op: report = staticmethod(lambda *a: None)
    I = bpy.data.images.new("Bleu", 64, 64); I.pixels = [0, 0, 1, 1] * 4096; I.filepath_raw = OUT + "/bleu.png"; I.file_format = "PNG"; I.save(); w = footage.add_image(C, OUT + "/bleu.png"); w.name = "Bleu"; w.scale = (6, 6, 1); x = cercle(); tools.cut(Op, C, w, x); assert x.name.startswith(w.name + " – "), x.name; o = texte(); C.view_layer.objects.active = o; r = A.text_path(to=x.name); ok("un masque sert de trace, depuis le panneau", r == {"FINISHED"} and text_path.spec(o)[1] == x and min(math.hypot(q[0], q[1]) for q in lettres(o)) > .95); A.text_path_set(key="c_perp"); f = rendu("masque", 0); ok("le masque coupe toujours le solide, et le texte se lit au bord", f(240, 135)[2] > 150 and f(5, 5)[2] < 30 and max(f(240 + int(108 * math.cos(t / 40)), 135 + int(108 * math.sin(t / 40)))[0] for t in range(252)) > 150, (f(240, 135), f(5, 5))); ok("case Perpendiculaire", o[fx.prop(text_path.mine(o)[0], "c_perp")] == 0.0); e = [k for k, *_ in text_path._shapes(None, C)]; ok("la liste montre le masque", x.name in e and o.name not in e, e)
def cadre():
    o = texte(); x = forme([(-2, 1), (2, 1)]); pris(o, x); C.view_layer.update(); B = [o.matrix_world @ v for v in cadres.box(o)]; L = lettres(o); ok("cadre de selection autour des lettres posees", abs(min(v.x for v in B) + 1.98) < .06 and 1 <= min(v.y for v in B) + .02 < 1.1, [tuple(round(c, 2) for c in v) for v in B][::7])
def effets():
    o = texte(); x = cercle(); pris(o, x); a = rendu("ef_a", 0); i = fx.add(C, o, "stroke"); b = rendu("ef_b", 0); ok("les autres effets marchent dessus (contour)", sum(a(x_, y_) != b(x_, y_) for x_ in range(0, 480, 4) for y_ in range(0, 270, 4)) > 20); y = cercle(.5, nom="Autre"); y.location.x = 1.5; pris(o, y); ok("changer de trace", max(q[0] for q in lettres(o)) > 1.7 and min(q[0] for q in lettres(o)) > .6, R(lettres(o))[:2]); bpy.data.objects.remove(y, do_unlink=True); C.view_layer.update(); text_suivi._tick(sc); ok("trace supprime : le texte redevient droit", text_path.spec(o) is None and text_path.NAME not in o.modifiers)
def garde():
    o = texte(); o.name = "T"; x = cercle(); pris(o, x, c_debut=40); L = R(lettres(o)); T.pick(C, [o, x]); A.duplicate(); D = [q for q in sc.objects if q.select_get()]; o2, x2 = next(q for q in D if q.type == "FONT"), next(q for q in D if q.type == "CURVE"); ok("dupliquer texte et trace ensemble", R(lettres(o2)) == L, text_path.spec(o2)[1].name); x2.data.splines[0].bezier_points[0].co.y = 2; ok("la copie du trace ne touche pas l'original", R(lettres(o)) == L)
    p = OUT + "/texte_trace.blend"; bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); q = bpy.data.objects["T"]; ok("projet relu : meme pose", R(lettres2(q)) == L, R(lettres2(q))[:2])
def lettres2(o):
    global C
    C = bpy.context; return lettres(o)
for f in (droit, coin, rond, stylee, trous, anime, animateurs, mots, masque, cadre, effets, garde): essai(f)
