"""Animer l'ordre des calques : la propriété Index, lue dans des images rendues"""
DIT = {"profondeur Z": ("Z depth", "Z 轴深度")}
import sys, os, time, subprocess; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.environ["AK_TESTS"] + "/t_precomp_lot.py").read().split("def place()")[0])
from bl_ext.user_default.nemo_kit import dossiers_lus
from bl_ext.user_default.nemo_kit import index, index_ui, paint, mattes, units, exprs, expr_commandes, press, traj
from bl_ext.user_default.nemo_kit.mouse import stopwatch
C = bpy.context
COUL = {"R": (1, 0, 0), "V": (0, 1, 0), "B": (0, 0, 1), "J": (1, 1, 0), "M": (1, 0, 1), "C": (0, 1, 1)}
def carre(n, genre="RECT", s=.5, **k): return lay(genre, n, COUL[n[0]], s=s, **k)
def pile(noms="RVB", **k): compo(); return [carre(n, **k) for n in reversed(noms)][::-1]        # le premier devant
def cle(o, *K):
    for f, v in K: index.key(o, f, v)
def coul(p): return next((n for n, c in COUL.items() if all(abs(a - b * 255) < 25 for a, b in zip(p, c))), tuple(p[:3]))
def vu(f, x=240, y=135): return coul(R_("i", f)(x, y))
def film(F, **k): return "".join(str(vu(f, **k)) for f in F)
def z(o): return round(o.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.z, 4)
def ordre(L, f): sc.frame_set(f); return "".join(o.name[0] for o in sorted(L, key=lambda o: -z(o)))

def base():
    r, v, b = L = pile(); ok("depart : le premier de la liste devant", vu(1) == "R")
    cle(b, (1, 3), (10, 1), (20, 2)); q = [ordre(L, f) for f in (1, 9, 10, 19, 20, 40)]
    ok("rangs exacts, les autres se decalent", q == ["RVB", "RVB", "BRV", "BRV", "RBV", "RBV"], q)
    ok("pixels rendus", film((1, 9, 10, 19, 20)) == "RRBBR", film((1, 9, 10, 19, 20)))
    fc = index.curve(b); ok("cles maintenues", all(k.interpolation == "CONSTANT" for k in fc.keyframe_points)); ok("position intacte", b.location.z == 0)
    for k in fc.keyframe_points: k.interpolation = "BEZIER"
    b.update_tag(); C.view_layer.update(); ok("un lissage n'y fait rien", all(k.interpolation == "CONSTANT" for k in index.curve(b).keyframe_points))
    for k in index.curve(b).keyframe_points: k.co.x += 5
    b.update_tag(); C.view_layer.update(); q = [ordre(L, f) for f in (14, 15)]; ok("cles deplacees : la pile suit sans rien demander", q == ["RVB", "BRV"], q)
    cle(r, (1, 1), (15, 3)); q = [ordre(L, f) for f in (1, 15, 25)]; ok("deux calques animes", q == ["RVB", "BVR", "VBR"], q)
    cle(v, (1, 1)); q = ordre(L, 1); ok("meme numero : pas de doublon de profondeur", len({z(o) for o in L}) == 3, q)

def cent():
    r, v, b = pile(); T.pick(C, [b]); sc.frame_set(12); bpy.ops.nemo_kit.index(do="FRONT"); k = [(q.co.x, q.co.y) for q in index.curve(b).keyframe_points]
    ok("passer devant : la place d'avant est gardee", k == [(sc.frame_start, 3), (12, 1)], k); ok("la ligne se montre", index.PATH in T.shown(b) and index.PATH in T.base_props(b)); ok("nom et valeur", T.name_of(index.PATH) == "Index" and T.value_cells(b, index.PATH) == [(None, "1")], T.value_cells(b, index.PATH))
    sc.frame_set(20); bpy.ops.nemo_kit.index(do="BACK"); sc.frame_set(30); bpy.ops.nemo_kit.index(do="FRONT"); sc.frame_set(35); bpy.ops.nemo_kit.index(do="HOME"); ok("devant, derriere, sa place", film((5, 12, 20, 30, 35)) == "RBRBR", film((5, 12, 20, 30, 35)))
    sc.frame_set(40); T.write_value(b, index.PATH, None, 1.2); T.key_if_animated(C, b, index.PATH, None); C.view_layer.update(); ok("tirer la valeur pose une cle", film((39, 40)) == "RB" and len(index.curve(b).keyframe_points) == 6, film((39, 40)))
    stopwatch(C, b, index.PATH); C.view_layer.update(); ok("chronometre coupe : la liste decide", film((1, 12, 40)) == "RRR" and not index.mine(b) and index.get(b) == 3, (index.get(b), len(index.mine(b))))
    T.write_value(b, index.PATH, None, 1); ok("sans cle, l'Index range la liste", dossiers_lus.ordered(sc)[0] == b and vu(1) == "B", [o.name for o in dossiers_lus.ordered(sc)])
    bpy.ops.nemo_kit.index(do="OFF"); ok("retire : plus aucune trace", index.KEY not in b and index.FLAG not in sc and not any(index.mine(o) for o in sc.objects) and index.PATH not in T.shown(b))
    n = lay("NULL", "N"); T.pick(C, [n])
    try: r = bpy.ops.nemo_kit.index(do="ANIM")
    except RuntimeError: r = {"CANCELLED"}
    ok("un nul est refuse", r == {"CANCELLED"} and index.KEY not in n)

