"""Travailler à plusieurs, sécurité : fichiers piégés, chemins qui sortent du dossier, mauvais code, messages abîmés. Rien de ce qui arrive ne doit lancer du code ni toucher au disque ailleurs"""
import functools, sys, os, time, zlib, socket, struct, json; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import partage_code as K, partage_colis as C, partage_empreinte as E, partage_fil as F, partage_medias as M, partage_messages as P, partage_session as PS, partage_sur as S
def refuse(f, *a):
    try: f(*a)
    except S.Refuse: return True
    except Exception as e: return repr(e)
    return False
compo(320, 180); bpy.ops.nemo_kit.add_layer(kind="RECT"); s = bpy.context.scene; o = s.objects["Rectangle"]; o[E.PART] = "a" * 12
TEMOIN = os.path.join(OUT, "piege"); base = os.path.join(OUT, "sur"); os.makedirs(base, exist_ok=True); COL = os.path.join(base, "x.blend")
if os.path.exists(TEMOIN): os.remove(TEMOIN)
MAL = f"__import__('os').mkdir({TEMOIN!r}) or 1"
# un calque piégé de toutes les façons
bpy.app.driver_namespace["piege"] = lambda: 1
t = bpy.data.texts.new("piege.py"); t.write(f"import os; os.mkdir({TEMOIN!r})"); t.use_module = True
d = o.driver_add("location", 0).driver; d.type = "SCRIPTED"; d.expression = "().__class__.__base__.__subclasses__()[0] and 1"; d.use_self = True
d2 = o.driver_add("location", 1).driver; d2.type = "SCRIPTED"; d2.expression = "sin(frame) * 2"
im = bpy.data.images.new("dehors", 8, 8); im.source = "FILE"; im.filepath_raw = "//../../../../etc/passwd"
im2 = bpy.data.images.new("reseau", 8, 8); im2.source = "FILE"; im2.filepath_raw = "\\\\serveur\\partage\\x.png"
m = o.data.materials[0] if o.data.materials else bpy.data.materials.new("m")
if not o.data.materials: o.data.materials.append(m)
m.use_nodes = True
for i in (im, im2): m.node_tree.nodes.new("ShaderNodeTexImage").image = i
n = m.node_tree.nodes.new("ShaderNodeScript"); n.mode = "INTERNAL"; n.script = t
s.render.filepath = "/etc/ecrase"
b = C.emballe([o], COL); med = M.Medias(base); C.desserre(b, COL)
ok("le chemin vers une autre machine est désarmé avant l'ouverture", b"\\\\serveur" not in open(COL, "rb").read())
o.driver_remove("location"); bpy.data.objects.remove(o); bpy.data.texts.remove(t); bpy.data.materials.remove(m); bpy.data.images.remove(im); bpy.data.images.remove(im2)
C.pose(s, COL, med, {"a" * 12: "Rectangle"}); q = s.objects["Rectangle"]; ex = [x.driver.expression for x in q.animation_data.drivers]
ok("un pilote qui cache du code est remplacé par zéro, un simple calcul reste", "0" in ex and "sin(frame) * 2" in ex and not any(x.driver.use_self for x in q.animation_data.drivers), ex)
ok("aucun texte ne se lance à l'ouverture", not any(x.use_module for x in bpy.data.texts), [x.name for x in bpy.data.texts])
ok("aucun nœud de script", not any(z.script or z.filepath for m in bpy.data.materials if m.node_tree for z in m.node_tree.nodes if z.bl_idname == "ShaderNodeScript"))
ch = [i.filepath for i in bpy.data.images if i.filepath]; ok("aucune image ne lit hors du dossier du partage", all(med.permis(c) for c in ch), ch)
ok("la matière est bien venue, avec ses trois pièges", [z.bl_idname for m in q.data.materials for z in m.node_tree.nodes if z.bl_idname in {"ShaderNodeScript", "ShaderNodeTexImage"}].__len__() == 3)
ok("le colis ne laisse pas de lien vers son fichier", not bpy.data.libraries, list(bpy.data.libraries))
bpy.context.view_layer.update(); s.frame_set(5); ok("le piège n'a pas servi", not os.path.exists(TEMOIN))
# une compo entière, avec son chemin de rendu
s.render.filepath = "/etc/ecrase"; bpy.data.libraries.write(COL, {s}, path_remap="NONE"); a = C.Arrivage(COL, med, True); L = a.neufs("scenes")
ok("le dossier de rendu d'un autre n'est pas gardé", L and all(not x.render.filepath.startswith("/etc") for x in L), [x.render.filepath for x in L]); a.ferme()
# fichiers abîmés
z = zlib.compress; bon = zlib.decompress(b)
ok("pas un fichier de Blender", refuse(C.desserre, z(b"bonjour" * 50), COL) is True); ok("coupé", refuse(C.desserre, z(bon[:len(bon) // 2]), COL) is True); ok("pas compressé", refuse(C.desserre, bon, COL) is True)
g, C.GROS = C.GROS, 10 ** 6; ok("un petit envoi qui se gonfle sans fin", refuse(C.desserre, z(bon[:32] + b"\0" * 10 ** 8), COL) is True); C.GROS = g
lib = os.path.join(base, "lib.blend"); r = bpy.data.objects.new("de loin", None); bpy.data.libraries.write(lib, {r}, fake_user=True); bpy.data.objects.remove(r)
with bpy.data.libraries.load(lib, link=True) as (la, ici): ici.objects = la.objects[:]
s.collection.objects.link(ici.objects[0]); COL = os.path.join(base, "y.blend"); bpy.ops.wm.save_as_mainfile(filepath=COL, copy=True, compress=False); ok("un fichier qui en lit d'autres", refuse(S.octets, bytearray(open(COL, "rb").read())) is True); bpy.data.libraries.remove(bpy.data.libraries[0])
# noms de fichiers
for nom, veut in (("../../x.png", "x.png"), ("C:\\Windows\\x.png", "x.png"), ("a/../b.mp4", "b.mp4"), ("CON.png", "_CON.png"), ("x.png:y.png", "x.png_y.png")): ok("nom rangé : " + repr(nom), S.nom_sur(nom) == veut, S.nom_sur(nom))
for nom in ("x.py", "x.blend", "..", ".bashrc", "x.png.exe", ""): ok("sorte refusée : " + repr(nom), refuse(S.nom_sur, nom) is True)
ok("numéro de média qui remonte", refuse(med.annonce, [{"id": "../../../../ab", "noms": ["x.png"], "poids": 1}]) is True)
ok("un fichier jamais annoncé ne part pas", med.ouvre("0" * 16, "passwd") is None and med.ouvre("../..", "x.png") is None)
# la porte : seul le bon code ouvre
ses = PS.partage("Ana", box=False); port = ses.fil.port
def attend(f, t=6):
    fin = time.time() + t
    while time.time() < fin and not f(): PS._horloge(); time.sleep(.02)
    return f()
def invite(role, cle):
    f = F.Fil(); f.rejoint(role, cle, [("127.0.0.1", port)]); q = []; attend(lambda: q.extend(f.ramasse()) or q); return f, q
r1, sec, _l = K.lit(ses.codes["commenter"])
f, q = invite("modifier", b"0" * 32); ok("mauvais secret", q and q[0][0] == "rate", q); f.arrete()
f, q = invite("modifier", K.cle(sec, "commenter")); ok("le code pour commenter n'ouvre pas l'autre rôle", q and q[0][0] == "rate", q); f.arrete()
x = socket.create_connection(("127.0.0.1", port)); x.sendall(b"GET / HTTP/1.1\r\n\r\n" * 20); attend(lambda: False, .3); x.close()
def dehors(nom, *M_, salue=True):
    f, q = invite("modifier", K.cle(sec, "modifier"))
    if salue: f.envoie(1, {"t": "salut", "nom": "Eve", "blender": list(bpy.app.version[:2]), "protocole": P.PROTOCOLE}); attend(lambda: len(ses.gens) == 2)
    for m, b in M_: f.envoie(1, m, b)
    q = []; ok(nom, attend(lambda: q.extend(e[0] for e in f.ramasse()) or "sort" in q) and PS.ouverte() is ses, q); f.arrete(); attend(lambda: len(ses.gens) == 1)
c = s[E.PART]; avant = {u: E.calque(o) for u, o in E.suivis(s).items()}
print("Une personne au code juste, mais au kit trafiqué")
dehors("parler avant de se présenter", ({"t": "lot", "c": c}, b""), salue=False)
dehors("numéro de compo refusé", ({"t": "lot", "c": "../x"}, b""))
dehors("numéro de calque refusé", ({"t": "lot", "c": c, "noms": {"x": "y"}, "v": {}}, b""))
dehors("faux colis", ({"t": "lot", "c": c, "noms": {"b" * 12: "y"}, "v": {}}, b"rien"))
dehors("rangement sans fond", ({"t": "lot", "c": c, "arbre": functools.reduce(lambda a, _: [["a" * 12, "n", [], a]], range(90), [])}, b""))
dehors("média sans nom", ({"t": "media"}, None))
ok("le projet n'a pas bougé", avant == {u: E.calque(o) for u, o in E.suivis(s).items()} and not os.path.exists(TEMOIN))
PS.arrete(); ok("la porte est fermée après le partage", socket.socket().connect_ex(("127.0.0.1", port)) != 0); ok("plus rien ne tourne", not bpy.app.timers.is_registered(PS._horloge) and PS._change not in bpy.app.handlers.depsgraph_update_post)
