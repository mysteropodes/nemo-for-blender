"""Sans fenêtre : une scène 3D montrée dans une compo. L'image est celle que rend la scène elle-même, et ses objets cachent les calques derrière eux."""
import os, json, numpy as np
from mathutils import Vector
exec(open(os.path.join(os.environ["AK_TESTS"], "commun.py")).read())
from bl_ext.user_default.nemo_kit import comp, decor, decor_lumiere, decor_marques, decor_pose, decor_veille, fusion, fusion_ordre
C, D, N, O = bpy.context, bpy.data, bpy.ops.nemo_kit, bpy.data.objects
def matiere(nom, c):
    m = D.materials.new(nom); next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*c, 1); return m
def boite(s, nom, lieu, taille, c):
    import bmesh; me = D.meshes.new(nom); b = bmesh.new(); bmesh.ops.create_cube(b, size=1); b.to_mesh(me); b.free(); me.materials.append(matiere(nom, c)); o = O.new(nom, me); o.location, o.scale = lieu, taille; s.collection.objects.link(o); return o
def lampe(s, nom, sorte, lieu, force):
    l = D.lights.new(nom, sorte); l.energy = force; o = O.new(nom, l); o.location = lieu; o.rotation_euler = (Vector((0, 0, 1)) - Vector(lieu)).to_track_quat("-Z", "Y").to_euler(); s.collection.objects.link(o); return o
def cle(o, p, f, v): setattr(o, p, v); o.keyframe_insert(p, frame=f)
def vide():
    for s in list(D.scenes)[1:]: comp.drop_scene(s)
    for L in (D.objects, D.collections, D.worlds, D.cameras, D.lights, D.meshes, D.materials):
        for x in list(L): L.remove(x)
    s = D.scenes[0]
    for k in list(s.keys()): del s[k]
    return s
def scene3d():
    """Un poteau rouge debout sur un sol, trois lumières, une caméra qui tourne et avance"""
    s = vide(); s.name = "Plateau"; s.render.engine = "BLENDER_EEVEE"; s.eevee.taa_render_samples = 8; s.view_settings.view_transform = "Standard"; r = s.render; r.resolution_x, r.resolution_y, r.resolution_percentage = 240, 136, 100; r.film_transparent = False
    boite(s, "Sol", (0, 0, -.05), (30, 30, .1), (.4, .45, .5)); boite(s, "Poteau", (0, 0, 1), (.5, .5, 2), (.8, .05, .05)); lampe(s, "Cle", "AREA", (-3, -4, 5), 400).data.size = 2; lampe(s, "Point", "POINT", (2, -2, 2), 80); lampe(s, "Soleil", "SUN", (1, -1, 5), .5)
    c = O.new("Oeil", D.cameras.new("Oeil")); s.collection.objects.link(c); s.camera = c; c.data.lens = 40; c.rotation_euler = (1.5, 0, 0)
    for f, x, a in ((0, -.6, -.08), (40, .6, .08)): cle(c, "location", f, (x, -6, 1.2)); cle(c, "rotation_euler", f, (1.5, 0, a))
    w = D.worlds.new("Air"); s.world = w; next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.1, .2, .35, 1); s.frame_start, s.frame_end = 0, 49; r.fps = 25; return s
def compo3d(s, w=240, h=136):
    c = D.scenes.new("Compo"); comp.setup(c, w, h, 25, 2, (.02, .02, .02), "2D"); C.window.scene = c; return c
