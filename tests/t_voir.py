"""Plusieurs viewers : l'un tenu par son cadenas montre sa compo pendant qu'on travaille dans une autre, à jour, au même endroit que la vue. PARTIE=simple|fusion|deux|projet|vues|barre|scene|geste|place|expr"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import voir, voir_vue as VV, voir_image as VI, comp_layer as CL, comp_ui, docking, zones, floating
P = os.environ.get("PARTIE") or "simple"; D = {}
def op(do, nom="", valeur=""):
    with vue(): return bpy.ops.nemo_kit.voir(do=do, nom=nom, valeur=valeur)
def regle(do, nom, valeur=""):
    with vue(): return bpy.ops.nemo_kit.voir_regle(do=do, nom=nom, valeur=valeur)
def pret(k="V1"): return lambda: k in voir.etat and voir.etat[k].tex is not None and voir.etat[k].fin and not voir.etat[k].vieux and not docking.etapes.occupe()
att = lambda k="V1": quand(pret(k), 2, 200)
def image(k="V1"): return pixels(voir.etat[k].tex)
def pareil(q, a, b, tol=.6):
    d = abs(reduite(a, 80, 45) - reduite(b, 80, 45)).max(2); part = float((d > 24).mean() * 100); ok(q, part < tol, ("% :", round(part, 2), "max", round(float(d.max()))))
def neuve(s, n=16):
    """La compo s prise dans la vue elle-même, par l'aperçu en mémoire : la référence"""
    f = s.frame_current; at = AI.place(s)
    with AI.ailleurs(s, at): return pixels(AI.prend(s, at, f, ech(4))[0])
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9; simple(60); D["A"] = S(); D["A"].name = "Logo"
    if P in ("geste", "expr"): ajoute("RECT", "Libre", color=(.9, .05, .9), s=.3, x=-3, y=-2)
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT")
def film():
    D["B"] = S(); S().name = "Film"; compo(1280, 720, n=60, color=(.3, .05, .05)); ajoute("ELLIPSE", "Gros", color=(.2, .8, .9), s=.8, x=-4)
    with vue(): k = CL.place(bpy.context, D["A"])
    k.scale = (.5, .5, 1); o = ajoute("RECT", "Voile", color=(.9, .8, .1), s=.4, x=3)
    if P == "fusion": o.active_material.ak_mode = "MULTIPLY"; effet(ajoute("ADJUST", "Réglage"), "vignette")
    S().frame_set(30)
def ref(): D["film"] = neuve(D["B"])
def ouvre(): ok("un viewer de plus", op("NEW") == {"FINISHED"})
def range_():
    Z = zones.zones(W().screen); ok("à droite de la compo, qui garde sa place", "V1" in Z and "VIEW" in Z and Z["V1"].x > Z["VIEW"].x and abs(Z["V1"].width / Z["VIEW"].width - 1) < .1, {k: (a.x, a.width) for k, a in Z.items()})
    ok("cadenas fermé sur la compo ouverte", voir.compo("V1") == D["B"] and voir.etat["V1"].tient); pareil("il montre la compo", image(), D["film"]); photo("ouvert")
def logo():
    with vue(): comp_ui.go(bpy.context, D["A"])
def reste():
    ok("on travaille dans l'autre compo", S() == D["A"]); ok("le viewer est resté sur la sienne", voir.compo("V1") == D["B"]); ok("les deux têtes de lecture vont ensemble", VI.image_de(D["B"], S()) == S().frame_current, (D["B"].frame_current, S().frame_current)); D["f"] = image(); photo("deux")
def retouche(): S().objects["Carré"].scale = (.9, .9, 1); S().objects["Carré"].location.x = 0; D["n"] = VV._vie["compte"]
def suivi():
    o = S().objects["Carré"]; ok("les poignées du calque retouché suivent", abs(o.matrix_world.to_scale().x - .9) < 1e-4, tuple(o.matrix_world.to_scale()))
    d = abs(image() - D["f"]).max(2) if image().shape == D["f"].shape else None; ok("ce qu'on change dans l'une se voit dans l'autre", d is not None and 1 < (d > 40).mean() * 100 < 60, d is not None and round(float((d > 40).mean() * 100), 1)); photo("retouche"); D["calme"] = VV._vie["compte"]
def repos(): ok("au repos, plus rien ne se calcule", VV._vie["compte"] == D["calme"], VV._vie["compte"] - D["calme"])
def calme_(): D["calme"] = VV._vie["compte"]
def reserve():
    s = S(); s.use_preview_range, s.frame_preview_start, s.frame_preview_end = True, 0, 3; calme(); remplis(4); D["pretes"] = len(AG.pretes(s)); voir.etat["V1"].vieux = True
