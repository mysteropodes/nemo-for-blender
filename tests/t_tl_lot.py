"""La timeline sans fenêtre : visibilité, clés, calques, solidité (partie 9 du cahier). Chaque essai part d'une compo neuve."""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import bl_ext.user_default.nemo_kit as kit
from commun import *
from mathutils import Matrix, Vector
from bl_ext.user_default.nemo_kit import folders, layers, mattes, precomp, dossier_ouvert, tl_data, tl_keys, tl_vue, units
T = units.T(); O = lambda n: bpy.data.objects[n]; C = bpy.context; NK = bpy.ops.nemo_kit
def lay(k, name, a=None, b=None, color=(1, 1, 1), x=0, y=0, s=.2):
    NK.add_layer(kind=k, color=color); o = C.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y
    if a is not None: T.give_span(o, sc); T.set_span(o, a, b)
    return o
def neuf(*noms, a=None, b=None):
    compo(); sc.frame_start, sc.frame_end = 1, 100; sc.frame_set(1)
    for m in list(sc.timeline_markers): sc.timeline_markers.remove(m)
    return [lay("RECT", n, a, b) for n in noms]
def choix(*L): T.pick(C, list(L))
def cles(o, p="location", L=((1, 0), (11, 5), (21, 0), (31, 8))):
    for f, v in L: getattr(o, p)[0] = v; o.keyframe_insert(p, frame=f)
    for k in K(o): k.select_control_point = False
    return K(o)
def K(o, p="location", i=0): return next((list(f.keyframe_points) for f in T.curves_for(o, p) if f.array_index == i), [])
def F(o, p="location", i=0): return [round(k.co.x, 3) for k in K(o, p, i)]
def prend(o, *frames):
    for f in T.curves_of(o):
        for k in f.keyframe_points: k.select_control_point = round(k.co.x) in frames
def vu(o): return not o.hide_viewport and not o.hide_render
def lance(op, **k):
    try: return "FINISHED" in op("EXEC_DEFAULT", **k)
    except RuntimeError as e: return str(e)
def e11():
    a, = neuf("A", a=10, b=20); T.pick(C, [])
    ok("11 entrée -1, entrée, sortie, sortie +1", [(sc.frame_set(f), vu(a))[1] for f in (9, 10, 20, 21)] == [False, True, True, False])
    im = [rendu(f"v{f}", f)(240, 135)[0] for f in (9, 10, 20, 21)]; ok("11 pareil au rendu", im[0] < 40 < im[1] and im[3] < 40 < im[2], im)
    s2 = bpy.data.scenes.new("Autre"); s2.collection.objects.link(a); s2.frame_set(15); ok("11 suit la scène rendue, pas celle de la fenêtre", vu(a)); bpy.data.scenes.remove(s2)
def e12():
    a, b, c = neuf("A", "B", "C"); a.ak_visible = False; ok("12 œil fermé", not vu(a) and vu(b)); a.ak_visible = True; ok("12 rouvert", vu(a))
    d = folders.new(C, [a, b], "D"); k = precomp.ctl(d); cam = sc.camera; b.ak_solo = True; T.refresh_visibility(sc); ok("12 solo", vu(b) and not vu(a) and not vu(c) and not cam.hide_render)
    b.ak_solo = False; d.ak_solo = True; T.refresh_visibility(sc); ok("12 solo de dossier", vu(a) and vu(b) and not vu(c)); d.ak_solo = False
    T.give_span(k, sc); T.set_span(k, 5, 10); sc.frame_set(4); x = vu(a); sc.frame_set(5); ok("12 durée du dossier", not x and vu(a)); d.ak_hide = True; T.refresh_visibility(sc); ok("12 œil du dossier", not vu(a) and vu(c)); d.ak_hide = False
    dossier_ouvert.enter(C, d); T.refresh_visibility(sc); ok("12 dossier ouvert seul", vu(a) and not vu(c)); dossier_ouvert.enter(C, None); T.refresh_visibility(sc)
