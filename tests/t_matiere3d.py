"""Sans fenêtre : la matière et l'opacité d'un objet de la scène 3D, réglées depuis la compo. Sa matière d'origine n'est jamais touchée, et tout tient sans l'extension."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.path.join(os.environ["AK_TESTS"], "commun.py")).read())
from bl_ext.user_default.nemo_kit import chrono, comp, decor, decor_objets as R, fx, fx_pile, fx_table_3d as table, matiere3d as M, matiere3d_aspects as A, reperes
C, D, N, O = bpy.context, bpy.data, bpy.ops.nemo_kit, bpy.data.objects
T = reperes.T
def peinte(nom, c):
    m = D.materials.new(nom); p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); p.inputs["Base Color"].default_value = (*c, 1); return m
def monde():
    """Un vide porte deux carrés face à la caméra, l'un rouge et l'autre bleu ; un troisième, seul, partage la matière rouge"""
    C.window.scene = D.scenes[0]
    for s in list(D.scenes)[1:]: comp.drop_scene(s)
    for L in (D.objects, D.collections, D.cameras, D.lights, D.meshes, D.materials):
        for x in list(L): L.remove(x)
    s = D.scenes[0]; s.name = "Vitrine"; s.world = None; rouge, bleu = peinte("Rouge", (.8, 0, 0)), peinte("Bleu", (0, 0, .8))
    for k in list(s.keys()): del s[k]
    def carre(nom, m, x, p=None):
        me = D.meshes.new(nom); me.from_pydata([(-.9, 0, -.9), (.9, 0, -.9), (.9, 0, .9), (-.9, 0, .9)], [], [(0, 1, 2, 3)]); me.materials.append(m); o = O.new(nom, me); s.collection.objects.link(o); o.parent = p; o.location.x = x; return o
    g = O.new("Groupe", None); s.collection.objects.link(g); a, b, t = carre("A", rouge, -2, g), carre("B", bleu, 0, g), carre("Seul", rouge, 2)
    cam = D.cameras.new("Oeil"); cam.type, cam.ortho_scale = "ORTHO", 6; q = O.new("Oeil", cam); s.collection.objects.link(q); q.location, q.rotation_euler = (0, -10, 0), (1.5707963, 0, 0); s.camera = q
    s.frame_start, s.frame_end = 0, 49; s.render.fps = 25; s.view_settings.view_transform = "Standard"
    c = D.scenes.new("Compo"); comp.setup(c, 120, 40, 25, 2, (0, 0, 0), "2D"); C.window.scene = c; k = decor.poser(c, s); R.lignes(c); R.ouvre(k, True); return s, c, g, a, b, t
def image(c, f=None):
    """La couleur au milieu de chacun des trois carrés"""
    import numpy as np
    if f is not None: c.frame_set(f)
    p = os.path.join(bpy.app.tempdir, "m3.png"); c.render.filepath = p; c.render.image_settings.file_format = "PNG"; c.eevee.taa_render_samples = 4; bpy.ops.render.render(write_still=True, scene=c.name)
    i = D.images.load(p, check_existing=False); V = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], 4); D.images.remove(i); return [tuple(round(float(v), 2) for v in V[20, x, :3]) for x in (20, 60, 100)]
def pareil(A_, B_): return all(abs(x - y) < .011 for p, q in zip(A_, B_) for x, y in zip(p, q))       # au centième, comme on les lit : une couleur sur 255 fait passer de .33 à .34 (Metal)
fil = lambda o: len(M._fils(o))
def habiller():
    s, c, g, a, b, t = monde(); m = a.data.materials[0]; n0 = len(m.node_tree.nodes); i = A.aspect(C, t, "or"); ok("un aspect se pose", i == 1 and A.porte(t) == "or", (i, A.porte(t)))
    ok("la matière d'origine n'est pas touchée", len(m.node_tree.nodes) == n0 and t.data.materials[0] == m and a.material_slots[0].material == m); ok("l'objet porte une jumelle", t.material_slots[0].link == "OBJECT" and t.material_slots[0].material[M.DE] == m)
    q = t.material_slots[0].material; A.aspect(C, t, "chrome"); ok("changer d'aspect garde la même jumelle", t.material_slots[0].material == q and A.porte(t) == "chrome"); A.aspect(C, a, "mat"); ok("deux objets de même matière se la partagent", a.material_slots[0].material == q, a.material_slots[0].material.name)
    A.aspect(C, t, "dessin"); ok("le dessin animé a la sienne", t.material_slots[0].material not in (q, m)); A.aspect(C, t, "plastique"); ok("sa couleur d'origine revient après un aspect coloré", t["fx1_colore"] == 0 and abs(t["fx1_couleur"][0] - .8) < 1e-3, (t["fx1_colore"], tuple(t["fx1_couleur"])))
    fx.set_param(t, 1, table.FX["matiere"][3][1], (0, 1, 0, 1)); fx.set_param(t, 1, table.FX["matiere"][3][2], 100); A.aspect(C, t, "satin"); ok("une couleur choisie reste d'un aspect à l'autre", tuple(t["fx1_couleur"])[:3] == (0, 1, 0) and t["fx1_colore"] == 100)
    A.retire(t); A.retire(a); ok("tout repart : la matière et le lien d'avant, plus de jumelle", t.material_slots[0].link == "DATA" and t.material_slots[0].material == m and not [x for x in D.materials if M.RECETTE in x] and not [k for k in t.keys() if k.startswith("fx")], [x.name for x in D.materials])
def groupe():
    s, c, g, a, b, t = monde(); A.aspect(C, g, "satin"); ok("le groupe habille ce qu'il porte", all(o.material_slots[0].link == "OBJECT" and fil(o) for o in (a, b)) and not fil(t)); ok("chacun garde sa couleur", a.material_slots[0].material[M.DE].name == "Rouge" and b.material_slots[0].material[M.DE].name == "Bleu")
    fx.set_param(g, 1, table.FX["matiere"][3][3], 77); C.view_layer.update(); D.scenes["Vitrine"].view_layers[0].update(); dg = C.evaluated_depsgraph_get(); ok("ses réglages descendent par des liens natifs", abs(a.evaluated_get(dg)["fx1_brillance"] - 77) < .01, a.evaluated_get(dg)["fx1_brillance"]); ok("et rien n'y appelle l'extension", all(not d.driver.use_self and "nemo" not in d.driver.expression for o in (a, b) for d in o.animation_data.drivers))
    A.aspect(C, b, "neon"); ok("un objet qui a sa matière ne suit plus le groupe", not fil(b) and A.porte(b) == "neon" and fil(a)); A.retire(b); ok("la perdre le rend au groupe", fil(b) and M.porteur(b) == g); A.retire(g); ok("le groupe déshabillé, plus de liens", not fil(a) and not fil(b) and a.material_slots[0].link == "DATA" and "fx1_verre" not in a)
    A.aspect(C, g, "or"); t.parent = g; ok("un objet rangé après coup dans le groupe s'accorde", M.accorde(s) and fil(t) and t.material_slots[0].link == "OBJECT"); ok("et une fois d'accord, plus rien à faire", not M.accorde(s))
def pixels():
    s, c, g, a, b, t = monde(); A.aspect(C, g, "aplat"); A.aspect(C, t, "aplat"); V = image(c); ok("un aplat : la couleur franche de chaque objet", V[0][0] > .85 and V[0][2] < .05 and V[1][2] > .85 and V[1][0] < .05 and V[2] == V[0], V)
    T().prepare_opacity(g); g["ak_opacite"] = 50.0; g.update_tag(); M.accorde(s); W = image(c); ok("l'opacité du groupe", all(.4 < W[i][k] / V[i][k] < .85 for i, k in ((0, 0), (1, 2))) and W[2] == V[2], (V, W)); T().prepare_opacity(a); a["ak_opacite"] = 0.0; M.accorde(s); X = image(c); ok("celle de l'objet s'y multiplie", max(X[0]) < .02 and X[1] == W[1], X)
    a["ak_opacite"] = 100.0; c.frame_set(0); g["ak_opacite"] = 0.0; g.keyframe_insert('["ak_opacite"]', frame=0); g["ak_opacite"] = 100.0; g.keyframe_insert('["ak_opacite"]', frame=20); M.accorde(s); Y, Z = image(c, 0), image(c, 20); ok("elle s'anime", max(Y[0]) < .02 and abs(Z[0][0] - V[0][0]) < .03, (Y, Z))
def degrade():
    """La matière glisse vers une deuxième couleur : le long de l'objet ou vers ses bords. Sans dégradé, ses nœuds restent ceux d'avant"""
    s, c, g, a, b, t = monde(); q = {x[0]: x for x in table.FX["matiere"][3]}; i = A.aspect(C, t, "aplat"); r = t.material_slots[0].material[M.RECETTE]; V = image(c)
    ok("sans dégradé, la recette d'avant", r == "o+1matiere0" and not [n for n in t.material_slots[0].material.node_tree.nodes if n.type == "ATTRIBUTE" and "couleur2" in n.attribute_name], r); ok("ses réglages se taisent", A.muets(t, i) == table.GLISSE and fx_pile.path(i, "couleur2") not in T().base_props(t), A.muets(t, i))
    regle = lambda **k: [fx.set_param(t, i, q[x], v) for x, v in k.items()]; regle(colore=100, couleur=(1, 0, 0, 1), couleur2=(0, 0, 1, 1), degrade=100, sens=1); M.accorde(s); ok("un dégradé change la matière", t.material_slots[0].material[M.RECETTE] == "o+1matiere0d1" and not A.muets(t, i))
    def bande(sens, **k):
        """Les couleurs du troisième carré : au bord gauche, au milieu, à droite ; puis en haut, en bas"""
        import numpy as np
        regle(sens=sens, **k); M.accorde(s); image(c); p = D.images.load(os.path.join(bpy.app.tempdir, "m3.png"), check_existing=False); P = np.array(p.pixels[:]).reshape(p.size[1], p.size[0], 4); D.images.remove(p); return [tuple(round(float(v), 2) for v in P[y, x, :3]) for y, x in ((20, 84), (20, 100), (20, 116), (36, 100), (4, 100))]
    G = bande(1); ok("de gauche à droite", G[0][0] > .9 > .4 > G[0][2] and G[2][2] > .9 > .4 > G[2][0] and all(abs(x[0] - x[2]) < .05 for x in (G[1], G[3], G[4])), G); H = bande(0); ok("de haut en bas", H[3][0] > .9 > .4 > H[3][2] and H[4][2] > .9 > .4 > H[4][0] and all(abs(x[0] - x[2]) < .05 for x in H[:3]), H); N_ = bande(1, etendue=0, milieu=25); ok("sans étendue, une limite franche là où on la met", N_[0][0] > .95 and N_[0][2] < .05 and N_[1][2] > .95 and N_[1][0] < .05, N_)
    ok("les autres objets n'ont pas bougé", image(c)[:2] == V[:2]); regle(degrade=0); M.accorde(s); ok("remis à zéro : la recette d'avant", t.material_slots[0].material[M.RECETTE] == r)
    for k in ("degrade", "couleur2", "sens", "milieu", "etendue"): del t[f"fx{i}_{k}"]
    ok("un objet habillé par une version d'avant ne bouge pas", not M.accorde(s) and A.porte(t) is not False); t.parent = g; A.retire(t); A.aspect(C, g, "aplat"); [g.pop(f"fx1_{k}") for k in ("degrade", "couleur2", "sens", "milieu", "etendue")]; A.retire(g); i = A.aspect(C, g, "aplat"); del g["fx1_couleur2"]; M._refait(a); ok("ni un groupe d'avant", "fx1_brillance" in a and "fx1_couleur2" not in a); fx.set_param(g, 1, q["degrade"], 50); M.accorde(s); ok("dès qu'on y touche, tout y est", "fx1_couleur2" in a)
def cles():
    s, c, g, a, b, t = monde(); c.frame_set(0); i = A.aspect(C, t, "mat"); p = fx_pile.path(i, "brillance"); ok("les réglages sont dans la timeline", p in T().base_props(t) and fx_pile.path(i, "couleur") in T().base_props(t), T().base_props(t)); ok("en toutes lettres", T().name_of(p) == "Brillance" and T().value_cells(t, p)[0][1].startswith("5"), T().value_cells(t, p))
    for q in fx_pile.paths(t): chrono.stopwatch(C, t, q)
    c.frame_set(20); A.aspect(C, t, "chrome"); L = [k.co[:] for k in T().curves_for(t, p)[0].keyframe_points]; ok("un aspect donné plus loin pose ses clés", [round(x) for x, _y in L] == [0, 20] and [round(y) for _x, y in L] == [5, 98], L); c.frame_set(10); ok("et l'on passe en douceur de l'un à l'autre", 20 < t["fx1_brillance"] < 90, t["fx1_brillance"])
def sans():
    """Un vieux projet, une scène 3D jamais habillée : rien ne bouge"""
    s, c, g, a, b, t = monde(); n = len(D.materials); ok("rien à accorder tant qu'on n'a rien réglé", not M.accorde(s) and len(D.materials) == n and not any(k.startswith(("ak_l", "fx")) for o in s.objects for k in o.keys()))
    vide = D.meshes.new("nu"); vide.from_pydata([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [], [(0, 1, 2)]); o = O.new("Nu", vide); s.collection.objects.link(o); R.lignes(c); A.aspect(C, o, "metal"); ok("un objet sans matière en reçoit une", o.material_slots[0].material is not None and M.RECETTE in o.material_slots[0].material); A.retire(o); ok("et la rend", o.material_slots[0].material is None)
    l = D.materials.new("Autre"); A.aspect(C, t, "metal"); t.material_slots[0].material = l; ok("une matière posée dans la scène 3D est habillée à son tour", M.accorde(s) and t.material_slots[0].material[M.DE] == l)
def effets():
    """Le bouton d'un effet va à l'objet 3D choisi ; ce qui n'existe que pour toute l'image va à un calque d'effets, et le dit"""
    s, c, g, a, b, t = monde(); l = O.new("Soleil", D.lights.new("Soleil", "SUN")); l.rotation_euler, l.data.energy = (1.2, 0, 0), 4; s.collection.objects.link(l); m = a.data.materials[0]; [o.select_set(False) for o in c.objects]; R.choisir(c, [t]); V = image(c); print("INFO deux rendus sans rien toucher", V, image(c), flush=True)
    regle = lambda o, i, cle, v: fx.set_param(o, i, next(q for q in fx_pile.FX[next(k for n, k, _ in fx_pile.stack(o) if n == i)][3] if q[0] == cle), v)
    ok("l'objet 3D choisi est celui des effets", R.vise(C) == t and R.vises(C) == [t]); ok("il ne reçoit que ce qui lui va", fx_pile.fits(t, "dissout") and fx_pile.fits(t, "hue") and not fx_pile.fits(t, "corner"))
    for k, cle, v, nul in (("dissout", "fin", 100, 0), ("wipe", "fin", 100, 0)):
        N.fx_add(kind=k); i = fx_pile.stack(t)[-1][0]; regle(t, i, cle, nul); W = image(c); regle(t, i, cle, v); X = image(c)
        ok(f"{k} : intact au début, disparu au bout, et lui seul", max(abs(x - y) for x, y in zip(W[2], V[2])) < .08 and max(X[2]) < .02 and pareil(X[:2], V[:2]), (V, W, X)); N.fx_edit(do="REMOVE", i=i); ok("retiré, il redevient lui-même", not fx_pile.stack(t) and t.material_slots[0].material == m)
    N.fx_add(kind="hue"); i = fx_pile.stack(t)[-1][0]; regle(t, i, "teinte", 120); W = image(c)[2]; ok("la teinte tourne : le rouge devient vert", W[1] > W[0] + .1, W); N.fx_edit(do="TOGGLE", i=i); ok("éteint, plus rien", image(c)[2] == V[2]); N.fx_edit(do="CLEAR")
    N.fx_add(kind="lisere"); ok("un contour lumineux habille l'objet", t.material_slots[0].material != m); N.fx_edit(do="CLEAR")
    for k in table.FORMES:
        N.fx_add(kind=k); i = fx_pile.stack(t)[-1][0]; ok(f"{k} : un modificateur de Blender, réglé par des liens natifs", [x.name for x in t.modifiers] == [f"AK 3D {i} {k}"] and all(d.driver.type != "SCRIPTED" for d in t.animation_data.drivers)); N.fx_edit(do="CLEAR"); ok("retiré avec l'effet, et ses liens", not t.modifiers and not [d for d in t.animation_data.drivers if "modifiers" in d.data_path])
    R.choisir(c, [g]); N.fx_add(kind="eclat"); ok("sur un groupe, chaque pièce le reçoit", len(a.modifiers) == len(b.modifiers) == 1 and not t.modifiers); i = fx_pile.stack(g)[-1][0]; regle(g, i, "quantite", 0); regle(g, i, "tourne", 0); X = image(c); ok("à zéro, rien ne bouge", pareil(X, V), (V, X, "sans rien toucher", image(c))); N.fx_edit(do="CLEAR")
    ok("une lueur n'a pas de sens sur un seul objet 3D : refusée", N.fx_add(kind="glow") == {"CANCELLED"} and not fx_pile.stack(g))
    k = next(k for k, v in fx_pile.FX.items() if v[2] == "A"); N.fx_add(kind=k); ok("un effet de toute l'image va à un calque d'effets", not fx_pile.stack(g) and any(k == q[1] for o in c.objects if o.get("ak_adjust") for q in fx_pile.stack(o)), k)