def gardees(): n = len(AG.pretes(S())); ok("un viewer qui se met à jour ne jette pas l'aperçu gardé", n == D["pretes"] == 4, (n, D["pretes"]))
def avance(): S().frame_set(10)
def suit(): ok("la tête de lecture entraîne le viewer", voir.etat["V1"].fait[1] == VI.image_de(D["B"], S()) == 10, voir.etat["V1"].fait); ok("sans déplacer celle de sa compo", D["B"].frame_current == 30, D["B"].frame_current); D["f10"] = image()
def joue(): D["n"] = VV._vie["compte"]; AL.joue(bpy.context)
def lit():
    ok("la compo se lit", W().screen.is_animation_playing or AG._vie["lit"]); ok("pendant la lecture, les viewers attendent", VV._vie["compte"] - D["n"] <= 1, VV._vie["compte"] - D["n"])
def arrete(): AL.joue(bpy.context)
def reprend_(): S().frame_set(10)
def ouvre_lui(): op("OPEN", "V1")
def compare():
    ok("double-clic : sa compo s'ouvre", S() == D["B"] and S().frame_current == 10, (S().name, S().frame_current)); pareil("et la vue montre la même chose que lui", neuve(D["B"]), D["f10"])
def libre(): op("LOCK", "V1"); op("NEW")
def deux():
    ok("deux viewers en plus", {"V1", "V2"} <= set(zones.zones(W().screen))); op("HOLD", "V2", "Logo"); ok("cadenas ouvert : il suit", voir.compo("V1") == S())
def trois(): ok("chacun sa compo", voir.compo("V2") == D["A"] and voir.compo("V1") == D["B"]); photo("trois"); regle("ZOOM", "V2", "200")
def zoome():
    v = voir.etat["V2"]; ok("200 % : calculé à la taille de la compo, pas plus", (v.tex.width, v.tex.height) == (1920, 1080), (v.tex.width, v.tex.height)); photo("zoom"); regle("ZOOM", "V2")
def souris():
    k, _w, a, r = next(z for z in voir.zones() if z[0] == "V2"); D["z"] = voir.echelle(voir.etat["V2"], D["A"], r); x, y = r.x + r.width // 2, r.y + r.height // 2; ev(x, y); ev(x, y, "WHEELUPMOUSE", "PRESS")
def molette(): k, _w, a, r = next(z for z in voir.zones() if z[0] == "V2"); ok("la molette zoome", abs(voir.echelle(voir.etat["V2"], D["A"], r) / D["z"] - 1.2) < .01, voir.etat["V2"].zoom); x, y = r.x + r.width // 2, r.y + r.height // 2; D["c"] = voir.etat["V2"].centre; D["xy"] = x, y
def appuie(): ev(*D["xy"], "LEFTMOUSE", "PRESS")
def bouge_(): ev(D["xy"][0] + 30, D["xy"][1] + 20)
def encore(): ev(D["xy"][0] + 40, D["xy"][1] + 20)
def lache(): ev(D["xy"][0] + 40, D["xy"][1] + 20, "LEFTMOUSE", "RELEASE")
def tiree(): c = voir.etat["V2"].centre; ok("tirer déplace l'image", abs(c[0] - D["c"][0] - 40) < 2 and abs(c[1] - D["c"][1] - 20) < 2, (D["c"], c)); ok("sans toucher aux calques", S() == D["B"])
def detache():
    with vue(): bpy.ops.nemo_kit.pane(pane="V2", do="FLOAT")
def dehors(): ok("détaché dans sa fenêtre", floating.state("V2") == "FLOAT", floating.state("V2")); ok("il montre toujours sa compo", voir.compo("V2") == D["A"] and voir.etat["V2"].tex is not None)
def rentre():
    with vue(): bpy.ops.nemo_kit.pane(pane="V2", do="DOCK")
def annule():
    with vue(): bpy.ops.ed.undo_push(message="essai"); bpy.data.objects["Carré"].location.y = 2; bpy.ops.ed.undo_push(message="essai 2"); bpy.ops.ed.undo()