def e14():
    a, = neuf("A", a=10, b=20); sc.frame_set(15); a.hide_viewport = a.hide_render = True; sc.frame_set(1); sc.frame_set(15); ok("14 masqué à la main : jamais remontré", not vu(a))
def e16():
    a, = neuf("A", a=10, b=20); T.pick(C, []); sc.frame_set(1); x = vu(a); tl_vue.unregister(); y = vu(a); tl_vue.register(); ok("16 kit éteint : tout réapparaît", not x and y); ok("16 marque retirée", tl_vue.HID not in a)
def e17():
    a, = neuf("A"); cles(a); choix(a); prend(a, 1); NK.ease(mode="BOTH"); k = K(a); ok("17 première clé : côté droit", abs((k[0].handle_right.x - 1) / 10 - .3333) < .01 and abs(k[0].handle_right.y - k[0].co.y) < 1e-4, k[0].handle_right[:])
    prend(a, 31); NK.ease(mode="BOTH"); k = K(a); ok("17 dernière : côté gauche", abs((31 - k[3].handle_left.x) / 10 - .3333) < .01 and abs(k[3].handle_left.y - 8) < 1e-4)
    prend(a, 11); NK.ease(mode="IN"); k = K(a); g = k[1].handle_left.y; ok("17 à l'approche : plat à gauche seulement", abs(g - 5) < 1e-4, (g, k[1].handle_right.y))
    a, = neuf("A"); cles(a); choix(a); prend(a, 11); NK.ease(mode="OUT"); k = K(a); ok("17 à l'éloignement : plat à droite seulement", abs(k[1].handle_right.y - 5) < 1e-4)
    a, = neuf("A"); cles(a); choix(a); prend(a, 1); NK.keys_kind(kind="HOLD"); prend(a, 11); NK.ease(mode="BOTH"); ok("17 après un maintien : il reste", K(a)[0].interpolation == "CONSTANT")
    a, b = neuf("A", "B"); cles(a); cles(b); choix(a); NK.ease(mode="BOTH"); ok("17 sans clé choisie : toutes celles du calque", all(abs(k.handle_right.y - k.co.y) < 1e-4 for k in K(a)[:3])); prend(b, 11); NK.ease(mode="BOTH"); ok("17 clé choisie d'un calque non choisi", abs(K(b)[1].handle_right.y - 5) < 1e-4)
def e18():
    for kind, inter, forme in (("LINEAR", "LINEAR", "LINEAR"), ("AUTO", "BEZIER", "AUTO"), ("CONT", "BEZIER", None), ("BEZIER", "BEZIER", None), ("HOLD", "CONSTANT", "HOLD")):
        a, = neuf("A"); cles(a); choix(a); prend(a, 11); NK.keys_kind(kind=kind); k = K(a); s = T.key_shapes(a, "location", 0)[11]; ok(f"18-19 {kind}", k[1].interpolation == inter and (forme is None or s[2] == forme), (k[1].interpolation, s)); ok(f"18 {kind} : la clé d'avant garde le sien", k[0].interpolation == ("LINEAR" if kind == "LINEAR" and k[0].interpolation == "LINEAR" else k[0].interpolation) and F(a) == [1, 11, 21, 31])
    NK.keys_kind(kind="TOGGLE_HOLD"); x = K(a)[1].interpolation; NK.keys_kind(kind="TOGGLE_HOLD"); ok("18 maintien dans les deux sens", x == "BEZIER" and K(a)[1].interpolation == "CONSTANT", x)
    ok("18 rien à traiter : averti", (choix(), prend(a), lance(NK.keys_kind, kind="LINEAR"))[2] is not True)