def px(s, nom, f=20):
    C.window.scene = s; s.frame_set(f); r = s.render; r.image_settings.media_type = "IMAGE"; r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"; r.filepath = os.path.join(OUT, nom + ".png"); bpy.ops.render.render(write_still=True)
    i = D.images.load(r.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(i.size[0] * i.size[1] * 4, np.float32); i.pixels.foreach_get(a); a = a.reshape(i.size[1], i.size[0], 4)[..., :3] * 255; D.images.remove(i); return a
def ecart(a, b):
    d = np.abs(a - b).max(2); return round(float(d.mean()), 3), int((d > 20).sum())
def pareil(nom, s, w=240, h=136, F=(0, 33), tol=12):
    ref = {f: px(s, f"dref{f}", f) for f in F}; c = compo3d(s, w, h); k = decor.poser(c, s); r = {f: ecart(px(c, f"dcompo{f}", f), ref[f]) for f in F}; ok(nom, all(m < 1.5 and n <= tol for m, n in r.values()), r); return c, k
def image():
    s = scene3d(); c, k = pareil("même image que la scène, caméra en mouvement", s)
    ok("pilotes simples : le fichier se lit sans l'extension", all(d.driver.is_simple_expression for x in (k, c.camera, c.camera.data) for d in x.animation_data.drivers), [d.driver.expression for x in (k, c.camera, c.camera.data) for d in x.animation_data.drivers if not d.driver.is_simple_expression])
    ok("les objets sont ceux de la scène, pas des copies", O["Poteau"].name in k.instance_collection.objects and "Poteau.001" not in O); ok("les lumières n'entrent pas dans la compo", not [o for o in c.objects if o.type == "LIGHT"])
    p = k[decor_marques.PROF]; ok("profondeur trouvée : juste derrière le poteau", 6.2 < p < 7.2, p); ok("rien à refaire", not decor.accorder(c)); q = px(s, "dencore", 33); ok("la scène d'origine n'a pas bougé", ecart(q, px(s, "dencore2", 33))[1] == 0 and ecart(q, px(c, "dcompo33b", 33))[1] <= 12)
def objectifs():
    s = scene3d(); s.camera.data.type, s.camera.data.ortho_scale = "ORTHO", 5; pareil("caméra orthographique", s, F=(33,))
    s = scene3d(); d = s.camera.data; d.shift_x, d.shift_y, d.sensor_fit, d.sensor_height = .12, -.08, "VERTICAL", 20; pareil("objectif décalé, capteur vertical", s, F=(33,))
    s = scene3d(); f = s.camera.data.dof; f.use_dof, f.focus_distance, f.aperture_fstop = True, 3, .5; pareil("flou de profondeur", s, F=(33,), tol=40)
    s = scene3d(); s.render.resolution_x, s.render.resolution_y = 136, 240; pareil("format vertical", s, 136, 240, F=(33,))
def ciel():
    s = scene3d(); O["Sol"].hide_render = True; im = D.images.new("Ciel", 32, 16, float_buffer=True); a = np.ones((16, 32, 4), np.float32); a[..., 0] = np.linspace(0, 1, 32); a[..., 1] = np.linspace(0, 1, 16)[:, None]; im.pixels.foreach_set(a.ravel()); im.pack()
    nt = s.world.node_tree; t = nt.nodes.new("ShaderNodeTexEnvironment"); t.image = im; nt.links.new(t.outputs[0], next(n for n in nt.nodes if n.type == "BACKGROUND").inputs[0]); w = s.world; c, k = pareil("un ciel en image tourne avec la caméra", s)
    ok("sur une copie", c.world != w and len(nt.nodes) == 3, len(nt.nodes)); decor.enlever(c, k); ok("copie jetée", len(D.worlds) == 2, [x.name for x in D.worlds])
    s = scene3d(); q = next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0]; c, k = compo3d(s), None; k = decor.poser(c, s); t = s.world.node_tree.nodes.new("ShaderNodeValToRGB"); s.world.node_tree.links.new(t.outputs[0], q); t.inputs[0].default_value = 1; ok("un nœud branché dans le ciel : la compo suit", decor.accorder(c) and not decor.accorder(c)); t.color_ramp.elements[1].color = (0, 1, 0, 1); ok("un dégradé retouché aussi", decor.accorder(c) and not decor.accorder(c))
    s.world.node_tree.nodes.remove(t); O["Sol"].hide_render = True
    for f, v in ((0, (1, 0, 0, 1)), (40, (0, 0, 1, 1))): q.default_value = v; q.keyframe_insert("default_value", frame=f)
    decor.enlever(c, k); c, k = pareil("un ciel animé suit le temps", s, F=(0, 40)); c.frame_set(10); ok("sans rien à refaire à chaque image", not decor.accorder(c)); s.world = None; c, k = pareil("pas de ciel du tout", s, F=(20,)); ok("et les calques fondus ne se mêlent pas à ce noir", fusion_ordre.plain(c))
