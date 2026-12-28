"""Défauts trouvés en relisant la 0.8.5, partie 9 : l'import, l'export, le suivi et l'interface"""
import math, os, sys, tempfile, time, types; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from collections import Counter
from mathutils import Vector
from bl_ext.user_default.nemo_kit import actions, anchor, ancre, anim2d, build2d, connect, dispositions as di, documents, dossier_effets, follow, follow_ops, footage, fx, fx_pile, import_svg, kitsu_session, langue, lignes_prises, outils_compo, paint, pdf, pixels, precomp, projet_lu, projet_range, puppet, renders, reshape, svg2d, temps_video, trace, track_points, track_poses, traits_pose, units, updates
from bl_ext.user_default.nemo_kit.shapes2d import Doc, Group, Shape, frame, shapes_of, tidy
T = units.T(); A = bpy.ops.nemo_kit; D = bpy.data; C = bpy.context; W = tempfile.mkdtemp() + "/"
def seul(*L): T.pick(C, list(L)); C.view_layer.update()
def rate(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return "ERREUR " + repr(e)
compo(480, 270); sc = C.scene; sc.frame_end = 30; sc.eevee.taa_render_samples = 1

# ---- 1. SVG
def svg(n, corps):
    p = W + n + ".svg"; open(p, "w").write('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 100 100" width="100" height="100">' + corps + "</svg>"); return p
def lu(p): return documents.read(p, documents.store(p))
def image(p): return pixels.read_png(documents.picture(C, p)[0])
s = '<symbol id="s" viewBox="0 0 10 10"><rect width="10" height="10" fill="red"/></symbol>'; d = lu(svg("sym", s + '<use xlink:href="#s" x="60" y="60" width="20" height="20"/><use xlink:href="#s" x="5" y="5" width="10" height="10"/>'))
F = [[round(v) for v in frame(q)] for q in shapes_of(d.root)]; ok("un symbole ne se voit que là où on s'en sert", F == [[60, 60, 80, 80], [5, 5, 15, 15]], F)
R = lambda x, y, c, k="": f'<rect x="{x}" y="{y}" width="50" height="50" fill="{c}" {k}/>'
p = svg("op", '<g opacity=".5">' + R(10, 10, "red") + R(40, 40, "blue") + "</g>"); a = image(p); ok("groupe à 50 % en métrage : là où ses formes se recouvrent, seule celle du dessus", np.allclose(a[100, 100], a[160, 160], atol=.02) and abs(a[100, 100][3] - .5) < .02, (a[100, 100], a[160, 160]))
d = lu(p); tidy(d); g = d.root.kids; ok("et en calques : un dossier composé d'un bloc", len(g) == 1 and isinstance(g[0], Group) and g[0].opacity == .5, len(g)); n = set(D.objects); c = build2d.build(C, lu(p), documents.store(p)); k = [o for o in D.objects if o not in n and o.get(dossier_effets.BLOC)]; ok("son contrôle porte l'opacité et la case D'un bloc", len(k) == 1 and k[0]["ak_opacite"] == 50 and k[0].ak_entier, [(o.name, o.get("ak_opacite")) for o in D.objects if o not in n])
d = lu(svg("op2", '<g opacity=".5"><rect width="20" height="20"/><rect x="50" width="20" height="20"/></g>')); tidy(d); ok("des formes qui ne se touchent pas : pas de dossier de plus", [(type(q), q.opacity) for q in d.root.kids] == [(Shape, .5)] * 2, len(d.root.kids))
d = rate(lu, svg("mot", '<defs><linearGradient id="g"><stop offset="0" stop-color="red"/><stop offset="1" stop-color="blue"/></linearGradient><pattern id="p" width="20" height="20" patternUnits="userSpaceOnUse"><rect width="10" height="10" fill="none" stroke="url(#g)"/></pattern></defs><rect width="100" height="100" fill="url(#p)"/>')); ok("un motif au contour en dégradé s'importe", not isinstance(d, str) and len(list(shapes_of(d.root))) > 20, d if isinstance(d, str) else len(list(shapes_of(d.root))))
S = "<style>.a{fill:#ff0000}rect.a{fill:#00ff00}#z{fill:#0000ff}g .b{fill:#ffff00}*{stroke:#ffffff}.a.c{fill:#00ffff}</style>"; d = lu(svg("css", S + '<rect class="a" width="9" height="9"/><circle class="a" cx="20" cy="20" r="5"/><rect id="z" class="a" x="40" width="9" height="9"/><g><rect class="b" x="60" width="9" height="9"/></g><rect class="b" x="80" width="9" height="9"/><rect class="c a" y="40" width="9" height="9"/>')); q = [(tuple(s.fill), tuple(s.line)) for s in shapes_of(d.root)]; w = (1, 1, 1)
ok("feuille de style : les mêmes règles gagnent", q == [((0, 1, 0), w), ((1, 0, 0), w), ((0, 0, 1), w), ((1, 1, 0), w), ((0, 0, 0), w), ((0, 1, 1), w)], q)
t0 = time.time(); lu(svg("gros", "<style>" + "".join(f".c{i}{{fill:#{i:06x}}}" for i in range(2000)) + "</style>" + "".join(f'<path class="c{i % 2000}" d="M0 0L1 1L0 1Z"/>' for i in range(4000)))); t0 = time.time() - t0; ok("un gros SVG de 2000 règles se lit vite", t0 < 5, t0)
s = Shape("t", [(False, [[0, y] * 3, [100, y] * 3]) for y in range(0, 50, 10)], None, (0, 0, 0), 4, cap=1, dash=(10, 10)); f = svg2d.Sheet(C, Doc("d", 100, 100, Group("")), lambda x, y: (x, y)); f.shape(s, 1); q = {(round(r[0][0][0][0], 4), round(r[0][0][1][0], 4)) for r in f.rows}; ok("tirets en dessin 2D : chaque ligne commence au même endroit", len(f.rows) >= 5 and len(q) == 1 and s.shift == 0, q)

# ---- 2. PDF
def fichier(n, corps, res=b"<< >>"):
    o = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>", b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] /Contents 4 0 R /Resources " + res + b" >>", b"<< /Length %d >>\nstream\n" % len(corps) + corps + b"\nendstream"]; out, at = b"%PDF-1.4\n", []
    for i, x in enumerate(o): at.append(len(out)); out += b"%d 0 obj\n" % (i + 1) + x + b"\nendobj\n"
    s = len(out); out += b"xref\n0 5\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % v for v in at) + b"trailer << /Root 1 0 R /Size 5 >>\nstartxref\n%d\n%%%%EOF" % s; open(W + n, "wb").write(out); return W + n