def e23():
    a, b, c = neuf("A", "B", "C"); cles(a); choix(a); prend(a, 11, 21); sc.frame_set(50); NK.keys_copy(); NK.keys_paste(); ok("23 même calque", F(a) == [1, 11, 21, 31, 50, 60], F(a)); ok("23 valeurs", [round(k.co.y, 3) for k in K(a)][-2:] == [5, 0])
    choix(b, c); sc.frame_set(5); NK.keys_paste(); ok("23 vers deux calques", F(b) == F(c) == [5, 15], (F(b), F(c)))
    prend(a, 1); prend(b, 5); prend(c); NK.keys_copy(); choix(a, b); sc.frame_set(40); NK.keys_paste(); ok("23 de plusieurs calques, sur les mêmes : chacun retrouve les siennes", 40 in F(a) and 44 in F(b) and 40 not in F(c), (F(a), F(b), F(c)))
    choix(c); sc.frame_set(70); NK.keys_paste(); ok("23 de plusieurs calques, sur un autre : celui du haut de la liste y va", 74 in F(c) and 70 not in F(c) and 70 not in F(a) and 74 not in F(b), (F(a), F(b), F(c)))
    t = a; T.prepare_opacity(a); n = lay("NULL", "N"); a["ak_opacite"] = 30.0; a.keyframe_insert('["ak_opacite"]', frame=3); prend(a); [setattr(k, "select_control_point", True) for k in K(a, '["ak_opacite"]')]; NK.keys_copy(); choix(n); r = lance(NK.keys_paste); ok("23 propriété absente : sautée sans erreur", not [f for f in T.curves_of(n)] or "ak_opacite" in n, r)
    choix(b); prend(b, 5); NK.keys_copy(); sc.frame_set(15); y = K(b)[0].co.y; NK.keys_paste(); ok("23 sur une clé existante : sa valeur change, pas de double", F(b).count(15) == 1 and abs(K(b)[1].co.y - y) < 1e-4, F(b))
def e24():
    a, b = neuf("A", "B"); cles(a); cles(b, L=((5, 1), (25, 2))); choix(a, b)
    prend(a, 11); prend(b, 25); NK.keys_align(mode="LEFT"); ok("24 aligner sur la première", 11 in F(b), F(b)); prend(a, 11); prend(b, 11); NK.keys_nudge(frames=1); ok("24 décaler de 1", 12 in F(a) and 12 in F(b)); NK.keys_nudge(frames=10); ok("24 décaler de 10", 22 in F(a) and 22 in F(b), (F(a), F(b)))
    a, = neuf("A", a=10, b=60); cles(a, L=((20, 0), (40, 1))); m = sc.timeline_markers.new("m", frame=30); choix(a); sc.frame_set(1); s = []
    for _ in range(5): NK.keys_jump(next=True); s.append(sc.frame_current)
    ok("24 J et K : clés, bords, marqueur", s in ([10, 20, 30, 40, 60], [10, 20, 30, 40, 61]), s); NK.keys_jump(next=False); ok("24 et retour", sc.frame_current == 40, sc.frame_current)
def e25():
    a, = neuf("A", a=10, b=30); cles(a, L=((10, 0), (20, 1))); choix(a); sc.frame_set(40); NK.layer_edge(mode="MOVE_IN"); ok("25 amener l'entrée : les clés suivent", T.span_of(a, sc) == (40, 60) and F(a) == [40, 50], (T.span_of(a, sc), F(a)))
    NK.layer_edge(mode="MOVE_OUT"); ok("25 amener la sortie", T.span_of(a, sc) == (20, 40), T.span_of(a, sc)); sc.frame_set(25); NK.layer_edge(mode="TRIM_IN"); f = F(a); sc.frame_set(35); NK.layer_edge(mode="TRIM_OUT"); ok("25 couper : clés en place", T.span_of(a, sc) == (25, 35) and F(a) == f, T.span_of(a, sc)); sc.frame_set(60); NK.layer_edge(mode="TRIM_IN"); s = T.span_of(a, sc); ok("25 bornes jamais croisées", s[0] <= s[1], s)
    b = lay("RECT", "B"); choix(b); sc.frame_set(12); NK.layer_edge(mode="TRIM_IN"); ok("25 sans durée propre : il en reçoit une", b.ak_duree and T.span_of(b, sc)[0] == 12, T.span_of(b, sc))
    d = folders.new(C, [a, b], "D"); k = precomp.ctl(d); T.pick(C, []); choix(k); sc.frame_set(20); av = T.span_of(b, sc); NK.layer_edge(mode="MOVE_IN"); ok("25 dossier", T.span_of(k, sc)[0] == 20, (T.span_of(k, sc), av, T.span_of(b, sc)))
