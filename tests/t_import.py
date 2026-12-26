"""Importer comme dans After : Métrage ou Composition, plusieurs fichiers, remplacer, recharger, projet enregistré, conversions et refus"""
DIT = {"logo - éléments": ("logo - assets", "logo-素材"), "compatible PDF": ("PDF Compatible", "PDF 兼容"), "abîmé": ("damaged", "损坏"), "vide": ("empty", "为空")}
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import shutil, time, tempfile
from bl_ext.user_default.nemo_kit import convert, documents, formats, footage, pixels, precomp
D = tempfile.mkdtemp(dir=OUT); C = bpy.context; J = lambda n: os.path.join(D, n)
def svg(nom, w, h, corps): open(J(nom), "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{corps}</svg>'); return J(nom)
def vide(w=480, h=270):
    compo(w, h, (1, 1, 1))
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
def pix(nom, h=270): px = rendu(nom); return lambda x, y: px(x, h - 1 - y)[:3]
def imp(*f, **k):
    try: return bpy.ops.nemo_kit.import_footage(directory=D, files=[{"name": n} for n in f], **k)
    except RuntimeError as e: return str(e)
A = svg("logo.svg", 200, 100, '<g id="Fond"><rect id="Carre" width="100" height="100" fill="red"/><rect id="Deux" x="100" width="100" height="100" fill="blue" opacity=".5"/></g>')
vide(); r = imp("logo.svg", how="COMP"); c = bpy.data.collections.get("logo"); ok("Composition : un dossier au nom du fichier", r == {"FINISHED"} and c is not None and {"Carre", "Deux"} <= {o.name for o in c.all_objects}, r); p = pix("i1"); ok("centré dans la compo", p(150, 90) == (255, 0, 0) and p(135, 90) == (255, 255, 255), (p(150, 90), p(135, 90)))
vide(); r = imp("logo.svg", how="FOOTAGE"); o = C.object; ok("Métrage : un seul calque", r == {"FINISHED"} and o.name == "logo" and o.type == "MESH" and len([x for x in sc.objects if x.get("ak_calque")]) == 1, o and o.name); ok("Métrage : taille du document", abs(o.dimensions.x - 2) < 1e-3 and abs(o.dimensions.y - 1) < 1e-3, tuple(o.dimensions))
p = pix("i2"); ok("Métrage : pixels", p(150, 90) == (255, 0, 0) and p(135, 90) == (255, 255, 255) and p(300, 90)[2] > 250 > p(300, 90)[0] > 120, (p(150, 90), p(300, 90))); ok("projet non enregistré : image incluse", footage and documents.images(o)[0].packed_file is not None)
o.location.x = .5; svg("logo.svg", 200, 100, '<rect width="200" height="100" fill="lime"/>'); os.utime(A, (time.time() + 5,) * 2); r = bpy.ops.nemo_kit.reload(); p = pix("i3"); ok("recharger : le fichier modifié", r == {"FINISHED"} and p(200, 90) == (0, 255, 0), p(200, 90)); ok("recharger : garde sa place", abs(o.location.x - .5) < 1e-6 and abs(o.dimensions.x - 2) < 1e-3, tuple(o.dimensions)); ok("recharger : rien de changé", bpy.ops.nemo_kit.reload() == {"CANCELLED"})
import numpy as np
pixels.png(J("photo.png"), np.full((60, 120, 3), (10, 120, 200), np.uint8)); bpy.ops.nemo_kit.replace(filepath=J("photo.png")); ok("remplacer un document par une image", abs(o.dimensions.x - 1.2) < 1e-3 and abs(o.scale.x - 1) < 1e-6 and "ak_source" not in o, (tuple(o.dimensions), tuple(o.scale)))
o.scale = (2, 2, 1); o.keyframe_insert("scale", frame=0); o.scale = (3, 3, 1); o.keyframe_insert("scale", frame=10); sc.frame_set(0); bpy.ops.nemo_kit.replace(filepath=J("logo.svg")); sc.frame_set(0); C.view_layer.update(); a = o.dimensions.x; sc.frame_set(10); C.view_layer.update(); ok("remplacer une image par un document, clés d'échelle justes", abs(a - 4) < 1e-3 and abs(o.dimensions.x - 6) < 1e-3, (a, o.dimensions.x)); sc.frame_set(0)
n = len(bpy.data.scenes); vide(); svg("grand.svg", 640, 360, '<rect id="Ciel" width="640" height="360" fill="navy"/>'); r = imp("grand.svg", how="COMP", where="NEW"); s = bpy.data.scenes.get("grand"); ok("nouvelle compo à la taille du document", r == {"FINISHED"} and s is not None and (s.render.resolution_x, s.render.resolution_y) == (640, 360) and s.get("ak_compo") and "Ciel" in {o.name.split(".")[0] for o in s.objects}, r); ok("la compo de départ n'est pas touchée", not any(o.get("ak_calque") for o in sc.objects))
if s: ok("même cadence et même durée", s.render.fps == sc.render.fps and abs(s.frame_end - sc.frame_end) <= 1, (s.render.fps, s.frame_end, sc.frame_end)); bpy.data.scenes.remove(s)
vide(); r = imp("logo.svg", "photo.png", "grand.svg", how="COMP"); ok("plusieurs fichiers d'un coup", {"logo", "grand"} <= {c.name for c in bpy.data.collections} and "photo" in bpy.data.objects, r)
E = os.environ["S"] + "/ech/"; r = bpy.ops.nemo_kit.import_footage(filepath=E + "fixe.heic"); i = documents.images(C.object)[0]; ok("non enregistré : image convertie incluse", r == {"FINISHED"} and i.packed_file is not None, i.filepath)
if convert.machine.ffmpeg(): r = bpy.ops.nemo_kit.import_footage(filepath=E + "film.3gp"); i = documents.images(C.object)[0]; ok("non enregistré : vidéo convertie gardée hors du dossier temporaire", os.path.isfile(i.filepath) and not i.filepath.startswith(bpy.app.tempdir) and "conversions" in i.filepath, i.filepath)
# ------------- projet enregistré : images à côté, jamais hors du dossier
bpy.ops.wm.save_as_mainfile(filepath=J("projet.blend")); r = imp("logo.svg", how="FOOTAGE"); q = bpy.path.abspath(documents.images(C.object)[0].filepath); ok("projet enregistré : image à côté", os.path.dirname(q) == J("logo - éléments") and documents.images(C.object)[0].packed_file is None, q)
o = C.object; svg("logo.svg", 200, 100, '<rect width="200" height="100" fill="blue"/>'); os.utime(A, (time.time() + 9,) * 2); r = bpy.ops.nemo_kit.reload(); n = bpy.path.abspath(documents.images(o)[0].filepath); px = rendu("i4")(int(240 + o.location.x * 100), int(135 + o.location.y * 100)); ok("projet enregistré : recharger", r == {"FINISHED"} and n != q and px[:3] == (0, 0, 255) and os.path.isfile(q), (n, px))
st = pixels.Store("/x/../../etc/.."); q = [st.file(n) for n in ("../../fuite", "/etc/passwd", "a/b\\c", "", "..", "CON", "é" * 300, "nul\0", "a", "A")]; ok("noms de calques assainis", all(os.path.dirname(os.path.realpath(x)) == os.path.realpath(st.dir) and len(os.path.basename(x)) < 90 for x in q) and len({x.lower() for x in q}) == len(q), q)
# ------------- refus clairs et conversions
sc = C.scene
def dit(f, d=None):
    """Le message que l'opérateur affiche"""
    if d is not None: open(J(f), "wb").write(d)
    assert imp(f) == {"CANCELLED"}
    try: documents.read(J(f), documents.store(J(f))) if f.endswith(formats.DOCS) else footage.add_image(C, J(f)); return ""
    except (ValueError, RuntimeError) as e: return str(e)
m = dit("vieux.eps", b"%!PS-Adobe"); ok(".eps : dit quoi faire", ".svg" in m, m); m = dit("vieux.ai", b"%!PS-Adobe-3.0 "); ok(".ai sans PDF : dit quoi faire", "compatible PDF" in m, m); m = dit("casse.psd", b"8BPS\0\1" + b"\0" * 9); ok(".psd abîmé", "abîmé" in m, m); m = dit("casse.mp4", b"rien du tout"); ok("vidéo abîmée", "casse.mp4" in m, m); m = dit("casse.svg", b"<svg"); ok(".svg abîmé", "svg" in m.lower() or "XML" in m, m)
svg("rien.svg", 100, 100, "<g/>"); m = dit("rien.svg"); ok("document vide", "vide" in m, m)
vrai = convert.machine.ffmpeg
if vrai(): convert.machine.ffmpeg = lambda: None; shutil.copy(os.environ["S"] + "/ech/film.3gp", J("film.3gp")); m = dit("film.3gp"); ok("3gp sans ffmpeg : message", "ffmpeg" in m, m); convert.machine.ffmpeg = vrai; r = imp("film.3gp"); ok("3gp avec ffmpeg : converti", r == {"FINISHED"} and C.object.name.startswith("film"), r)