def sortes():
    compo(); r = lay("RECT", "R", COUL["R"], s=.5); t = lay("TEXT", "V", COUL["V"]); t.data.body = "■"; t.data.size = 4; so = lay("SOLID", "B", COUL["B"]); e = lay("ELLIPSE", "J", COUL["J"], s=.5)
    im = bpy.data.images.new("im", 64, 64); im.pixels = [1, 0, 1, 1] * 4096; im.filepath_raw = OUT + "/im.png"; im.file_format = "PNG"; im.save()
    bpy.ops.nemo_kit.import_footage(filepath=OUT + "/im.png"); m = C.object; m.name = "M"; m.scale = (4, 4, 1)
    p = paint.new_layer(C, "C"); d = p.data.layers[0].frames[0].drawing; d.add_strokes([2]); s = d.strokes[0]
    for a, x in zip(s.points, (-2, 2)): a.position, a.radius, a.opacity, a.vertex_color = (x, 0, 0), .8, 1, (0, 1, 1, 1)
    d.tag_positions_changed(); p.data.update_tag(); tri(); L = [p, m, e, so, t, r]; ok("trait 2D, image, ellipse, solide, texte, rectangle", [o.name for o in dossiers_lus.ordered(sc) if o.type != "CAMERA"] == [o.name for o in L], [o.name for o in dossiers_lus.ordered(sc)])
    for i, o in enumerate(L): cle(o, (1, i + 1), (5 + 5 * i, 1), (10 + 5 * i, i + 1))
    got = film([5 + 5 * i for i in range(6)]); ok("chaque sorte de calque passe devant a son tour", got == "CMJB" + got[4] + "R", got); ok("le texte aussi", ordre(L, 25)[0] == "V", ordre(L, 25))

def dossiers():
    compo(); r, v, b, j = [carre(n) for n in "JBVR"][::-1]; c = folders.new(C, [v, b]); k = precomp.ctl(c); tri(); ok("dossier au milieu", ordre([r, v, b, j], 1) == "RVBJ", ordre([r, v, b, j], 1)); L = [r, v, b, j]
    T.pick(C, [k]); sc.frame_set(10); bpy.ops.nemo_kit.index(do="FRONT"); sc.frame_set(20); bpy.ops.nemo_kit.index(do="BACK"); q = [ordre(L, f) for f in (1, 10, 20)]; ok("le dossier entier passe devant puis derriere", q == ["RVBJ", "VBRJ", "RJVB"], q); ok("pixels", film((1, 10, 20)) == "RVR", film((1, 10, 20)))
    ok("la ligne Index du dossier", index.PATH in T.shown(k) and T.value_cells(k, index.PATH)[0][1] == "3", T.value_cells(k, index.PATH))
    cle(b, (1, 3), (10, 2)); q = [ordre(L, f) for f in (1, 10, 20)]; ok("un calque bouge dans son dossier, deplace lui aussi", q == ["RVBJ", "BVRJ", "RJBV"], q)
    cle(b, (30, 1), (35, 9)); q = [ordre(L, f) for f in (30, 35)]; ok("il ne sort pas de son dossier", q == ["RJBV", "RJVB"], q)
    cle(r, (1, 1), (5, 3)); q = ordre(L, 5); ok("un calque ne se glisse pas dans un dossier : il passe derriere", q == "VBRJ" , q)
    fx.add(C, k, "shadow"); tri(); b0 = k[precomp.BACK]; q = []
    for f in (1, 10, 20): sc.frame_set(f); q.append(round(min(z(v), z(b)) - z(b0), 4))
    ok("l'ombre du dossier reste juste dessous", q == [.005] * 3, q)
    sc.ak_dans = c.name; ok("dossier ouvert seul : numeros a partir de 1", index.shift(b) == 1, index.shift(b)); sc.ak_dans = ""

