"""Travailler à plusieurs, sécurité : fichiers piégés, chemins qui sortent du dossier, mauvais code, messages abîmés. Rien de ce qui arrive ne doit lancer du code ni toucher au disque ailleurs"""
import collections, functools, sys, os, time, zlib, socket, struct, json; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import porte
from bl_ext.user_default.nemo_kit import expr_sur, partage_code as K, partage_colis as C, partage_empreinte as E, partage_fil as F, partage_medias as M, partage_messages as P, partage_session as PS, partage_sur as S, rive_calque
def refuse(f, *a):
    try: f(*a)
    except S.Refuse: return True
    except Exception as e: return repr(e)
    return False
compo(320, 180); bpy.ops.nemo_kit.add_layer(kind="RECT"); s = bpy.context.scene; o = s.objects["Rectangle"]; o[E.PART] = "a" * 12
G = 2 ** 29; TEMOIN = os.path.join(OUT, "piege"); base = os.path.join(OUT, "sur"); os.makedirs(base, exist_ok=True); COL = os.path.join(base, "x.blend")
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
o[rive_calque.CLE] = json.dumps({"id": "../../../ailleurs", "src": "/etc/passwd"})
n = m.node_tree.nodes.new("ShaderNodeScript"); n.mode = "INTERNAL"; n.script = t
s.render.filepath = "/etc/ecrase"
b = C.emballe([o], COL, G); med = M.Medias(base); C.desserre(b, COL, G)
ok("le chemin vers une autre machine est désarmé avant l'ouverture", b"\\\\serveur" not in open(COL, "rb").read())
o.driver_remove("location"); bpy.data.objects.remove(o); bpy.data.texts.remove(t); bpy.data.materials.remove(m); bpy.data.images.remove(im); bpy.data.images.remove(im2)
RC = rive_calque.CLE; C.pose(s, COL, med, {"a" * 12: "Rectangle"}); q = s.objects["Rectangle"]; ex = [x.driver.expression for x in q.animation_data.drivers]
ok("un pilote qui cache du code est remplacé par zéro, un simple calcul reste", "0" in ex and "sin(frame) * 2" in ex and not any(x.driver.use_self for x in q.animation_data.drivers), ex)
ok("aucun texte ne se lance à l'ouverture", not any(x.use_module for x in bpy.data.texts), [x.name for x in bpy.data.texts])
ok("aucun nœud de script", not any(z.script or z.filepath for m in bpy.data.materials if m.node_tree for z in m.node_tree.nodes if z.bl_idname == "ShaderNodeScript"))
ch = [i.filepath for i in bpy.data.images if i.filepath]; ok("aucune image ne lit hors du dossier du partage", all(med.permis(c) for c in ch), ch)
# deux caméras pareilles, celle de chacun : elles ne se confondent pas en arrivant l'une après l'autre
from bl_ext.user_default.nemo_kit import partage_empreinte as E2
K_ = [bpy.data.objects.new(f"Vue {i}", bpy.data.cameras.new("Vue")) for i in (1, 2)]
for i, z in enumerate(K_): s.collection.objects.link(z); z[E2.PART] = str(i) * 12
E2.numerote_blocs({}); P_ = [os.path.join(OUT, f"vue{i}.blend") for i in (1, 2)]
for z, p in zip(K_, P_): C.desserre(C.emballe([z], p, G), p, G)
for z in K_: d = z.data; bpy.data.objects.remove(z); bpy.data.cameras.remove(d)
for i, p in enumerate(P_): C.pose(s, p, med, {str(i) * 12: f"Vue {i + 1}"})
ok("deux caméras pareilles restent deux", s.objects["Vue 1"].data != s.objects["Vue 2"].data); [bpy.data.objects.remove(s.objects[f"Vue {i}"]) for i in (1, 2)]
ok("la matière est bien venue, avec ses trois pièges", [z.bl_idname for m in q.data.materials for z in m.node_tree.nodes if z.bl_idname in {"ShaderNodeScript", "ShaderNodeTexImage"}].__len__() == 3)
ok("la fiche d'un calque Rive ne nomme pas un autre dossier", RC not in q, q.get(RC))
try: rive_calque.dossier("../../ailleurs"); r = False
except ValueError: r = True
ok("ni celle d'un projet ouvert à la main", r)
ok("le colis ne laisse pas de lien vers son fichier", not bpy.data.libraries, list(bpy.data.libraries))
bpy.context.view_layer.update(); s.frame_set(5); ok("le piège n'a pas servi", not os.path.exists(TEMOIN))
# un nettoyage qui échoue à mi-chemin ne laisse rien
long = "+".join(["1"] * 2400); ok("une formule sans fin est refusée, sans erreur", expr_sur._prep(long) is False or isinstance(expr_sur._prep(long), tuple))
av = {k: len(getattr(bpy.data, k)) for k in S.SORTES if hasattr(bpy.data, k)}; vrai, S._coeur = S._coeur, lambda x, m: 1 / 0; r = refuse(C.pose, s, COL, med, {"a" * 12: "Rectangle"}); S._coeur = vrai
ok("un colis à moitié nettoyé est jeté en entier", r is True and av == {k: len(getattr(bpy.data, k)) for k in av}, r)
# une compo entière, avec son chemin de rendu
s.render.filepath = "/etc/ecrase"; bpy.data.libraries.write(COL, {s}, path_remap="NONE"); a = C.Arrivage(COL, med, True); L = a.neufs("scenes")
ok("le dossier de rendu d'un autre n'est pas gardé", L and all(not x.render.filepath.startswith("/etc") for x in L), [x.render.filepath for x in L]); a.ferme()
# fichiers abîmés
z = zlib.compress; bon = zlib.decompress(b)
ok("pas un fichier de Blender", refuse(C.desserre, z(b"bonjour" * 50), COL, G) is True); ok("coupé", refuse(C.desserre, z(bon[:len(bon) // 2]), COL, G) is True); ok("pas compressé", refuse(C.desserre, bon, COL, G) is True)
ok("un petit envoi qui se gonfle sans fin", refuse(C.desserre, z(bon[:32] + b"\0" * 10 ** 8), COL, 10 ** 6) is True)
lib = os.path.join(base, "lib.blend"); r = bpy.data.objects.new("de loin", None); bpy.data.libraries.write(lib, {r}, fake_user=True); bpy.data.objects.remove(r)
with bpy.data.libraries.load(lib, link=True) as (la, ici): ici.objects = la.objects[:]
s.collection.objects.link(ici.objects[0]); COL = os.path.join(base, "y.blend"); bpy.ops.wm.save_as_mainfile(filepath=COL, copy=True, compress=False); ok("un fichier qui en lit d'autres", refuse(S.octets, bytearray(open(COL, "rb").read())) is True); bpy.data.libraries.remove(bpy.data.libraries[0])
# une police d'ailleurs
for d, _s, L in os.walk(bpy.utils.system_resource("DATAFILES")):
    P1 = next((os.path.join(d, x) for x in L if x.lower().endswith(S.POLICES)), None)
    if P1: break
if ok("une police pour l'essai", P1) or P1:
    fo = bpy.data.fonts.load(P1); L = [fo]; S.nettoie(L, med); ok("une police hors du partage est remplacée, et ne sera pas offerte aux autres", not L and not any(P1 == p for p in med.liste()[1]), [x.filepath for x in bpy.data.fonts])
# des chemins rangés là où personne ne regarde
bpy.ops.rigidbody.world_add(); rb = s.rigidbody_world.point_cache; rb.use_external = True; rb.filepath = "\\\\serveur\\partage\\x"; g = bpy.data.node_groups.new("Lit", "GeometryNodeTree"); lu, mot = g.nodes.new("GeometryNodeImportOBJ"), g.nodes.new("FunctionNodeInputString"); mot.string = "\\\\serveur\\partage\\x.obj"; g.links.new(lu.inputs[0], mot.outputs[0]); avant = lu.inputs[0].is_linked, rb.filepath
S.nettoie([s, g], med); ok("une simulation ne garde pas un dossier d'ailleurs", "serveur" in avant[1] and "serveur" not in rb.filepath, rb.filepath); ok("un nœud qui lit un fichier ne reçoit pas son chemin par un fil", avant[0] and not lu.inputs[0].is_linked)
oublis = [f"{k}.{p.identifier}" for k in S.SORTES for t in [bpy.data.bl_rna.properties[k].fixed_type] for p in t.properties if p.type == "POINTER" and p.fixed_type.identifier in ("PointCache", "RigidBodyWorld", "LibraryWeakReference", "SequenceEditor") and p.fixed_type.identifier not in S._menent()]; ok("Blender dit lui-même où sont les chemins", not oublis and len(S._menent()) > 100, oublis)
bpy.data.node_groups.remove(g); bpy.ops.rigidbody.world_remove()
# ce que chacun a le droit de dire
TOUS = {"salut", "porte", "cle", "bienvenue", "non", "gens", "ok", "lot", "neuve", "sans", "bac", "vif", "media", "fichier", "rem", "ici", "redis", "bilan"} | {"prete", "image", "rendu_etat", "rendu", "peinte", "suite", "rendu_fin"}      # la seconde série : un rendu à plusieurs
ok("l'hôte n'écoute pas ce que seul un hôte dit", not {"bienvenue", "porte", "non", "gens", "ok", "rendu", "peinte", "suite", "rendu_fin"} & (P.RECUS[True, "modifier"] | P.RECUS[True, "commenter"])); ok("celui qui commente ne touche pas au projet", P.RECUS[True, "commenter"] == {"salut", "cle", "media", "rem", "ici", "redis"})
ok("chaque message est prévu", set().union(*P.RECUS.values()) == TOUS)
# commentaires : on ne touche qu'aux siens
from bl_ext.user_default.nemo_kit import remarques as R
r0 = R.neuf("d'Ana", 3, "Ana"); si = {}
v = R.admet(r0, R.change(r0, texte="volé", efface=True), si, "Eve"); ok("il n'efface pas la remarque d'un autre", v["texte"] == "d'Ana" and not v["efface"], v)
v = R.admet(r0, R.change(r0, fait=True, tour=10 ** 8), si, "Eve"); ok("il peut cocher, sans gagner pour toujours", v["fait"] and v["tour"] == 1, v["tour"])
v = R.admet(r0, R.repond(r0, "Ana", "menti"), si, "Eve"); ok("sa réponse porte son nom", v["reponses"][0]["auteur"] == "Eve", v)
ok("il ne remplit pas la mémoire", sum(R.admet(None, R.neuf(str(i), 1, "x"), si, "Eve") is not None for i in range(900)) < 501)
si, r = {}, R.neuf("à Eve", 1, "Eve"); r = R.admet(None, r, si, "Eve"); s0 = r
for i in range(60):                                     # des réponses, puis la même remarque sans réponse : le compte ne redescend pas
    q = {**s0, "tour": r["tour"], "reponses": [{"id": f"{i}-{j}", "auteur": "Eve", "texte": "x" * 4000, "date": "2020"} for j in range(20)]}; r = R.admet(r, q, si, "Eve") or r; r = R.admet(r, {**s0, "tour": r["tour"]}, si, "Eve") or r
ok("alléger une remarque ne vide pas son compte", R.octets(r) <= R.UN and sum(si.values()) >= R.octets(r) - 200, (R.octets(r), sum(si.values()))); ok("ni ne pousse dehors les réponses des autres", len(r["reponses"]) <= R.REPONSES)
si = {}; n = sum((q := R.admet(None, R.neuf("y" * 4000, 1, "x"), si, "Eve")) is not None for _ in range(400)); r = R.neuf("z", 1, "Ana")
for i in range(300): r = R.admet(r, {**r, "reponses": [*r["reponses"], {"id": str(i), "auteur": "", "texte": "x" * 4000, "date": "1"}]}, si, "Eve") or r
ok("ni en répondant aux autres", sum(si.values()) <= R.PLACE and R.octets(r) <= R.UN and len(r["reponses"]) <= R.REPONSES, (n, sum(si.values())))
si = {}; R.admet(None, {**r0, "texte": "leurre"}, si, "Eve", compo="A"); v = R.admet(r0, R.change(r0, texte="volé", efface=True), si, "Eve", compo="B"); ok("un numéro repris dans une autre compo ne donne aucun droit", v["texte"] == "d'Ana" and not v["efface"] and v["auteur"] == "Ana", v)
r = r0
for i in range(300): r = R.admet(r, {**r, "reponses": [*r["reponses"], {"id": str(i), "auteur": "", "texte": "x", "date": "1"}]}, si, "Eve", compo="B") or r
ok("il reste de la place pour les réponses des autres", len(r["reponses"]) == R.REPONSES - R.RESTE, len(r["reponses"])); ok("ne rien changer ne redit rien", R.admet(r, r, si, "Eve", compo="B") is r)
# noms de fichiers
for nom, veut in (("../../x.png", "x.png"), ("C:\\Windows\\x.png", "x.png"), ("a/../b.mp4", "b.mp4"), ("CON.png", "_CON.png"), ("x.png:y.png", "x.png_y.png")): ok("nom rangé : " + repr(nom), S.nom_sur(nom) == veut, S.nom_sur(nom))
ok("un nom qui se lit à l'envers est redressé", S.nom_sur("a\u202egnp.png") == "a_gnp.png")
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
    f = F.Fil(); f.rejoint(role, cle, [("127.0.0.1", port)]); q = []; attend(lambda: q.extend(f.ramasse()) or q); f.admet(1, F.FICHIER); return f, q
r1, sec, _l = K.lit(ses.codes["commenter"])
f, q = invite("modifier", b"0" * 32); ok("mauvais secret", q and q[0][0] == "rate", q); f.arrete()
for k in ("commenter", "modifier"): f, q = invite("modifier", K.cle(sec, k)); ok("ce que contient le code pour commenter n'ouvre pas l'autre rôle : " + k, q and q[0][0] == "rate", q); f.arrete()
fort = K.lit(ses.codes["modifier"])[1]
x = socket.create_connection(("127.0.0.1", port)); x.sendall(b"GET / HTTP/1.1\r\n\r\n" * 20); attend(lambda: False, .3); x.close()
def commente():
    """Un invité qui n'a que le code pour commenter envoie un gros fichier"""
    f, q = invite("commenter", K.cle(sec, "commenter")); f.envoie(1, {"t": "rem", "c": "x"}, b"0" * 10 ** 6); q = []
    ok("aucun fichier de qui ne fait que commenter", attend(lambda: q.extend(e[0] for e in f.ramasse()) or "sort" in q) and ses.fil.poids == 0, q); f.arrete()
commente()
def dehors(nom, *M_, salue=True):
    f, q = invite("modifier", K.cle(fort, "modifier"))
    if salue: [f.envoie(1, m) for m in porte.salut("Eve")]; attend(lambda: len(ses.gens) == 2)
    for m, b in M_: f.envoie(1, m, b)
    q = []; ok(nom, attend(lambda: q.extend(e[0] for e in f.ramasse()) or "sort" in q) and PS.ouverte() is ses, q); f.arrete(); attend(lambda: len(ses.gens) == 1)
c = s[E.PART]; avant = {u: E.calque(o) for u, o in E.suivis(s).items()}
print("Une personne au code juste, mais au kit trafiqué")
dehors("parler avant de se présenter", ({"t": "lot", "c": c}, b""), salue=False)
dehors("numéro de compo refusé", ({"t": "lot", "c": "../x"}, b""))
dehors("numéro de calque refusé", ({"t": "lot", "c": c, "noms": {"x": "y"}, "v": {}}, b""))
dehors("faux colis", ({"t": "lot", "c": c, "noms": {"b" * 12: "y"}, "v": {}}, b"rien"))
dehors("rangement sans fond", ({"t": "lot", "c": c, "arbre": functools.reduce(lambda a, _: [["a" * 12, "n", [], a]], range(90), [])}, b""))
def dit(t, **k): return {"t": t, **k}, b""
PROJET = bpy.data.filepath, len(bpy.data.objects)
for x in (dit("bienvenue", c=c, toi=1, nom="x", v={}, medias=[]), dit("non"), dit("ok", c=c, v={}), dit("gens", L={})): dehors("un invité qui se prend pour l'hôte : " + x[0]["t"], x)
ok("le projet de l'hôte est resté ouvert", PROJET == (bpy.data.filepath, len(bpy.data.objects)))
dehors("se présenter deux fois", dit("salut", nom="Eve", blender=[5, 3], protocole=1))
dehors("nombre sans fin", ({"t": "ici", "c": c, "f": float("inf"), "s": []}, None))
vrai, F._paquet = F._paquet, lambda m, n=0: F.TETE.pack(77, n, len(json.dumps(m))) + json.dumps(m).encode()
dehors("moitié de caractère", ({"t": "ici", "c": "\ud800", "f": 1, "s": []}, None)); F._paquet = vrai
dehors("média sans nom", ({"t": "media"}, None))
dehors("noms qui n'en sont pas", ({"t": "lot", "c": c, "noms": 5}, b"")); dehors("fond infini", ({"t": "lot", "c": c, "reg": {"fond": [float("nan")]}}, b""))
ok("le projet n'a pas bougé", avant == {u: E.calque(o) for u, o in E.suivis(s).items()} and not os.path.exists(TEMOIN))
f1, _q = invite("commenter", K.cle(sec, "commenter")); [f1.envoie(1, m) for m in porte.salut("Zoé")]; attend(lambda: len(ses.gens) == 2)
# un fichier réécrit pendant qu'il part
GROS = os.path.join(base, "film.mov"); open(GROS, "wb").write(b"a" * 40 * 2 ** 20); vu = M.Lecture(GROS); ok("un fichier se lit par morceaux", vu[0:5] == b"aaaaa" and len(vu[len(vu) - 3:len(vu) + 9]) == 3)
n = max(ses.fil.tous()); f1._plein = lambda _q: True; ses.fil.envoie(n, {"t": "fichier", "id": "1", "nom": "film.mov"}, vu); attend(lambda: ses.fil.liens[n].lourd[0][2] > 0); open(GROS, "wb").write(b"b" * 99); del f1._plein; ses.fil.envoie(n, {"t": "fichier", "id": "2", "nom": "petit.png"}, b"fin")
q = []; attend(lambda: q.extend(e for e in f1.ramasse() if e[0] != "message" or e[2]["t"] == "fichier") or len(q) == 2, 20); ok("réécrit pendant l'envoi : l'autre sait qu'il ne l'a pas, la suite arrive", [(e[2]["id"], e[3]) for e in q if e[0] == "message"] == [("1", None), ("2", b"fin")], [(e[0], len(e[3] or b"")) for e in q])
class Lent(M.Lecture):
    def __getitem__(self, k): time.sleep(1); return super().__getitem__(k)
ses.fil.envoie(n, {"t": "fichier", "id": "3", "nom": "x"}, Lent(GROS)); time.sleep(.3); t = time.time(); ses.fil.tous(); ses.fil.ramasse(); ok("un disque lent ne fige pas Blender", time.time() - t < .3, time.time() - t); attend(lambda: False, 1.5)
# une avalanche de petits messages pendant que Blender est occupé
f2, _q = invite("modifier", K.cle(fort, "modifier")); [f2.envoie(1, m) for m in porte.salut("Ben")]; attend(lambda: len(ses.gens) == 3); a, b = sorted(n for n in ses.gens if n)
for i in range(4000): f1.envoie(1, {"t": "ici", "c": c, "f": i, "s": []})
time.sleep(1); f2.envoie(1, {"t": "ici", "c": c, "f": 7, "s": []}); time.sleep(.5); ok("quatre mille souris n'en font qu'une", len(ses.fil.recus) <= 2, len(ses.fil.recus)); attend(lambda: ses.ici.get(b, {}).get("f") == 7 and ses.ici.get(a, {}).get("f") == 3999); ok("la dernière compte, et l'autre est entendu", (ses.ici[a]["f"], ses.ici[b]["f"]) == (3999, 7), ses.ici)
vrai, F.FILE = F.FILE, 50
for i in range(3000): f1.envoie(1, {"t": "redis", "c": c})
time.sleep(1); f2.envoie(1, {"t": "redis", "c": c}); time.sleep(.5); k = collections.Counter(q[1] for q in ses.fil.recus); ok("le bavard patiente, personne n'est coupé", k[a] < 3000 and k[b] == 1 and set(ses.fil.tous()) == {a, b}, k); attend(lambda: not ses.fil.recus and not ses.fil.liens[a].nombre, 20); F.FILE = vrai; ok("tout finit par se lire", ses.fil.poids == 0 and set(ses.gens) == {0, a, b}, ses.fil.poids)
f2.envoie(1, {"t": "ici", "c": c, "f": 1, "s": [[]] * 9000}); attend(lambda: b not in ses.gens); ok("une souris démesurée est refusée", set(ses.gens) == {0, a}, ses.gens); f2.arrete()
f3, _q = invite("commenter", K.cle(sec, "commenter")); attend(lambda: len(ses.fil.tous()) == 2); ses.renvoie(a); attend(lambda: a not in ses.gens); ok("ses autres liaisons sont coupées aussi", attend(lambda: not ses.fil.tous()), ses.fil.tous()); f3.arrete()
f, q = invite("commenter", K.cle(sec, "commenter")); ok("sorti, son code ne marche plus", q and q[0][0] == "rate", q); f.arrete(); f1.arrete(); sec = K.lit(ses.codes["commenter"])[1]
f1, _q = invite("commenter", K.cle(sec, "commenter")); [f1.envoie(1, m) for m in porte.salut("Zoé")]; attend(lambda: len(ses.gens) == 2); ok("le nouveau code marche", len(ses.gens) == 2, ses.gens)
# quelqu'un qui donne signe de vie mais ne lit plus rien : ce qu'on lui envoie s'entasse chez l'hôte
MO = b"0" * 2 ** 20
def muet(role, cle, m, f, fois):
    """Combien d'octets l'attendent au plus, et s'il est encore là à la fin"""
    x, _q = invite(role, cle); attend(lambda: len(ses.fil.tous()) == 2); n = max(ses.fil.tous()); x._plein = lambda _q: True; attend(lambda: False, .3); lien = ses.fil.liens[n]; haut = 0
    for i in range(fois):
        ses.fil.envoie(n, m, f); haut = max(haut, sum(lien.entasse()))
    attend(lambda: n not in ses.fil.tous(), 2); la = n in ses.fil.tous(); x.arrete(); attend(lambda: len(ses.fil.tous()) == 1); return haut / 2 ** 20, la
h, la = muet("commenter", K.cle(sec, "commenter"), {"t": "lot"}, MO, 400); ok("un muet qui commente ne garde pas plus de 256 Mo chez l'hôte", 200 < h < 260 and not la, (h, la))
h, la = muet("commenter", K.cle(sec, "commenter"), {"t": "rem", "x": "0" * 2 ** 22}, None, 80); ok("en messages, seize fois moins", 8 < h < 21 and not la, (h, la))
h, la = muet("commenter", K.cle(sec, "commenter"), {"t": "bienvenue"}, MO, 400); ok("un gros projet au début ne fait sortir personne", h < 1 and la, (h, la))
h, la = muet("modifier", K.cle(fort, "modifier"), {"t": "lot"}, MO, 400); ok("celui qui modifie a plus de place", h > 380 and la, (h, la))
n0 = len(ses.fil.tous("commenter")); L = [invite("commenter", K.cle(sec, "commenter"))[0] for _ in range(F.PAREILS + 3)]; attend(lambda: False, .5); n = len(ses.fil.tous("commenter")) - n0; ok("d'une même adresse, peu de liaisons sans être entré", n == F.PAREILS, n); [x.arrete() for x in L]; attend(lambda: len(ses.fil.tous()) == 1)
muets = [socket.create_connection(("127.0.0.1", port)) for _ in range(F.PAREILS)]; attend(lambda: False, F.PRESSE + .3); f, q = invite("commenter", K.cle(sec, "commenter")); ok("des visiteurs muets ne ferment la porte à personne", attend(lambda: len(ses.fil.tous()) == 2), q); f.arrete(); [x.close() for x in muets]; attend(lambda: len(ses.fil.tous()) == 1 and not ses.fil.saluent); ok("et ne laissent rien derrière eux", not ses.fil.saluent)
vrai, F.Fil._dehors = F.Fil._dehors, lambda _s, _ou: 0         # comme s'ils venaient chacun de chez eux
L = [invite("commenter", K.cle(sec, "commenter"))[0] for _ in range(F.INVITES - F.GARDEES + 3)]; attend(lambda: False, .5); n = len(ses.fil.tous("commenter")); f, q = invite("modifier", K.cle(fort, "modifier")); ok("ceux qui commentent ne prennent pas toutes les places", n == F.INVITES - F.GARDEES and q and q[0][0] == "entre", (n, q)); [x.arrete() for x in (*L, f)]; attend(lambda: len(ses.fil.tous()) == 1); F.Fil._dehors = vrai
tombes = 0
for i in range(15):                                     # l'erreur d'une liaison coupée net restait dans OpenSSL, et la suivante la prenait pour elle
    f, q = invite("modifier", K.cle(fort, "modifier")); f.admet(1, 0); attend(lambda: False, .05); q += f.ramasse(); tombes += any(e[0] == "sort" for e in q); n = max(ses.fil.tous(), default=1)
    if n != 1: ses.fil.envoie(n, {"t": "x"}, b"0" * 120000); [ses.fil.envoie(n, {"t": "y"}) for _ in range(40)]; attend(lambda: n not in ses.fil.tous(), 1)
    f.arrete()
ok("une coupure brutale ne fait tomber personne d'autre", len(ses.gens) == 2 and f1.tous() == [1] and not tombes, (tombes, ses.gens)); f1.arrete()
PS.arrete(); ok("la porte est fermée après le partage", socket.socket().connect_ex(("127.0.0.1", port)) != 0); ok("plus rien ne tourne", not bpy.app.timers.is_registered(PS._horloge) and PS._change not in bpy.app.handlers.depsgraph_update_post)