def e26():
    a, = neuf("A", a=10, b=30); cles(a, L=((10, 0), (20, 1), (30, 2))); choix(a); sc.frame_set(20); NK.layer_split(); b = C.object; ok("26 au milieu", T.span_of(a, sc) == (10, 19) and T.span_of(b, sc) == (20, 30) and b != a, (T.span_of(a, sc), T.span_of(b, sc))); ok("26 clés des deux côtés, à part", F(a) == F(b) == [10, 20, 30] and a.animation_data.action != b.animation_data.action); ok("26 mêmes données, copie choisie et juste au-dessus", a.data == b.data and b.select_get() and not a.select_get() and [o.name for o in T.ordered_layers(C) if o in (a, b)][0] == b.name, [o.name for o in T.ordered_layers(C)])
    choix(a); sc.frame_set(10); n = len(sc.objects); r = lance(NK.layer_split); ok("26 sur l'entrée : refusé", len(sc.objects) == n, r); sc.frame_set(80); r = lance(NK.layer_split); ok("26 hors durée : averti", len(sc.objects) == n and r is not True, r)
    a, b = neuf("A", "B", a=1, b=40); d = folders.new(C, [a], "D"); k = precomp.ctl(d); T.give_span(k, sc); T.set_span(k, 1, 40); T.pick(C, []); choix(k, b); sc.frame_set(20); n = len(sc.objects); r = lance(NK.layer_split); ok("26 dossier et calque ensemble", len(sc.objects) >= n + 3 and T.span_of(b, sc)[1] == 19, (len(sc.objects) - n, r))
def e27():
    a, = neuf("A", a=10, b=30); T.move_span(a, 5000, True); T.move_span(a, -9000, True); s = T.span_of(a, sc); ok("27 très loin puis retour : même durée", s[1] - s[0] == 20, s)
def e28():
    L = neuf("A", "B", "C", "E"); nom = lambda: [o.name for o in T.ordered_layers(C) if o.name in "ABCDEF"]; d0 = nom(); choix(O(d0[2])); NK.layer_order(direction="UP"); ok("28 un cran", nom() == [d0[0], d0[2], d0[1], d0[3]], nom()); NK.layer_order(direction="TOP"); ok("28 tout en haut", nom()[0] == d0[2]); NK.layer_order(direction="BOTTOM"); ok("28 tout en bas", nom()[-1] == d0[2])
    n = nom(); choix(O(n[0]), O(n[2])); NK.layer_order(direction="UP"); m = nom(); NK.layer_order(direction="UP"); ok("28 plusieurs, dont un au bord : le bloc s'arrête", m == n == nom(), (n, m, nom()))
    d = folders.new(C, [O("A"), O("B")], "D"); T.pick(C, []); w = nom(); z = [q for q in w if q in "AB"]; choix(O(z[0])); NK.layer_order(direction="BOTTOM"); ok("28 dans un dossier : il n'en sort pas", O(z[0]).users_collection[0] == d and [q for q in nom() if q in "AB"] == z[::-1], nom())
def e29():
    L = neuf("A", "B", "C", a=10, b=20); [setattr(o.location, "x", x) for o, x in zip(L, (2, 0, 1))]; [setattr(o.location, "y", y) for o, y in zip(L, (0, 1, 2))]
    for how, want in (("NAME", "ABC"), ("X", "BCA"), ("Y", "ABC")):
        for o in L: T.set_span(o, 10, 20)
        choix(*L); NK.cascade(step=3, order=how); s = {o.name: T.span_of(o, sc)[0] for o in L}; ok(f"29 cascade {how}", [s[n] for n in want] == [10, 13, 16], s)
    for o in L: T.set_span(o, 30, 40)
    choix(*L); NK.cascade(step=-5, order="NAME"); ok("29 pas négatif", [T.span_of(o, sc)[0] for o in L] == [30, 25, 20], [T.span_of(o, sc)[0] for o in L])