def caches():
    r, v, b = pile(); m = lay("ELLIPSE", "Cm", s=.2); tri(); mattes.give(C, b, m); tri(); cle(b, (1, 4), (10, 1)); ok("un calque a cache passe devant, toujours decoupe", (vu(1), vu(10), vu(10, 150, 135)) == ("R", "B", "R"), (vu(1), vu(10), vu(10, 150, 135)))
    c = folders.new(C, [v]); tri(); mattes.give(C, precomp.ctl(c), m); tri(); cle(precomp.ctl(c), (1, 3), (15, 1)); q = vu(15), vu(15, 150, 135); ok("un dossier a cache aussi", q == ("V", "R"), q)
    cle(m, (1, 1), (15, 4)); q = vu(15), vu(15, 150, 135); ok("le rang du cache lui-meme n'y change rien", q == ("V", "R"), q)

def trois_d():
    compo(mode="3D"); r, v, b = [carre(n) for n in "BVR"][::-1]; m = carre("M"); layers.set_3d(sc, [m], True); m.location.z = 1; tri(); cle(b, (1, 4), (10, 2)); ok("un calque 3D devant garde sa profondeur", film((1, 10)) == "MM" and m.delta_location.z == 0, film((1, 10)))
    m.location.z = -1; tri(); ok("derriere : la pile 2D se voit", film((1, 10)) == "RB", film((1, 10))); T.pick(C, [m])
    try: q = bpy.ops.nemo_kit.index(do="ANIM")
    except RuntimeError: q = {"CANCELLED"}
    ok("sur un calque 3D : refuse, avec la raison", q == {"CANCELLED"} and "profondeur Z" in index.able(m)); layers.set_3d(sc, [b], True); tri(); ok("passe en 3D : sorti de la pile", not index.mine(b) and b.delta_location.z == 0, (len(index.mine(b)), b.delta_location.z)); layers.set_3d(sc, [b], False); tri(); ok("repasse en 2D : son Index revient", film((1, 10)) == "RB", film((1, 10)))

def parents():
    r, v, b = L = pile(); T.attach(v, b); tri(); q = [z(o) for o in L]; ok("parente : meme pile", q == [.03, .02, .01], q)
    cle(b, (1, 3), (10, 1)); sc.frame_set(10); C.view_layer.update(); q = [z(o) for o in L]; ok("le parent passe devant sans emporter son enfant", q == [.02, .01, .03], q)
    n = lay("NULL", "N"); T.attach(n, b); T.attach(r, n); tri(); q = [ordre(L, f) for f in (1, 10)]; ok("avec un nul entre les deux", q == ["RVB", "BRV"], q)
    r2, v2, b2 = L = pile(); T.attach(v2, b2); folders.put(sc, [b2], None, r2); tri(); q = [z(o) for o in (b2, r2, v2)]; ok("sans Index : changer l'ordre d'un parent n'emporte plus l'enfant", q == [.03, .02, .01], q)
    a = lay("ELLIPSE", "C", COUL["C"], s=.4); traj_ = a.location.copy(); a.keyframe_insert("location", frame=1); a.location = (1, 1, 0); a.keyframe_insert("location", frame=20); a[traj.KEY] = [0.0]; traj.settle(a, True); cle(a, (1, 1), (10, 4)); traj.forget(a); C.view_layer.update(); ok("la trajectoire courbe ne touche pas au rang", len(index.mine(a)) == 1, len(index.mine(a)))