def apres(): ok("annuler garde les viewers et leurs cadenas", {"V1", "V2"} <= set(zones.zones(W().screen)) and voir.compo("V2") is not None and voir.compo("V2").name == "Logo", (list(zones.zones(W().screen)), voir.compo("V2")))
def garde(): D["B"].name if False else None; bpy.data.scenes["Logo"].name = "Marque"; D["blend"] = OUT + "/viewers.blend"; bpy.ops.wm.save_as_mainfile(filepath=D["blend"]); bpy.ops.wm.open_mainfile(filepath=D["blend"])
def relu(): ok("projet relu : chaque cadenas retrouve sa compo, même renommée", voir.compo("V2") is not None and voir.compo("V2").name == "Marque" and voir.etat["V2"].tex is not None, (voir.compo("V2"), list(voir.etat))); photo("relu")
# ---------- une scène 3D montrée dans la compo du viewer
def plateau():
    # un poteau rouge, sur un sol, posé dans « Film » ; on doit le voir dans le viewer, de partout
    import bmesh
    from bl_ext.user_default.nemo_kit import decor_marques
    s = bpy.data.scenes.new("Plateau"); s.world = bpy.data.worlds.new("Air")
    for n, lieu, t, c in (("Sol", (0, 0, -.05), (30, 30, .1), (.4, .45, .5)), ("Poteau", (0, 0, 1), (.8, .8, 3), (.9, .03, .03))):
        me = bpy.data.meshes.new(n); b = bmesh.new(); bmesh.ops.create_cube(b, size=1); b.to_mesh(me); b.free(); m = bpy.data.materials.new(n); next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*c, 1); me.materials.append(m)
        o = bpy.data.objects.new(n, me); o.location, o.scale = lieu, t; s.collection.objects.link(o)
    l = bpy.data.lights.new("Cle", "SUN"); l.energy = 3; q = bpy.data.objects.new("Cle", l); q.rotation_euler = .6, .3, 0; s.collection.objects.link(q)
    c = bpy.data.objects.new("Oeil", bpy.data.cameras.new("Oeil")); c.location, c.rotation_euler = (0, -7, 1.2), (1.5, 0, 0); s.collection.objects.link(c); s.camera = c; D["P"] = s
    with vue(): bpy.ops.nemo_kit.project_add(key="C:Plateau")
    ok("la scène 3D est posée", decor_marques.du(D["B"]) is not None)
def rouges(i): q = i[:, :, :3].astype(int); return round(float(((q[:, :, 0] > 90) & (q[:, :, 1] < 70) & (q[:, :, 2] < 70)).mean() * 100), 2)
def scene_vue(): D["sc"] = image(); ok("le viewer montre la scène 3D", rouges(D["sc"]) > .5, rouges(D["sc"])); photo("scene"); logo()
def scene_reste(): ok("on travaille ailleurs", S() == D["A"]); S().frame_set(30); voir.etat["V1"].vieux = True
def scene_tenue(): ok("à la même image", voir.etat["V1"].fait[1] == 30, voir.etat["V1"].fait); print("COULEURS avant, après :", *[[tuple(int(v) for v in q[y, x, :3]) for y in (4, 22, 40) for x in (4, 40, 75)] for q in (reduite(D["sc"], 80, 45), reduite(image(), 80, 45))]); pareil("verrouillé, il la montre toujours", image(), D["sc"]); photo("scene_tenue"); D["P"].objects["Poteau"].location.x = 1.5; voir.etat["V1"].vieux = True
def scene_suit(): d = abs(image()[:, :, :3].astype(int) - D["sc"][:, :, :3].astype(int)).max(2); ok("le poteau déplacé dans la scène se déplace dans le viewer", (d > 24).mean() * 100 > .5, round(float((d > 24).mean() * 100), 2)); photo("scene_suit"); d3("V1", "LIBRE1")
def scene_libre(): ok("une vue libre ne casse rien", voir.etat["V1"].fait[3][0] == "LIBRE1" and voir.etat["V1"].tex is not None); photo("scene_libre")
# ---------- modes de fusion : la grande vue et un viewer de la même compo se partagent un écran, à la taille de la grande vue
def espionne():
    from bl_ext.user_default.nemo_kit import fusion_vue as FV
    D["ecran"], vrai = [], FV._screen
    def note(s, taille, *a):
        at = FV.place(s)
        if s == D["B"] == S() and at: D["ecran"].append((tuple(taille), tuple(FV._size(s, at))))
        return vrai(s, taille, *a)
    FV._screen = note