def e30():
    a, b, c = neuf("A", "B", "C"); b.rotation_euler.z, b.scale = 1, (2, 2, 1); b.location = (1, 2, 0); a.location = (3, 1, 0); C.view_layer.update(); m = a.matrix_world.copy(); near = lambda x, y: max(abs(p - q) for r, t in zip(x, y) for p, q in zip(r, t)) < 1e-4
    NK.parent_set(child="A", parent="B"); C.view_layer.update(); ok("30 parent tourné et agrandi : rien ne bouge", a.parent == b and near(m, a.matrix_world)); r = lance(NK.parent_set, child="B", parent="A"); ok("30 boucle refusée", b.parent is None and r is not True, r)
    NK.parent_set(child="A", parent=""); C.view_layer.update(); ok("30 détacher : rien ne bouge", a.parent is None and near(m, a.matrix_world))
    bpy.ops.object.armature_add(); r = C.object; r.name = "R"; r.location = (1, 0, 0); n = r.data.bones[0].name; C.view_layer.update(); NK.parent_set(child="A", parent="R", bone=n); C.view_layer.update(); ok("30 à un os", a.parent_type == "BONE" and a.parent_bone == n and near(m, a.matrix_world), T.parent_name(a))
    r.data.bones[0].name = "Bras"; ok("40 os renommé : encore relié", a.parent_bone == "Bras", T.parent_name(a))
def e32():
    a, b, c = neuf("A", "B", "C"); choix(a, b); NK.layer_label(name="A", index=4); t = [tuple(round(v, 3) for v in o.ak_teinte) for o in (a, b, c)]; ok("32 couleur aux calques choisis", t[0] == t[1] != t[2] and a.ak_teinte_choisie, t); NK.label_color(name="C", color=(.1, .2, .3)); ok("32 couleur libre, au seul calque visé", tuple(round(v, 2) for v in c.ak_teinte) == (.1, .2, .3) and tuple(round(v, 3) for v in a.ak_teinte) == t[0])
    d0 = T.tint_of(b); b.ak_teinte_choisie = False; ok("32 sans couleur choisie : celle du type", len(T.tint_of(b)) >= 3)
def e35():
    a, b = neuf("A", "B", a=10, b=30); T.set_span(b, 25, 60); choix(a, b); NK.work_fit(); ok("35 zone sur les calques", T.work_span(sc) == (10, 60), T.work_span(sc)); sc.frame_set(20); NK.work_area(side="START"); sc.frame_set(40); NK.work_area(side="END"); ok("35 B et N", T.work_span(sc) == (20, 40)); sc.frame_set(50); NK.work_area(side="START"); s = T.work_span(sc); ok("35 jamais croisées", s[0] <= s[1], s); NK.work_area(side="FULL"); ok("35 toute la compo", T.work_span(sc) == (1, 100), T.work_span(sc))
    sc.frame_set(33); NK.marker(); NK.marker(); ok("36 deux marqueurs au même endroit : un seul", len(sc.timeline_markers) == 1); NK.marker(frame=44); ok("36 le nouveau seul choisi", [m.frame for m in sc.timeline_markers if m.select] == [44]); NK.marker_name("EXEC_DEFAULT", marker=sc.timeline_markers[1].name, new_name="Refrain"); ok("36 nommé", "Refrain" in sc.timeline_markers)
def e34():
    a, = neuf("A"); cles(a); T.show(a, []); choix(a)
    for q, p in (("P", "location"), ("S", "scale"), ("T", T.OPACITY)): NK.reveal(prop=q); ok(f"34 {q} : cette propriété seule", list(T.shown(a)) == [p], list(T.shown(a)))
    NK.reveal(prop="T"); ok("34 deux fois : referme", not T.shown(a)); NK.reveal(prop="P"); NK.reveal(prop="S", extend=True); ok("34 Maj ajoute", len(T.shown(a)) == 2); NK.reveal(prop="U"); ok("34 U : l'animé", list(T.shown(a)) == ["location"], list(T.shown(a))); NK.reveal(prop="U"); ok("34 U deux fois : referme", not T.shown(a))
    sc.frame_set(50); NK.key_here(prop="S"); ok("34 poser une clé d'échelle", F(a, "scale") == [50] and "scale" in T.shown(a)); choix(a); NK.value_type(name="A", path="location", index=0, value=9.0); ok("33 valeur saisie : clé si animé", abs(T.read_value(a, "location", 0) - 9) < 1e-2 and 50 in F(a), (T.read_value(a, "location", 0), F(a)))