def liste():
    r, v, b = L = pile(); cle(b, (1, 3), (10, 1), (20, 2)); K = lambda o: [round(k.co.y) for k in index.curve(o).keyframe_points]
    m = carre("M"); C.view_layer.update(); ok("un calque ajoute dessus decale les numeros", K(b) == [4, 2, 3], K(b)); q = [ordre([*L, m], f) for f in (1, 10, 20)]; ok("chacun garde ses voisins", q == ["MRVB", "MBRV", "MRBV"], q)
    m.name = "Mauve"; C.view_layer.update(); ok("renommer ne change rien", K(b) == [4, 2, 3], K(b)); folders.put(sc, [m], None, None); tri(); q = [ordre([*L, m], f) for f in (1, 10, 20)]; ok("descendre un calque : les autres gardent leurs voisins", q == ["RVBM", "BRVM", "RBVM"] and K(b) == [3, 1, 2], (q, K(b)))
    folders.put(sc, [m], None, r); bpy.data.objects.remove(m); C.view_layer.update(); ok("supprime : les numeros reviennent", K(b) == [3, 1, 2], K(b)); T.pick(C, [b]); bpy.ops.nemo_kit.duplicate(); d = C.object; C.view_layer.update(); L4 = [r, v, b, d]
    sc.frame_set(10); ok("dupliquer : la copie a ses cles, sans doublon de profondeur", d != b and index.keyed(d) and len({z(o) for o in L4}) == 4 and index.curve(d) != index.curve(b), [(o.name, z(o)) for o in L4]); K0 = K(b); index_ui.off(d); index.sync(sc); ok("copie sans Index : l'original garde le sien", K(b) == K0 and index.keyed(b))
    for o in (b,): bpy.data.objects.remove(o)
    index.sync(sc); layers.sync_stack(sc); ok("le dernier calque anime supprime : tout est rendu", index.FLAG not in sc and not any(index.mine(o) for o in sc.objects), [o.name for o in sc.objects if index.mine(o)])

def annule():
    r, v, b = pile(); T.pick(C, [b]); bpy.ops.ed.undo_push(message="depart"); sc.frame_set(10); bpy.ops.nemo_kit.index("EXEC_DEFAULT", True, do="FRONT"); a = film((1, 10)); bpy.ops.ed.undo(); globals()["sc"] = C.scene; import commun; commun.sc = sc; o = bpy.data.objects["B"]; C.view_layer.update()
    ok("annuler", a == "RB" and index.KEY not in o and not index.mine(o) and film((1, 10)) == "RR", (a, film((1, 10)))); bpy.ops.ed.redo(); globals()["sc"] = C.scene; commun.sc = sc; C.view_layer.update(); o = bpy.data.objects["B"]; ok("retablir", index.keyed(o) and film((1, 10)) == "RB", film((1, 10)))

def expression():
    r, v, b = pile(); index.key(b, 1, 3)
    if not exprs.js.available(): return
    e = expr_commandes.put(b, index.PATH, "time < 0.4 ? 3 : 1"); C.view_layer.update(); index.sync(sc); ok("une expression commande l'Index", not e and film((3, 30)) == "RB", (e, film((3, 30)))); from bl_ext.user_default.nemo_kit import links
    ok("le pickwhip est refuse, avec la raison", "Index" in (links.put(b, index.PATH, None, "valeur", r, units.OPA) or ""))

