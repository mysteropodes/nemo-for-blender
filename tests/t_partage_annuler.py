"""Travailler à plusieurs : annuler juste après avoir reçu le travail d'un autre ne défait que le sien, une étape à la fois ; changer un calque qui vient d'arriver, ou que l'autre efface, ne se perd pas"""
import sys, os, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import porte
from bl_ext.user_default.nemo_kit import partage_bilan as B, partage_colis as C, partage_empreinte as E, partage_etat, partage_messages as P, partage_session as PS
compo(640, 360); s = bpy.context.scene; c = "x"
for _ in range(3): bpy.ops.nemo_kit.add_layer(kind="RECT")
ses = PS.partage("Ana", box=False); bpy.app.timers.unregister(PS._horloge); c = s[E.PART]; partis = []; ses.gens[2] = {"nom": "Ben", "teinte": "3F6BF5", "role": "modifier"}
ses.fil.tous = lambda role=None: [2]; ses.fil.envoie = lambda n, m, b=b"", cle=None: partis.append((m, b)); ses.fil.renvoie = lambda n: partis.append(("dehors", n))
a, b, d = [u for u, q in E.suivis(s).items() if q.type == "CURVE"]
def tourne(t=.6):
    fin = time.time() + t
    while time.time() < fin: ses.passe(); bpy.context.view_layer.update(); time.sleep(.01)
