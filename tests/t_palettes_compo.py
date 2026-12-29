"""Relever les couleurs d'une compo : compos posées, dossiers, dessins et leurs intermédiaires ; relever encore complète la même palette"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.path.join(os.environ["AK_TESTS"], "t_comps.py")).read().split("\nfor f in ([globals()")[0])
from bl_ext.user_default.nemo_kit import palette as P, palette_releve as R, teintes_dessin as TD, aplats, anim2d, bucket, paint, tween, tween_lu
X = bpy.ops.nemo_kit; hx = lambda p: sorted(P.hexa(w.color) for w in p.swatches); de = lambda h, p=None: next(w for w in (p or P.current()).swatches if P.hexa(w.color) == h); lin_ = P.from_hex
def rien_choisi(): [o.select_set(False) for o in C.scene.objects]; C.view_layer.objects.active = None
def releve(*L): rien_choisi(); T.pick(C, L); r = X.palette(do="COMP"); tri(); tri(); return r == {"FINISHED"}
def rond(cx, cy, r, n=40): t = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.c_[cx + np.cos(t) * r, cy + np.sin(t) * r]
def trait(dr, Q, c, r=.05, plusieurs=False):
    dr.add_strokes([len(Q)]); s = dr.strokes[-1]; s.material_index, s.cyclic = 0, True
    for i, (p, q) in enumerate(zip(s.points, Q)): p.position, p.radius, p.opacity, p.vertex_color = (*q, 0), r, 1, (*(c if not plusieurs or i % 2 else (1, 1, 1)), 1)
    dr.set_types(type="POLY", indices=[len(dr.strokes) - 1])
def aplat(dr, Q, c, fin=None): bucket.lay_down(dr, [Q], {"color": (*c, 1), "alpha": 1.0, bucket.SEED: (0, 0, 1), bucket.COL2: (*(fin or (0, 0, 0)), 1 if fin else 0), bucket.D0: (-1, 0, 1 if fin else 0), bucket.D1: (1, 0, 0)})
def calque(nom, *K):
    o = paint.new_layer(C, nom); lay_ = o.data.layers[0]
    for f in K: yield (next((q for q in lay_.frames if q.frame_number == f), None) or lay_.frames.new(f)).drawing
def fait(o): [f.drawing.tag_positions_changed() for f in o.data.layers[0].frames]; anim2d.touch(o)
D1 = lambda o, f: bucket.shown(o.data.layers[0], f)
encre = lambda o, f, i=-1: P.hexa(D1(o, f).strokes[i].points[0].vertex_color)

def poses():
    A = vide(); M = neuve("Motif"); lay("RECT", "Bleu", (0, 0, 1), 0, 0, .1); B = logo(); km = cl.place(C, M); tri(); va(A); lay("RECT", "Fond", lin_("202020"), 0, 0, 1); k = cl.place(C, B); tri()
    ok("la compo posée choisie : ses couleurs, celles de la compo dedans aussi, pas les autres", releve(k) and hx(P.current()) == ["0000FF", "00BCFF", "FF0000", "FFFF00"], hx(P.current())); p = P.current(); U = [w.uid for w in p.swatches]
    ok("toute la compo : la même palette, une teinte de plus", releve() and len(P.every()) == 1 and P.current() == p and hx(P.current()) == ["0000FF", "00BCFF", "202020", "FF0000", "FFFF00"] and [w.uid for w in P.current().swatches][:4] == U, hx(P.current()))
    de("0000FF").color = lin_("00FF00"); tri(); tri(); ok("changer la teinte : jusque dans l'origine de la compo la plus profonde", P.hexa(aplats.flat_color(O["Bleu"])) == "00FF00", P.hexa(aplats.flat_color(O["Bleu"])))
    r = px("pal_pose", 20); ok("et à l'image", ((r[..., 1] > 240) & (r[..., 0] < 15) & (r[..., 2] < 15)).sum() > 50)
    va(B); ok("ouverte seule, elle a sa palette", releve() and len(P.every()) == 2 and P.current().name == "Logo", [q.name for q in P.every()])

def encore():
    A = vide(); [P.store() and P.store().ak_palettes.clear()]; a, b = lay("RECT", "A", lin_("FF3020"), -1), lay("RECT", "B", lin_("20C040"), 1); releve(); p = P.current(); p.swatches[0].name = "Marque"; avant = [(w.uid, w.name, P.hexa(w.color)) for w in p.swatches]; l0 = P.links(a)
    n = len(P.every()); ok("sans rien de neuf : rien ne change", releve() and len(P.every()) == n and [(w.uid, w.name, P.hexa(w.color)) for w in P.current().swatches] == avant and P.links(a) == l0)
    c = lay("ELLIPSE", "C", lin_("FF3020"), 0, 1); d = lay("ELLIPSE", "D", lin_("112233"), 0, -1); releve(); q = P.current(); ok("deux calques ajoutés : l'un prend la teinte qui existe, l'autre en ajoute une", [(w.uid, w.name, P.hexa(w.color)) for w in q.swatches[:2]] == avant and len(q.swatches) == 3 and P.links(c)["fond"] == P.links(a)["fond"])
    e = P.new("Client", [lin_("ABCDEF")]); P.link(d, "fond", e.swatches[0].uid); P.put(d, "fond", e.swatches[0].color); releve(); ok("un calque relié à une autre palette y reste", P.links(d)["fond"] == P.every()[1].swatches[0].uid and len(P.current().swatches) == 3 and P.current().name == A.name, P.links(d))
    n_ = aplats.color_source(b); q = n_.outputs[0].path_from_id("default_value"); [(setattr(n_.outputs[0], "default_value", (*v, 1)), n_.id_data.keyframe_insert(q, frame=f)) for f, v in ((1, lin_("20C040")), (40, (1, 1, 1)))]; A.frame_set(40); C.view_layer.update(); u = P.links(b)["fond"]
    releve(); ok("une couleur animée garde son lien", P.links(b)["fond"] == u and len(P.current().swatches) == 3, hx(P.current()))
    P.current().uid = ""; del A[P.RELEVE]; n = len(P.every()); releve(); ok("une palette d'avant est reconnue", len(P.every()) == n and A[P.RELEVE] == P.current().uid != "")
    P.store().ak_palettes.remove(P.store().ak_palette_i); P.store().ak_palette_i = 0; releve(); ok("supprimée : une neuve", P.current().name == A.name and len(P.every()) == n)

def dessin():
    A = vide(); A.ak_2d = True; P.store().ak_palettes.clear(); G = calque("Croquis", 1, 9); R_, V_, J, N = lin_("D02010"), lin_("108040"), lin_("F0C020"), lin_("101040")
    for x, dr in zip((-1, 1), G): trait(dr, rond(x, 0, .8), R_); trait(dr, rond(x, 0, .2), N); aplat(dr, rond(x, 0, .8), V_); aplat(dr, rond(x, .4, .15), J, N)
    o = O["Croquis"]; trait(D1(o, 1), rond(0, 1.2, .1), R_, plusieurs=True); fait(o); r0 = px("enc0", 1); sig = tween.crc(D1(o, 1))
    ok("quatre couleurs relevées, le trait bariolé laissé", releve() and hx(P.current()) == ["101040", "108040", "D02010", "F0C020"], hx(P.current())); ok("relever ne change pas l'image, ni ne fait passer le dessin pour retouché", ecart(px("enc1", 1), r0)[0] == 0 and tween.crc(D1(o, 1)) == sig)
    ok("relever encore : à jour", releve() and len(P.current().swatches) == 4 and len(P.links(o)) == 4, P.links(o))
    de("D02010").color = (0, 1, 1); ok("la teinte change le trait sur tous les dessins", [P.hexa(s.points[0].vertex_color) for f in (1, 9) for s in D1(o, f).strokes if s.material_index != paint.FILL and len(s.points) == 40][::2][:1] == ["00FFFF"] and P.hexa(P.get(o, next(s for s, u in P.links(o).items() if u == de("00FFFF").uid))) == "00FFFF")
    de("101040").color = (1, 0, 1); v = [tuple(round(float(x), 2) for x in q) for q in bucket.raw(D1(o, 1), bucket.COL2)]; ok("le bout du dégradé et le petit trait suivent ensemble", (1, 0, 1, 1) in v and "FF00FF" in {P.hexa(s.points[0].vertex_color) for s in D1(o, 9).strokes}, v)
    de("108040").color = (0, 1, 1); de("00FFFF").color; W = [w for w in P.current().swatches if P.hexa(w.color) == "00FFFF"]; W[0].color, W[1].color = R_, V_
    ok("deux teintes passées par la même couleur ne se mélangent pas", {P.hexa(c.couleur) for c in TD.encres(o)} == {"D02010", "108040", "F0C020", "FF00FF"}, [P.hexa(c.couleur) for c in TD.encres(o)])
    r = px("enc2", 1); ok("et à l'image", ecart(r, r0)[1] > 20)

def intermediaires():
    A = vide(); A.ak_2d = True; P.store().ak_palettes.clear()
    for x, dr in zip((-1, 1), calque("Balle", 1, 9)): trait(dr, rond(x, 0, .6), lin_("D02010")); aplat(dr, rond(x, 0, .6), lin_("108040"))
    o = O["Balle"]; fait(o); C.view_layer.objects.active = o; tween.compute(o, 1, 9, {**tween_lu.read(o, 1), "step": 1, "live": True}); K = lambda: anim2d.keys(o); n = sum(v == "TWEEN" for v in K().values()); ok("des intermédiaires", n == 7, K())
    releve(); ok("deux couleurs, intermédiaires compris", hx(P.current()) == ["108040", "D02010"], hx(P.current())); de("D02010").color = (0, 0, 1); de("108040").color = (1, 1, 0)
    tout = lambda: ({P.hexa(e.couleur) for e in TD.encres(o)}, sum(v == "TWEEN" for v in K().values())); ok("tous changent et restent des intermédiaires", tout() == ({"0000FF", "FFFF00"}, n) and not any(tween.touched(dr) for f, v in K().items() if v == "TWEEN" for dr in tween_lu.at(o, f)), tout())
    tween.check(o); ok("recalculés : mêmes couleurs", tout() == ({"0000FF", "FFFF00"}, n), tout()); de("0000FF").color = (1, 0, 0); ok("et toujours reliés", tout() == ({"FF0000", "FFFF00"}, n), tout())
    d = D1(o, 1); bucket.lay_down(d, [rond(-1, 0, .3)], bucket.look_of(d, next(i for i, s in enumerate(d.strokes) if s.material_index == paint.FILL))); de("FFFF00").color = (0, 1, 0); ok("un aplat refait garde sa teinte", {P.hexa(s.fill_color) for s in d.strokes if s.material_index == paint.FILL} == {"00FF00"})
    B = neuve("Autour"); k = cl.place(C, A); tri(); P.store().ak_palettes.clear(); [o.pop(P.KEY, None) for o in D.objects]; ok("un dessin dans une compo posée", releve(k) and hx(P.current()) == ["00FF00", "FF0000"], hx(P.current())); de("FF0000").color = (1, 1, 1); tri(); ok("son origine suit", "FFFFFF" in {P.hexa(e.couleur) for e in TD.encres(A.objects["Balle"])}, [q.name for q in A.objects])
    f = os.path.join(OUT, "encres.blend"); C.window_manager; bpy.ops.wm.save_as_mainfile(filepath=f); r0 = px("enc_kit", 5); import subprocess
    subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", *__import__("carte").pareille(), f, "--python-expr", f"import bpy; s = bpy.context.scene; s.frame_set(5); s.render.filepath = {OUT + '/cp_enc_nu.png'!r}; bpy.ops.render.render(write_still=True)"], capture_output=True, timeout=200)
    i = D.images.load(OUT + "/cp_enc_nu.png"); i.colorspace_settings.name = "Non-Color"; a = np.round(np.array(i.pixels[:]).reshape(i.size[1], i.size[0], -1) * 255); ok("même image sans le kit", ecart(a[..., :3], r0[..., :3])[1] == 0, ecart(a[..., :3], r0[..., :3]))
    bpy.ops.wm.open_mainfile(filepath=f); de("FFFFFF").color = (0, 0, 0); ok("relu : toujours relié", "000000" in {P.hexa(e.couleur) for e in TD.encres(D.objects["Balle"])})
[essai(f) for f in (poses, encore, dessin, intermediaires)]; print("FIN")