def couleurs():
    """Une scène aux couleurs de Blender : les calques changent avec elle, ou gardent les leurs"""
    s = scene3d(); s.view_settings.view_transform = "AgX"; r = px(s, "dagx"); c = compo3d(s); N.add_layer(kind="SOLID", color=(1, 1, 1)); o = C.object; a = px(c, "dblanc"); ok("le calque blanc, avant", a.min() > 250, float(a.min())); C.window.scene = c; ok("posée par le bouton", N.decor(do="PLACE", scene=s.name) == {"FINISHED"}); k = decor_marques.du(c); ok("ses couleurs sont annoncées", decor.change_couleurs(c, s) == "AgX")
    k[decor_marques.PROF] = 1.0; k.update_tag(); a = px(c, "dblanc2"); ok("de la scène : le blanc devient gris", a.max() < 240, float(a.max())); o.hide_render = True; ok("et l'image 3D est celle de la scène", ecart(px(c, "dagx2"), r)[1] <= 12); o.hide_render = False
    C.window.scene = c; N.decor(do="COMP"); a = px(c, "dblanc3"); ok("de la compo : le blanc est blanc", a.min() > 250, float(a.min())); ok("et le reste", not decor.accorder(c)); C.window.scene = c; N.decor(do="SCENE"); ok("retour aux couleurs de la scène", c.view_settings.view_transform == "AgX"); N.decor(do="COMP"); N.decor(do="OFF"); ok("retirée : les couleurs de la compo", c.view_settings.view_transform == "Standard")
    s.view_settings.view_transform = "Standard"; k = decor.poser(c, s); ok("mêmes couleurs : rien à annoncer", not decor.change_couleurs(c, s))
def calques():
    s = scene3d(); c = compo3d(s); k = decor.poser(c, s); nu = px(c, "dnu"); N.add_layer(kind="SOLID", color=(0, 1, 0)); o = C.object; a = px(c, "dcache"); vert = (a[..., 1] > 200) & (a[..., 0] < 60)
    rouge = nu[..., 0] > 1.5 * nu[..., 1]; ok("le poteau cache le calque", rouge.sum() > 300 and vert[rouge].mean() < .02 and vert[:, :40].mean() > .4, (int(rouge.sum()), float(vert[rouge].mean()), float(vert.mean())))
    k[decor_marques.PROF] = 3.0; k.update_tag(); a = px(c, "ddevant"); ok("profondeur réduite : le calque passe devant", ((a[..., 1] > 200) & (a[..., 0] < 60))[rouge].mean() > .98); k[decor_marques.PROF] = 6.6; k.update_tag()
    base = px(c, "dbase")
    [x.select_set(x == o) for x in c.objects]; N.set_mode(mode="MULTIPLY"); a = px(c, "dmult"); z = rouge.copy(); z[1:-1, 1:-1] &= rouge[2:, 1:-1] & rouge[:-2, 1:-1] & rouge[1:-1, 2:] & rouge[1:-1, :-2]
    ok("Produit : le poteau reste devant, inchangé", ecart(a[z][None], base[z][None])[1] <= 6, ecart(a[z][None], base[z][None])); f = vert & ~rouge; ok("Produit : le ciel est multiplié derrière", a[f][:, 0].mean() < 6 and a[f][:, 2].mean() < 6 and abs(a[f][:, 1].mean() - nu[f][:, 1].mean()) < 25, (a[f].mean(0).tolist(), nu[f].mean(0).tolist()))
    N.set_mode(mode="NORMAL"); N.add_layer(kind="RECT", color=(0, 0, 1)); q = C.object; q.scale = (.1, .1, 1); q.location = (-.9, 0, 0); [x.select_set(x == o) for x in c.objects]; C.view_layer.objects.active = o; N.set_mode(mode="SCREEN"); a = px(c, "ddessus"); ok("un calque au-dessus d'un calque fondu se voit", ((a[..., 2] > 200) & (a[..., 0] < 60)).sum() > 60, int(((a[..., 2] > 200) & (a[..., 0] < 60)).sum()))
    ok("rien ne reste du rendu", not [x.name for L in (D.scenes, D.objects, D.cameras) for x in L if x.name.startswith(fusion.TEMP)])