im = lambda x, h: b"q 20 0 0 20 %d 10 cm BI /W 1 /H 1 /CS /RGB /BPC 8 /F /AHx ID %s> EI Q\n" % (x, h)
d = lu(fichier("inl.pdf", im(0, b"FF0000") + im(30, b"00FF00") + im(60, b"0000FF"))); q = [pixels.read_png(k.path)[0, 0, :3].round().astype(int).tolist() for k in shapes_of(d.root)]; ok("petites images d'un PDF : chacune garde la sienne", q == [[1, 0, 0], [0, 1, 0], [0, 0, 1]], q)
G = b"<< /Pattern << /P1 << /PatternType 2 /Shading << /ShadingType 2 /ColorSpace /DeviceRGB /Coords [0 0 50 0] /Function << /FunctionType 2 /Domain [0 1] /C0 [1 0 0] /C1 [0 0 1] /N 1 >> >> >> >> >>"
d = rate(lu, fichier("poch.pdf", b"/Pattern cs /P1 scn q 50 0 0 50 0 0 cm BI /W 8 /H 1 /IM true /F /AHx ID 0F> EI Q", G)); a = None if isinstance(d, str) else pixels.read_png(next(shapes_of(d.root)).path); ok("un pochoir rempli d'un dégradé garde ses couleurs", a is not None and a[0, 2, 0] > .9 and a[0, 2, 2] < .1 and abs(a[0, a.shape[1] // 2 - 2, 0] - .5) < .1 and a[0, 0, 3] == 1 and a[0, -1, 3] == 0, d if a is None else (a.shape, a[0, 2], a[0, a.shape[1] // 2 - 2]))
rng = np.random.default_rng(4); H, L = 60, 200; a = rng.integers(0, 256, (H, L + 1), np.uint8); a[:, 0] = np.arange(H) % 5; e = np.zeros((H, L), int)
for y in range(H):
    for x in range(L):
        l, u, c = (e[y, x - 3] if x > 2 else 0), (e[y - 1, x] if y else 0), (e[y - 1, x - 3] if y and x > 2 else 0); v = l + u - c; k = min((abs(v - l), 0, l), (abs(v - u), 1, u), (abs(v - c), 2, c))[2]; e[y, x] = (a[y, x + 1] + (0, l, u, (l + u) // 2, k)[a[y, 0]]) & 255
ok("filtres d'image : le calcul en biais donne les mêmes points", pdf.unfilter(a.tobytes(), H, L, 3) == e.astype(np.uint8).tobytes()); b = rng.integers(0, 256, (1200, 3001), np.uint8); b[:, 0] = 4; t0 = time.time(); pdf.unfilter(b.tobytes(), 1200, 3000, 3); t0 = time.time() - t0; ok("et une photo d'un PDF se lit en moins d'une seconde", t0 < 1, t0)

# ---- 3. suites d'images
def photo(n, c): pixels.png(W + n, np.full((8, 8, 4), (*c, 255), np.uint8)); return W + n
os.makedirs(W + "s"); [photo(f"s/im_{i:04d}.png", (i * 40, 0, 0)) for i in range(1, 6)]; p = photo("s/photo.png", (9, 9, 9)); o = rate(footage.add_image, C, p, True); im_ = lambda o: next(n.image for n in o.material_slots[0].material.node_tree.nodes if n.type == "TEX_IMAGE"); ok("« Séquence d'images » sur un fichier sans numéro : une image", not isinstance(o, str) and im_(o).source == "FILE", o)
a = footage.add_image(C, W + "s/im_0001.png", True); b = footage.add_image(C, W + "s/im_0001.png"); c = footage.add_image(C, W + "s/im_0001.png"); ok("la première image d'une suite s'importe aussi seule", [im_(x).source for x in (a, b, c)] == ["SEQUENCE", "FILE", "FILE"] and im_(b) == im_(c) != im_(a), [im_(x).source for x in (a, b, c)])

# ---- 4. suivi
sc.frame_set(3); src = a; ok("suivi : l'image affichée, sans calculer toute la table", all(track_points.here(src, sc) == t.get(f, t[max(t)]) for t in [track_points.table(src, sc)] for f in (3, 9, 30) if not sc.frame_set(f)))
n = [0]; vrai = temps_video.now
def compte(*x): n[0] += 1; return vrai(*x)
temps_video.now = compte; track_points.here(src, sc); temps_video.now = vrai; ok("une seule image lue par dessin de la vue", n[0] == 1, n); sc.frame_set(1)
os.rename(W + "s", W + "t"); src.ak_clip = None; q = rate(track_poses.automatic, C, src, src); ok("stabiliser une vidéo disparue : une phrase, pas une erreur", q[1] == 1 and q[0].endswith("im_0001.png"), q)
seul(src); q = rate(A.track_do, do="ADD"); ok("y poser un point aussi", q == {"CANCELLED"} or "Vidéo introuvable" in str(q) and "Traceback" not in str(q), q)

# ---- 5. file de rendu
Q = sc.ak_rendus; depart, renders._start = renders._start, lambda *a: None; suite, avant = renders.begin, renders._keep(sc)
for x in "abc": renders.add(sc, W + x, "PNG")
Q[0].state = "DONE"; renders._now.update(home=sc.session_uid); renders.begin(); A.queue(do="CLEAN"); sc.name = "Autre nom"; renders.begin = lambda: None; renders.done("DONE"); renders.begin = suite
ok("corbeille et nouveau nom pendant un rendu : c'est bien lui qui se termine", [(q.path[-1], q.state) for q in Q] == [("b", "DONE"), ("c", "WAIT")] and renders._keep(sc) == avant, [(q.path[-1], q.state) for q in Q]); renders._now.clear(); Q.clear()
class Opt: kind, span, quality, size, codec = "PNG", "COMP", "HIGH", "100", ""
renders.once(C, Opt(), W + "d"); sc.name = "Compo"; renders.done("DONE"); ok("export direct d'une compo renommée : elle reprend ses réglages", renders._keep(sc) == avant and not renders._now, dict(renders._now)); renders._start = depart
renders._now.update(scene=-1); ok("un rendu en cours refuse le suivant", not renders.once(C, Opt(), W + "e")); renders._now.clear()
renders._last["state"] = "DONE"; renders._loaded(); ok("changer de projet : le rendu coupé n'est pas pris pour fini", renders._last["state"] != "DONE")
i = sc.render.image_settings; i.file_format, i.color_depth = "PNG", "16"; A.still(filepath=W + "un.png"); ok("« Enregistrer l'image » garde la profondeur de couleur", (i.file_format, i.color_depth) == ("PNG", "16") and os.path.exists(W + "un.png"), i.color_depth); i.color_depth = "8"

# ---- 6. réseau et actions enregistrées
q = actions.clean("KeyError: 'bpy_prop_collection[key]: key \"Client Secret\" not found'"), actions.clean("KeyError: 'Client Secret'"), actions.clean("AttributeError: 'Object' object has no attribute 'foo'"); ok("actions enregistrées : aucun nom de calque", not any("Client" in x for x in q) and "'foo'" in q[2], q)
class Faux: properties = types.SimpleNamespace(bl_rna=bpy.types.Operator.bl_rna_get_subclass_py("NEMO_KIT_OT_attach").bl_rna if False else A.attach.get_rna_type(), is_property_set=lambda k: True, to="Client Secret", where="1", new="NONE")
q = actions.props(Faux); ok("ni le calque choisi dans une liste", "Client" not in q and "where=1" in q, q)
updates.S.update(quiet=True, found={"version": "9"}, out=("error", "réseau"), job=None); updates._poll(); q = updates.S["say"]; updates.S.update(found=None, out=("error", "réseau")); updates._poll(); ok("une mise à jour ratée le dit ; une simple recherche au démarrage, non", "réseau" in q and updates.S["say"] == "", q)

# ---- 7. liaisons, volets, dossiers du projet
def solide(): A.add_layer(kind="SOLID", color=(1, 0, 0)); return C.object
a, b = solide(), solide(); b.location.x = 2; C.view_layer.update(); anchor.ensure(a); a.rotation_euler.z, a.scale.x = .7, 1.5; C.view_layer.update(); anchor.place(a, Vector((.5, .3, 0))); C.view_layer.update()
def bouts(l): C.view_layer.update(); e = l.evaluated_get(C.evaluated_depsgraph_get()); return [e.matrix_world @ p.co for p in e.data.splines[0].bezier_points]
l = connect.connect(C, [a, b], "CHAIN", "ARC"); q = bouts(l); ok("le trait part de l'ancrage animé", (q[0].xy - ancre.world(a).xy).length < 1e-3 and (q[1].xy - ancre.world(b).xy).length < 1e-3, (q, ancre.world(a)))
a[ancre.KEY][0] += 80; a.location.y += 1; a.rotation_euler.z = -.4; a.update_tag(); q = bouts(l); ok("et le suit quand il bouge", (q[0].xy - ancre.world(a.evaluated_get(C.evaluated_depsgraph_get())).xy).length < 1e-3, (q, ancre.world(a)))
for h in ("AK_PT_text_presets", "AK_PT_selected", "AK_PT_planche"):
    d = di.tidy(di.usine()); g = di.find(d, h)[0]; di.put(d, h, g); d = di.tidy(d); r = di.tidy(di.recode(di.recode(d, True), False)); ok(f"onglet détaché {h[6:]} : il garde son nom", r["G"] == d["G"], (d["G"], r["G"]))
u = di.usine(); ok("les onglets d'origine s'écrivent comme avant", all("=" not in t[0] for L in di.recode(u, True)["G"].values() for t in L) and di.recode(di.recode(u, True), False) == u)
vrai = langue.ailleurs; langue.ailleurs = lambda t: ("Footage",) if t == "Vidéos" else vrai(t); u = projet_range.new("Footage"); ok("un dossier rangé en anglais sert encore en français", projet_range.same("Vidéos") == projet_range.same("02 Vidéos") == u and projet_range.same("Sons") is None); langue.ailleurs = vrai; projet_range.drop(u)

# ---- 8. tracés
o = solide(); x = solide(); n = o.get("ak_fx"); ok("un calque qui ne peut pas suivre ne garde pas d'effet vide", not follow_ops.attach(C, o, x) and o.get("ak_fx") == n, o.get("ak_fx"))
P, Z = [[True, [0, 0, 0, 0, 0, 0, 0], [0, 1, 0, 1, 0, 1, 0], [0, 1, 1, 1, 1, 1, 1]]], [[True, [0, 2, 0, 2, 0, 2, 0], [0, 3, 0, 3, 0, 3, 0], [0, 3, 1, 3, 1, 3, 1]]]; ok("entre deux clés, un contour que l'autre n'a pas reste", len(trace.mix(P + Z, P, .5)) == 2 and len(trace.mix(P, P + Z, .5)) == 1 and trace.mix(P + Z, P, .5)[1] == Z[0])
A.add_layer(kind="TEXT"); o = C.object
while fx.add(C, o, "slider") is not None: pass
seul(o); q = rate(A.text_vertical); ok("Vertical quand la pile est pleine : le dit", "effets" in str(q) or q == {"FINISHED"} and len(fx_pile.stack(o)) == fx.SLOTS, q)
sc.ak_2d = True; o = paint.new_layer(C, "Dessin"); lay = o.data.layers[0]; dr = lay.frames[0].drawing if len(lay.frames) else lay.frames.new(1).drawing; dr.add_strokes([40, 5]); s = dr.strokes[len(dr.strokes) - 2]
for i, p in enumerate(s.points): p.position, p.radius, p.opacity = (i / 20, math.sin(i / 6) / 2, 0), .01 + i / 1000, 1
dr.tag_positions_changed(); seul(o); q = lignes_prises.lines(o, sc.frame_current)[-2]; lignes_prises.choose(C, o, q); K = lignes_prises.points(o, q); lignes_prises.sel["pts"] = {0, len(K) - 1}; A.reshape_key(do="DEL"); s = dr.strokes[-2]; ok("supprimer les deux bouts d'un trait : il s'arrête à leurs voisins", len(s.points) == K[-2] - K[1] + 1 and abs(s.points[0].radius - .01 - K[1] / 1000) < 1e-5, (K, len(s.points)))
dr.remove_strokes(); dr.add_strokes([40, 5])
for i, p in enumerate(dr.strokes[0].points): p.position, p.radius = (i / 20, 0, 0), .01 + i / 1000
i = 0; traits_pose.garde(dr, i, 10, 30); s = dr.strokes[i]; ok("un trait raccourci garde les points du milieu, avec leur épaisseur", len(s.points) == 21 and abs(s.points[0].position[0] - .5) < 1e-5 and abs(s.points[20].radius - .04) < 1e-5 and len(dr.strokes[i + 1].points) == 5, len(s.points)); sc.ak_2d = False

# ---- 9. Échap
o = solide(); seul(o); q = puppet.add_pin(C, o, 0, 0); z = types.SimpleNamespace(tool="PUPPET", o=q, start=q.location.copy(), fresh=True); outils_compo.AK_OT_canvas.cancel_all(z, C); ok("Échap en posant un coin : il repart", not puppet.pins(o) and "ak_pins" not in o and C.object == o)
cam = sc.camera; z = types.SimpleNamespace(tool="ORBIT", cam=cam, m=cam.matrix_world.copy(), flat=True); from bl_ext.user_default.nemo_kit.comp import place_camera
z.cam = place_camera(sc, "3D"); C.view_layer.update(); z.m = z.cam.matrix_world.copy(); outils_compo.AK_OT_canvas.cancel_all(z, C); ok("Échap en tournant la caméra d'une compo 2D : elle reste en 2D", sc.camera.data.type == "ORTHO", sc.camera.data.type)
