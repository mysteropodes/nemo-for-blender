"""Les préréglages : garder des clés, des effets, une animation, des calques, une compo ; les reposer ; les ranger ; les donner"""
GARDE = "Glisse|Lueur"
import os, sys, shutil, tempfile; sys.path.insert(0, os.environ["R"] + "/tests")
import bpy, json, numpy as np
from bl_ext.user_default.nemo_kit import autre_projet, comp_lu, dossier, expr_commandes, folders, fx, fx_pile, machine, presets, presets_garde as G, presets_rayon as R, reperes, tl_keys
C, ops, T = bpy.context, bpy.ops.nemo_kit, reperes.T
def ok(n, c, d=""): print("RESULTAT", "ok" if c else "ECHEC", n, "" if c else d)
D = tempfile.mkdtemp(); presets.folder = lambda: D; R.stale(); R.choix.now = {k: list(v) if isinstance(v, list) else v for k, v in R.choix.start.items()}; R.choix.name = "essai_choisis.json"
away = []; machine.trash = lambda p: (away.append(p), shutil.move(p, tempfile.mkdtemp()))
ops.comp_new(preset="16_9", fps=25, seconds=4, comp_name="Atelier", color=(.02, .02, .05)); S = C.scene
def calque(kind, name, x=0, y=0, k=1, col=(1, .4, .2)):
    ops.add_layer(kind=kind, color=col); o = C.object; o.name = name; o.location.x, o.location.y = x, y; o.scale = (k, k, 1); return o