def suit():
    s = scene3d(); c = compo3d(s); k = decor.poser(c, s); boite(s, "Neuf", (1, 0, .5), (.6, .6, 1), (.1, .8, .1)); lampe(s, "Rouge", "POINT", (-2, -2, 1), 200).data.color = (1, .1, .1); ref = px(s, "dneuf", 33); a = px(c, "dneufc", 33)
    ok("objet et lumière ajoutés : suivis avant le rendu", ecart(a, ref)[1] <= 12, ecart(a, ref)); O["Point"].data.energy = 400; O["Poteau"].location.x = -.7; ref = px(s, "dbouge", 33); ok("réglés après coup : suivis tout seuls", ecart(px(c, "dbougec", 33), ref)[1] <= 12 and not decor.accorder(c))
    O.remove(O["Rouge"]); ref = px(s, "dsans", 33); ok("lumière supprimée : suivie", ecart(px(c, "dsansc", 33), ref)[1] <= 12 and len([o for o in O if decor_lumiere.DE in o]) == 3)
    c.render.resolution_x, c.render.resolution_y = 200, 200; decor.accorder(c); ok("compo redimensionnée : le cadre suit", abs(k[decor_pose.GRAND] - 2) < 1e-6, k[decor_pose.GRAND]); s.camera = None; ok("scène privée de caméra : rien ne casse", not decor.accorder(c))
def proches(c, e): return all(decor._egal(decor._etat(c)[b][n], v) for b, q in json.loads(e).items() if b != 'engine' for n, v in q.items()) and c.render.engine == json.loads(e)['engine']
def retour():
    s = scene3d(); c = compo3d(s); cam, w, e = c.camera, c.world, json.dumps(decor._etat(c)); n = len(O), len(D.collections), len(D.cameras), len(D.lights); s.view_settings.view_transform, s.view_settings.exposure = "AgX", .5
    k = decor.poser(c, s); ok("couleurs de la scène", c.view_settings.view_transform == "AgX"); decor.enlever(c, k); ok("enlevée : caméra, fond et réglages rendus", (c.camera, c.world) == (cam, w) and proches(c, e), [(b, n, v, decor._etat(c)[b][n]) for b, q in json.loads(e).items() if b != 'engine' for n, v in q.items() if v != json.loads(json.dumps(decor._etat(c)))[b][n]]); ok("sans rien laisser", n == (len(O), len(D.collections), len(D.cameras), len(D.lights)) and not [q for q in c.keys() if "decor" in q], [q for q in c.keys()])
    k = decor.poser(c, s); O.remove(k); decor.accorder(c); decor.menage(); ok("calque effacé à la main : pareil", c.camera == cam and n == (len(O), len(D.collections), len(D.cameras), len(D.lights)))
    k = decor.poser(c, s); c2 = c.copy(); k2 = k.copy(); c2.collection.objects.unlink(k) if k.name in c2.collection.objects else None; c2.collection.objects.link(k2); decor.accorder(c2, k2); decor.accorder(c, k); ok("compo dupliquée : chacune son dossier", k.instance_collection != k2.instance_collection); decor.enlever(c2, k2); ok("l'original reste", len(k.instance_collection.objects) == 5 and c.camera is not None, len(k.instance_collection.objects))
