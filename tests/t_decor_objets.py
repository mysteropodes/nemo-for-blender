"""Sans fenêtre : les objets d'une scène 3D dans la timeline de la compo. Leurs lignes, leurs propriétés, leurs clés, et ce que la timeline ne doit jamais toucher."""
import os
exec(open(os.path.join(os.environ["AK_TESTS"], "commun.py")).read())
from bl_ext.user_default.nemo_kit import chrono, comp, decor, decor_marques, decor_objets as R, expr_commandes, expr_notes, liens_lus, reperes, tl_data, tl_keys, tl_valeurs
C, D, N, O = bpy.context, bpy.data, bpy.ops.nemo_kit, bpy.data.objects
T = reperes.T
def pose(s, nom, donnee=None, lieu=(0, 0, 0), parent=None, dossier=None):
    o = O.new(nom, donnee); o.location, o.parent = lieu, parent; (dossier or s.collection).objects.link(o); return o
def cle(o, p, f, v): setattr(o, p, v); o.keyframe_insert(p, frame=f)
def monde():
    """Une voiture (un vide) porte sa caisse, qui porte deux roues ; un décor rangé dans un dossier ; une lampe et une caméra"""
    for s in list(D.scenes)[1:]: comp.drop_scene(s)
    for L in (D.objects, D.collections, D.cameras, D.lights, D.meshes, D.materials):
        for x in list(L): L.remove(x)
    s = D.scenes[0]; s.name = "Route"
    for k in list(s.keys()): del s[k]
    cube = D.meshes.new("Cube"); cube.from_pydata([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    v = pose(s, "Voiture"); k = pose(s, "Caisse", cube, (0, 0, 1), v); pose(s, "Roue av", cube, (1, 0, -.5), k); pose(s, "Roue ar", cube, (-1, 0, -.5), k)
    d = D.collections.new("Ville"); s.collection.children.link(d); pose(s, "Tour", cube, (4, 8, 2), None, d); vide = D.collections.new("Rien"); s.collection.children.link(vide)
    l = D.lights.new("Lampe", "POINT"); l.energy = 500; pose(s, "Lampe", l, (3, -3, 6)); s.camera = pose(s, "Oeil", D.cameras.new("Oeil"), (0, -12, 2)); s.camera.rotation_euler = (1.5, 0, 0)
    cle(v, "location", 0, (-2, 0, 0)); cle(v, "location", 40, (2, 0, 0)); s.frame_start, s.frame_end = 0, 49; s.render.fps = 25
    c = D.scenes.new("Compo"); comp.setup(c, 240, 136, 25, 2, (.02, .02, .02), "2D"); C.window.scene = c; return s, c, decor.poser(c, s)
noms = lambda c, mot="": [(x.name, d) for x, _p, d in R.lignes(c, mot)]
def lignes():
    s, c, k = monde(); L = noms(c)
    ok("tout est replié au départ", L == [("Voiture", 0), ("Lampe", 0), ("Oeil", 0), ("Ville", 0)] or sorted(L) == sorted([("Voiture", 0), ("Lampe", 0), ("Oeil", 0), ("Ville", 0)]), L); ok("un dossier vide ne se montre pas", "Rien" not in dict(L)); ok("et le calque aussi", not T().is_unfolded(k))
    R.deplie(k, O["Voiture"], True); R.deplie(k, O["Caisse"], True); L = noms(c); ok("les enfants sous leur parent, en retrait", {("Caisse", 1), ("Roue av", 2), ("Roue ar", 2)} <= set(L), L); R.deplie(k, D.collections["Ville"], True); ok("ce que range un dossier aussi", ("Tour", 1) in noms(c))
    ok("chercher trouve un objet replié, avec ses parents", [n for n, _d in noms(c, "roue av")] == ["Voiture", "Caisse", "Roue av"], noms(c, "roue av")); ok("et rien quand rien ne porte ce nom", noms(c, "zzz") == [])
    R.deplie(k, O["Caisse"], False); ok("refermé", "Roue av" not in dict(noms(c))); T().unfold(k); ok("le triangle du calque montre ses objets", T().is_unfolded(k) and R.ouvert(c)); decor.enlever(c, k); ok("scène retirée : plus d'objets", noms(c) == [] and not decor_marques.ailleurs(O["Caisse"]))
    comp.drop_scene(s); ok("scène effacée : rien ne casse", R.lignes(c) == [] and R.pris(c) == [])
def proprietes():
    s, c, k = monde(); R.lignes(c); q, l, v = O["Caisse"], O["Lampe"], O["Voiture"]
    ok("Position, Rotation, Échelle", T().base_props(q) == ["location", "rotation_euler", "scale"], T().base_props(q)); ok("une lampe : son intensité", T().base_props(l)[-1] == "data.energy" and tl_valeurs.name_of("data.energy") == "Intensité", T().base_props(l)); ok("une caméra : sa focale", T().base_props(O["Oeil"])[-1] == "data.lens")
    ok("en mètres, comme dans la scène", [t for _i, t in T().value_cells(q, "location")] == ["0,00", "0,00", "1,00"], T().value_cells(q, "location")); q.rotation_euler = (0, 0, .5); R.lignes(c); a = T().value_cells(q, "rotation_euler"); ok("en degrés, dans le sens de la scène", "28,6°" in a[-1][1], a)
    ok("l'intensité s'affiche", T().value_cells(l, "data.energy")[0][1].startswith("500"), T().value_cells(l, "data.energy")); T().write_value(q, "location", 2, 2.5); ok("écrire règle l'objet lui-même", abs(q.location.z - 2.5) < 1e-6, tuple(q.location)); T().write_value(l, "data.energy", None, 750); ok("et l'intensité de la lampe", abs(l.data.energy - 750) < 1e-3, l.data.energy)
    C.window.scene = s; ok("dans sa scène, un objet garde les propriétés d'un calque", not decor_marques.ailleurs(q) and "data.energy" not in T().base_props(l)); C.window.scene = c
def cles():
    s, c, k = monde(); R.lignes(c); q, l, v = O["Caisse"], O["Lampe"], O["Voiture"]; R.ouvre(k, True)
    ok("ce qui était déjà animé se voit", T().animated(v) == ["location"] and T().animated(q) == []); n = R.revele(c); ok("montrer ce qui est animé : la voiture seule", n == 1 and T().shown(v) == ["location"] and not T().shown(q), (n, T().shown(v)))
    c.frame_set(10); T().write_value(q, "rotation_euler", 2, 0); chrono.stopwatch(C, q, "rotation_euler"); tl_data.add_key(q, "rotation_euler", None, c.frame_current); c.frame_set(30); T().write_value(q, "rotation_euler", 2, 90); tl_data.add_key(q, "rotation_euler", None, c.frame_current); F = T().curves_for(q, "rotation_euler"); ok("deux clés posées depuis la compo", F and [p.co.x for p in F[0].keyframe_points] == [10, 30], [[p.co.x for p in f.keyframe_points] for f in F])
    c.frame_set(20); dg = C.evaluated_depsgraph_get(); z = q.evaluated_get(dg).rotation_euler.z; ok("il tourne dans la compo", .2 < z < 1.4, z); C.window.scene = s; s.frame_set(20); ok("et dans sa scène, à la même image", abs(q.rotation_euler.z - z) < 1e-4, (q.rotation_euler.z, z)); C.window.scene = c
    chrono.stopwatch(C, l, "data.energy"); G = T().curves_for(l, "data.energy"); ok("l'intensité s'anime, ses clés dans la lampe", len(G) == 1 and l.data.animation_data and not l.animation_data, G); chrono.stopwatch(C, l, "data.energy"); ok("chronomètre éteint : plus de clés", not T().curves_for(l, "data.energy"))
def choix():
    s, c, k = monde(); R.lignes(c); R.ouvre(k, True); q, v = O["Caisse"], O["Voiture"]; T().pick(C, [k]); T().pick(C, []); R.choisir(c, [q]); ok("choisi depuis la compo, choisi dans sa scène", q.select_get(view_layer=s.view_layers[0]) and R.pris(c) == [q], R.pris(c)); R.choisir(c, [v], True); ok("Maj en ajoute", set(R.pris(c)) == {q, v}); T().pick(C, [k]); ok("un calque choisi passe avant", R.pris(c) == [] and R.choisis(C) == [k])
    T().pick(C, [q]); ok("choisir un objet lâche les calques", R.choisis(C) == [q], R.choisis(C)); N.reveal(prop="P"); T().pick(C, [k]); T().pick(C, []); ok("un calque choisi puis lâché ne ramène pas un vieux choix", R.pris(c) == [], R.pris(c)); T().pick(C, [q]); ok("la touche P montre sa position", T().shown(q) == ["location"], T().shown(q)); T().pick(C, [O["Lampe"]]); N.reveal(prop="T"); ok("la touche T n'invente pas d'opacité à une lampe", "ak_opacite" not in O["Lampe"] and not D.materials); T().pick(C, [q]); N.reveal(prop="T"); ok("et montre celle d'un objet qui se voit", T().shown(q) == [reperes.OPA] and q["ak_opacite"] == 100, T().shown(q))
    k.select_set(True); C.view_layer.objects.active = k; N.reveal(prop="U"); ok("U sur la scène 3D : ce qui est animé", T().shown(v) == ["location"] and not T().shown(q), (T().shown(v), T().shown(q))); T().pick(C, [q]); expr_commandes.put(q, "location", "value"); ok("Alt+clic sur son chronomètre : son expression à lui, et le calque de la scène n'en reçoit pas à sa place", list(expr_notes.recs(q)) == ["location"] and not any("ak_exprs" in o for o in c.objects)); liens_lus.remove(q, "location"); ok("retirée : l'objet n'a plus de pilote", "ak_exprs" not in q and not any(d.data_path == "location" for d in q.animation_data.drivers))
def clics():
    """Les clés cachées ne bougent pas, et seules celles qu'on voit s'effacent"""
    s, c, k = monde(); R.lignes(c); v = O["Voiture"]; cle(v, "scale", 0, (1, 1, 1)); cle(v, "scale", 40, (2, 2, 2)); T().pick(C, []); R.ouvre(k, True); T().show(v, ["location"]); P = R.porteurs(C); ok("un objet déplié porte des clés pour la timeline", v in P and O["Caisse"] not in P)
    F = T().all_curves(P); ok("seulement les courbes de ce qui se voit", {f.data_path for f in F} == {"location"}, {f.data_path for f in F})
    for f in T().curves_of(v):
        for p in f.keyframe_points: p.select_control_point = p.co.x == 40
    tl_keys.drop_keys(C); ok("lâcher les clés visibles", not any(p.select_control_point for f in T().curves_for(v, "location") for p in f.keyframe_points))
def rangement():
    """Un objet au fond de deux dossiers et de deux parents : sa ligne se déplie"""
    s, c, k = monde(); a, b = D.collections.new("Port"), D.collections.new("Quai"); s.collection.children.link(a); a.children.link(b); g = pose(s, "Grue", None, (0, 0, 0), None, b); q = pose(s, "Crochet", D.meshes["Cube"], (0, 0, 3), g, b); R.lignes(c); R.jusqua(c, q); L = noms(c); ok("un objet pris dans l'image : tout ce qui le range s'ouvre", ("Crochet", 3) in L and "Tour" not in dict(L), L)
def oeil():
    s, c, k = monde(); R.lignes(c); v = O["Voiture"]; R.oeil(c, v); ok("l'œil d'un vide cache ce qu'il porte", all(O[n].hide_render for n in ("Voiture", "Caisse", "Roue av")) and not O["Tour"].hide_render); R.oeil(c, v); ok("et le remontre", not any(o.hide_render for o in s.objects)); R.oeil(c, D.collections["Ville"]); ok("l'œil d'un dossier", D.collections["Ville"].hide_render and not O["Tour"].hide_render)
def nombreux():
    import time
    s, c, k = monde(); me = D.meshes["Cube"]
    for i in range(1000): pose(s, f"Pierre {i}", me, (i, 0, 0))
    decor.accorder(c); t = time.perf_counter(); n = len(R.lignes(c)); ms = (time.perf_counter() - t) * 1000; ok("mille objets : la liste reste rapide", n == 1004 and ms < 60, (n, round(ms, 1)))
seul = os.environ.get("PARTIE", "")
for f in (lignes, proprietes, cles, choix, clics, rangement, oeil, nombreux):
    if not seul or f.__name__ in seul.split(","): print("==", f.__name__); f()