def vals(o, i=0): return [(round(k.co.x), round(k.co.y, 2)) for fc in T().curves_for(o, "location") if fc.array_index == i for k in fc.keyframe_points]
a = calque("RECT", "A", -3, 0, .4)
for f, x in ((10, -3), (20, 1), (30, 3)): a.location.x = x; a.keyframe_insert("location", index=0, frame=f)
fx.add(C, a, "glow"); i = fx_pile.stack(a)[0][0]; a[fx_pile.prop(i, "rayon")] = 10.0; a.keyframe_insert(fx_pile.path(i, "rayon"), frame=10); a[fx_pile.prop(i, "rayon")] = 90.0; a.keyframe_insert(fx_pile.path(i, "rayon"), frame=30)
T().pick(C, [a]); count = lambda: {k: len(getattr(bpy.data, k)) for k in ("objects", "materials", "scenes", "collections", "curves", "node_groups", "images", "actions")}
n0 = count()
# ---- animation, dans un dossier neuf
k = R.new_dir("Mes entrées"); r = ops.preset_save(name="Glisse", genre="ANIM", home=k, rest="LAST"); ok("animation gardée", r == {"FINISHED"} and R.mine() == ["Mes entrées/Glisse"], (r, R.mine()))
ok("sa vignette est écrite", os.path.getsize(presets.path("Mes entrées/Glisse", ".webp")) > 1500); m = R.meta("Mes entrées/Glisse"); ok("genre, durée et image au repos", m["genre"] == "ANIM" and abs(m["duree"] - .8) < .05 and 0 < m["repos"] < 12, m)
n1 = count(); ok("rien ne reste de la compo provisoire", {q: n1[q] - n0[q] for q in n0 if n1[q] != n0[q]} in ({}, {"node_groups": n1["node_groups"] - n0["node_groups"]}) and n1["node_groups"] - n0["node_groups"] <= 1, (n0, n1))
i_ = bpy.data.images.load(presets.path("Mes entrées/Glisse", ".webp")); P = np.array(i_.pixels[:]).reshape(270, 640, 4); bpy.data.images.remove(i_)
where = [float((lambda q: (q * np.arange(160)).sum() / max(q.sum(), 1e-6))(P[270 - (n // 4 + 1) * 90:270 - n // 4 * 90, n % 4 * 160:n % 4 * 160 + 160, 0].clip(.3, 1).sum(0) - 27)) for n in range(12)]; ok("elle montre le mouvement : de gauche à droite", where[-1] - where[0] > 40, [round(w) for w in where])
b = calque("ELLIPSE", "B", 0, 1, .4); S.frame_set(50); T().pick(C, [b]); r = ops.preset_apply(name="Mes entrées/Glisse"); ok("reposée à la tête de lecture, par rapport au calque", vals(b) == [(50, -6), (60, -2), (70, 0)] and [q[1] for q in fx_pile.stack(b)] == ["glow"], (vals(b), fx_pile.stack(b)))
# ---- effets seuls
T().pick(C, [a]); ops.preset_save(name="Lueur", genre="EFFETS"); d = presets.get("Lueur"); ok("effets seuls : ni position", len(d["effets"]) == 1 and all(c["p"].startswith('["fx') for c in d["cles"]) and d["cles"], [c["p"] for c in d["cles"]])
# ---- clés choisies
for o in (a, b):
    for fc in T().curves_of(o):
        for q in fc.keyframe_points: q.select_control_point = q.select_left_handle = q.select_right_handle = False
for q in next(iter(T().curves_for(a, "location"))).keyframe_points[:2]: q.select_control_point = True
ok("des clés choisies : on le devine", G.guess(C) == "CLES", G.guess(C)); ops.preset_save(name="Deux clés", genre="CLES", rest="NONE"); d = presets.get("Deux clés"); ok("deux clés, sans l'effet", [len(c["k"]) for c in d["cles"]] == [2] and not d["effets"], d)
c = calque("RECT", "C", 2, 0, .3); S.frame_set(0); T().pick(C, [c]); ops.preset_apply(name="Deux clés"); ok("reposées telles quelles", vals(c) == [(0, -3), (10, 1)], vals(c))
# ---- calques, avec un dossier, un parent et une expression
p = calque("RECT", "Porte", -1, 0, .5, (.2, .6, 1)); e = calque("ELLIPSE", "Poignée", -.5, 0, .1); e.parent = p; e.matrix_parent_inverse = p.matrix_world.inverted(); expr_commandes.put(e, "rotation_euler", 'value + layer("Porte").transform.rotation'); 
for x in (p, e): T().give_span(x, S); T().set_span(x, 25, 75)
box = folders.new(C, [p, e], "Décor"); box = box if isinstance(box, bpy.types.Collection) else S.collection.children_recursive[-1]; T().pick(C, [dossier.ctl(box)]); ok("un dossier choisi : des calques", G.guess(C) == "CALQUES", G.guess(C))
names = sorted(o.name for o in S.objects); n0 = count(); r = ops.preset_save(name="Porte complète", genre="CALQUES", home=k); ok("calques gardés", r == {"FINISHED"} and os.path.exists(presets.path("Mes entrées/Porte complète", ".blend")), r)
ok("les noms de la compo n'ont pas bougé", sorted(o.name for o in S.objects) == names and not [o.name for o in bpy.data.objects if o.name.startswith("~")], [o.name for o in S.objects]); n1 = count(); ok("rien ne traîne après", all(n1[q] <= n0[q] + (q == "node_groups") for q in n0), (n0, n1))
ok("le fichier garde les vrais noms", {q[1] for s_ in autre_projet.look(presets.path("Mes entrées/Porte complète", ".blend")) for q in s_[1]} == {"Décor 1", "Porte", "Poignée"}, autre_projet.look(presets.path("Mes entrées/Porte complète", ".blend")))
ops.comp_new(preset="16_9", fps=25, seconds=8, comp_name="Autre", color=(0, 0, 0)); S2 = C.scene if C.scene != S else bpy.data.scenes["Autre"]
S2.frame_set(100); r = ops.preset_apply(name="Mes entrées/Porte complète"); L = [o for o in S2.objects if o.name.startswith(("Porte", "Poignée"))]
ok("reposés dans une autre compo, à la tête de lecture", r == {"FINISHED"} and len(L) == 2 and all(tuple(map(round, T().span_of(o, S2))) == (100, 150) for o in L), (r, [(o.name, T().span_of(o, S2)) for o in L]))
q = next((o for o in L if o.name.startswith("Poignée")), None); ok("parent et dossier suivent", q and q.parent and q.parent.name.startswith("Porte") and any(x.name.startswith("Décor") for x in S2.collection.children_recursive), q and q.parent)
# ---- une compo
ops.preset_save(name="Mon générique", genre="COMPO", home="/"); 
ops.comp_new(preset="16_9", fps=25, seconds=8, comp_name="Finale", color=(0, 0, 0)); S3 = C.scene; S3.frame_set(12); r = ops.preset_apply(name="Mon générique"); K = [o for o in S3.objects if comp_lu.COMP in o]
ok("une compo revient posée comme un calque", r == {"FINISHED"} and C.scene == S3 and len(K) == 1 and comp_lu.comp_of(K[0]).name.startswith("Autre"), (r, K, C.scene.name)); ok("elle commence à la tête de lecture", K and round(T().span_of(K[0], S3)[0]) == 12, K and T().span_of(K[0], S3))
# ---- ranger
R.choix.put("fav", ["Mes entrées/Glisse"]); new = R.move_dir(k, "Entrées à moi"); ok("un dossier renommé, les favoris suivent", R.choix.all()["fav"] == ["Entrées à moi/Glisse"] and "Entrées à moi/Porte complète" in R.mine(), (R.choix.all(), R.mine()))
z = R.move("Lueur", "Entrées à moi", "glisse"); ok("rangé dans un dossier, sans écraser", z == "Entrées à moi/glisse 2" or z == "Entrées à moi/glisse", z); ok("un dossier ne se range pas dans lui-même", R.move_dir("Entrées à moi", "Entrées à moi/x") == "")
R.new_dir("A/B"); ok("un dossier dans un autre", {"A", "A/B"} <= set(R.dirs()), R.dirs()); f = os.path.join(D, "..", "lot" + R.PACK); n = R.pack(f, R.mine()); keep = R.mine(); D2 = tempfile.mkdtemp(); presets.folder = lambda: D2; R.stale(); got = R.unpack(f)
ok("donnés puis reçus ailleurs, dossiers et images compris", sorted(got) == sorted(keep) and os.path.exists(presets.path("Entrées à moi/Porte complète", ".blend")) and os.path.exists(presets.path("Entrées à moi/Glisse", ".webp")), got); again = R.unpack(f); ok("reçus deux fois : rien n'est écrasé", len(R.mine()) == 2 * len(keep), R.mine())
import zipfile; g = os.path.join(D, "piege.zip"); zipfile.ZipFile(g, "w").writestr("../../sortie.json", "{}"); zz = zipfile.ZipFile(g, "a"); zz.writestr("../../sortie.json", "{}") if False else None; zz.close(); got = R.unpack(g); ok("un fichier reçu ne sort jamais du dossier", got and not got[0].startswith("..") and os.path.realpath(presets.path(got[0])).startswith(os.path.realpath(D2)), got)
R.drop("Entrées à moi/Glisse"); ok("supprimer : à la corbeille, avec son image", len(away) == 2 and "Entrées à moi/Glisse" not in R.mine(), away)
# ---- ce qui pourrait mal tourner
ok("un nom ne prend ni la marque des livrés, ni un nom que Windows garde", [R.clean(x) for x in ("@Client", " @ marque ", "CON", "aux.fin", "x" * 79 + " y", "a/b")] == ["Client", "marque", "CON_", "aux.fin_", "x" * 79, "a-b"], [R.clean(x) for x in ("@Client", " @ marque ", "CON", "aux.fin", "x" * 79 + " y", "a/b")])
os.makedirs(os.path.join(D2, "@Reçu")); R.stale(); ok("un dossier posé à la main avec cette marque est laissé de côté", "@Reçu" not in R.dirs(), R.dirs()); os.rmdir(os.path.join(D2, "@Reçu"))
for n_, t_ in (("faux", '{"genre": "RIEN", "repos": "x"}'), ("liste", "[1, 2]"), ("coupé", '{"genre": "ANI')): open(presets.path(n_), "w").write(t_)
R.stale(); T().pick(C, [C.scene.objects[0]]); m = R.meta("faux"); ok("un fichier faux ou coupé n'arrête pas le volet", m["genre"] == "ANIM" and m["repos"] == 0 and R.meta("liste") == {} and R.meta("coupé") == {}, (m, R.meta("liste")))
def pose(n_):
    try: return ops.preset_apply(name=n_)
    except RuntimeError as e_: return f"Préréglage « {n_} » illisible" in str(e_)
[print("PREVU", f"Préréglage « {n_} » illisible") for n_ in ("liste", "coupé")]; ok("ni la pose", pose("liste") is True and pose("coupé") is True)
from bl_ext.user_default.nemo_kit import presets_vitrine as PV, vitrine_images as I
open(presets.path("faux", ".webp"), "wb").write(b"RIFF rien"); w_ = presets.path("faux", ".webp"); I._todo[:] = [w_]; I.still["at"] = I.still["at"] or {"x": 0}; I._load(); I._todo.clear(); I.moving(w_); ok("une image illisible n'est pas redemandée sans fin", w_ in I._tex and not I._todo, (I._todo, list(I._tex)))
PV.shelf.image("faux", False); os.utime(w_, (1, 1)); PV.shelf.image("faux", False); ok("refaite, elle se relit", w_ in I._todo, (I._todo, PV._dates)); I._todo.clear(); I._tex.clear()
g = os.path.join(D, "moitie.zip"); zz = zipfile.ZipFile(g, "w"); [zz.writestr(n_ + ".json", t_) for n_, t_ in (("un", "{}"), ("deux", "{}"), ("trois", "pas du json"))]; zz.close(); was_ = R.mine()
try: R.unpack(g); r = "passé"
except ValueError: r = ""
R.stale(); ok("un lot abîmé n'entre pas à moitié", r == "" and R.mine() == was_, (r, set(R.mine()) - set(was_)))
for n_ in ("faux", "liste", "coupé"): os.remove(presets.path(n_))
R.stale(); u_, v_ = calque("RECT", "U", -2, 0, .2), calque("RECT", "V", 2, 0, .2)
for o_, f_ in ((u_, 0), (v_, 10)):
    for k_ in (0, 1): o_.location.y = k_; o_.keyframe_insert("location", index=1, frame=f_ + 5 * k_)
T().pick(C, [u_, v_]); r = ops.preset_save(name="Cascade", genre="ANIM"); d = presets.get("Cascade"); ok("deux calques : leur décalage est gardé", sorted(q_.get("retard", 0) for q_ in d["calques"]) == [0, .4], d); S3.frame_set(60); order_ = [n_[1] for n_ in G.picked(C)]; ops.preset_apply(name="Cascade")
ok("et rendu", {o_.name: vals(o_, 1)[2:] and vals(o_, 1)[2][0] for o_ in (u_, v_)} == {"U": 60, "V": 70}, [vals(o_, 1) for o_ in (u_, v_)])
j_ = bpy.data.images.new("Peinte", 8, 8); j_.filepath_raw = os.path.join(D, "peinte.png"); j_.file_format = "PNG"; j_.save(); bpy.data.images.remove(j_); j_ = bpy.data.images.load(os.path.join(D, "peinte.png")); j_.pixels.foreach_set(np.tile(np.array([1, .5, 0, 1], np.float32), 64)); j_.update()
mt_ = bpy.data.materials.new("Peinture"); mt_.use_nodes = True; tx_ = mt_.node_tree.nodes.new("ShaderNodeTexImage"); tx_.image = j_; u_.data.materials.clear(); u_.data.materials.append(mt_); n_ = len(bpy.data.images); ok("l'image est bien modifiée", j_.is_dirty)
T().pick(C, [u_, v_]); ops.preset_save(name="Toile", genre="CALQUES"); ok("une peinture pas encore enregistrée reste dans le projet", j_.is_dirty and tx_.image == j_ and abs(j_.pixels[1] - .5) < .01 and len(bpy.data.images) == n_, (j_.is_dirty, tx_.image, j_.pixels[1], [q_.name for q_ in bpy.data.images]))
S3.frame_set(0); had_ = set(bpy.data.images); ops.preset_apply(name="Toile"); new_ = [q_ for q_ in bpy.data.images if q_ not in had_]; ok("et elle est dans le préréglage", new_ and any(abs(q_.pixels[1] - .5) < .01 for q_ in new_), [(q_.name, q_.pixels[1]) for q_ in new_]); ok("le dossier des calques reposés porte le nom du préréglage", any(c_.name.startswith("Toile") for c_ in S3.collection.children_recursive) and not any(G.TEMP in c_.name for c_ in S3.collection.children_recursive), [c_.name for c_ in S3.collection.children_recursive])
# ---- livrés
ok("les livrés : quatre rayons, 31 préréglages au moins", len(R.ours()) == 4 and sum(len(q[1]) for q in R.ours().values()) >= 31, {g: len(q[1]) for g, q in R.ours().items()}); bad = []
o = calque("RECT", "Fondu", 0, 0, .3); T().pick(C, [o]); S3.frame_set(0); ops.preset_apply(name="@0/0"); S3.frame_set(25); ok("un fondu arrive à 100 %", abs(o["ak_opacite"] - 100) < .1, o["ak_opacite"]); S3.frame_set(0)
for g, (name, Q) in R.ours().items():
    for key in Q:
        o = calque("TEXT" if g == R.TEXT else "RECT", "Essai", 0, 0, .3); T().pick(C, [o])
        if key.endswith("/WEIGHT"): o.data.body, o.data.font = "TOITOI", bpy.data.fonts.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "police_variable.ttf"))      # la graisse ne bouge que sur une police variable, et Blender râle pour une lettre que la police n'a pas
        r = ops.preset_apply(name=key)
        if r != {"FINISHED"} or not (T().curves_of(o) or fx_pile.stack(o) or o.get("ak_expr") or any("expr" in q for q in o.keys())): bad.append((key, r, list(o.keys())))
ok("chaque livré se pose", not bad, bad[:4])