def gestes():
    s = scene3d(); C.window.scene = s; ok("Voir dans Motion", N.decor(do="NEW") == {"FINISHED"} and C.scene != s and decor_marques.du(C.scene) is not None); c = C.scene; ok("même format, même durée", (c.render.resolution_x, c.render.resolution_y, c.frame_start, c.frame_end) == (240, 136, 0, 49), (c.frame_start, c.frame_end))
    decor_marques.du(c)[decor_marques.PROF] = 1.0; N.decor(do="DEPTH"); ok("Juste derrière le sujet", 6 < decor_marques.du(c)[decor_marques.PROF] < 7.4, decor_marques.du(c)[decor_marques.PROF]); N.decor(do="OFF"); ok("Retirer", decor_marques.MARQUE not in c)
    s.camera = None; ok("sans caméra : refusé, et dit", bool(decor.refus(s)) and N.decor(do="PLACE", scene=s.name) == {"CANCELLED"}); ok("une compo ne se pose pas ainsi", bool(decor.refus(c)))
def soin():
    from bl_ext.user_default.nemo_kit import projet_lu, projet_ligne
    s = scene3d(); s.view_settings.view_transform = "AgX"; c = compo3d(s); cam, w = c.camera, c.world; k = decor.poser(c, s); vue = c.camera; comp.setup(c, 240, 136, 25, 3, (.5, 0, 0), "3D")
    ok("réglages de la compo : ciel, couleurs et caméra de la scène gardés", (c.world.get(decor_lumiere.DE), c.camera, c.view_settings.view_transform, c.frame_end) == (s.world, vue, "AgX", 74) and not decor.accorder(c)); ok("le fond choisi est déjà prêt dans son ciel", [round(v, 3) for v in c.world.node_tree.nodes[decor_marques.NOEUD].inputs[0].default_value] == [.5, 0, 0, 1]); ok("la couleur de fond choisie attend son tour", [round(v, 3) for v in comp.get_background(c)] == [.5, 0, 0]); decor.enlever(c, k); ok("et revient sans la scène", c.world == w and c.camera == cam and [round(v, 3) for v in comp.get_background(c)] == [.5, 0, 0])
    c.camera = None; O.remove(cam); k = decor.poser(c, s); ok("compo sans caméra : elle en reçoit une", c.camera is not None and decor.enlever(c, k) and c.camera is not None)
    k = decor.poser(c, s); projet_lu.stale(); ok("le projet sait que la scène sert", ("Compo", k.name) in projet_lu.known(True)[0].get("C:" + s.name, [])); ok("sa caméra ne se perd pas", k[decor.OEIL] == s.camera)
    a = O["Cle"].data; a.shape = "RECTANGLE"; a.size_y = .2; ok("forme d'une lumière changée : suivie", decor.accorder(c) and next(o for o in O if o.get(decor_lumiere.DE) == O["Cle"]).data.shape == "RECTANGLE" and not decor.accorder(c)); a = O["Point"]
    for f, v in ((0, False), (30, True)): a.hide_render = v; a.keyframe_insert("hide_render", frame=f)
    decor.accorder(c); ref = px(s, "deteint", 40); ok("lumière qui s'éteint en route : suivie", ecart(px(c, "deteintc", 40), ref)[1] <= 12, ecart(px(c, "deteintc", 40), ref))
    b = D.scenes.new("Autre"); q = O.new("Oeil 2", D.cameras.new("Oeil 2")); b.collection.objects.link(q); b.camera = q; C.window.scene = c
    class Dit:
        dit = []
        def report(self, g, t): self.dit.append(t)
    L = [x for x in projet_lu.comps() if x.kind == "SCENE"]; r = projet_ligne.lay_all(Dit(), C, L); ok("deux scènes à la fois : une seule posée, et dit", len(L) > 1 and len(r) == 1 and sum(decor_marques.est(o) for o in c.objects) == 1 and Dit.dit, (len(L), len(r), Dit.dit))