def nu():
    """Enregistré, rouvert sans l'extension : la même image, avec ses clés et ses groupes"""
    import subprocess, numpy as np
    s, c, g, a, b, t = monde(); A.aspect(C, g, "plastique"); A.aspect(C, t, "or"); fx.add(C, t, "remous"); i = fx.add(C, g, "dissout"); q = table.FX["dissout"][3][0]
    p = fx_pile.path(i, "fin"); fx.set_param(g, i, q, 0.); g.keyframe_insert(p, frame=0); fx.set_param(g, i, q, 100.); g.keyframe_insert(p, frame=20); T().prepare_opacity(t); t["ak_opacite"] = 100.; t.keyframe_insert('["ak_opacite"]', frame=0); t["ak_opacite"] = 0.; t.keyframe_insert('["ak_opacite"]', frame=40); M.accorde(s)
    ici = [image(c, f) for f in (0, 10, 30)]; f, d = os.path.join(bpy.app.tempdir, "nu.blend"), os.path.join(bpy.app.tempdir, "nu_"); bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
    r = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", *__import__("carte").pareille(), f, "-S", c.name, "-o", d + "##", "-F", "PNG", "-f", "0,10,30"], capture_output=True, text=True); seul = []
    for n in (0, 10, 30):
        j = D.images.load(f"{d}{n:02}.png", check_existing=False); Z = np.array(j.pixels[:]).reshape(j.size[1], j.size[0], 4); D.images.remove(j); seul.append([tuple(round(float(v), 2) for v in Z[20, x, :3]) for x in (20, 60, 100)])
    ok("la même image sans l'extension", all(abs(x - y) < .03 for A_, B_ in zip(ici, seul) for u, w in zip(A_, B_) for x, y in zip(u, w)), (ici, seul)); ok("et elle bouge bien", ici[0] != ici[1] != ici[2])
