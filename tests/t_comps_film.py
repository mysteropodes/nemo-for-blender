"""Sans fenêtre : une compo posée « par sa caméra ». Blender la filme avec sa caméra, ses lumières et son décor ; ici, elle n'est qu'une image."""
import os
exec(open(os.path.join(os.environ["AK_TESTS"], "t_comps.py")).read().split("\nfor f in ([globals()")[0])
from bl_ext.user_default.nemo_kit import film_rendu, filmed, fusion, fusion_ordre
_vide = vide
def vide():
    """Rien des essais d'avant, dossiers compris"""
    A = _vide()
    for c in list(D.collections): D.collections.remove(c)
    return A
def decor(nom="Scène", w=480, h=270, monde=None, lampe=True):
    """Une compo en volume : un cube et un sol éclairés, une caméra qui tourne"""
    s = neuve(nom, w, h); me = D.meshes.new("Cube"); import bmesh; b = bmesh.new(); bmesh.ops.create_cube(b, size=2); b.to_mesh(me); b.free(); o = O.new("Cube", me); s.collection.objects.link(o); m = D.materials.new("Rouge"); next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.8, .1, .05, 1); me.materials.append(m)
    lin(o, "rotation_euler", (1, 0), (50, 2), i=2)
    if lampe: l = D.lights.new("Lampe", "SUN"); l.energy = 3; q = O.new("Lampe", l); q.rotation_euler = (.6, .4, 0); s.collection.objects.link(q)
    c = s.camera; c.data.type = "PERSP"; c.data.lens = 40; c.location = (0, -7, 3); c.rotation_euler = (1.17, 0, 0); lin(c, "location", (1, -1.5), (50, 1.5), i=0); lin(c.data, "shift_x", (1, 0), (50, .1))
    if monde: s.world = D.worlds.new("Ciel"); s.world.color = monde; next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (*monde, 1)
    tri(); return s
def seule(s, nom, f):
    """La compo rendue seule, sur fond noir comme celui de l'hôte"""
    va(s); return px(nom, f)
def base_film():
    A = vide(); B = decor(); ref = {f: seule(B, f"fref{f}", f) for f in (1, 12, 30)}; ok("la scène se voit", ref[1][..., 0].max() > 100, ref[1][..., :3].max())
    ok("elle demande sa caméra", filmed.needs(B)); va(A); t = time.perf_counter(); k = cl.place(C, B); dt = (time.perf_counter() - t) * 1000; tri(); c = precomp.folder(k, A)
    ok("posée par sa caméra, toute seule", filmed.on(k) and k.get(precomp.SHEET) is not None and c.hide_render, f"{dt:.0f} ms"); ok("caméra et lumière suivent", {"Cube", "Lampe"} <= set(membres(k)) and any(o.type == "CAMERA" for o in c.all_objects), list(membres(k)))
    ok("la caméra d'ici reste la sienne", comp.comp_camera(A) == A.camera and cl.OF not in A.camera)
    r = {f: ecart(px(f"film{f}", f), ref[f]) for f in ref}; ok("même image que la compo seule", all(v[1] < 40 for v in r.values()), r)
    ok("rien ne reste du rendu", not [x.name for L in (D.scenes, D.objects, D.materials, D.meshes, D.cameras) for x in L if x.name.startswith(fusion.TEMP)], [x.name for L in (D.scenes, D.objects, D.materials, D.meshes, D.cameras) for x in L if x.name.startswith(fusion.TEMP)])
    ok("rien à refaire", not cl.settle(A) and not precomp.settle(A) and not cl.owed(A))
def pose(B, **q):
    k = cl.place(C, B, **q); tri(); return k
def filme(k, on=True): k.ak_par_camera = on; tri(); return k
def temps():
    A = vide(); B = decor(); ref = {f: seule(B, f"tref{f}", f) for f in (1, 12, 30)}; va(A); k = pose(B, frame=11); r = {f: ecart(px(f"tfilm{f}", f + 10), ref[f]) for f in ref}; ok("posée 10 images plus tard : caméra, cube et lumière à son heure", all(v[1] < 40 for v in r.values()), r)
    p = px("tavant", 5); ok("rien avant son entrée", p[..., :3].max() <= 1, p[..., :3].max())
    q = pose(B); precomp.folder(k, A).ak_hide = True; r = ecart(px("tdeux", 12), ref[12]); ok("posée deux fois, chacune son heure", r[1] < 40, r)