def calque():
    """Un calque comme un autre dans la timeline : début, fin, œil, remplacement ; mais un seul par compo"""
    from bl_ext.user_default.nemo_kit.reperes import T
    s = scene3d(); c = compo3d(s); k = decor.poser(c, s); vert = lambda a: a[:, :, 1].mean() > 200 and a[:, :, 0].mean() < 60; N.add_layer(kind="SOLID", color=(0, 1, 0)); o = C.object
    b = D.scenes.new("Bleue"); boite(b, "Mur", (0, 3, 0), (20, .1, 20), (0, 0, 1)); lampe(b, "LB", "SUN", (0, 0, 5), 3); q = O.new("OB", D.cameras.new("OB")); q.location = (0, -5, 0); q.rotation_euler = (1.5708, 0, 0); b.collection.objects.link(q); b.camera = q; r = b.render; r.resolution_x, r.resolution_y, r.resolution_percentage = 240, 136, 100; b.eevee.taa_render_samples = 8; b.view_settings.view_transform = "Standard"
    def seul(): [x.select_set(x == k) for x in c.objects]; C.view_layer.objects.active = k
    t = k[decor.SIGNE]; T().pick(C, [k]); ok("se choisit dans la timeline", k.select_get() and not o.select_get()); T().give_span(k, c); T().set_span(k, 10, 30); ok("la couper ne demande aucun accord", decor.signe(c, k, s) == t); k.hide_render = True; ok("la cacher non plus", decor.signe(c, k, s) == t); k.hide_render = False; L = [vert(px(c, f"dduree{f}", f)) for f in (5, 20, 35)]; ok("début et fin : absente avant et après, devant entre les deux", L == [True, False, True], L); o.hide_render = True; decor.accorder(c); L = [px(c, f"dfond{f}", f)[5, 5].round().tolist() for f in (5, 20, 35)]; ok("hors de sa durée, le fond de la compo revient", max(L[0] + L[2]) < 50 and L[0] == L[2] and L[1][2] > 120, L)
    c.render.filepath = OUT + "/danim_####"; c.frame_start, c.frame_end = 8, 11; bpy.ops.render.render(animation=True); i = [D.images.load(OUT + f"/danim_{f:04d}.png") for f in (9, 10)]; L = [round(q.pixels[2], 2) for q in i]; ok("dans une animation aussi", L[0] < .2 and L[1] > .45, L); c.frame_start, c.frame_end = 0, 49; o.hide_render = False
    c.frame_set(20); seul(); 
    c.use_preview_range = True; c.frame_preview_start, c.frame_preview_end = 14, 18; import inspect
    from bl_ext.user_default.nemo_kit import folders, workarea, bench, presets_garde, parents_commandes
    for f in (N.duplicate, N.layer_split, lambda: N.folder(do="NEW"), lambda: N.comp(do="NEW", name="Dedans"), lambda: N.press(do="COPY"), lambda: N.press(do="PASTE"), lambda: N.press(do="CUT"), lambda: folders.new(C, [k], "Boite")): seul(); f(); C.window.scene = c
    seul(); ok("ni dans la zone de travail prélevée, ni dans les copies en grille, ni dans un préréglage", k not in workarea.targets(C) and k not in bench.picked(C) and not presets_garde.picked(C)); c.use_preview_range = False
    v = O.new("Nul", None); c.collection.objects.link(v); ok("pas de parent", parents_commandes.refuse(k, v) and not T().attach(k, v) and k.parent is None and T().attach(v, k)); O.remove(v)
    ok("ni copiée, ni rangée ailleurs", [x for x in O if decor_marques.est(x)] == [k] and k.name in c.collection.objects, [(x.name, [z.name for z in x.users_scene]) for x in O if decor_marques.est(x)]); o.parent = k; k.name = "Plateau"
    N.decor(do="PLACE", scene="Bleue"); ok("remplacée : même calque, même durée, mêmes suiveurs", decor_marques.du(c) == k and (k.ak_entree, k.ak_sortie) == (10, 30) and o.parent == k and k.name == "Bleue" and sorted(x.name for x in k.instance_collection.objects if decor_lumiere.DE not in x) == ["Mur"]); o.hide_render = True; r, d = px(b, "dbleue"), px(c, "dbleuec"); ok("et la bonne image", ecart(r, d)[1] <= 12, ecart(r, d))
    ok("aucune lumière de l'ancienne ne reste", len([x for x in O if decor_lumiere.DE in x]) == 1); decor.poser(c, s); k.name = "Mon décor"; decor.poser(c, b); ok("un nom choisi reste", k.name == "Mon décor"); decor.enlever(c, k); ok("retirée : la compo retrouve sa caméra", c.camera is not None and c.camera.data.type == "ORTHO" and decor_marques.MARQUE not in c)