def duree():
    """Le début et la fin : l'objet et ce qu'il porte ne se voient qu'entre les deux, sans l'extension, et l'œil garde son sens"""
    from bl_ext.user_default.nemo_kit import decor_duree as U
    s, c, g, a, b, t = monde(); A.aspect(C, g, "aplat"); A.aspect(C, t, "aplat"); vu = lambda f: [max(v) > .5 for v in image(c, f)]; ok("sans durée, tout se voit", vu(0) == vu(49) == [True] * 3 and U.montree(c, t) == (0, 49))
    U.donne(c, t, 10, 20); ok("caché hors de sa barre", [vu(f)[2] for f in (9, 10, 20, 21)] == [False, True, True, False] and vu(30)[:2] == [True, True]); ok("ses liens se calculent sans Python", all(d.driver.is_simple_expression for d in U.liens(t)) and len(U.liens(t)) == 2)
    U.donne(c, g, 15, 40); U.donne(c, a, 0, 30); ok("un groupe cache ce qu'il porte, et chacun garde sa durée", [vu(f)[:2] for f in (14, 15, 30, 31, 41)] == [[False, False], [True, True], [True, True], [False, True], [False, False]])
    ok("hors de sa barre, l'œil reste ouvert", not R.eteint(t)); R.oeil(c, t); ok("l'œil fermé le cache partout", R.eteint(t) and not vu(15)[2]); R.oeil(c, t); ok("rouvert, sa durée est restée", vu(15)[2] and not vu(21)[2])
    t.parent = g; ok("rangé dans un groupe, il en prend aussi la durée", U.accorde(s) and not vu(12)[2] and vu(18)[2] and not U.accorde(s)); t.parent = None; U.accorde(s); U.rend(t); U.rend(g); U.rend(a); ok("rendue, plus aucun lien", not U.liens(t) and not U.liens(a) and not U.liens(b) and vu(49) == [True] * 3 and not [k for o in (t, a, b, g) for k in o.keys() if k.endswith("3d") and k != M.LIENS])
    [o.select_set(False) for o in c.objects]; R.choisir(c, [t]); c.frame_set(12); N.layer_edge(mode="TRIM_IN"); c.frame_set(30); N.layer_edge(mode="TRIM_OUT"); ok("les touches d'un calque coupent un objet 3D", U.duree(t) == (12, 30), U.duree(t)); c.frame_set(20); N.layer_edge(mode="MOVE_IN"); ok("et le déplacent", U.duree(t) == (20, 38), U.duree(t)); N.decor_duree(do="TOUT"); ok("durer autant que la scène", U.duree(t) is None)
    l = O.new("Lampe", D.lights.new("Lampe", "SUN")); s.collection.objects.link(l); decor.accorder(c); U.donne(c, l, 10, 20); decor.accorder(c); q = next(o for o in D.objects if o.type == "LIGHT" and o != l); E = []
    for f in (5, 15): c.frame_set(f); E.append(q.data.energy)
    ok("une lumière s'allume et s'éteint", E[0] == 0 and E[1] > 0, E)