def nettete(): voir.etat["V1"].vieux = True; D["B"].objects["Voile"].location.x += .5
def nette(): E = D["ecran"]; ok("la grande vue garde sa netteté", E and all(a == b for a, b in E), sorted(set(E))); photo("nette"); D["B"].objects["Voile"].location.x -= .5; D["film"] = neuve(D["B"])
# ---------- déplacer un calque pendant qu'un viewer montre la compo où il est posé
COULEURS = {"Carré": lambda q: (q[:, :, 0] > 170) & (q[:, :, 1] < 150) & (q[:, :, 2] < 90), "Libre": lambda q: (q[:, :, 0] > 150) & (q[:, :, 1] < 90) & (q[:, :, 2] > 150)}
def centre(n): y, x = np.nonzero(COULEURS[n](image()[:, :, :3].astype(int))); return (round(float(x.mean()), 1), round(float(y.mean()), 1), len(x)) if len(x) > 20 else None
def decale(): return {q.name: (*q.delta_location, *q.delta_scale, *q.delta_rotation_euler) for q in bpy.data.objects}
def dans_logo(): logo(); S().frame_set(12)
def dit_film(): ok("la compo du viewer garde son image", D["B"].frame_current == 30 and voir.etat["V1"].fait[1] == 12, (D["B"].frame_current, voir.etat["V1"].fait[1]))
def saisit(n):
    def f():
        o = S().objects[n]; D["avant"] = centre(n), tuple(o.location); D["decale"] = decale()
        for q in S().objects: q.select_set(q == o)
        S().view_layers[0].objects.active = o; r = G("VIEW_3D", "WINDOW"); D["xy"] = r.x + r.width // 2, r.y + r.height // 2; ev(*D["xy"])
        with vue(): bpy.ops.transform.translate("INVOKE_DEFAULT")
    return f
def mene(x, y): return lambda: ev(D["xy"][0] + x, D["xy"][1] + y)
def pendant(n):
    def f():
        D["mi"] = centre(n); a = D["avant"][0]; ok(n + " : le geste est en cours", bool(W().modal_operators), [m.bl_idname for m in W().modal_operators]); ok(n + " : le viewer le suit pendant le geste", None not in (a, D["mi"]) and D["mi"][0] - a[0] > 8, (a, D["mi"])); photo("geste_" + n); ev(D["xy"][0] + 120, D["xy"][1], "LEFTMOUSE", "PRESS"); ev(D["xy"][0] + 120, D["xy"][1], "LEFTMOUSE", "RELEASE")
    return f
def apres_geste(n):
    def f():
        c, m = centre(n), D["mi"]; ok(n + " : relâché, il reste où on l'a mis", None not in (c, m) and abs(c[0] - m[0]) < 2 and abs(c[1] - m[1]) < 2, (m, c)); ok(n + " : et le calque a bougé pour de bon", S().objects[n].location.x - D["avant"][1][0] > .1, S().objects[n].location.x)
        ok(n + " : aucun décalage oublié", decale() == D["decale"], [q for q, v in decale().items() if v != D["decale"].get(q)]); D["calme"] = VV._vie["compte"]
    return f
def prend_cle():
    # tête posée sur une clé, calque pris en son centre : c'est la clé de la trajectoire qu'on tire
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    r = G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, A("VIEW_3D").spaces.active.region_3d, S().objects["Carré"].matrix_world.translation); D["avant"] = centre("Carré"), None; D["xy"] = int(r.x + q.x), int(r.y + q.y); ev(*D["xy"])
def cle_tiree():
    c, a = centre("Carré"), D["avant"][0]; ok("la clé est tirée", [m.bl_idname for m in W().modal_operators] == ["NEMO_KIT_OT_path"], [m.bl_idname for m in W().modal_operators]); ok("une clé tirée sur sa trajectoire se voit pendant le geste", None not in (a, c) and c[0] - a[0] > 20, (a, c)); D["mi"] = c; ev(D["xy"][0] + 90, D["xy"][1], "LEFTMOUSE", "RELEASE")
def cle_lachee(): c, m = centre("Carré"), D["mi"]; ok("relâchée, elle y reste", None not in (c, m) and abs(c[0] - m[0]) < 2, (m, c)); S().frame_set(12)
def cle_seule():
    # une clé changée sans toucher au calque : le viewer doit le voir aussi
    from bl_ext.user_default.nemo_kit import comp_lien
    o = S().objects["Carré"]; D["avant"] = centre("Carré"), None; A_ = o.animation_data.action; c = next(c for l in A_.layers for st in l.strips for b in st.channelbags for c in b.fcurves if c.data_path == "location" and c.array_index == 1)
    for k in c.keyframe_points: k.co.y += 1.5
    c.update(); A_.update_tag()
def cle_vue(): c, a = centre("Carré"), D["avant"][0]; ok("une clé changée se voit dans le viewer", None not in (c, a) and abs(c[1] - a[1]) > 8, (a, c)); photo("cle"); revient()
def revient():
    with vue(): comp_ui.go(bpy.context, D["B"])