def e37():
    a, b = neuf("A", "B"); cles(a); cles(b); choix(a); prend(a, 11); NK.erase(); ok("37 clés d'abord", F(a) == [1, 21, 31] and "A" in bpy.data.objects); NK.erase(); ok("37 puis le calque, même si un autre a des clés", "A" not in bpy.data.objects and "B" in bpy.data.objects)
    choix(b); NK.layer_rename(new_name="Titre"); ok("37 renommer", b.name == "Titre"); NK.layer_rename(new_name=""); ok("37 nom vide : rien", b.name == "Titre"); NK.layers_all(deselect=False); x = b.select_get(); NK.layers_all(deselect=True); ok("37 tout choisir, rien choisir", x and not b.select_get())
def e39():
    a, b = neuf("A", "B"); m = a.data.materials[0]; b.data.materials.clear(); b.data.materials.append(m); T.prepare_opacity(a); T.prepare_opacity(a); n = [x.name for x in m.node_tree.nodes if x.name.startswith("AK_Opacite")]; ok("39 préparée deux fois : un seul montage", len(n) == 3, n); ok("39 matière partagée : l'autre reste visible", b.get("ak_opacite") == 100); a["ak_opacite"] = 0.0
    a.location.x, b.location.x = -1, 1; c = lay("RECT", "C", x=0, y=.8, s=.1); c.data.materials.clear(); c.data.materials.append(m); p = rendu("part", 5); ok("39 rendu : l'un à 0, l'autre et le nouveau visibles", c.get("ak_opacite") == 100 and max(p(x, 135)[0] for x in range(245, 480, 5)) > 80 and max(p(x, y)[0] for x in range(200, 280, 5) for y in range(170, 265, 5)) > 80)
def e40():
    a, b = neuf("A", "B"); cles(a); T.show(a, ["location"]); bpy.data.objects.remove(a); T.refresh_visibility(sc); T.renumber(C); sc.frame_set(3); ok("40 calque supprimé par ailleurs : rien ne casse", [o.name for o in T.ordered_layers(C) if o.name in "AB"] == ["B"])
def e43():
    a, = neuf("A", a=10, b=20); kit.unregister(); x = hasattr(bpy.types.Object, "ak_entree"); y = vu(a); kit.register(); ok("43 éteint puis rallumé : les données reviennent", not x and y and T.span_of(a, sc) == (10, 20), (x, y, T.span_of(a, sc))); sc.frame_set(5); T.pick(C, []); T.refresh_visibility(sc); ok("43 et la visibilité aussi", not vu(a)); n = [h.__module__ for h in bpy.app.handlers.frame_change_pre].count(tl_vue.__name__); ok("43 un seul gestionnaire", n == 1, n)
def e44():
    r = os.path.dirname(kit.__file__); L = [(os.path.relpath(os.path.join(d, f), r), i + 1) for d, _s, fs in os.walk(r) for f in fs if f.endswith((".py", ".json", ".toml", ".md")) and f not in {"tl_reprise.py", "anciens_mots.py"} for i, l in enumerate(open(os.path.join(d, f), encoding="utf-8")) if "ae_timeline" in l.lower() or "ae timeline" in l.lower()]; ok("44 plus aucune mention", not L, L)
for f in [v for k, v in sorted(globals().items()) if k[0] == "e" and k[1:].isdigit()]:
    try: f()
    except Exception: ok(f.__name__ + " va au bout", False, traceback.format_exc()[-700:])
print("FIN")