def projet():
    """Une matière faite avec les nœuds de Blender : posée depuis la compo, retouchée, reprise"""
    from bl_ext.user_default.nemo_kit import matiere3d_projet as P
    s, c, g, a, b, t = monde(); v = peinte("Verte", (0, .8, 0)); rouge = a.data.materials[0]; A.aspect(C, t, "or"); [o.select_set(False) for o in c.objects]; R.choisir(c, [t]); ok("la liste : les siennes, pas nos jumelles", [m.name for m in P.liste()] == ["Bleu", "Rouge", "Verte"], [m.name for m in P.liste()])
    N.matiere(do="PROJET", cle="Verte"); ok("posée d'un clic, à la place de l'aspect", t.material_slots[0].material == v and A.porte(t) is None and P.portees(t) == [v]); ok("la forme partagée n'a pas changé de matière", t.data.materials[0] == rouge)
    e = next(n for n in v.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); e.inputs["Emission Color"].default_value, e.inputs["Emission Strength"].default_value = (0, 1, 0, 1), 1; T().prepare_opacity(t); t["ak_opacite"] = 50.0; M.accorde(s); q = t.material_slots[0].material; V = image(c)[2]; ok("avec une opacité, elle garde ses nœuds", q != v and q[M.DE] == v and .1 < V[1] < .95 and V[2] < .1, V)
    e.inputs["Emission Color"].default_value = (0, 0, 1, 1); ok("retouchée dans ses nœuds, l'image suit", M.accorde(s) and image(c)[2][2] > .3 and not M.accorde(s), image(c)[2]); ok("et l'ancienne jumelle est partie", len([m for m in D.materials if M.RECETTE in m]) == 1)
    t["ak_opacite"] = 100.0; M.accorde(s); N.matiere(do="ORIGINE"); ok("reprise : sa matière et son lien d'avant, sous l'opacité", P.portees(t) == [rouge] and t[M.LIENS] == "D" and not P.posee(t) and not [k for k in t.keys() if k.startswith(P.AVANT)], (P.portees(t), t.get(M.LIENS)))
    R.choisir(c, [g]); N.matiere(do="PROJET", cle="Verte"); ok("sur un groupe, chaque objet la prend", all(o.material_slots[0].material == v for o in (a, b))); N.matiere(do="ORIGINE"); ok("et chacun reprend la sienne", a.material_slots[0].link == "DATA" and [o.material_slots[0].material.name for o in (a, b)] == ["Rouge", "Bleu"])
def calque():
    """Certains effets de couleur vont aux deux : un calque les garde à plat"""
    monde(); N.add_layer(kind="RECT", color=(1, 1, 1)); o = C.object
    for k in ("fill", "seuil"): fx.add(C, o, k)
    ok("un calque avec un effet de couleur reste un calque", not M.a_nous(o) and M.LIENS not in o and M.pile(o), (M.a_nous(o), M.LIENS in o))
    ok("ses effets se calculent dans sa matière", any(n.name.startswith("AK_fx") for m in o.material_slots for n in m.material.node_tree.nodes))
seul = os.environ.get("PARTIE", "")
for f in (habiller, groupe, pixels, degrade, cles, sans, effets, nu, duree, projet, calque):
    if not seul or f.__name__ in seul.split(","): print("==", f.__name__); f()