def monde():
    A = vide(); B = decor(monde=(.1, .3, .6)); ref = seule(B, "mref", 20); va(A); k = pose(B); p = px("mfilm", 20); r = ecart(p[1:-1, 1:-1], ref[1:-1, 1:-1]); ok("avec son décor, fond compris", r[1] < 40 and p[2, 2, 2] > 100, (r, p[2, 2]))
def taille():
    for n, w, h in (("Carrée", 270, 270), ("Haute", 150, 270), ("Large", 480, 120), ("Double", 960, 540)):
        A = vide(); B = decor(n, w, h); ref = seule(B, "lref", 25); va(A); k = pose(B)
        if n == "Double": k.scale = (.5, .5, 1); k.update_tag(); ref = ref.reshape(270, 2, 480, 2, 4).mean(axis=(1, 3))
        p = px("l" + n, 25); H, W = min(h, 270), min(w, 480); y, x = (270 - H) // 2, (480 - W) // 2; z = p[y:y + H, x:x + W].copy(); r = ecart(z[1:-1, 1:-1], ref[1:-1, 1:-1]); p[max(0, y - 1):y + H + 1, max(0, x - 1):x + W + 1] = 0; ok(f"{n} : cadrée comme chez elle, rien autour", (r[1] < 60 if n != "Double" else np.abs(z - ref).mean() < 1.2) and p[..., :3].max() <= 1, (r, round(float(np.abs(z - ref).mean()), 2), p[..., :3].max()))
def pareil():
    """Une compo à plat donne la même image filmée ou d'un bloc : tout ce que reçoit le calque-compo se compare ainsi"""
    A = vide(); B = logo(); va(A); f = lay("SOLID", "Fond", (.1, .25, .4), s=1); k = pose(B); c = precomp.folder(k, A); ok("à plat : pas filmée d'office", not filmed.on(k)); h = lay("RECT", "Devant", (0, .4, 0), .9, .2, .1); tri()
    def vus(nom, tol=60, img=None, seuil=70):
        q = "p_" + "".join(x for x in nom if x.isalnum() and x.isascii())[:14]; a = px(q + "0", img or 20); filme(k); b = px(q + "1", img or 20); filme(k, False); r = ecart(a[1:-1, 1:-1], b[1:-1, 1:-1]); ok(nom, r[1] <= tol and r[0] < seuil, r); return a, b
    a0, _b = vus("entre deux calques", 200)
    k["ak_opacite"] = 40.0; k.update_tag(); vus("opacité"); k["ak_opacite"] = 100.0; k.update_tag()
    k.location.x, k.location.y, k.rotation_euler.z = .4, -.2, .3; k.scale = (.7, .7, 1); k.update_tag(); vus("déplacée, tournée, réduite", 2000); k.location.z = 3; k.rotation_euler.x = .8; k.update_tag(); vus("penchée en 3D", 5000, seuil=256)      # chez elle, tout est sur un seul plan : pas de décalage entre ses calques, 1 ou 2 pixels
    k.location.z = 0; k.rotation_euler = (0, 0, 0); k.location.x = k.location.y = 0; k.scale = (1, 1, 1); k.update_tag()
    for m in ("ADD", "MULTIPLY", "DIFFERENCE"): c.ak_mode = m; tri(); vus("mode " + m)
    c.ak_mode = "NORMAL"; h.active_material.ak_mode = "SCREEN"; tri(); vus("un calque fondu par-dessus", 200); h.active_material.ak_mode = "NORMAL"
    for e, q in (("blur", {"rayon": 12.0}), ("hue", {"teinte": 90.0}), ("fill", {}), ("invert", {}), ("tint", {}), ("wipe", {}), ("levels", {}), ("mosaic", {})):
        i = fx.add(C, k, e)
        for n, v in q.items(): k[fx.prop(i, n)] = v
        k.update_tag(); tri(); vus("effet " + e, 800) if fusion.LIVE or e not in fusion_ordre.GROUPED else None; fx.drop(k, i); fx.save(k, []); tri()      # en 5.2, un bloc ordinaire les prend calque par calque
    r = ecart(px("pfin", 20), a0); ok("tout remis : même image qu'au début", r[1] == 0, r)
