"""Le panneau Projet : dossiers, étiquettes, tri, recherche, à quoi sert chaque élément, rangement automatique, fichiers déplacés, projet rassemblé"""
DIT = {"01 Compos": ("01 Comps", "01 合成"), "02 Précompos": ("02 Precomps", "02 预合成"), "04 Inutilisés": ("04 Unused", "04 未使用"), "04 Sons": ("04 Sounds", "04 音效"), "/don/essai (rassemblé)": ("/don/essai (collected)", "/don/essai (已收集)"), "/chez un ami/Médias/": ("/chez un ami/Media/", "/chez un ami/媒体/")}
import os, sys, shutil; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, projet_lu as P, projet_range as R, projet_liens as L_, projet_ligne as V, tl_data
PHOTOS = R.NAMES["IMAGE"]                             # des photos, pas des images du temps : « Images » en anglais aussi
C, A, N_ = bpy.context, bpy.ops.nemo_kit, os.path.normpath; D = os.path.join(OUT, "projet"); shutil.rmtree(D, ignore_errors=True); os.makedirs(D + "/a/photos"); os.makedirs(D + "/b")
def png(p, c):
    i = bpy.data.images.new("t", 64, 36); i.pixels = list(c) * (64 * 36); i.filepath_raw = p; i.file_format = "PNG"; i.save(); bpy.data.images.remove(i)
for n, c in (("plan 2.png", (1, 0, 0, 1)), ("plan 10.png", (0, 1, 0, 1)), ("jamais.png", (0, 0, 1, 1))): png(D + "/a/photos/" + n, c)
wav = os.environ["S"] + "/snd/bip.wav"; shutil.copy(wav, D + "/a/voix.wav")
compo(); sc.name = "Film"; H = sc
for q in list(bpy.data.scenes):
    if q != H: comp.drop_scene(q)
