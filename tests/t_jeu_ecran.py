"""Le jeu de dessins, à la souris : la commande, les vignettes, un clic qui montre et qui pose une clé, l'os à suivre et sa réglette, défaire avec Cmd+Z."""
import os, sys, math; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import dossier, folders, footage, jeu, jeu_dessin as D, jeu_os, jeu_ui as U, maille_calque as mc, panes, peek, precomp
ICI = os.path.dirname(os.path.abspath(__file__)); C = bpy.context
def op(nom, *a, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(*a, **k)
    return f
def lay(k, nom, c, x=0, y=0, s=(.3, .3)):
    with vue(): bpy.ops.object.select_all(action="DESELECT"); bpy.ops.nemo_kit.add_layer(kind=k, color=c)
    o = C.view_layer.objects.active; o.name = nom; o.location.x += x; o.location.y += y; o.ak_scale_free = True; o.scale = (*s, 1); return o
def main_(nom, doigts, c=(1, .55, .35)):
    """Une main de quelques formes : une paume, et ses doigts"""
    L = [lay("ELLIPSE", nom + " paume", c, 0, 0, (.16, .28))] + [lay("RECT", f"{nom} doigt {i}", c, -.45 + .3 * i, h, (.04, .2)) for i, h in enumerate(doigts)] 
    return folders.new(C, L, nom)
def monte():
    k = [main_("Ouverte", (.5, .8, .85, .7)), main_("Poing", (.1, .2, .2, .1)), main_("Pointe", (.1, .85, .2, .1)), main_("Paix", (.1, .85, .85, .1)), lay("TEXT", "Stop", (1, .2, .2), s=(.5, .5))]
    c = folders.new(C, k, "Main"); T.refresh_visibility(S()); T.pick(C, [precomp.ctl(c)]); R["c"] = "Main"; R["k"] = precomp.ctl(c).name; R["L"] = [x.name for x in c.all_objects if x.type in jeu.DRAWN and not dossier.is_ctl(x)]
    with vue(): bpy.ops.ed.undo_push(message="main")
K = lambda: O(R["k"]); vus = lambda: sorted(n for n in R["L"] if O(n).visible_get())
etat = lambda: {o.name: (o.hide_viewport, o.hide_render, sorted(o.keys()), len(o.animation_data.drivers) if o.animation_data else 0) for o in S().objects}
def region(): return next((r for a in W().screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI" and peek.panel(r, "AK_PT_jeu")), None)
def place(n):
    """Le milieu de la vignette du dessin n, à l'écran"""
    r = region(); q = peek.panel(r, "AK_PT_jeu"); u = 20 * C.preferences.system.ui_scale; y = q[5] - .5 * u
    for h, L in U._state["rows"]:
        if n in L: return r.x + q[1] + .5 * u + (L.index(n) + .5) * (q[3] - q[1] - u) / len(L), r.y + y - (h - 1) * u / 2
        y -= h * u
def chrono():
    """Le chronomètre du jeu : au début de la ligne sous les vignettes"""
    r = region(); q = peek.panel(r, "AK_PT_jeu"); u = 20 * C.preferences.system.ui_scale; return r.x + q[1] + u, r.y + q[5] - .5 * u - sum(h for h, _L in U._state["rows"]) * u - .65 * u
def voir():
    """Sur un écran de 1080 points, la ligne du chronomètre passe sous le bord du volet : on le fait défiler, comme à la main"""
    r = region(); x, y = chrono()
    R["tours"] = R.get("tours", 0) + 1
    if y > r.y + 20 or R["tours"] > 20: return None
    ev(x, r.y + r.height / 2); ev(x, r.y + r.height / 2, "WHEELDOWNMOUSE", "PRESS"); return ATTENDS
def pose():
    """Un autre calque choisi change la hauteur du volet d'au-dessus : celui du jeu glisse, et sans carte graphique il met du temps à s'arrêter"""
    t, R["ou"] = R.get("ou"), chrono(); return t == R["ou"]
calme = [rien] * 4 + [quand(lambda: not U._state["stale"] and not U._state["todo"], 6, 60), rien, rien]
clique = lambda n, **k: [geste(lambda: presse(*place(n)) if not k else [lambda: clic(*place(n), **k)]), rien, *calme]
va = lambda f: [lambda: S().frame_set(f), rien, rien]
def du(n): m = jeu.noms(K())[n - 1]; return sorted(x for x in R["L"] if x == m or x.startswith(m.replace(" 1", "") + " "))
def bon(n, dit): return lambda: ok(dit, jeu.numero(K()) == n and vus() == du(n), (jeu.numero(K()), vus(), du(n)))
def os_():
    im = footage.add_image(C, ICI + "/maille/cactus.png"); im.name = "Bras"; im.ak_scale_free = True; im.scale = (.3, .3, 1); im.location.x += 3; T.pick(C, [im])
    with vue(): bpy.ops.nemo_kit.maille(do="TRACE")
    w, h = mc.Frame(im).size; x = mc.add_bones(C, im, [(-1, (w / 2, h * .9), (w / 2, h * .5)), (0, (w / 2, h * .5), (w / 2, h * .1))])[1].id_data; b = x.pose.bones[1]; b.name = "Poignet"; R["os"] = x.name
    for f, a in ((0, -60), (40, 60)): b.rotation_euler.z = math.radians(a); b.keyframe_insert("rotation_euler", index=2, frame=f)
    for fc in T.curves_of(x):
        for p in fc.keyframe_points: p.interpolation = "LINEAR"
    folders.settle(S()); T.pick(C, [K()]); R["cle"] = next(q[0] for q in jeu_os.cibles(S(), K()) if q[0].endswith("Poignet"))
def dessine():
    with vue(): bpy.ops.object.select_all(action="DESELECT")
    from bl_ext.user_default.nemo_kit import anim2d, paint
    o = paint.new_layer(C, "Tete"); L = o.data.layers[0]; [L.frames.remove(f) for f in [q.frame_number for q in L.frames]]
    for f, yeux in ((0, (-.5, .5)), (5, (-.1, .8)), (10, (.9,))):
        dr = L.frames.new(f).drawing
        for cx, cy, rx in ((0, 0, 1.6), *((x, .3, .15) for x in yeux)):
            P = [(cx + rx * math.cos(i / 9 * math.pi), cy + rx * math.sin(i / 9 * math.pi)) for i in range(19)]; dr.add_strokes([19]); s = dr.strokes[-1]; s.material_index = 0
            for p, q in zip(s.points, P): p.position, p.radius, p.opacity, p.vertex_color = (*q, 0), .06, 1, (.2, .7, 1, 1)
        dr.set_types(type="POLY", indices=list(range(len(dr.strokes)))); dr.tag_positions_changed()
    anim2d.touch(o)
    if C.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    T.pick(C, [o]); R["g"] = o.name
def pousse():
    with vue(): bpy.ops.ed.undo_push(message="tete")
LL = [esc, rien, monte, rien, rien, lambda: panes.show(C, "Propriétés", "R"), rien, rien, lambda: R.update(avant=etat()), op("jeu", "EXEC_DEFAULT", True, do="MAKE"), rien, *calme, lambda: touche("Z", oskey=True), *[rien] * 6, lambda: ok("Cmd+Z rend le dossier d'avant", etat() == R["avant"], [(k, v, etat().get(k)) for k, v in R["avant"].items() if etat().get(k) != v][:3]),
 lambda: T.pick(C, [K()]), rien, op("jeu", "EXEC_DEFAULT", True, do="MAKE"), rien, *calme,
 lambda: ok("le dossier est un jeu de cinq dessins", jeu.lu(K()) and len(jeu.noms(K())) == 5 and vus() == du(1), jeu.lu(K()) and (jeu.noms(K()), vus())), lambda: ok("cinq vignettes peintes, toutes différentes", len({k for k in U._state["keys"] if k in U._pics}) == 5, len(U._state["keys"])),
 lambda: ok("le volet est à l'écran", region() and U._state["rows"], U._state["rows"]), *[rien] * 4, shot("jeu"),
 *clique(3), bon(3, "un clic sur une vignette montre ce dessin"), lambda: ok("sans clé : le chronomètre est éteint", not T.curves_for(K(), jeu.chemin(K()))), shot("jeu3"),
 *va(0), lambda: T.pick(C, [O("Stop")]), rien, *calme, quand(pose, 6, 60), voir, quand(pose, 6, 60), geste(lambda: presse(*chrono())), rien, *calme, lambda: ok("un dessin choisi : le volet et le chronomètre restent ceux du jeu", len(T.curves_for(K(), jeu.chemin(K()))) == 1 and not T.curves_of(O("Stop")), ([c.data_path for c in T.curves_of(O("Stop"))], "cliqué", R["ou"], "maintenant", chrono(), peek.panel(region(), "AK_PT_jeu"), region().height)), *va(12), *clique(5), *va(24), *clique(2), lambda: ok("chronomètre allumé : une clé franche par clic", [(p.co.x, p.co.y, p.interpolation) for p in T.curves_for(K(), jeu.chemin(K()))[0].keyframe_points] == [(0, 3, "CONSTANT"), (12, 5, "CONSTANT"), (24, 2, "CONSTANT")], [(tuple(p.co), p.interpolation) for p in T.curves_for(K(), jeu.chemin(K()))[0].keyframe_points]),
 lambda: T.pick(C, [K()]), rien, *va(6), bon(3, "image 6"), *va(18), bon(5, "image 18"), *va(30), bon(2, "image 30"), lambda: T.show(K(), [jeu.chemin(K())]), *[rien] * 4, shot("cles"),
 os_, rien, *calme, op("jeu_suivre", "EXEC_DEFAULT", True), lambda: None, *[rien] * 2]
LL[-3] = lambda: op("jeu_suivre", "EXEC_DEFAULT", True, cible=R["cle"])()
LL += [rien, *calme, *va(0), bon(1, "suit l'os : premier dessin"), *va(20), bon(3, "au milieu"), *va(40), bon(5, "dernier"), *va(28), *calme, shot("os"), *clique(1), bon(jeu and 4, "un clic ne change rien quand un os commande"), op("jeu", "EXEC_DEFAULT", True, do="FREE"), rien, *va(18), bon(5, "ne suit plus : ses clés reviennent"),
 lambda: S().frame_set(0), rien, op("jeu", "EXEC_DEFAULT", True, do="UNDO"), *[rien] * 4, lambda: ok("défaire le jeu : tout se voit", len(vus()) == len(R["L"]) and not jeu.lu(K()), len(vus())), lambda: ok("rien n'en reste", {k: v for k, v in etat().items() if k in R["L"]} == {k: v for k, v in R["avant"].items() if k in R["L"]} and [x for x in etat()[R["k"]][2] if x not in R["avant"][R["k"]][2]] == ["ak_fx", "ak_fxn"], [(k, v, etat().get(k)) for k, v in R["avant"].items() if etat().get(k) != v][:3]), shot("defait"),
 dessine, rien, rien, pousse, rien, lambda: R.update(avant=etat()), op("jeu", "EXEC_DEFAULT", True, do="MAKE"), rien, *calme, lambda: ok("un calque dessiné : trois vignettes", len(jeu.noms(O(R["g"]))) == 3 and len({k for k in U._state["keys"] if k in U._pics}) == 3, U._state["keys"]), *clique(3), lambda: ok("un clic change son dessin", jeu.numero(O(R["g"])) == 3), *[rien] * 4, shot("tete"),
 lambda: touche("Z", oskey=True), *[rien] * 5, lambda: ok("Cmd+Z rend le dessin d'avant le clic", jeu.numero(O(R["g"])) == 1, jeu.numero(O(R["g"]))), lambda: touche("Z", oskey=True), *[rien] * 5, lambda: ok("Cmd+Z rend le calque d'avant", not jeu.lu(O(R["g"])) and etat()[R["g"]] == R["avant"][R["g"]], (etat()[R["g"]], R["avant"][R["g"]])), shot("annule"), esc]
deroule(LL, .1)