def boites():
    s = scene3d(); c = compo3d(s); decor.poser(c, s); N.add_layer(kind="SOLID", color=(0, 1, 0)); o = C.object; [x.select_set(x == o) for x in c.objects]; N.set_mode(mode="MULTIPLY"); a = px(c, "dseule"); g = D.scenes.new("Mère"); comp.setup(g, 240, 136, 25, 2, (0, 0, 0), "2D"); C.window.scene = g
    from bl_ext.user_default.nemo_kit import comp_layer; k = comp_layer.place(C, c); b = px(g, "dmere"); ok("compo posée dans une autre : le poteau cache encore le calque fondu", ecart(a, b)[1] <= 250, ecart(a, b))
def fichier():
    s = scene3d(); c = compo3d(s); k = decor.poser(c, s); a = px(c, "dfic", 33); p = os.path.join(OUT, "decor.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p)
    c = D.scenes["Compo"]; k = decor_marques.du(c); ok("rouvert : même image, rien à refaire", ecart(px(c, "dfic2", 33), a)[1] <= 4 and not decor.accorder(c)); import subprocess; q = os.path.join(OUT, "dnu33.png")
    subprocess.run([bpy.app.binary_path, "--factory-startup", *(["--gpu-backend", "opengl"] if sys.platform.startswith("linux") else []), "-b", p, "--python-expr", f"import bpy; s = bpy.data.scenes['Compo']; bpy.context.window.scene = s; s.frame_set(33); s.render.filepath = {q!r}; assert 'nemo' not in ' '.join(bpy.context.preferences.addons.keys()); bpy.ops.render.render(write_still=True, scene='Compo')"], capture_output=True, timeout=400)
    i = D.images.load(q); i.colorspace_settings.name = "Non-Color"; b = np.empty(i.size[0] * i.size[1] * 4, np.float32); i.pixels.foreach_get(b); b = b.reshape(i.size[1], i.size[0], 4)[..., :3] * 255; ok("sans l'extension : même image", ecart(a, b)[1] <= 4, ecart(a, b))
def ailleurs():
    """Gardée dans « Mes modèles », ou reprise d'un autre projet : la compo emporte sa scène 3D, ses lumières et son ciel"""
    from bl_ext.user_default.nemo_kit import autre_projet, comp_layer, comp_lu, modeles
    def neuf(): bpy.ops.wm.read_homefile(app_template=""); C.scene.name = "Accueil"; g = D.scenes.new("Hôte"); comp.setup(g, 240, 136, 25, 2, (0, 0, 0), "2D"); C.window.scene = g; globals()["O"] = D.objects; return g
    def suivie(nom, c):
        k, t = decor_marques.du(c), c.get(decor_marques.MARQUE); q = k and k.instance_collection
        ok(nom + " : la scène 3D suit la compo", isinstance(t, bpy.types.Scene) and t.camera is not None and "Poteau" in t.objects and k[decor.OEIL] == t.camera, t)
        ok(nom + " : ses lumières et son ciel aussi", q is not None and len([o for o in q.objects if o and decor_lumiere.DE in o]) == 3 and c.world is not None and c.world.get(decor_lumiere.DE) == t.world, [o.name for o in q.objects] if q else None)
        ok(nom + " : la compo saurait retrouver sa caméra et son fond", c.get(decor.VUE) is not None and c.get(decor_marques.MONDE) is not None)
        ok(nom + " : rien du montage de l'enregistrement ne reste, elle se rend", all(l.use for x in (c, C.scene) for l in x.view_layers) and not [x.name for x in D.scenes if fusion_ordre.PACKED in x or x.name.startswith(fusion.TEMP)])
    s = scene3d(); c = compo3d(s); decor.poser(c, s); N.add_layer(kind="SOLID", color=(0, 1, 0)); o = C.object; [x.select_set(x == o) for x in c.objects]; N.set_mode(mode="MULTIPLY"); g = D.scenes.new("Mère"); comp.setup(g, 240, 136, 25, 2, (0, 0, 0), "2D"); C.window.scene = g; comp_layer.place(C, c)
    p = os.path.join(OUT, "ailleurs.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); i = modeles.garde(c, "Avec décor"); RENDU = not os.environ.get("SANS_RENDU"); a = px(c, "dail", 0) if RENDU else None
    b = os.path.join(OUT, "mere_sans_kit.png")
    if RENDU: mere = px(g, "dmere2", 0)
    import subprocess; r = subprocess.run([bpy.app.binary_path, "--factory-startup", *(["--gpu-backend", "opengl"] if sys.platform.startswith("linux") else []), "-b", p, "--python-expr", f"import bpy; s = bpy.data.scenes['Mère']; T = [q for q in bpy.data.scenes if q.name.startswith('{fusion.TEMP}')]; print('SANS_DECOR', [q.name for q in T if len(q.objects) == 1 and q.objects[0].type == 'CAMERA' and q.background_set is None], len(T)); s.frame_set(0); s.render.filepath = {b!r}; s.render.image_settings.media_type = 'IMAGE'; s.render.image_settings.file_format = 'PNG'; {RENDU} and bpy.ops.render.render(write_still=True, scene=s.name)"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok("compo posée, sans le kit : chaque tranche garde la scène qu'elle montre", "SANS_DECOR [] " in r.stdout, [l for l in r.stdout.splitlines() if "DECOR" in l] or r.stderr[-400:])
    if RENDU: z = D.images.load(b); z.colorspace_settings.name = "Non-Color"; e = np.empty(z.size[0] * z.size[1] * 4, np.float32); z.pixels.foreach_get(e); e = ecart(e.reshape(z.size[1], z.size[0], 4)[..., :3] * 255, mere); ok("compo posée, sans le kit : même image", e[1] <= 25, e)
    g = neuf(); k = modeles.pose(C, i); m = modeles.ici(i); suivie("modèle", m); ok("modèle posé", k is not None and comp_lu.comp_of(k) == m)
    if RENDU: ok("modèle : même image", ecart(px(m, "dail2", 0), a)[1] <= 12, ecart(px(m, "dail2", 0), a)); ok("modèle posé : même image", ecart(px(g, "dail3", 0), a)[1] <= 25, ecart(px(g, "dail3", 0), a))
    neuf(); m = autre_projet.whole(C, p, "Compo"); suivie("compo reprise", m); neuf(); m = autre_projet.whole(C, p, "Mère"); suivie("compo reprise dans une autre", comp_lu.parts(m)[0])
    ok("la liste ne propose pas la scène 3D comme calque", not [q for n, L in autre_projet.look(p) for q in L if q[1].startswith("Plateau")], autre_projet.look(p))
    g = neuf(); n = len(D.scenes), len(D.collections), len(D.lights), len(D.worlds); ok("ses calques seuls : sans la scène 3D", autre_projet.layers(C, p, "Compo") == 1 and not [o for o in O if decor_marques.est(o)]); ok("rien d'elle ne reste", n == (len(D.scenes), len(D.collections), len(D.lights), len(D.worlds)), (n, [q.name for q in D.scenes], [q.name for q in D.collections], [q.name for q in D.lights], [q.name for q in D.worlds]))
    modeles.ote(i)
seul = os.environ.get("PARTIE", "")
for f in (image, objectifs, ciel, couleurs, calques, suit, retour, gestes, soin, calque, boites, fichier, ailleurs):
    if not seul or f.__name__ in seul.split(","): f()