for n in ("plan 2.png", "plan 10.png"): A.place(path=D + "/a/photos/" + n)
o2 = next(o for o in H.objects if o.name.startswith("plan 2")); A.place(path=D + "/a/voix.wav"); A.import_footage(filepath=D + "/a/photos/jamais.png", alone=True)
B = bpy.data.scenes.new("Logo"); comp.setup(B, 300, 200, 25, 2, (0, 0, 0), "2D", 0); C.window.scene = H; cl.place(C, B)
by = lambda n: next(x for x in P.everything() if x.name == n); noms = lambda **k: [x.name for x in P.rows(**k)]; frais = lambda: (P.stale(), P.known(True))[1]
ok("tout y est, une ligne par fichier", sorted(noms()) == sorted(["Film", "Logo", "plan 2.png", "plan 10.png", "voix.wav", "jamais.png"]), noms())
ok("plan 2 avant plan 10", noms().index("plan 2.png") < noms().index("plan 10.png"), noms()); ok("importé sans calque", not any(o.name.startswith("jamais") for o in H.objects))
u, lost = frais(); ok("à quoi ça sert : l'image, le son, la compo", [u.get(by(n).key) for n in ("plan 2.png", "voix.wav")] == [[("Film", o2.name)], [("Film", "voix")]] and u[by("Logo").key][0][0] == "Film" and not u[by("jamais.png").key] and not lost, (u, lost))
ok("chercher « inutilisé »", noms(text="inutilisé") == ["jamais.png"], noms(text="inutilisé")); ok("chercher dans la langue de Blender", noms(text="Inutilisés".casefold()) == ["jamais.png"] and noms(text="Utilisé".casefold()) == noms(text="used"), noms(text="Inutilisés".casefold())); ok("chercher « used »", "jamais.png" not in noms(text="used") and len(noms(text="used")) == 4, noms(text="used"))
ok("montrer les sons", noms(show="SOUND") == ["voix.wav"]); ok("trier par genre", noms(sort="KIND")[:2] == ["Film", "Logo"], noms(sort="KIND"))
# dossiers
V.chosen[:] = [by("plan 2.png").key, by("voix.wav").key]; A.project(do="FOLDER"); f = by("Dossier"); ok("nouveau dossier : les choisis dedans", {x.name for x in P.content(f.key[2:])} == {"plan 2.png", "voix.wav"} and V.chosen == [f.key])
A.project_rename(name="Tournage"); ok("renommé", by("Tournage").key == f.key); g = R.new("Prises", f.key[2:]); R.put(by("plan 2.png"), g)
ok("dossier dans un dossier", [(x.name, x.depth) for x in P.rows()][:4] == [("Tournage", 0), ("Prises", 1), ("plan 2.png", 2), ("voix.wav", 1)], [(x.name, x.depth) for x in P.rows()]); ok("jamais dans lui-même", R.put(by("Tournage"), g) is False)
A.project(do="CLOSE"); ok("replié", "plan 2.png" not in noms()); ok("mais la recherche le trouve", noms(text="plan 2") == ["plan 2.png"]); A.project(do="OPEN")
# étiquettes
V.chosen[:] = [by("plan 10.png").key, f.key]; A.project_label(index=8); ok("étiquettes", by("plan 10.png").label == 8 and by("Tournage").label == 8); A.project_same(); ok("choisir la même", len(V.chosen) == 2)
o = V.lay_all(None, C, [by("plan 10.png")])[0]; ok("le calque posé la prend", o.ak_teinte_choisie and all(abs(a - b) < .01 for a, b in zip(o.ak_teinte, tl_data.tint(8)))); o3 = V.lay(C, by("plan 10.png"), frame=10, at=(1, 2)); ok("posé à l'image 10, à sa place", (o3.ak_entree, round(o3.location.x), H.frame_current) == (10, 1, H.frame_current) and o3.ak_duree, (o3.ak_entree, tuple(o3.location)))
V.chosen[:] = [by("plan 10.png").key]; A.project_label(index=-1); ok("retour à celle de son genre", not by("plan 10.png").chosen_label)
# le fichier garde tout
F = D + "/a/essai.blend"; bpy.ops.wm.save_as_mainfile(filepath=F); bpy.ops.wm.open_mainfile(filepath=F); C = bpy.context; H = bpy.data.scenes["Film"]
ok("après réouverture", [(x.name, x.depth) for x in P.rows()][:4] == [("Tournage", 0), ("Prises", 1), ("plan 2.png", 2), ("voix.wav", 1)] and "jamais.png" in noms(), [(x.name, x.depth) for x in P.rows()])
# retirer
V.chosen[:] = [by("Prises").key]; A.project_delete(); ok("un dossier retiré rend son contenu d'un cran", by("plan 2.png").home == f.key[2:])
V.chosen[:] = [by("plan 2.png").key]
try: r = A.project_delete()
except RuntimeError: r = {"CANCELLED"}
ok("un média utilisé reste", r == {"CANCELLED"} and by("plan 2.png")); A.project_unused("EXEC_DEFAULT"); ok("les inutilisés s'en vont, le fichier reste sur le disque", "jamais.png" not in noms() and os.path.exists(D + "/a/photos/jamais.png"))
# rangement
A.import_footage(filepath=D + "/a/photos/jamais.png", alone=True); frais(); ok("aperçu sans rien toucher", [(n, len(L)) for n, L in R.plan(numbers=True, unused=True)] == [("01 Compos", 1), ("02 Précompos", 1), ("03 " + PHOTOS, 1), ("04 Inutilisés", 1)] and by("Film").home == "", [(n, len(L)) for n, L in R.plan(numbers=True, unused=True)])
A.project_tidy("EXEC_DEFAULT", auto=True); h = {x.name: next((d["nom"] for d in P.folders() if d["id"] == x.home), "") for x in P.everything() if x.kind != "FOLDER"}
ok("rangé par genre, mes dossiers gardés", h == {"Film": "Compos", "Logo": "Précompos", "plan 10.png": PHOTOS, "jamais.png": PHOTOS, "plan 2.png": "Tournage", "voix.wav": "Tournage"}, h)
A.project_tidy("EXEC_DEFAULT", loose=False, numbers=True, auto=True); h = {x.name: next((d["nom"] for d in P.folders() if d["id"] == x.home), "") for x in P.everything() if x.kind != "FOLDER"}
ok("tout reclassé et numéroté, sans doublon ni dossier vide", h["voix.wav"] == "04 Sons" and h["plan 2.png"] == "03 " + PHOTOS and sorted(d["nom"] for d in P.folders()) == ["01 Compos", "02 Précompos", "03 " + PHOTOS, "04 Sons"], (h, [d["nom"] for d in P.folders()]))
R.arrivals(""); png(D + "/b/neuf.png", (1, 1, 1, 1)); A.import_footage(filepath=D + "/b/neuf.png", alone=True); R.arrivals(""); ok("ce qui arrive se range tout seul", by("neuf.png").home == by("plan 2.png").home); A.project_tidy("EXEC_DEFAULT", how="DISK", loose=False); ok("comme sur le disque", {"photos", "b", "a"} <= {d["nom"] for d in P.folders()}, [d["nom"] for d in P.folders()])
# fichiers déplacés
bpy.ops.wm.save_mainfile(); os.rename(D + "/a/photos", D + "/b/photos"); os.rename(D + "/a/voix.wav", D + "/b/voix.wav"); _u, lost = frais(); ok("introuvables vus", len(lost) == 4, lost); ok("chercher « introuvable »", len(noms(text="introuvable")) == 4)
A.project_find("EXEC_DEFAULT", directory=D + "/b"); _u, lost = frais(); o2 = next(o for o in H.objects if o.name.startswith("plan 2")); ok("tous retrouvés d'un coup", not lost and by("plan 2.png").path == N_(D + "/b/photos/plan 2.png") and by("plan 2.png").home, (lost, by("plan 2.png").path)); s = next(q for q in H.sequence_editor.strips_all if q.type == "SOUND"); ok("le son relu au nouvel endroit", N_(bpy.path.abspath(s.sound.filepath)) == N_(D + "/b/voix.wav"), s.sound.filepath)
# remplacer
V.chosen[:] = [by("plan 2.png").key]; A.project_replace("EXEC_DEFAULT", filepath=D + "/b/neuf.png"); u, _l = frais(); ok("remplacé partout", ("Film", o2.name) in u[by("neuf.png").key], u[by("neuf.png").key])
# rassembler
bpy.ops.wm.save_mainfile(); avant = {x.name: x.path for x in P.media()}; os.makedirs(D + "/don"); A.project_collect("EXEC_DEFAULT", directory=D + "/don"); T_ = D + "/don/essai" + " (rassemblé)"; faits = sorted(f for _b, _d, F_ in os.walk(T_) for f in F_)
ok("copie complète, sans les inutilisés", faits == ["essai.blend", "neuf.png", "plan 10.png", "voix.wav"], faits); ok("le projet ouvert n'a pas bougé", {x.name: x.path for x in P.media()} == avant and N_(bpy.data.filepath) == N_(F))
os.rename(D + "/b", D + "/ailleurs"); os.rename(T_, D + "/chez un ami"); bpy.ops.wm.open_mainfile(filepath=D + "/chez un ami/essai.blend"); _u, lost = frais(); seuls = [k for k in lost if "plan 2" not in k and "jamais" not in k]; H = bpy.data.scenes["Film"]
ok("ouverte ailleurs, tout se lit", not seuls and by("neuf.png").path.startswith(N_(D + "/chez un ami/Médias/")) and any(q.type == "SOUND" and os.path.exists(bpy.path.abspath(q.sound.filepath)) for q in H.sequence_editor.strips_all), (lost, by("neuf.png").path))
print("FIN")
