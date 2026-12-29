"""Sans fenêtre : une compo affichée sur un objet de la scène 3D. Elle est dessinée en images à côté du projet ; l'objet les porte dans une matière de Blender, qui se rend sans Nemo Kit."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.path.join(os.environ["AK_TESTS"], "commun.py")).read())
import shutil, subprocess, tempfile, numpy as np
from mathutils import Matrix
from bl_ext.user_default.nemo_kit import comp, compo_objet as K, decor, decor_objets as R, matiere3d as M, matiere3d_aspects as A, matiere3d_projet as P, reperes
C, D, N, O = bpy.context, bpy.data, bpy.ops.nemo_kit, bpy.data.objects
dos = tempfile.mkdtemp(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(dos, "projet.blend"))
def forme(nom, V, F, m, x, uv=False):
    me = D.meshes.new(nom); me.from_pydata(V, [], F); me.materials.append(m); o = O.new(nom, me); D.scenes["Vitrine"].collection.objects.link(o); o.location.x = x
    if uv: q = me.uv_layers.new(name="UV"); [setattr(q.data[i], "uv", u) for i, u in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))]
    return o
def monde():
    """Trois plaques grises face à la caméra, une compo dont la moitié gauche est rouge puis verte, la droite vide"""
    s = D.scenes[0]; [D.objects.remove(o) for o in list(D.objects)]; [D.materials.remove(m) for m in list(D.materials)]; s.name = "Vitrine"; [s.__delitem__(k) for k in list(s.keys())]; s.world = None; s.frame_start, s.frame_end, s.render.fps = 0, 4, 25; s.view_settings.view_transform = "Standard"
    g = D.materials.new("Gris"); p = next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); p.inputs["Base Color"].default_value = (.5, .5, .5, 1); p.inputs["Specular IOR Level"].default_value = 0
    V, F = [(-.9, 0, -.9), (.9, 0, -.9), (.9, 0, .9), (-.9, 0, .9)], [(0, 1, 2, 3)]; a, b, u = forme("A", V, F, g, -2), forme("B", V, F, g, 0), forme("U", V, F, g, 2, True)
    l = O.new("Soleil", D.lights.new("Soleil", "SUN")); l.rotation_euler, l.data.energy = (1.5708, 0, 0), 3.14159; s.collection.objects.link(l)
    cam = D.cameras.new("Oeil"); cam.type, cam.ortho_scale = "ORTHO", 6; q = O.new("Oeil", cam); s.collection.objects.link(q); q.location, q.rotation_euler = (0, -10, 0), (1.5707963, 0, 0); s.camera = q
    e = D.scenes.new("Écran"); comp.setup(e, 40, 40, 25, .2, (0, 0, 1), "2D"); e.eevee.taa_render_samples = 4; C.window.scene = e; N.add_layer(kind="RECT", color=(1, 0, 0)); r = C.object; r.scale = (20 / (r.dimensions.x * 100), 40 / (r.dimensions.y * 100), 1); r.location.x = -.1; r.name = "Moitié"
    v = D.scenes.new("Compo"); comp.setup(v, 120, 40, 25, .2, (0, 0, 0), "2D"); C.window.scene = v; q = decor.poser(v, s); R.lignes(v); R.ouvre(q, True); return s, e, v, a, b, u, r
def image(c, f=0):
    c.frame_set(f); p = os.path.join(bpy.app.tempdir, "co.png"); c.render.filepath = p; c.render.image_settings.file_format = "PNG"; c.eevee.taa_render_samples = 4; bpy.ops.render.render(write_still=True, scene=c.name)
    i = D.images.load(p, check_existing=False); V = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], 4)[..., :3]; D.images.remove(i); return V
at = lambda V, x, y=20: tuple(round(float(v), 2) for v in V[y, x])
rouge = lambda c: c[0] > .8 and c[1] < .1 and c[2] < .1
gris = lambda c: .6 < c[0] < .85 and max(c) - min(c) < .03
s, e, v, a, b, u, r = monde()
def choisit(*L): R.choisir(v, list(L))
def affiche(**k): return N.compo_objet("EXEC_DEFAULT", True, compo="Écran", **{"taille": 100, "fond": False, **k})
avant = image(v); ok("trois plaques grises", all(gris(at(avant, x)) for x in (20, 60, 100)), [at(avant, x) for x in (20, 60, 100)])
ok("la compo se propose, pas celle qui montre déjà la scène", K.possibles(s) == [e], [c.name for c in K.possibles(s)])
choisit(a); ok("elle s'affiche", affiche(place="FACE") == {"FINISHED"}); m = K.portee(a); im = K.images(e, False, s); d = os.path.dirname(bpy.path.abspath(im.filepath))
ok("ses images sont à côté du projet, une par image", os.path.dirname(d) == dos and sorted(os.listdir(d)) == [f"compo_{i + 1:05d}.png" for i in range(5)], (d, os.listdir(d)))
V = image(v); ok("à gauche la compo, là où elle est vide la couleur de l'objet", rouge(at(V, 12)) and gris(at(V, 28)), (at(V, 12), at(V, 28))); ok("les autres plaques n'ont pas bougé", np.abs(V[:, 45:] - avant[:, 45:]).max() < .01)
ok("la matière d'origine n'est pas touchée", a.data.materials[0].name == "Gris" and len([n for n in a.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE"]) == 0)
A.aspect(C, a, "aplat"); M.accorde(s); V = image(v); from bl_ext.user_default.nemo_kit import fx, fx_pile; i = A.numero(a); [fx.set_param(a, i, next(z for z in fx.FX["matiere"][3] if z[0] == k), z_) for k, z_ in (("degrade", 100), ("couleur2", (0, 0, 1, 1)), ("etendue", 1), ("milieu", 0))]; M.accorde(s); W = image(v); ok("ni sa couleur ni son dégradé ne cachent la compo", rouge(at(W, 12)) and at(W, 28)[2] > .8 and at(W, 28)[0] < .1, (at(W, 12), at(W, 28))); ok("un aspect se pose par-dessus, sans la retirer", rouge(at(V, 12)) and not rouge(at(V, 28)) and K.portee(a) == m, (at(V, 12), at(V, 28))); A.retire(a); ok("et s'en va sans elle", K.portee(a) == m and rouge(at(image(v), 12)))
n = len(os.listdir(dos)); choisit(b, u); affiche(place="FACE", taille=50); V = image(v); ok("sur deux objets à la fois, sans redessiner", K.portee(b) and K.portee(u) and len(os.listdir(dos)) == n); ok("deux fois plus petite", gris(at(V, 46)) and rouge(at(V, 56)) and gris(at(V, 64)), [at(V, x) for x in (46, 56, 64)])
choisit(u); affiche(place="UV"); V = image(v); ok("selon son dépliage", rouge(at(V, 84)) and rouge(at(V, 97)) and gris(at(V, 104)), [at(V, x) for x in (84, 97, 104)]); choisit(b); affiche(place="UV"); ok("pas déplié : de face", b.active_material[K.CHOIX][0] == K.UV or rouge(at(image(v), 52)))
# le temps : la compo change en route, et ses images avec elle quand on les refait
r.location.x = -.1; r.keyframe_insert("location", frame=e.frame_start + 2); r.location.x = .1; r.keyframe_insert("location", frame=e.frame_start + 3); [setattr(k, "interpolation", "CONSTANT") for f in reperes.T().curves_of(r) for k in f.keyframe_points]
choisit(a); W = image(v, 4); affiche(place="FACE"); ok("tant qu'on ne les refait pas, ses images restent", np.abs(image(v, 4) - W).max() < .01); affiche(place="FACE", refaire=True); V, W = image(v, 0), image(v, 4)
ok("refaites, elles bougent avec la compo", rouge(at(V, 12)) and gris(at(V, 28)) and gris(at(W, 12)) and rouge(at(W, 28)), [at(q, x) for q in (V, W) for x in (12, 28)]); ok("tous les objets qui la montrent suivent ; les vieilles images restent pour une annulation", rouge(at(W, 110 - 45)) and len(os.listdir(dos)) == n + 1 and len(os.listdir(d)) == 5, (at(W, 65), os.listdir(dos))); ok("la compo est rendue comme elle était", e.frame_current == e.frame_start and not e.render.film_transparent, (e.frame_current, e.render.film_transparent))
affiche(place="FACE", fond=True); V = image(v); ok("avec son fond", rouge(at(V, 12)) and at(V, 28)[2] > .8 and at(V, 28)[0] < .1, at(V, 28)); ok("une autre suite, à part", K.images(e, True, s) != K.images(e, False, s))
# une autre cadence : une image de la scène 3D pour deux de la compo
ok("rangées à partir du projet", K.images(e, False, s).filepath.startswith("//"), K.images(e, False, s).filepath); e.render.fps = 50; ok("faites pour une autre cadence, elles ne resservent pas", K.images(e, False, s) is None); ok("une compo deux fois plus rapide en donne deux fois moins", [q[0] - e.frame_start for q in K.heures(e, s)] == [0, 2], K.heures(e, s)); e.render.fps = 25
# le dossier perdu : on refait, sans rien casser
import glob
q = os.path.dirname(bpy.path.abspath(K.images(e, False, s).filepath)); shutil.rmtree(q); ok("dossier perdu : elles ne servent plus", K.images(e, False, s) is None); choisit(a); ok("et se refont", affiche(place="FACE") == {"FINISHED"} and K.images(e, False, s) is not None and rouge(at(image(v, 0), 12)))
# la compo change de forme : elle se replace sur tous les objets
e.render.resolution_x = 80; choisit(b); affiche(place="FACE", taille=100); choisit(a); W = image(v, 0); m0 = K.portee(a); ok("refaite plus large : elle ne se déforme pas", K.images(e, False, s) is not None and gris(at(W, 20, 32)) and gris(at(W, 20, 8)) and rouge(at(W, 18, 20)), [at(W, 18, y) for y in (4, 8, 20, 32)]); e.render.resolution_x = 40; affiche(place="FACE", refaire=True)
# deux matières : chacune reste sous la compo
k = D.materials.new("Autre"); pbr = next(n for n in k.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); pbr.inputs["Base Color"].default_value = (0, 0, 1, 1); pbr.inputs["Specular IOR Level"].default_value = 0; g = D.materials["Gris"]
c2 = forme("Deux", [(-.9, 0, -.9), (.9, 0, -.9), (.9, 0, 0), (-.9, 0, 0), (.9, 0, .9), (-.9, 0, .9)], [(0, 1, 2, 3), (3, 2, 4, 5)], g, 2); c2.data.materials.append(k); c2.data.polygons[1].material_index = 1; u.hide_render = True; R.lignes(v); choisit(c2); affiche(place="FACE")
W = image(v, 0); ok("deux matières : les deux restent sous la compo", rouge(at(W, 92, 10)) and rouge(at(W, 92, 30)) and gris(at(W, 108, 10)) and at(W, 108, 30)[2] > .5 and at(W, 108, 30)[0] < .1, [at(W, x, y) for x in (92, 108) for y in (10, 30)]); N.matiere(do="ORIGINE"); ok("et reviennent", [q.material.name for q in c2.material_slots] == ["Gris", "Autre"]); c2.hide_render = True
from bl_ext.user_default.nemo_kit import ralenti_menage as G
bpy.ops.wm.save_mainfile(); ok("les suites abandonnées se proposent au ménage, pas celles qui servent", len(G.inutiles()) >= 1 and not any(G._memes(os.path.dirname(bpy.path.abspath(i.filepath)), q[0]) for i in D.images if i.get("ak_affiche") and i.users for q in G.inutiles()), G.inutiles())
# en volume : tout autour, de face sans son dos, en reflet
import bmesh
def boule(nom, x):
    me = D.meshes.new(nom); q = bmesh.new(); bmesh.ops.create_uvsphere(q, u_segments=32, v_segments=16, radius=.9); [setattr(f, "smooth", True) for f in q.faces]; q.to_mesh(me); q.free(); me.materials.append(D.materials["Gris"]); o = O.new(nom, me); s.collection.objects.link(o); o.location.x = x; return o
for o in (a, b, u): o.hide_render = True
x1, x2, x3 = boule("Boule 1", -2), boule("Boule 2", 0), boule("Boule 3", 2); R.lignes(v); C.view_layer.update(); s.view_layers[0].update()
choisit(x1); affiche(place="FACE", fond=True); choisit(x2); affiche(place="TOUR", fond=True); choisit(x3); affiche(place="REFLET", fond=True); V = image(v); bleu = lambda c: c[2] > 3 * max(c[0], .02)
R_ = lambda c: c[0] > 3 * max(c[2], .02)
ok("de face, puis en reflet : la gauche à gauche", R_(at(V, 12)) and bleu(at(V, 28)) and R_(at(V, 92)) and bleu(at(V, 108)), [at(V, x) for x in (12, 28, 92, 108)]); ok("tout autour : le milieu devant, et elle se répète", R_(at(V, 57)) and bleu(at(V, 63)) and bleu(at(V, 43)) and R_(at(V, 77)), [at(V, x) for x in (43, 57, 63, 77)])
x1.rotation_euler.z = 3.14159; V = image(v); ok("de face : rien dans son dos", gris(tuple(round(q / max(at(V, 12)[0], .01) * .7, 2) for q in at(V, 12))), at(V, 12)); x1.rotation_euler.z = 0
# annuler, reprendre, et sans l'extension
choisit(x1); N.matiere(do="ORIGINE"); ok("on reprend la matière d'origine", K.portee(x1) is None and x1.active_material.name == "Gris"); ok("elle ne se range pas parmi les matières du projet", sorted(q.name for q in P.liste()) == ["Autre", "Gris"], [q.name for q in P.liste()])
ici = [image(v, f) for f in (0, 4)]; f, z = os.path.join(dos, "nu.blend"), os.path.join(dos, "nu_"); v.render.filepath = z + "##"; bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
if bpy.app.binary_path:
    subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", *__import__("carte").pareille(), f, "-S", v.name, "-o", z + "##", "-F", "PNG", "-f", "0,4"], capture_output=True)
    def lit(p): i = D.images.load(p); q = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], 4)[..., :3]; D.images.remove(i); return q
    ok("la même image sans l'extension", all(np.abs(lit(f"{z}{n:02d}.png") - q).max() < .02 for n, q in zip((0, 4), ici)))
shutil.rmtree(dos)
