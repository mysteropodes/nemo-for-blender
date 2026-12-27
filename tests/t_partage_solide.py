"""Travailler à plusieurs : un fichier absent, un départ au mauvais moment, un envoi trop gros ou une avalanche de commentaires ne bloquent personne et ne perdent rien"""
import contextlib, io, json, sys, os, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import porte
from bl_ext.user_default.nemo_kit import partage_avis as PA, partage_colis as C, partage_empreinte as E, partage_messages as P, partage_session as PS, partage_sur as S, remarques as R, remarques_compo as RC
def casse(*_a): raise OSError("disque plein")
def journal(): return contextlib.redirect_stderr(io.StringIO())       # l'erreur est voulue : on la lit au lieu de la laisser dans le journal
def leve(f, *a):
    try: f(*a)
    except Exception as e: return type(e).__name__
    return ""
compo(640, 360); s = bpy.context.scene; bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object
ses = PS.partage("Ana", box=False); bpy.app.timers.unregister(PS._horloge); c = s[E.PART]; partis = []
ses.fil.tous = lambda role=None: [n for n, g in ses.gens.items() if n and role in (None, g["role"])]; ses.fil.envoie = lambda n, m, b=b"", cle=None: partis.append((n, m)); ses.fil.renvoie = lambda n: partis.append((n, "dehors"))
def gens(**k): ses.gens = {0: ses.gens[0], **{int(n[1:]): {"nom": r[0], "teinte": "3F6BF5", "role": r[1]} for n, r in k.items()}}
def lots(): return [m for _n, m in partis if m["t"] == "lot"]
def file():
    while ses.attente: P.projet(ses, *ses.attente.pop(0))
    while ses.avis: ses.avis_apres = 0; PA.tour(ses)
def redites(n=99):
    """Ce que l'hôte finit par redire, sans attendre le débit"""
    for _ in range(n): ses.dits.clear(); PA.tour(ses)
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
ok("une avalanche de commentaires ne prend qu'une place", not any(L) and not ses.avis and not ses.attente, len(ses.avis)); ok("les autres continuent", leve(P.recoit, ses, 2, q, None, "modifier") == ""); ok("rien d'inutile n'est gardé en attente", not ses.avis and [q[1]["L"] for q in ses.attente] == [[]], ses.attente)
for i in range(300): P.recoit(ses, 1, {"t": "rem", "c": c, "L": [{"id": "une", "texte": str(i), "tour": i}]}, None, "commenter")
ok("trois cents retouches attendent en une", [(x[0]["texte"], x[2]) for x in ses.avis[1, c]["L"].values()] == [("299", 300)])
for i in range(300): P.recoit(ses, 1, {"t": "rem", "c": f"{i:012x}", "L": [R.neuf("x", 1, "x")]}, None, "commenter")
ok("une compo inventée ne prend pas la place des vraies", list(ses.avis) == [(1, c)])
gros = {"t": "rem", "c": c, "L": [R.neuf("x" * 2000, 1, "x") for _ in range(200)]}; ses.attente.clear(); ses.avis.clear(); partis.clear(); L = [leve(P.recoit, ses, 1, {**gros, "L": [R.neuf("x" * 2000, 1, "x") for _ in range(200)]}, None, "commenter") for _ in range(60)]
ok("ni en octets, sans renvoyer personne, et il le sait", sum(q["poids"] for q in ses.avis.values()) <= PA.AVIS and not any(L) and (1, True) in [(n, m.get("refus")) for n, m in partis] and not any(m == "dehors" for _n, m in partis), sum(q["poids"] for q in ses.avis.values()))
t = time.time(); [P.recoit(ses, 1, {"t": "rem", "c": c, "L": [{"id": "petit", "texte": str(i), "tour": i}]}, None, "commenter") for i in range(200)]; ok("un petit message ne coûte pas le prix des autres", time.time() - t < 1, time.time() - t)
ses.avis.clear(); ses.servis.clear(); gens(_1=("Eve", "commenter"), _3=("Zoé", "commenter")); s2 = bpy.data.scenes.new("Autre"); s2[E.PART] = "f" * 12; ses.etat.compos["f" * 12] = ses.etat.compos[c]; ses.avis_apres = 0
for n, k in ((1, c), (1, "f" * 12), (3, c)): P.recoit(ses, n, {"t": "rem", "c": k, "L": [R.neuf("tour", 1, "x")]}, None, "commenter")
PA.tour(ses); ses.avis_apres = 0; PA.tour(ses); ok("chacun son tour", list(ses.avis) == [(1, "f" * 12)], list(ses.avis)); ses.avis.clear(); del ses.etat.compos["f" * 12]; bpy.data.scenes.remove(s2); gens(_1=("Eve", "commenter"), _2=("Ben", "modifier"))
# réunies ou rendues, les retouches finissent pareilles des deux côtés
def eve(*L):
    for r in L: P.recoit(ses, 1, {"t": "rem", "c": c, "L": [r]}, None, "commenter")
    ses.avis_apres = 0; PA.tour(ses)