def revenu(): ok("revenu dans la première compo, à l'image où elle était", S() == D["B"] and S().frame_current == 30, (S().name, S().frame_current))
# ---------- un calque qui en suit un autre par une expression : juste aussi là où sa compo est posée
def suiveur():
    from bl_ext.user_default.nemo_kit import expr_commandes
    o = ajoute("ELLIPSE", "Suiveur", color=(.95, .95, .1), s=.3); ok("l'expression est bonne", not expr_commandes.put(o, "location", 'thisComp.layer("Libre").transform.position + [300, 100]')); S().frame_set(12); bpy.ops.ed.undo_push(message="suiveur")
def reflet(n): return next(o for o in D["B"].objects if o is not None and o.name.startswith(n))
def ou_est(o):
    # sa place dans la compo d'origine, expression comprise, lue comme la lirait un rendu
    vl = next(s for s in (D["A"], D["B"]) if o.name in s.objects).view_layers[0]; vl.update(); e = o.evaluated_get(vl.depsgraph); q = e.location + e.delta_location; return round(q.x, 3), round(q.y, 3)
def juste(quand_):
    a, b, c, d = ou_est(D["A"].objects["Libre"]), ou_est(D["A"].objects["Suiveur"]), ou_est(reflet("Libre.")), ou_est(reflet("Suiveur.")); proche = lambda p, q: max(abs(p[0] - q[0]), abs(p[1] - q[1])) < .01
    ok(quand_ + " : le suiveur est juste chez lui", proche((a[0] + 3, a[1] - 1), b), (a, b)); ok(quand_ + " : et là où sa compo est posée", proche(a, c) and proche(b, d), (a, b, c, d))
def pendant_suit(n): b, d = ou_est(D["A"].objects["Suiveur"]), ou_est(reflet("Suiveur.")); ok(f"geste {n} : le suiveur suit déjà pendant qu'on tire", bool(W().modal_operators) and max(abs(b[0] - d[0]), abs(b[1] - d[1])) < .01 and b[0] - D["avant"][1][0] > 3.1, (b, d, D["avant"][1]))
def deplace(n): return [saisit("Libre"), rien, mene(40, 0), rien, mene(80, 0), *r3, rien, rien, lambda: pendant_suit(n), lambda: ev(D["xy"][0] + 80, D["xy"][1], "LEFTMOUSE", "PRESS"), lambda: ev(D["xy"][0] + 80, D["xy"][1], "LEFTMOUSE", "RELEASE"), *r3, att(), *r3, lambda: juste(f"geste {n}")]
def rendu(nom):
    # le film rendu pour de bon : le suiveur doit y être à sa place, d'après la compo d'origine
    s = D["B"]; s.render.filepath, s.render.resolution_percentage, s.render.image_settings.file_format = OUT + "/" + nom + ".png", 50, "PNG"; bpy.ops.render.render(write_still=True, scene=s.name)
    i = bpy.data.images.load(OUT + "/" + nom + ".png"); w, h = i.size; q = np.array(i.pixels[:], np.float32).reshape(h, w, 4); bpy.data.images.remove(i); y, x = np.nonzero((q[:, :, 0] > .7) & (q[:, :, 1] > .7) & (q[:, :, 2] < .45)); return (float(x.mean()) / w * 1280, float(y.mean()) / h * 720, len(x)) if len(x) else None
def ouvre_film(): revient()
def film_juste():
    juste("sa compo ouverte"); bpy.data.objects["Voile"].hide_render = True; k = reflet("Logo"); m = reflet("Suiveur.").matrix_world.translation; D["r"] = rendu("avant"); juste("après le rendu"); f = D["B"].frame_current; bl = D["A"].objects["Suiveur"]; print("PART rendu", D["r"], tuple(m), f)
    d = D["B"].camera.data.ortho_scale / 1280; ok("le rendu le montre à sa place", D["r"] and abs(D["r"][0] - 640 - m.x / d) < 4 and abs(D["r"][1] - 360 - m.y / d) < 4, (D["r"], 640 + m.x / d, 360 + m.y / d))
def rouvre(): D["blend"] = OUT + "/expr.blend"; bpy.ops.wm.save_as_mainfile(filepath=D["blend"]); bpy.ops.wm.open_mainfile(filepath=D["blend"])
def film_relu(): D["A"], D["B"] = bpy.data.scenes["Logo"], bpy.data.scenes["Film"]; juste("projet relu"); q = rendu("apres"); ok("projet relu : le même rendu", D["r"] and q and max(abs(a - b) for a, b in zip(q, D["r"])) < 4, (D["r"], q)); photo("expr_relu")
# ---------- la place des viewers et de leurs barres
def nouveau(): op("NEW")
def places(n):
    def f():
        s = S(); Z = {z[0]: z[3] for z in voir.zones()}; H = {k: voir.echelle(voir.etat[k], s, r) * s.render.resolution_y for k, r in Z.items()}
        ok(f"{n} viewers : chacun montre une image lisible", len(Z) == n and min(H.values()) > {1: 200, 2: 200, 3: 130, 4: 110}[n] / bpy.context.preferences.system.ui_scale, {k: (Z[k].width, Z[k].height, round(h)) for k, h in H.items()}); photo(f"places{n}")
    return f