def fichier():
    r, v, b = pile(); c = folders.new(C, [r, v]); k = precomp.ctl(c); fx.add(C, k, "shadow"); tri(); cle(b, (1, 3), (10, 1), (20, 3)); cle(v, (1, 2), (15, 1)); F = (1, 9, 10, 15, 19, 20, 30); a = film(F); p = OUT + "/index.blend"; bpy.ops.wm.save_as_mainfile(filepath=p); ok("avant d'enregistrer", a == "RRBBBVV", a)
    env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = OUT + "/vide"; os.makedirs(OUT + "/vide", exist_ok=True); os.makedirs(OUT + "/nu", exist_ok=True)
    x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", p, "-o", OUT + "/nu/f_####", "-F", "PNG", "-s", "1", "-e", "30", "-a"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=80 * 2 * float(os.environ.get("LENT", 1)))
    def lu(f): i = bpy.data.images.load(f"{OUT}/nu/f_{f:04d}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"; w = i.size[0]; q = i.pixels[(135 * w + 240) * 4:][:3] if False else [i.pixels[(135 * w + 240) * 4 + j] for j in range(3)]; return coul([u * 255 for u in q])
    n = "".join(str(lu(f)) for f in F); ok("rendu en arriere-plan, sans Nemo Kit, image par image", n == a, (n, x.stderr[-200:]))
    bpy.ops.wm.open_mainfile(filepath=p); globals()["sc"] = C.scene; import commun; commun.sc = sc; ok("rouvert : memes images", film(F) == a, film(F)); o = bpy.data.objects["B"]; ok("rouvert : cles et ligne", index.keyed(o)); cle(o, (25, 1)); ok("rouvert : une nouvelle cle marche", vu(25) == "B")
    sc.render.use_motion_blur = True; ok("flou de mouvement : coupe nette", film((9, 10, 19, 20)) == "RBBV", film((9, 10, 19, 20))); sc.render.use_motion_blur = False

def temps():
    def mesure(anime):
        compo(); L = [carre(n, s=.3) for n in "RVBJMC" * 10]; sc.frame_end = 100; tri()
        if anime:
            for j, o in enumerate(L[::6]): cle(o, *((1 + 7 * i + j, 1 + (13 * i + 5 * j) % 60) for i in range(12)))
        D = C.evaluated_depsgraph_get(); sc.frame_set(1); best = []
        for _ in range(3):
            t0 = time.perf_counter()
            for f in range(1, 101): sc.frame_set(f)
            best.append((time.perf_counter() - t0) * 10)
        t0 = time.perf_counter(); [layers.sync_stack(sc) for _ in range(10)]; return min(best), (time.perf_counter() - t0) * 100
    a, b = mesure(False), mesure(True); ok("60 calques, temps par image sans puis avec Index (ms)", b[0] < a[0] + 3, [round(q, 2) for q in (a[0], b[0])]); ok("mise a jour de la pile sans puis avec (ms)", b[1] < 30, [round(q, 2) for q in (a[1], b[1])])
    n = 20000; t0 = time.perf_counter(); index_ui.off  # sans Index : la veille ne lit qu'une propriété de la compo
    compo(); t0 = time.perf_counter(); [index._watch(sc) for _ in range(n)]; ok("personne ne s'en sert : cout de la veille (microsecondes)", (time.perf_counter() - t0) / n * 1e6 < 5, round((time.perf_counter() - t0) / n * 1e6, 2))

def suivi():
    from bl_ext.user_default.nemo_kit import rig, web
    r, v, b = L = pile(); a = lay("ELLIPSE", "C", COUL["C"], s=.4); [rig.add_pin(C, b, x, 0) for x in (-1, 1)]; rig.build(b); n = rig.add_null(C, b, 0, 0); n.name = "N"; tri()
    e = carre("M", s=.3); T.attach(e, n); tri(); q = sorted(len({z(o) for o in (r, v, b, a, e)}) for _ in (0,)); ok("un calque parente a un nul suiveur a son propre rang", q == [5], [(o.name, z(o)) for o in (r, v, b, a, e, n)])
    cle(e, (1, 1), (10, 5)); cle(n, (1, 1)); cle(b, (1, 5), (10, 1)); q = ordre([r, v, b, a, e], 1), ordre([r, v, b, a, e], 10); ok("nul suiveur, son calque et la forme animes", q[0][0] == "M" and q[1][0] == "B", q)
    v2 = lay("RECT", "V2", COUL["V"], s=.5); fx.add(C, v2, "stroke"); T.pick(C, [v2]); bpy.ops.nemo_kit.attach(where="1", new="ARROW"); f = C.object; f.name = "Fleche"; tri(); k = next(c for c in f.constraints if c.name == "AK Suivre · rang")
    cle(f, (1, 1), (10, 7)); q = []
    for g in (1, 10): sc.frame_set(g); m = f.evaluated_get(C.evaluated_depsgraph_get()); q.append(round(m.matrix_world.translation.z - m.delta_location.z, 5)); q.append(sum(z(o) > z(f) for o in (r, v, b, a, e, v2)))
    ok("un calque qui suit un trace change de rang aussi", q[0] == q[2] == 0 and q[1] == 0 and q[3] > 2, q)
    index_ui.off(f); index.sync(sc); index_ui.off(e); index_ui.off(b); index_ui.off(n) if index.KEY in n else None; index.sync(sc); ok("contraintes rendues a la pile fixe", not any(index.mine(o) for o in sc.objects), [o.name for o in sc.objects if index.mine(o)]); tri(); ok("rang fixe retrouve", abs(z(f) - f.delta_location.z) < 1e-5, (z(f), f.delta_location.z))
seul = os.environ.get("PARTIE")
for f in (base, cent, sortes, dossiers, caches, trois_d, parents, liste, annule, expression, suivi, fichier, temps):
    if not seul or f.__name__ in seul.split(","): essai(f)