def chez(L, r):
    """Ce qu'il reste chez Eve de sa version r, une fois lu ce que l'hôte lui redit"""
    redites(); v = r
    for n, m in partis:
        for x in m["L"] if n == 1 and m["t"] == "rem" else (): v = x if x["id"] in m["tel"] else R.reunit(v, x)
    partis.clear(); return v
ses.siennes.clear(); ses.ecrits = 0; partis.clear(); a0 = R.neuf("un", 1, "Eve"); a1 = R.change(a0, texte="deux"); a2 = R.change(a1, texte="trois"); eve(a0, a1, a2); ici = RC.trouve(s, a0["id"]); ok("trois retouches réunies gardent leur rang", ici == a2 == chez([], a2), (ici, a2))
RC.pose(s, R.change(ici, fait=True)); ok("la coche de l'hôte arrive ensuite chez elle", chez([], a2)["fait"])
b0 = R.neuf("d'Ana", 1, "Ana"); RC.pose(s, b0, False); b1 = R.change(b0, fait=True); b2 = R.change(b1, fait=False); eve(b1, b2); ok("cocher puis décocher garde le même rang", RC.trouve(s, b0["id"]) == chez([], b2), RC.trouve(s, b0["id"]))
ses.siennes.clear(); a3 = R.change(R.change(RC.trouve(s, a0["id"]), texte="corrigé"), texte="corrigé encore"); eve(a3); ici = RC.trouve(s, a0["id"]); v = chez([], a3); ok("une correction qui n'est plus permise lui est rendue comme chez l'hôte", ici["texte"] == "trois" and v == ici, (ici, v))
j = "a" * 32; ses.jetons[1] = ses.jetons[8] = j; a4 = R.neuf("avant la coupure", 1, "Eve"); eve(a4); gens(_8=("Eve", "commenter")); a5 = R.change(a4, texte="après"); P.recoit(ses, 8, {"t": "rem", "c": c, "L": [a5]}, None, "commenter"); ses.avis_apres = 0; PA.tour(ses); ok("revenue, elle reprend ses commentaires", RC.trouve(s, a4["id"])["texte"] == "après"); ses.jetons.clear(); ses.siennes.clear(); ses.ecrits = 0; ses.a_dire.clear()
# un geste abandonné : les autres l'ont vu bouger, sa place se redit
u = o[E.PART]; gens(_2=("Ben", "modifier")); ses.flotte(); partis.clear(); ses.flotte(); un = not lots(); ses.vifs = {(c, u)}; P.pose_vifs(ses); ses.flotte(); ok("après un geste abandonné, la place du calque se redit", un and len(lots()) == 1 and u in lots()[0]["val"], partis); partis.clear(); ses.avis.clear(); gens(_1=("Eve", "commenter"), _2=("Ben", "modifier"))
ok("une liste qui n'en est pas une", leve(P.recoit, ses, 1, {**gros, "L": 5}, None, "commenter") == "ValueError"); ses.attente.clear()
# plus personne à qui demander un fichier
i, F = "a" * 16, ["un.png", "deux.png", "trois.png"]; gens(_2=("Ben", "modifier")); partis.clear(); P.demande(ses, [{"id": i, "noms": F, "poids": 3}]); ok("il en demande un", [m["nom"] for _n, m in partis] == F[:1], partis)
gens(_2=("Ben", "modifier"), _3=("Léa", "commenter"))
P._media(ses, 3, {"id": i, "nom": F[1]}, None); P._media(ses, 3, {"id": i, "nom": F[1]}, None); ok("une demande ne s'attend qu'une fois", ses.demandes == [(3, (i, F[1]))], ses.demandes); partis.clear()
P._fichier(ses, 2, {"id": i, "nom": F[0]}, b"1"); ok("un fichier arrivé ne fait pas renoncer au suivant", ses.cours == (i, F[1]) and ses.demandes == [(3, (i, F[1]))] and not any(n == 3 for n, _m in partis), (ses.cours, partis))
garde, ses.medias.garde = ses.medias.garde, casse
with journal() as j: P._fichier(ses, 2, {"id": i, "nom": F[1]}, b"1")
ses.medias.garde = garde; ok("disque plein : on passe au suivant, et qui attendait le sait", "disque plein" in j.getvalue() and ses.cours == (i, F[2]) and (3, {"t": "fichier", "id": i, "nom": F[1]}) in partis, (ses.cours, partis))
ses.manque.append((i, F[1])); ses.demandes.append((3, (i, F[1]))); gens(_3=("Léa", "commenter")); partis.clear(); P.parti(ses, 2)
ok("celui qui avait les fichiers est parti : rien ne reste pris", ses.cours is None and not ses.manque and not ses.demandes and F[1] in ses.medias.trop, (ses.cours, ses.manque)); ok("qui le demandait a sa réponse", partis == [(3, {"t": "fichier", "id": i, "nom": F[1]})], partis)
# un envoi qui ne part pas
def change(x): x.data.extrude += .1; x.data.update_tag(); ses.etat.tout_sale = True
gens(_2=("Ben", "modifier")); ses.flotte(); vrai, partis[:] = C.emballe, []; o.name = "Lourd"; change(o); C.emballe = casse
with journal() as j: vus = [ses.flotte() for _ in range(30)]
C.emballe = vrai; ok("l'erreur se voit, et n'arrête pas le partage", not any(vus) and "disque plein" in ses.dit and PS.ouverte() is ses and ses.pannes == 0, ses.dit); ok("on attend de plus en plus longtemps", 0 < ses.reprise - time.monotonic() <= 10.1)
ok("un envoi raté repart ensuite, une seule fois", ses.flotte() and len(lots()) == 1 and "Lourd" in lots()[0]["noms"].values() and ses.flotte() and len(lots()) == 1, partis)
bpy.context.window.scene = s; bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); e = bpy.context.object; ses.flotte(); partis.clear(); change(o); change(e); u, w = o[E.PART], e[E.PART]
def pese(blocs, chemin, gros):
    if o in blocs or s in blocs: raise S.TropGros("calques trop gros")
    return vrai(blocs, chemin, gros)