def garde_zoom(): regle("ZOOM", "V1", "75"); voir.etat["V1"].centre = (12.0, -7.0); D["blend"] = OUT + "/zoom.blend"; bpy.ops.wm.save_as_mainfile(filepath=D["blend"]); bpy.ops.wm.open_mainfile(filepath=D["blend"])
def zoom_relu(): v = voir.etat.get("V1"); ok("projet relu : le zoom et le cadrage du viewer reviennent", v is not None and v.zoom and abs(v.zoom - .75) < .01 and abs(v.centre[0] - 12) < 1, v and (v.zoom, v.centre)); photo("zoom_relu")
# ---------- la barre du bas et les vues 3D
def d3(nom, k):
    with vue(): bpy.ops.nemo_kit.vue3d(vue=k, nom=nom)
def pied():
    a = next(z[2] for z in voir.zones() if z[0] == "V1"); h = {q.type: q for q in a.regions}; ok("la barre du bas", h["TOOL_HEADER"].alignment == "BOTTOM" and h["TOOL_HEADER"].height > 15 and h["HEADER"].alignment == "TOP", (h["TOOL_HEADER"].alignment, h["HEADER"].alignment))
    D["base"] = image(); recule(); photo("pied")
def recule():
    # deux calques écartés en profondeur, et une caméra en perspective : de côté, on doit les voir l'un devant l'autre
    s = S(); from bl_ext.user_default.nemo_kit import comp, layers; comp.deepen(s); L = [o for o in s.objects if o.type != "CAMERA" and not o.name.startswith("Nemo Kit")]; layers.set_3d(s, L, True, True); D["L"] = L; L[-1].location.z = 4; L[-1].rotation_euler.y = .6
def part(k="V1"):
    # ce qui n'est pas le fond, en % du viewer
    q = image(k)[:, :, :3].astype(float); return round(float((abs(q - q[2, 2]).max(2) > 12).mean() * 100), 2)
def cote(): D["cam"] = image(); d3("V1", "GAUCHE")
def aretes_():
    # un calque plat, de gauche : un trait debout, à sa hauteur ; une compo posée compte pour un calque
    from bl_ext.user_default.nemo_kit import vues3d, vues3d_calques as VC
    s, v, r, T = S(), voir.viewer("V1"), next(z for z in voir.zones() if z[0] == "V1")[3], []; vue_, proj = voir.regard(v, s, r); m, t = proj @ vue_, (r.width, r.height); N = {o.name for o in VC.calques(s)}
    ok("un contour par calque, compo posée comprise", N == {"Gros", "Voile", "Logo"}, N); VC.contours(type("P", (), {"line": lambda self, ab, c, w=1: T.append(ab)})(), VC.releve(s), m, t)
    E = [[vues3d.ecran(m, q, t) for q in ab] for ab in VC.aretes(s.objects["Gros"])]; X = [q[0] for ab in E for q in ab]; Y = [q[1] for ab in E for q in ab]
    ok("même par la tranche, il se voit", len(T) >= 12 and max(X) - min(X) < 1 and max(Y) - min(Y) > 20, (len(T), max(X) - min(X), max(Y) - min(Y)))
