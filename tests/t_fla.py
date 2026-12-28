"""Import .fla : de petits documents fabriqués ici. Scènes, symboles, interpolations, masque, guide, images sans perte, fichiers abîmés"""
GARDE = "Essai|Balle|Boucle|Dessin|Photo|Clair|Plan|Fond|Forme|Trait"
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import fla_fabrique as F, struct
from bl_ext.user_default.nemo_kit import fla_images, fla_lu, import_fla, precomp
from bl_ext.user_default.nemo_kit.comp_lu import COMP
from bl_ext.user_default.nemo_kit.reperes import T
def cles(o, path, i=0): return next(([(round(p.co.x), round(p.co.y, 2), p.interpolation) for p in c.keyframe_points] for c in T().curves_for(o, path) if c.array_index == i), [])
def lit(p, **k):
    r = bpy.ops.nemo_kit.import_footage(filepath=p, **k); return r == {"FINISHED"}
def rend(s, nom, f):
    if bpy.context.window: bpy.context.window.scene = s
    s.render.resolution_percentage = 25; s.eevee.taa_render_samples = 4; s.frame_set(f)
    im = s.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; s.render.filepath = os.path.join(OUT, nom + ".png"); bpy.ops.render.render(write_still=True, scene=s.name)
    i = bpy.data.images.load(s.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; p = list(i.pixels)
    return lambda x, y: tuple(round(v * 255) for v in p[((h - 1 - int(y / 4)) * w + int(x / 4)) * 4:][:3])
compo()
# ---- la scène d'essai
p = F.essai(os.path.join(OUT, "essai.fla"), decale=54)
ok("le fichier s'importe, sommaire faux compris", lit(p))
s = next((s for s in bpy.data.scenes if s.name.startswith("Essai")), None)
ok("la scène devient une compo ouverte, à sa taille et à sa durée", s and (s.render.resolution_x, s.render.resolution_y, s.render.fps, s.frame_end - s.frame_start + 1) == (1920, 1080, 24, 48), s and s.frame_end)
O = {o.name: o for o in s.objects}
poses = [o for o in s.objects if o.get(COMP)]
ok("chaque symbole posé est une compo posée", sorted({o[COMP].name.split(".")[0] for o in poses}) == ["Balle", "Boucle"] and len(poses) == 5, [o.name for o in poses])
def anime(debut): return next(o for o in s.objects if o.name.startswith(debut) and len(T().curves_for(o, "location")))
a = anime("Classique, accélération")
ok("interpolation : deux clés, position et transparence", [q[0] for q in cles(a, "location")] == [0, 24] and [q[1] for q in cles(a, '["ak_opacite"]')] == [100, 50], (cles(a, "location"), cles(a, '["ak_opacite"]')))
ok("un tour complet pendant le trajet", abs(abs(cles(a, "rotation_euler", 2)[-1][1]) - 6.28) < .02, cles(a, "rotation_euler", 2))
s.frame_set(6); x6 = a.location.x; s.frame_set(12); x12 = a.location.x; s.frame_set(0); x0 = a.location.x; s.frame_set(24); x24 = a.location.x
ok("l'accélération se retrouve", (x12 - x0) / (x24 - x0) < .4 and (x6 - x0) / (x24 - x0) < .13, [(x - x0) / (x24 - x0) for x in (x6, x12)])
g = anime("Sur le guide"); Y = []
for f in (0, 18, 36): s.frame_set(f); Y.append(g.location.y)
ok("le calque suit le tracé du guide", Y[1] > Y[0] + 1 and abs(Y[2] - Y[0]) < .05, Y)
gu = [o for o in s.objects if o.name.startswith("Guide")]
ok("le calque guide est là, mais pas au rendu", gu and all(o.ak_guide for o in gu), [(o.name, o.ak_guide) for o in gu])
d = [o for o in s.objects if o.type == "GREASEPENCIL"]
n = [o for o in d if o.name.startswith("Image par image")]
ok("image par image : un dessin par image clé", n and len(n[0].data.layers[0].frames) == 12, [(o.name, len(o.data.layers[0].frames)) for o in d])
i = [o for o in d if o.name.startswith("Interpolation de forme")]
ok("interpolation de forme : les dessins intermédiaires sont faits", i and len(i[0].data.layers[0].frames) > 20, i and len(i[0].data.layers[0].frames))
b = next(q for q in bpy.data.scenes if q.name.startswith("Balle"))
c = [o for o in b.objects if o.type == "CURVE"]
ok("un dessin d'une seule image se retouche à la plume", c and all(sp.type == "BEZIER" for o in c for sp in o.data.splines), [o.type for o in b.objects])
v = rend(s, "f6", 6)
ok("masque : la balle ne se voit qu'à travers", v(1375 + 20, 260)[0] > 200 and v(1375 + 20, 260)[1] < 130 and min(v(1290, 260)) > 240, (v(1395, 260), v(1290, 260)))
ok("boucle : troisième dessin à l'image 6", proche(v(1500, 715), (242, 201, 76), 12), v(1500, 715))
ok("le guide n'est pas rendu", min(v(960, 600)) > 240, v(960, 600))
v = rend(s, "f40", 40)
k = [v(x, 200) for x in range(1000, 1110, 4)]
ok("le contour garde sa couleur dans une compo posée, à moitié transparent", min(sum(q) for q in k) < 3 * 200, k[-6:])
# ---- images sans perte, plusieurs scènes d'une image, objets cachés
R, V, X = (255, 200, 30, 20), (128, 0, 64, 0), (0, 0, 0, 0)
t = fla_images.decode(F.image([[R, V], [X, R]]))
ok("image sans perte : couleurs démultipliées", t is not None and t.tolist() == [[[200, 30, 20, 255], [0, 128, 0, 128]], [[0, 0, 0, 0], [200, 30, 20, 255]]], t is not None and t.tolist())
t = fla_images.decode(F.image([[0, 1, 1, 0]] * 3, [R, (255, 9, 8, 7)]))
ok("image à palette", t is not None and t[2].tolist() == [[200, 30, 20, 255], [9, 8, 7, 255], [9, 8, 7, 255], [200, 30, 20, 255]], t is not None and t[0].tolist())
ok("image coupée : refusée sans erreur", fla_images.decode(F.image([[R] * 30] * 30)[:60]) is None)
photo = f'<DOMBitmapInstance libraryItemName="Photo">{F.mat(100, 50, 10)}</DOMBitmapInstance>'
L = [F.layer("Forme cachée", [F.frame(0, 1, F.shape(F.rect_edges(0, 0, 400, 300), "#00FF00"))], 'visible="false"'), F.layer("Photo", [F.frame(0, 1, photo)])]
p = F.ecrit(os.path.join(OUT, "plans.fla"), [("Plan 1", L), ("Plan 2", [F.layer("Trait", [F.frame(0, 1, F.shape(F.rect_edges(50, 50, 100, 80), None, "#FF0000", 10))])])], images={"Photo": F.image([[R] * 20] * 10)}, w=400, h=300, fond="#0000FF")
ok("deux scènes d'une seule image", lit(p))
s = next(q for q in bpy.data.scenes if q.name.startswith("Plan 1"))
ok("elles durent cinq secondes", s.frame_end - s.frame_start + 1 == 120 and any(q.name.startswith("Plan 2") for q in bpy.data.scenes), s.frame_end)
v = rend(s, "plan", 60)
ok("l'image est à sa place, le calque caché ne se voit pas, le fond a sa couleur", proche(v(200, 100), (200, 30, 20), 4) and proche(v(350, 250), (0, 0, 255), 4) and proche(v(40, 20), (0, 0, 255), 4), (v(200, 100), v(350, 250), v(40, 20)))
h = [o for o in s.objects if o.name.startswith("Forme cachée")]
ok("le calque caché est importé, caché", h and not h[0].ak_visible)
# ---- ce qui ne se lit pas
avant = set(bpy.data.scenes), bpy.context.window.scene if bpy.context.window else None
def refuse(nom, octets):
    q = os.path.join(OUT, nom + ".fla"); open(q, "wb").write(octets)
    try: import_fla.bring(bpy.context, q); return ""
    except ValueError as e: return str(e)
bon = open(p, "rb").read()
ok("un ancien .fla : on dit comment faire", "2010" in refuse("ancien", b"\xd0\xcf\x11\xe0" + b"\0" * 900))
ok("un fichier coupé, vide ou étranger", all(refuse(f"abime{i}", b) for i, b in enumerate((bon[:len(bon) // 2], b"", b"bonjour", b"PK\3\4" + b"\0" * 60))))
ok("un document sans calque", bool(refuse("vide", open(F.ecrit(os.path.join(OUT, "v.fla"), []), "rb").read())))
ok("rien ne reste dans le projet", set(bpy.data.scenes) == avant[0], len(set(bpy.data.scenes) - avant[0]))
boucle = F.ecrit(os.path.join(OUT, "rond.fla"), [("Plan 3", [F.layer("a", [F.frame(0, 1, F.inst("Serpent", 0, 0))])])], {"Serpent": F.symbole("Serpent", F.layer("a", [F.frame(0, 1, F.inst("Serpent", 5, 5) + F.shape(F.rect_edges(0, 0, 20, 20), "#FF0000"))]))})
ok("un symbole rangé dans lui-même ne tourne pas en rond", lit(boucle))
# ---- fichier enregistré puis rouvert
f = os.path.join(OUT, "fla.blend"); bpy.ops.wm.save_as_mainfile(filepath=f); bpy.ops.wm.open_mainfile(filepath=f); sc = bpy.context.scene
s = next(q for q in bpy.data.scenes if q.name.startswith("Essai")); v = rend(s, "relu", 6)
ok("rouvert, le même rendu", proche(v(1500, 715), (242, 201, 76), 12), v(1500, 715))