def penchee():
    """À demi effacée et penchée : elle seule s'efface, pas le calque du dessous"""
    A = vide(); B = logo(); va(A); f = lay("SOLID", "Fond", (.1, .25, .4), s=1); tri(); nu = px("q0", 20); k = pose(B); k["ak_opacite"] = 50.0; k.scale = (.7, .7, 1)
    for n, on in (("filmée", True), ("à plat", False)):
        filme(k, on)
        for t in (.3, .7, 1.2): k.rotation_euler.y = t; k.update_tag(); p = px("q1", 20); ok(f"{n}, penchée de {t} : le fond reste entier", np.abs(p[5:40, 5:40] - nu[5:40, 5:40]).max() <= 1, (nu[9, 9], p[9, 9]))
def dedans():
    A = vide(); B = decor(); f = lay("SOLID", "Aplat", (.2, .5, .2), s=.3); f["ak_3d"] = 1; f.location = (0, -1.5, 1.2); f.rotation_euler = (1.4, 0, 0); f.active_material.ak_mode = "ADD"; tri(); ref = seule(B, "dref", 20); va(A); k = pose(B); r = ecart(px("dfilm", 20), ref); ok("un mode de fusion dans la compo filmée", r[1] < 60, r)
def niveaux3():
    A = vide(); B = decor(); M = neuve("Milieu"); g = lay("SOLID", "Bleu", (0, .1, .5), s=1); k = pose(B, frame=6); k.scale = (.6, .6, 1); k.rotation_euler.y = .5; k.update_tag(); tri(); ref = seule(M, "nref", 20); ok("filmée au milieu", ref[..., 0].max() > 60, ref[..., 0].max())
    va(A); q = pose(M, frame=4); ok("celle du milieu se pose à plat", not filmed.on(q) and len(filmed.films(A)) == 1); r = ecart(px("nplat", 23), ref); ok("trois niveaux, la dernière filmée", r[1] < 120, r)
    filme(q); r = ecart(px("nfilm", 23)[1:-1, 1:-1], ref[1:-1, 1:-1]); ok("trois niveaux, toutes filmées", r[1] < 120 and len(filmed.films(A)) == 2, r); ok("rien à refaire", not cl.settle(A) and not cl.owed(A))
def bascule():
    A = vide(); B = decor(); va(A); n0 = len(B.objects); k = pose(B); n = len(O); w = [tuple(round(v, 4) for r in o.matrix_basis for v in r) for o in B.objects]
    filme(k, False); c = precomp.folder(k, A); ok("décochée : ses calques parmi ceux d'ici", not c.hide_render and not any(o.type in {"CAMERA", "LIGHT"} for o in c.all_objects) and k.get(precomp.SHEET) is None and all(o.parent == k for o in c.objects if not precomp.inner(o)))
    ok("l'origine n'a rien perdu", len(B.objects) == n0 and w == [tuple(round(v, 4) for r in o.matrix_basis for v in r) for o in B.objects] and B.camera is not None); filme(k); ok("recochée : comme avant", len(O) == n and filmed.on(k), (n, len(O)))
    ref = seule(B, "bref", 20); va(A); r = ecart(px("bfilm", 20), ref); ok("même image après l'aller-retour", r[1] < 40, r); m = membres(k); m["Cube"].scale = (.5, .5, .5); m["Cube"].update_tag(); tri(); ok("réglé ici : remonte", abs(O["Cube"].scale.x - .5) < 1e-5)
    va(B); O["Lampe"].data.energy = 9; O["Cube"].location.z = .4; tri(); ref = seule(B, "bref2", 20); va(A); tri(); r = ecart(px("bfilm2", 20), ref); ok("réglé là-bas : redescend, lumière comprise", r[1] < 40, r)