def cote_vu(): aretes_(); ok("de gauche, tout le viewer est dessiné", voir.etat["V1"].fait[3][0] == "GAUCHE" and .02 < part() < 60, part()); D["g"] = image(); photo("gauche"); d3("V1", "FACE")
def face_vue(): ok("de face, la compo se voit en entier", part() > 1 and not np.array_equal(image(), D["g"]), part()); photo("face"); d3("V1", "LIBRE1")
def libre_vue():
    k, _w, a, r = next(z for z in voir.zones() if z[0] == "V1"); D["xy"], D["q"], D["i"] = (r.x + r.width // 2, r.y + r.height // 2), voir.etat["V1"].angle().copy(), image(); photo("libre"); ev(*D["xy"], alt=True); ev(*D["xy"], "LEFTMOUSE", "PRESS", alt=True)
def tire(n): return lambda: ev(D["xy"][0] + n, D["xy"][1], alt=True)
def lache_(): ev(D["xy"][0] + 80, D["xy"][1], "LEFTMOUSE", "RELEASE")
def tournee():
    v = voir.etat["V1"]; ok("Alt+tirer tourne la vue", v.angle().rotation_difference(D["q"]).angle > .3 and v.vue == "LIBRE1", v.angle().rotation_difference(D["q"]).angle); ok("et l'image suit", image().shape != D["i"].shape or (abs(image().astype(float) - D["i"]) > 24).any()); photo("tournee"); d3("V1", "CAMERA")
def revenue(): pareil("la caméra : la même image qu'avant", image(), D["cam"])
def avance_(): regle("ALPHA", "V1"); regle("GUIDE", "V1", "safe"); regle("GUIDE", "V1", "thirds")
def alpha(): i = voir.etat["V1"].tex; b = i.read(); b.dimensions = i.width * i.height * 4; D["vide"] = int(np.frombuffer(b, np.uint8)[3::4].min()); damier()
def damier(): v = voir.etat["V1"]; ok("le damier : le vide est transparent", v.fait[4] and D["vide"] < 8 and not S().render.film_transparent, D["vide"]); photo("damier"); regle("ALPHA", "V1"); regle("COUCHE", "V1", "R"); voir.etat["V1"].expo = 1
def couche(): photo("rouge"); ok("rien ne change dans la compo", S().ak_channel == "RGB" and S().ak_exposure == 0 and not S().ak_alpha); regle("COUCHE", "V1", "RGB"); regle("EXPO0", "V1"); D["t"] = voir.etat["V1"].tex.width; regle("RES", "V1", "4")
def quart(): ok("un quart de la résolution", abs(voir.etat["V1"].tex.width - D["t"] / 4) < 2, (D["t"], voir.etat["V1"].tex.width)); regle("RES", "V1", "AUTO"); d3("", "DESSUS")
def grande():
    r3 = A("VIEW_3D").spaces.active.region_3d; ok("la vue principale passe au-dessus", r3.view_perspective == "ORTHO" and vues3d_ui.ici(bpy.context) == "DESSUS", (r3.view_perspective, vues3d_ui.ici(bpy.context))); photo("dessus"); d3("", "LIBRE2")
def grande_libre():
    ok("puis libre", vues3d_ui.ici(bpy.context) == "LIBRE2", vues3d_ui.ici(bpy.context)); photo("principale"); r = G("VIEW_3D", "WINDOW"); D["xy"], D["q"] = (r.x + r.width // 2, r.y + r.height // 2), A("VIEW_3D").spaces.active.region_3d.view_rotation.copy(); ev(*D["xy"], alt=True); ev(*D["xy"], "LEFTMOUSE", "PRESS", alt=True)
def grande_tournee():
    r3 = A("VIEW_3D").spaces.active.region_3d; ok("Alt+tirer la tourne aussi", r3.view_rotation.rotation_difference(D["q"]).angle > .3, r3.view_rotation.rotation_difference(D["q"]).angle); d3("", "CAMERA"); d3("V1", "DROITE")
def reste_note():
    ok("la caméra revient", vues3d_ui.ici(bpy.context) == "CAMERA"); D["blend"] = OUT + "/vues.blend"; bpy.ops.wm.save_as_mainfile(filepath=D["blend"]); bpy.ops.wm.open_mainfile(filepath=D["blend"])
def notee(): v = voir.etat.get("V1"); ok("projet relu : la vue et les repères du viewer reviennent", v is not None and v.vue == "DROITE" and v.reperes == {"safe", "thirds"}, v and (v.vue, v.reperes)); photo("vues_relu")
def ferme(): op("CLOSE", "V2"); op("CLOSE", "V1")
def fini(): Z = zones.zones(W().screen); ok("fermés, la compo reprend sa place", not any(voir.est(k) for k in Z) and not voir.etat, list(Z)); ok("rien ne reste dans le projet", voir.CLE not in W().screen); photo("fini")
if os.environ.get("DIAGV"):
    def dit(s, dg):
        if not VV._vie["occupe"]: print("DIAG", s.name, [(u.id.name, u.is_updated_geometry, u.is_updated_transform, u.is_updated_shading) for u in dg.updates][:6], VV._vie["compte"], round(time.time() % 1000, 1), flush=True)
    bpy.app.handlers.depsgraph_update_post.append(dit)
r3 = [rien] * 3; r8 = [rien] * 8
L = [monte, *r8, film, *r8, ref, ouvre, *r3, att(), range_, logo, *r3, att(), reste, retouche, *r3, att(), suivi]
if P == "fusion": i = L.index(ouvre); L[i:i] = [espionne]; i = L.index(logo); L[i:i] = [nettete, *r3, att(), nette, *r3, att()]
if P in ("simple", "fusion"): L += [*r8, repos, reserve, *r3, att(), gardees, avance, *r3, att(), suit, joue, *r8, lit, arrete, rien, reprend_, *r3, att(), ouvre_lui, *r3, compare]
if P in ("vues", "barre"):
    from bl_ext.user_default.nemo_kit import vues3d_ui
    geste = [tire(20), tire(50), tire(80), lache_]
    L = [monte, *r8, film, *r8, ouvre, *r8, att(), pied, *r3, att()]
    if P == "vues": L += [cote, *r3, att(), cote_vu, *r3, att(), face_vue, *r3, att(), libre_vue, *geste, *r3, att(), tournee, *r3, att(), revenue]
    else: L += [avance_, *r3, att(), alpha, *r3, att(), couche, *r3, att(), quart, *r3, grande, *r3, grande_libre, *geste, rien, grande_tournee, *r3, reste_note, *r8, att(), notee]
if P == "scene": L = [monte, *r8, film, *r8, plateau, *r8, ouvre, *r8, att(), scene_vue, *r8, scene_reste, *r8, att(), scene_tenue, *r8, att(), scene_suit, *r8, att(), scene_libre]
r2 = [rien] * 2
def geste_(n): return [saisit(n), rien, mene(40, 0), rien, mene(80, 0), rien, mene(120, 0), *r3, *r2, pendant(n), *r3, att(), apres_geste(n)]
if P == "geste": L = [monte, *r8, film, *r8, ouvre, *r3, att(), dans_logo, *r3, att(), dit_film, *geste_("Libre"), *r8, repos, *geste_("Carré"), *r8, repos, lambda: S().frame_set(0), *r8, att(), prend_cle, rien, lambda: ev(*D["xy"], "LEFTMOUSE", "PRESS"), rien, mene(30, 0), rien, mene(60, 0), rien, mene(90, 0), *r3, *r2, cle_tiree, *r3, att(), cle_lachee, *r3, att(), cle_seule, *r3, att(), cle_vue, *r8, revenu]
if P == "expr": L = [monte, *r8, film, *r8, ouvre, *r3, att(), logo, *r3, suiveur, *r8, att(), lambda: juste("posé"), *deplace(1), *deplace(2), *deplace(3), ouvre_film, *r8, film_juste, rouvre, *r8, *r8, film_relu]
if P == "place": L = [monte, *r8, film, *r8] + [q for n in (1, 2, 3, 4) for q in (nouveau, *r8, att(f"V{n}"), places(n))] + [garde_zoom, *r8, *r8, att(), zoom_relu]
if P == "deux": L += [ouvre_lui, *r3, libre, *r8, deux, *r3, att("V2"), calme_, *r8, repos, trois, *r3, att("V2"), zoome, souris, *r3, molette, appuie, bouge_, encore, lache, rien, tiree]
# ---------- le bouton de la barre : détacher, rattacher
def fenetre(k): return next((w for w in bpy.context.window_manager.windows if k in zones.zones(w.screen)), None)
def presse(k):
    """Clique le bouton, juste à gauche de la croix, dans la fenêtre où est ce viewer"""
    from ecran import simule
    w = fenetre(k); r = next(q for q in zones.zones(w.screen)[k].regions if q.type == "HEADER"); x, y = int(r.x + r.width - 2.4 * r.height), r.y + r.height // 2
    simule(w, type="MOUSEMOVE", value="NOTHING", x=x, y=y); simule(w, type="LEFTMOUSE", value="PRESS", x=x, y=y); simule(w, type="LEFTMOUSE", value="RELEASE", x=x, y=y)
def parti(): ok("le bouton détache le viewer dans sa fenêtre", floating.state("V1") == "FLOAT" and fenetre("V1") != W(), floating.state("V1")); ok("il montre toujours sa compo", voir.compo("V1") == S() and voir.etat["V1"].tex is not None)
def revenu(): ok("le même bouton le rattache", floating.state("V1") == "DOCK" and len(bpy.context.window_manager.windows) == 1, (floating.state("V1"), len(bpy.context.window_manager.windows))); ok("avec son image", voir.etat["V1"].tex is not None); photo("revenu")
def photo_f():
    with bpy.context.temp_override(window=fenetre("V1")): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=3); bpy.ops.screen.screenshot(filepath=OUT + "/dehors.png")
if P == "bouton": L = [monte, *r8, film, *r8, ouvre, *r8, att(), lambda: photo("dedans"), lambda: presse("V1"), *r8, *r8, att(), parti, photo_f, lambda: presse("V1"), *r8, *r8, att(), revenu]
if P == "projet": L += [libre, *r8, deux, *r3, att("V2"), detache, *r8, att("V2"), dehors, rentre, *r8, annule, *r8, apres, garde, *r8, *r8, att("V2"), relu, ferme, *r8, fini]
lance(L)
