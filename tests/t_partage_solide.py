"""Travailler à plusieurs : un fichier absent, un départ au mauvais moment, un envoi trop gros ou une avalanche de commentaires ne bloquent personne et ne perdent rien"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import partage_colis as C, partage_empreinte as E, partage_messages as P, partage_session as PS, partage_sur as S, remarques as R, remarques_compo as RC
def leve(f, *a):
    try: f(*a)
    except Exception as e: return type(e).__name__
    return ""
compo(640, 360); s = bpy.context.scene; bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object
ses = PS.partage("Ana", box=False); bpy.app.timers.unregister(PS._horloge); c = s[E.PART]; partis = []
ses.fil.tous = lambda: [n for n in ses.gens if n]; ses.fil.envoie = lambda n, m, b=b"", cle=None: partis.append((n, m)); ses.fil.renvoie = lambda n: partis.append((n, "dehors"))
def gens(**k): ses.gens = {0: ses.gens[0], **{int(n[1:]): {"nom": r[0], "teinte": "3F6BF5", "role": r[1]} for n, r in k.items()}}
def file():
    while ses.attente: P.projet(ses, *ses.attente.pop(0))
# fichiers absents
perdu = os.path.join(OUT, "disque débranché", "plan_0001.png"); im = bpy.data.images.new("plan", 8, 8); im.source = "SEQUENCE"; im.filepath_raw = perdu; im.use_fake_user = True
bpy.ops.mesh.primitive_plane_add(); m = bpy.data.materials.new("m"); n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im; bpy.context.object.data.materials.append(m)
ok("une séquence sur un disque débranché n'arrête pas le partage", leve(ses.medias.liste) == "", leve(ses.medias.liste))
ok("deux absents du même nom restent deux", ses.medias.numero("/plan3/clip.mov") != ses.medias.numero("/plan4/clip.mov"))
# les commentaires de quelqu'un qui part
gens(_1=("Zoé", "commenter"), _2=("Ben", "modifier"))
for n, r in ((1, "commenter"), (2, "modifier")): P.recoit(ses, n, {"t": "rem", "c": c, "L": [R.neuf("de " + str(n), 3, "x")]}, None, r)
gens(); file(); ok("les commentaires de ceux qui viennent de partir sont gardés", sorted(r["texte"] for r in RC.de(s)) == ["de 1", "de 2"], [r["texte"] for r in RC.de(s)]); ok("celui qui commente garde son nom", {r["texte"]: r["auteur"] for r in RC.de(s)}["de 1"] == "Zoé")
# l'avalanche
gens(_1=("Eve", "commenter"), _2=("Ben", "modifier")); q = {"t": "rem", "c": c, "L": [[]] * 2000}; L = [leve(P.recoit, ses, 1, q, None, "commenter") for _ in range(300)]
ok("une avalanche de commentaires est arrêtée", L[0] == "" and L[-1] == "ValueError" and len(ses.attente) == 200, len(ses.attente)); ok("les autres continuent", leve(P.recoit, ses, 2, q, None, "modifier") == ""); ok("rien d'inutile n'est gardé en attente", all(q[1]["L"] == [] for q in ses.attente))
gros = {"t": "rem", "c": c, "L": [R.neuf("x" * 2000, 1, "x") for _ in range(200)]}; ses.attente.clear(); L = [leve(P.recoit, ses, 1, gros, None, "commenter") for _ in range(60)]
ok("ni en octets", sum(q[1]["poids"] for q in ses.attente) <= P.AVIS[1] and L[-1] == "ValueError", sum(q[1]["poids"] for q in ses.attente)); ok("une liste qui n'en est pas une", leve(P.recoit, ses, 1, {**gros, "L": 5}, None, "commenter") == "ValueError"); ses.attente.clear()
# plus personne à qui demander un fichier
i, F = "a" * 16, ["un.png", "deux.png", "trois.png"]; gens(_2=("Ben", "modifier")); partis.clear(); P.demande(ses, [{"id": i, "noms": F, "poids": 3}]); ok("il en demande un", [m["nom"] for _n, m in partis] == F[:1], partis)
gens(); P.parti(ses, 2); ok("celui qui avait les fichiers est parti : rien ne reste pris", ses.cours is None and len(ses.manque) == 2, (ses.cours, ses.manque))
gens(_3=("Léa", "commenter")); partis.clear(); P._media(ses, 3, {"id": i, "nom": F[1]}, None); ok("qui le demande a sa réponse", partis == [(3, {"t": "fichier", "id": i, "nom": F[1]})], partis)
gens(_4=("Ben", "modifier")); partis.clear(); P._suivant(ses); ok("on le redemande au suivant", ses.cours == (i, F[1]) and partis[0][0] == 4, partis); ses.cours = None; ses.manque.clear()
# un envoi qui ne part pas
vrai, partis[:] = C.emballe, []; o.name = "Lourd"; o.data.extrude += .1; o.data.update_tag(); ses.etat.tout_sale = True
def casse(*_a): raise OSError("disque plein")
C.emballe = casse; ok("l'erreur se voit", leve(ses.flotte) == "OSError"); C.emballe = vrai; ses.flotte(); L = [m for _n, m in partis if m["t"] == "lot" and "Lourd" in m["noms"].values()]
ok("un envoi raté repart au passage suivant", len(L) == 1, partis); ses.flotte(); ok("une seule fois", len([1 for _n, m in partis if m["t"] == "lot"]) == 1, partis)
taille, P.LOT = P.LOT, 1000; partis.clear(); o.data.extrude += .1; o.data.update_tag(); ses.etat.tout_sale = True; ses.flotte(); ok("un calque trop gros se dit, et les autres ne reçoivent rien", "Lourd" in ses.dit and not partis, (ses.dit, partis)); P.LOT = taille
gens(_2=("Ben", "modifier")); ses.deballe = casse; P.projet(ses, 2, {"t": "lot", "c": c, "noms": {}, "v": {}}, b"x", "modifier"); ok("disque plein : celui qui a envoyé le sait", any(m["t"] == "ok" and m.get("plein") for _n, m in partis), partis)
# les écouteurs des autres
def autre(*_a): pass
bpy.app.handlers.save_post.append(autre)
with S.muet(): ok("muet pendant la lecture", autre not in bpy.app.handlers.save_post)
ok("un écouteur d'un autre greffon est rendu", autre in bpy.app.handlers.save_post)
with S.muet(True): pass
ok("sauf quand on ouvre un projet, comme le fait Blender", autre not in bpy.app.handlers.save_post)
PS.arrete()