def gestes3():
    A = vide(); B = decor(); va(A); k = pose(B); op = bpy.ops.nemo_kit; n = len(O); T.pick(C, [k]); op.duplicate(); tri(); U = cl.uses(A); ok("dupliquée : sa propre feuille", len(U) == 2 and all(filmed.on(u) and u.get(precomp.SHEET) for u in U) and U[0][precomp.SHEET] != U[1][precomp.SHEET], len(U))
    ref = seule(B, "gref", 20); va(A); r = ecart(px("gdeux", 20), ref); ok("deux images superposées : seuls les bords se renforcent", r[0] < 70, r); T.pick(C, [next(u for u in U if u != k)]); op.folder(do="DELETE"); tri(); ok("supprimée sans restes", len(cl.uses(A)) == 1 and len(O) == n, (n, len(O)))
    q = precomp.folder(k, A); f = folders.new(C, [q], "Boîte"); tri(); kk = precomp.ctl(f); kk["ak_opacite"] = 50.0; kk.update_tag(); p = px("gboite", 20); ok("rangée dans un dossier à 50 %", 20 < p[..., 0].max() < ref[..., 0].max(), (p[..., 0].max(), ref[..., 0].max())); kk["ak_opacite"] = 100.0; kk.update_tag(); r = ecart(px("gboite2", 20), ref); ok("puis à 100 %", r[1] < 60, r)
    m = lay("RECT", "Cache", s=.3); d = mattes.give(C, k, m); p = px("gcache", 20); ok("découpée par un cache", not d and p[20, 20, :3].max() <= 1 and p[..., 0].max() > 60, d); ok("ne sert pas de cache", bool(mattes.give(C, m, q))); mattes.free(k); O.remove(m)
    T.pick(C, [k]); op.comp(do="PLAIN"); tri(); ok("en dossier : plus rien de filmé", (len(filmed.films(A)), [o.name for o in A.objects if precomp.SHEET in o], [x.name for x in A.collection.children_recursive if x.hide_render]) == (0, [], []) and not filmed.films(A) and not any(o.get(precomp.SHEET) for o in A.objects) and not any(x.hide_render for x in A.collection.children_recursive), (len(filmed.films(A)), [o.name for o in A.objects if precomp.SHEET in o], [x.name for x in A.collection.children_recursive if x.hide_render]))
def fichier3():
    A = vide(); B = decor(); ref = seule(B, "sref", 20); va(A); k = pose(B); p = os.path.join(OUT, "film.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); ok("après l'enregistrement : plus rien de provisoire", not [s.name for s in D.scenes if s.name.startswith(fusion.TEMP)]); bpy.ops.wm.open_mainfile(filepath=p); globals()["O"] = D.objects; A = D.scenes["Hote"]; va(A); r = ecart(px("sfilm", 20), ref); ok("rouvert : même image", r[1] < 40, r); ok("rien à refaire", not cl.settle(A) and not cl.owed(A))
def moteurs():
    A = vide(); B = decor(); B.render.engine = "CYCLES"; B.cycles.samples = 32; B.cycles.use_denoising = False; B.cycles.seed = 1; ref = seule(B, "cref", 20); va(A); k = pose(B); p = px("cfilm", 20); d = float(np.abs(p - ref).mean()); ok("la compo garde son moteur : Cycles dans une compo EEVEE", d < .6, (round(d, 3), A.render.engine))
def feuille_svg():
    A = vide(); B = decor(); va(A); k = pose(B); tri(); A.frame_set(20); film_rendu.develop(k, A); i = filmed.picture(k[precomp.SHEET]); a = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], 4); ok("l'image se développe sans la vue", tuple(i.size) == (480, 270) and a[..., 0].max() > .2 and a[2, 2, 3] == 0, (tuple(i.size), float(a[..., 0].max())))
def ordre():
    A = vide(); B = decor(); va(A); k = pose(B); h = lay("RECT", "Devant", (0, 1, 0), s=.4); tri(); n = lambda: [x[1].name.split(".")[0] for x in folders.tree(A) if x[0] == "COLL" or x[1].type != "CAMERA"]; w = n(); filme(k, False); a = n(); filme(k); b = n(); ok("cocher ou décocher ne change pas l'ordre des calques", w == a == b and w[0] == "Devant", (w, a, b)); va(B); lay("RECT", "Ajouté", s=.1); tri(); va(A); tri(); ok("un calque de plus dans la compo non plus", n() == w, n())
for f in [globals()[n] for n in (os.environ.get("AK_F") or os.environ.get("PARTIE") or "base_film,temps,monde,taille,pareil,penchee,dedans,niveaux3,bascule,gestes3,ordre,fichier3,moteurs,feuille_svg").split(",")]: essai(f)
print("FIN")