def o(u): return E.suivis(bpy.context.scene).get(u)
def x(u): return round(o(u).location.x, 3)
def bouge(u, v): o(u).location.x = v; bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="bouge"); tourne()
def ben(m, b=b""): P.recoit(ses, 2, {"t": "lot", "c": c, "v": {}, "noms": {}, "val": {}, "retire": [], "rv": {}, **m}, b, "modifier"); tourne()
def v(u): return ses.etat.compos[c].fiches[u].version
def place(u, n): q = C.valeurs(o(u)); q["m"]["location"][0] = n; ben({"val": {u: q}, "v": {u: v(u)}})
def dits(t="lot"): return [m for m, _b in partis if m["t"] == t]
bpy.ops.ed.undo_push(message="départ"); bouge(a, 1); bouge(a, 2); place(b, 5); ok("la place donnée par Ben", (x(a), x(b)) == (2, 5), (x(a), x(b)))
bpy.ops.ed.undo(); tourne(); ok("une annulation : mon dernier geste, et lui seul", (x(a), x(b)) == (1, 5), (x(a), x(b)))
bpy.ops.ed.undo(); tourne(); ok("la suivante : celui d'avant", (x(a), x(b)) == (0, 5), (x(a), x(b)))
bouge(a, 3); bpy.ops.ed.undo(); tourne(); bpy.ops.ed.redo(); tourne(); ok("sans rien reçu entre-temps, rétablir marche", (x(a), x(b)) == (3, 5), (x(a), x(b)))
place(b, 6); place(b, 7); bouge(a, 4); place(b, 8); bouge(d, 1); bpy.ops.ed.undo(); tourne(); ok("trois arrivées, un geste défait", (x(a), x(b), x(d)) == (4, 8, 0), (x(a), x(b), x(d)))
bpy.ops.ed.undo(); tourne(); ok("puis l'autre", (x(a), x(b), x(d)) == (3, 8, 0), (x(a), x(b), x(d)))
bpy.ops.ed.undo(); bpy.ops.ed.undo(); tourne(); ok("annuler encore ne casse rien et garde Ben", x(b) == 8 and all(map(o, (a, b, d))), (x(a), x(b)))
# régler après coup l'opération qu'on vient de faire (F9), avec une arrivée entre les deux ; rétablir avant que l'horloge ait passé
avant = len(E.suivis(bpy.context.scene)); bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", True, kind="ELLIPSE"); tourne(); place(b, 6); w = bpy.context.window_manager.windows[0]; z = next(z for z in w.screen.areas if z.type == "VIEW_3D")
with bpy.context.temp_override(window=w, area=z, region=next(r for r in z.regions if r.type == "WINDOW")): bpy.ops.ed.undo_redo()
tourne(); ok("une opération réglée après coup se refait, une seule fois", len(E.suivis(bpy.context.scene)) == avant + 1 and x(b) == 6, (len(E.suivis(bpy.context.scene)), avant, x(b)))
bouge(a, 21); bouge(a, 22); place(b, 8); bpy.ops.ed.undo(); bpy.ops.ed.redo(); tourne(); ok("annuler puis rétablir aussitôt : rien de défait", (x(a), x(b)) == (22, 8), (x(a), x(b)))
bouge(a, 23); place(b, 9); bpy.ops.ed.undo(); bpy.ops.ed.undo(); tourne(); ok("deux annulations d'un coup", (x(a), x(b)) == (21, 9), (x(a), x(b)))
bouge(a, 24); place(b, 10); bpy.ops.ed.undo(); o(d).location.x = 50; bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="neuf"); tourne(); ok("un geste neuf fait aussitôt après une annulation n'est pas emporté", (x(d), x(b)) == (50, 10), (x(d), x(b)))
# un calque qui vient d'arriver, changé dans la seconde
tourne(1.2); partis.clear(); place(b, 9); o(b).location.x = 10; bpy.context.view_layer.update(); tourne(1.8); ok("changé juste après son arrivée : dit quand même", any(b in m["val"] and m["val"][b]["m"]["location"][0] == 10 for m in dits()), dits())
tourne(1.2); partis.clear(); place(b, 11); o(b).data.extrude = .25; o(b).data.update_tag(); bpy.context.view_layer.update(); tourne(.4); q = C.valeurs(o(b)); q["m"]["location"][0] = 12; P.recoit(ses, 2, {"t": "vif", "c": c, "val": {b: q}}, b"", "modifier"); tourne(1.8)
ok("changé pendant que l'autre le tire : dit quand même", any(b in m["noms"] for m in dits()), dits())
for i in range(5): partis.clear(); place(b, 5 + i); o(b).location.x = 0; bpy.context.view_layer.update(); tourne(1.2)
ok("remis cinq fois à la même place : dit à chaque fois", any(b in m["val"] and m["val"][b]["m"]["location"][0] == 0 for m in dits()), dits())
# je change son épaisseur, Ben le déplace, j'annule : mon épaisseur se défait chez tous, sa place reste
tourne(1.2); o(b).data.extrude = .4; o(b).data.update_tag(); bpy.context.view_layer.update(); bpy.ops.ed.undo_push(message="épaisseur"); tourne(1.2); place(b, 13); tourne(1.2); partis.clear(); bpy.ops.ed.undo(); tourne(2.4)
ok("annuler mon réglage sur un calque que Ben a déplacé depuis : défait ici, dit aux autres, sa place gardée", o(b).data.extrude != .4 and x(b) == 13 and any(b in m["noms"] for m in dits()), (o(b).data.extrude, x(b), [(list(m["noms"]), list(m["val"])) for m in dits()]))
# un dessin vide
g = bpy.data.grease_pencils.new("Vide"); q = bpy.data.objects.new("Dessin", g); bpy.context.scene.collection.objects.link(q); g.layers.new("L").frames.new(1); g.layers[0].frames.new(9); g.layers[0].frames[0].drawing.add_strokes([3]); g.layers[0].frames[0].drawing.remove_strokes()
bpy.context.view_layer.update(); partis.clear(); tourne(1); ok("une image vide n'arrête pas le partage", any("Dessin" in m["noms"].values() for m in dits()) and not ses.echec, ses.dit)
ses.dit = ""; ben({"c": "a" * 12, "arbre": []}); ok("un rangement pour une compo effacée : rien ne se casse", not ses.dit, ses.dit)
# deux sosies ne partagent pas leur dessin
ok("chaque dessin a son numéro", len({o(u).data[E.PART_BLOC] for u in (a, b, d)}) == 3); n = os.path.join(OUT, "sosie.blend"); q = o(a); garde = q.data; q.data = garde.copy(); q.data[E.PART_BLOC] = "f" * 12; b_ = C.emballe([q], n, 2 ** 29); vieux = q.data; q.data = garde; bpy.data.batch_remove([vieux])
ben({"noms": {a: "Sosie"}, "v": {a: v(a)}}, b_); ok("arrivé avec le même dessin que son voisin, il garde le sien", o(a).data not in (o(b).data, o(d).data) and o(a).data[E.PART_BLOC] == "f" * 12)
# la version de Ben, à côté de la mienne : leurs dessins portent déjà deux numéros quand elles repartent
numeros = []; vrai = C.emballe; C.emballe = lambda *k: (numeros.append([z.get(E.PART_BLOC) for z in bpy.data.curves]), vrai(*k))[1]; w = v(a); o(a).data.extrude = .1; o(a).data.update_tag(); o(a).name = "Moi"; bpy.context.view_layer.update(); tourne(1.4); o(a).data.extrude = 0; q = vrai([o(a)], n, 2 ** 29); numeros.clear()
ben({"noms": {a: "Lui"}, "v": {a: w - 1}}, q); C.emballe = vrai; ok("deux dessins, deux numéros, dès le premier envoi", any("version de Ben" in z.name for z in bpy.context.scene.objects) and numeros and all(len(set(L)) == len(L) for L in numeros), numeros)
# effacé ici pendant que Ben le changeait
col = C.emballe([o(d)], n, 2 ** 29); w = v(d); bpy.data.objects.remove(o(d)); tourne(); partis.clear(); ben({"noms": {d: "Gardé"}, "v": {d: w}}, col); ok("il reste, et Ben l'a aussi", o(d) is not None and any(d in m["noms"] and "arbre" in m for m in dits()), dits())
# le bilan
partis.clear(); B.bouge(ses); ses.bilan = 0; tourne(.6); L = dits("bilan"); ok("au calme, l'hôte dit où il en est", len(L) == 1 and {a, b, d} <= set(L[0]["v"]) and L[0]["arbre"] == C.feuille(bpy.context.scene), L); m = P.propre(L[0])
ses.hote, ses.envois, s = False, 0, bpy.context.scene; partis.clear(); B.compare(ses, m); ok("pareil : rien à redemander", not partis, partis); o(b).name = "Autre"; B.compare(ses, m); ok("un nom différent se reprend", o(b).name == m["noms"][b], o(b).name)
for _ in range(5): B.compare(ses, {**m, "v": {**m["v"], b: 99}})
ok("une version en retard se redemande, deux fois au plus", [q["U"] for q in dits("redis")] == [[b], [b]], partis); partis.clear(); B.compare(ses, {**m, "v": {**m["v"], **{"%012x" % i: 1 for i in range(3000)}}}); L = dits("redis"); ok("trois mille calques en retard : une demande courte, pour toute la compo", len(L) == 1 and "U" not in L[0] and len(str(L[0])) < 200, L)
C.pose(s, None, ses.medias, {}, m["arbre"][::-1]); B.compare(ses, m); ok("l'ordre se reprend", C.feuille(s) == m["arbre"], C.feuille(s)); ses.hote = True
PS.arrete(); ok("rien ne reste dans les compos", all("ak_pas" not in k for k in bpy.data.scenes))