C.emballe = pese; ses.flotte(); ok("un calque trop gros se dit, le reste part", "Lourd" in ses.dit and any(w in m["noms"] for m in lots()) and not any(u in m["noms"] for m in lots()), (ses.dit, partis))
partis.clear(); P._rend(ses, 2, c, [u]); ok("le rendre à un invité ne renvoie personne, et il sait qu'il manque quelque chose", not any(m == "dehors" for _n, m in partis) and partis[-1][1].get("plein") and not any(m["noms"] for m in lots()), partis); partis.clear(); P._redis(ses, 2, {"c": c, "neuve": True}, None); P.redit(ses); ok("ni redire une compo trop grosse, et il le sait", [(n, m.get("plein")) for n, m in partis] == [(2, True)] and ses.redit_apres > 0, partis); partis.clear()
del ses.etat.compos[c]; ses.flotte(); ok("une compo trop grosse n'est pas tenue pour envoyée", c in ses.etat.remises and not partis); ses.flotte(); ok("et ne se réessaie pas tout de suite", not partis and c in ses.etat.remises)
v = {e[E.PART]: 1 for e in [e]}; x = ses.etat.recoit({"t": "lot", "c": c, "noms": {}, "val": {w: C.valeurs(e)}, "v": v, "retire": []}, None, None, 2, "Ben"); ok("ce que change dedans quelqu'un arrivé depuis est pris", w in x[0], x)
C.emballe = vrai; ses.etat.remises[c] = 0, 15; ses.flotte(); L = [m for _n, m in partis if m["t"] == "neuve"]; ok("elle part quand elle le peut, avec ses versions", len(L) == 1 and L[0]["v"][w] == ses.etat.compos[c].fiches[w].version > 1 and not ses.etat.remises, partis)
# une compo à redire : pas plus vite que l'autre ne lit
partis.clear(); ses.redites.clear(); ses.redit_apres = 0; gens(_7=("Eve", "commenter")); ses.fil.retard = lambda n: 1
for _ in range(500): P._redis(ses, 7, {"c": c}, None); P.redit(ses)
ok("rien ne s'entasse vers qui ne lit pas", not partis and len(ses.a_redire) == 1, partis); ses.fil.retard = lambda n: 0
for _ in range(500): P._redis(ses, 7, {"c": c}, None); P.redit(ses)
ok("ni plus d'une compo à la fois", len(lots()) == 1, len(partis)); ses.a_redire.clear()
# un petit message ne fait pas renvoyer des mégaoctets
gros = R.propre({**R.neuf("dessin", 1, "Ana"), "traits": [{"teinte": "FF0000", "epais": 5, "points": [.123, .456] * 1500} for _ in range(12)]}); RC.pose(s, gros, False); gens(_2=("Ben", "modifier"), _7=("Eve", "commenter")); petit = {"id": gros["id"], "fait": True}; poids = R.octets(gros); partis.clear()
PA.range_(ses, 7, {"c": c, "nom": "Eve", "L": [R.propre(petit)] * 500}, "commenter"); redites(); L = [r for n, m in partis if n == 2 for r in m["L"]]; ok("cité 500 fois, redit une seule", len(L) == 1 and L[0]["fait"] and len(L[0]["traits"]) == 12 and poids > 10 ** 5, (len(L), poids))
partis.clear(); PA.range_(ses, 7, {"c": c, "nom": "Eve", "L": [R.propre(petit)]}, "commenter"); redites(); ok("rien de neuf, rien à redire aux autres", not [n for n, _m in partis if n != 7], len(partis)); partis.clear()
ses.fil.retard = lambda n: 1
for i in range(300): PA.range_(ses, 7, {"c": c, "nom": "Eve", "L": [R.propre({**petit, "fait": bool(i % 2)})]}, "commenter"); PA.tour(ses)
ok("cocher et décocher sans fin n'entasse rien vers qui ne lit pas", not partis and len(ses.a_dire[2]) == 1, len(partis)); ses.fil.retard = lambda n: 0; redites(); ok("il reçoit le dernier état, une fois", [r["fait"] for n, m in partis if n == 2 for r in m["L"]] == [True], len(partis))
partis.clear(); RC.pose(s, R.change(gros, texte="b")); PA.tour(ses); RC.pose(s, R.change(RC.trouve(s, gros["id"]), texte="c")); PA.tour(ses); ok("pas plus vite que le débit", len([1 for n, _m in partis if n == 2]) == 1, len(partis)); redites()
# une remarque refusée : son auteur le sait
partis.clear(); ses.ecrits = PA.ECRITS; PA.range_(ses, 7, {"c": c, "nom": "Eve", "L": [R.neuf("de trop", 1, "x")]}, "commenter"); ses.ecrits = 0; ok("un commentaire refusé se dit à son auteur", any(n == 7 and m.get("refus") for n, m in partis) and "refusé" in ses.dit, partis)
# ce que d'autres changent pendant que je tourne la vue, un calque choisi
gens(_2=("Ben", "modifier")); bpy.context.window.scene = s; [x.select_set(x is o) for x in s.objects]; u = o[E.PART]; ses.flotte(); fiche = lambda: ses.etat.compos[c].fiches[u]; vrai_geste, P.gesture = P.gesture, lambda: True; partis.clear(); x0 = o.location.x
for _ in range(3): P.dit_ici(ses)
ok("tourner la vue ne dit rien des calques choisis", not ses.vifs and not any(m["t"] == "vif" for _n, m in partis), ses.vifs)
o.location.x += 1; P.dit_ici(ses); ok("le bouger, si", ses.vifs == {(c, u)}); o.location.x = x0; P.dit_ici(ses); vus = [m["val"][u]["m"] for _n, m in partis if m["t"] == "vif"]; ok("Échap : les autres le voient revenir", len(vus) == 2 and vus[0] != vus[1], vus)
P.gesture = lambda: False; P.dit_ici(ses); partis.clear(); P.pose_vifs(ses); ses.flotte(); ok("et sa place se redit", len(lots()) == 1 and list(lots()[0]["val"]) == [u], partis); P.gesture = lambda: True; P.dit_ici(ses); P.dit_ici(ses); ok("le geste d'après repart de là", not ses.vifs, ses.vifs); P.gesture = vrai_geste
# deux personnes bougent le même calque, ou rangent en même temps : tout le monde finit pareil
def de_ben(**k): partis.clear(); P.projet(ses, 2, P.propre({"t": "lot", "c": c, "v": {}, "noms": {}, "val": {}, "retire": [], **k}), None, "modifier")
ses.etat._calme = lambda *_a: None; v = fiche().version; o.location.x = 3; ses.etat.tout_sale = True; ses.flotte(); q = C.valeurs(o); o.location.x = 7; q7 = C.valeurs(o); o.location.x = 3; de_ben(v={u: v}, val={u: q7}); ok("sa place l'emporte, et lui est redite", abs(o.location.x - 7) < 1e-4 and any(n == 2 and u in m["noms"] for n, m in partis if m["t"] == "lot"), partis)
de_ben(v={u: fiche().version}, val={u: q}); ok("à jour, rien ne lui est redit", not lots(), partis)
a = C.feuille(s); de_ben(arbre=a); ok("le rangement lui est redit, sous son nom, si un autre venait d'y toucher", [(m["de"], m["arbre"]) for m in lots()] == [(2, a)], partis); de_ben(arbre=a); ok("mais pas deux fois", not lots(), partis)
# un geste des autres ne cache pas un changement d'ici
fiche().calme = 0; ses.etat.tout_sale = True; ses.flotte(); fiche().calme = 0; o.data.extrude += .1; o.data.update_tag(); bpy.context.view_layer.update(); o.select_set(False); P._vif(ses, 2, {"c": c, "val": {u: q7}}, None); partis.clear(); ses.etat.tout_sale = True; ses.flotte(); ok("un geste des autres ne cache pas ce qui restait à dire", any(u in m["noms"] for m in lots()), partis); del ses.etat._calme
# les commentaires d'une compo refaite
s3 = bpy.data.scenes.new("Refaite"); RC.pose(s3, R.neuf("tenu", 1, "Ana"), False); k = s3.session_uid; bpy.data.scenes.remove(s3); s3 = bpy.data.scenes.new("Refaite"); RC._annule(); ok("une compo du même nom ne reçoit pas les commentaires d'une autre", not RC.de(s3)); RC.reprend(s3, [k]); ok("une compo refaite retrouve les siens", [r["texte"] for r in RC.de(s3)] == ["tenu"]); bpy.data.scenes.remove(s3); ses.flotte()
# parti avant d'être accueilli
ses.arrivees, ses.saluent = [(11, "x", "commenter"), (12, "y", "modifier")], {11, 12}; ses._evenement(("sort", 11, "parti")); ok("reparti, il ne prend plus la place des suivants", ses.arrivees == [(12, "y", "modifier")] and ses.saluent == {12}); ses.arrivees, ses.saluent = [], set(); gens(_2=("Ben", "modifier"), _7=("Eve", "commenter")); partis.clear()
# faire sortir : le code change, l'autre reste
code = dict(ses.codes); ses.renvoie(7); ok("faire sortir change l'invitation de ce rôle, pas l'autre", ses.codes["commenter"] != code["commenter"] and ses.codes["modifier"] == code["modifier"] and (7, "dehors") in partis, partis)
ses._evenement(("message", 7, {"t": "rem", "c": c, "L": [R.neuf("trop tard", 1, "x")]}, None, "commenter")); ok("ce qu'il avait encore à dire ne compte plus", not ses.avis)
ses.frappes[9] = time.monotonic() - 99; ses.frappes[2] = 0; partis.clear(); ses._muets(); ok("une liaison qui ne se présente pas est coupée, les autres non", partis == [(9, "dehors")] and not ses.frappes, partis)
# un fichier là, mais illisible
vieux, ses.medias.ouvre = ses.medias.ouvre, casse; partis.clear()
with journal() as j: P._donne(ses, 2, "b" * 16, "x.png")
ses.medias.ouvre = vieux; ok("un fichier illisible a une réponse", partis == [(2, {"t": "fichier", "id": "b" * 16, "nom": "x.png"})], partis)
ses.deballe = casse; partis.clear()
with journal() as j: P.projet(ses, 2, {"t": "lot", "c": c, "noms": {}, "v": {}}, b"x", "modifier")
ok("disque plein : celui qui a envoyé le sait", any(m["t"] == "ok" and m.get("plein") for _n, m in partis), partis)
vieux, P._accueil = P._accueil, casse; partis.clear()
with journal() as j: ses.arrivees = [(5, "Zoé", "modifier"), (6, "Max", "modifier")]; P.accueille(ses)
P._accueil = vieux; ok("un accueil raté ne fait pas attendre pour rien", partis == [(5, "dehors")] and len(ses.arrivees) == 1, partis)
class Lent: pret = False
ses.prepare = Lent; ses.arrivee_apres = 0; P.accueille(ses); ok("une arrivée à la fois", len(ses.arrivees) == 1); ses.arrivees.clear(); ses.prepare = None
# les commentaires voyagent en paquets
gens(_2=("Ben", "modifier")); partis.clear(); L = [R.neuf("x" * 4000, 1, "x") for _ in range(1500)]; RC.ecrit(s, R.reunis(RC.de(s), L), False); PA.dit(ses, c, L); redites(); L = [len(json.dumps(m)) for _n, m in partis]; ok("en paquets que l'autre accepte", len(L) > 1 and max(L) < PA.PAQUET + 200 and sum(len(m["L"]) for _n, m in partis) == 1500, L)
# une scène 3D garde son numéro après une annulation
p = bpy.data.scenes.new("Plateau"); ses.etat.numerote(); n = p[E.PART_3D]; del p[E.PART_3D]; ses.etat.numerote(); ok("une scène 3D retrouve son numéro", p[E.PART_3D] == n); q = p.copy(); ses.etat.numerote(); ok("sa copie en a un autre", p[E.PART_3D] == n != q[E.PART_3D])
# les écouteurs des autres
def autre(*_a): pass
bpy.app.handlers.save_post.append(autre)
with S.muet(): ok("muet pendant la lecture", autre not in bpy.app.handlers.save_post)
ok("un écouteur d'un autre greffon est rendu", autre in bpy.app.handlers.save_post)
with S.muet(True): pass
ok("sauf quand on ouvre un projet, comme le fait Blender", autre not in bpy.app.handlers.save_post)
PS.arrete()
# rien ne part, longtemps
ses = PS.partage("Ana", box=False); bpy.app.timers.unregister(PS._horloge); ses.etat.cherche = casse
with journal() as j: ses.flotte(); un = PS.ouverte() is ses; ses.echec -= PS.PATIENCE + 1; ses.flotte(); deux = PS.ouverte() is ses; [ses.flotte() for _ in range(6)]
ok("après une minute sans rien pouvoir envoyer, le partage s'arrête en le disant", un and deux and PS.ouverte() is None and "ne partaient plus" in PS.dernier[0], PS.dernier)
