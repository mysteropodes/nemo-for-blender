"""La feuille d'exposition, sans fenêtre : les numéros des dessins, écrire un numéro dans des cases, la suite gardée, la planche, les notes, l'aller-retour .xdts"""
import sys, os, json; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, cadence, cases, feuille as F, feuille_numeros as N, feuille_xdts as X, liens, paint, planche as P, tween as W
compo(960, 540); sc.ak_2d = True; sc.frame_end = 23; C = bpy.context
def rond(n): t = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.c_[np.cos(t), np.sin(t)]
def calque(poses, nom="Dessin"):
    o = paint.new_layer(C, nom); L = o.data.layers[0]; [L.frames.remove(f) for f in [q.frame_number for q in L.frames]]
    for k, n in poses.items():
        dr = L.frames.new(k).drawing
        if n:
            dr.add_strokes([n]); dr.set_types(type="POLY", indices=[0]); s = dr.strokes[0]; s.material_index = 0
            for p, v in zip(s.points, rond(n)): p.position, p.radius, p.opacity = (*v, 0), .03, 1
        dr.tag_positions_changed()
    anim2d.touch(o); return o
num = lambda o: F.numeros(o)
def pts(o, f):                                          # combien de points a le dessin montré à l'image f ; 0 : rien
    d = bucket.shown(o.data.layers[0], f); return sum(len(s.points) for s in d.strokes) if d else 0
vu = lambda o, fin=23: [pts(o, f) for f in range(fin + 1)]
# ---- les numéros
o = calque({0: 10, 4: 11, 8: 0, 12: 12})
ok("numéros dans l'ordre d'apparition, rien pour une case vide", num(o) == {0: "1", 4: "2", 12: "3"}, num(o))
liens.put(o, 0, 16); anim2d.touch(o); ok("le même dessin garde son numéro", num(o)[16] == "1", num(o))
# ---- écrire
ok("un numéro déjà là : rien ne change", F.pose(o, 4, 4, "2") == "PAREIL")
av = vu(o); r = F.pose(o, 5, 6, "1")
ok("le dessin 1 aux images 5 et 6, la suite revient au 2", r == "" and vu(o) == av[:5] + [10, 10] + av[7:], (r, vu(o)))
ok("la suite est le même dessin 2, pas une copie", num(o)[7] == "2" and 7 in liens.groups(o)[4], (num(o), liens.groups(o)))
r = F.pose(o, 20, 20, "3"); ok("sur la dernière tenue : le nouveau dessin va jusqu'au bout", vu(o)[19:] == [10, 12, 12, 12, 12], (r, vu(o)))
r = F.pose(o, 13, 14, ""); ok("vide : plus rien, puis le dessin 3 revient", vu(o)[12:16] == [12, 0, 0, 12], vu(o))
r = F.pose(o, 2, 2, "9"); ok("un numéro inconnu attend son dessin", r == "ATTEND" and pts(o, 2) == 0 and num(o)[2] == "9" and pts(o, 3) == 0 and pts(o, 4) == 11, (r, num(o)))
d = o.data.layers[0].get_frame_at(2).drawing; d.add_strokes([7]); d.tag_positions_changed(); anim2d.touch(o)
ok("dessiné, il garde le numéro annoncé", num(o)[2] == "9" and anim2d.keys(o)[2] == "FULL", num(o))
r = F.pose(o, 18, 18, "9"); ok("et se repose par son numéro", r == "" and pts(o, 18) == 7 and 18 in liens.groups(o)[2], (r, num(o)))
# ---- un dessin remplacé partout n'est pas perdu
for f in [f for f, t in num(o).items() if t == "9"]: F.pose(o, f, f, "1")
ok("le 9 n'est plus sur la feuille, il est sur la planche", "9" not in num(o).values() and [c.name for c in P.cards(o) if c.aside is not None] == ["9"], (num(o), [(c.frames, c.name, c.aside) for c in P.cards(o)]))
r = F.pose(o, 21, 21, "9"); ok("retaper 9 le ramène", r == "" and pts(o, 21) == 7 and num(o)[21] == "9", (r, num(o)))
# ---- la source est dans les cases visées
o = calque({0: 10, 3: 11, 6: 12}, "B"); r = F.pose(o, 0, 5, "2"); ok("le dessin pris dans la plage même", vu(o)[:8] == [11] * 6 + [12] * 2 and num(o) == {0: "2", 6: "3"}, (r, vu(o)[:8], num(o)))
ok("aucune clé de rangement ne reste", max(anim2d.keys(o)) < 100, anim2d.keys(o))
o = calque({0: 10, 3: 11, 6: 12}, "B2"); r = F.pose(o, 0, 8, "3"); ok("le dernier des trois sur toute la plage", vu(o)[:9] == [12] * 9 and num(o) == {0: "3"} and max(anim2d.keys(o)) < 100, (vu(o)[:9], num(o), anim2d.keys(o)))
# ---- déplacer, copier, effacer : les numéros suivent
o = calque({0: 10, 4: 11, 8: 12}, "D"); F.fige(o); anim2d.remap(o, {0: 8, 8: 0}); ok("déplacés, ils gardent leurs numéros", num(o) == {0: "3", 4: "2", 8: "1"}, num(o))
anim2d.shift(o, 4, 3); ok("la suite reculée aussi", num(o) == {0: "3", 7: "2", 11: "1"}, num(o))
anim2d.drop(o, [7]); ok("effacé : son numéro s'en va", num(o) == {0: "3", 11: "1"} and set(N.notes(o.data)) == {0, 11}, N.notes(o.data))
F.refait(o); ok("renuméroter", num(o) == {0: "1", 11: "2"}, num(o))
P.rename(o, P.cards(o)[0], "A"); ok("un nom donné sur la planche se lit sur la feuille", num(o)[0] == "A", num(o))
# ---- les intermédiaires
o = calque({0: 10, 8: 10, 16: 12}, "T"); W.apply([(o, 0, 8)], {}); W.check(o); ok("les intermédiaires n'ont pas de numéro", num(o) == {0: "1", 8: "2", 16: "3"} and anim2d.keys(o)[4] == "TWEEN", num(o))
F.pose(o, 4, 4, "3"); W.check(o); ok("un dessin posé au milieu d'un intervalle : il reprend de part et d'autre", pts(o, 4) == 12 and num(o)[4] == "3" and "TWEEN" in (anim2d.keys(o).get(2), anim2d.keys(o).get(3)), anim2d.keys(o))
# ---- notes et cadence
F.annote(sc, 6, " Ah ! "); F.annote(sc, 12, "x"); F.annote(sc, 12, ""); ok("une note, une note effacée", F.notes(sc) == {6: "Ah !"}, F.notes(sc))
# ---- .xdts
duree, cols, notes = F.dite(C); t = X.ecrit(sc.name, duree, cols, notes); nom, du, C2, N2 = X.lit(t)
ok("la première ligne et la version", t.split("\n")[0] == "exchangeDigitalTimeSheet Save Data" and json.loads(t.split("\n", 1)[1])["version"] == 5, t[:80])
ok("aller-retour : durée, colonnes, notes", (nom, du, N2) == (sc.name, 24, {6: "Ah !"}) and [c[0] for c in C2] == [c[0] for c in cols], (nom, du, N2, [c[0] for c in C2]))
def tenu(L):                                            # la même suite, sans les reprises du même dessin
    return [q for i, q in enumerate(L) if i == 0 or L[i - 1][1] != q[1]]
ok("les cases aussi", tenu(dict(C2)["Dessin"]) == tenu(dict(cols)["Dessin"]), (dict(C2)["Dessin"], dict(cols)["Dessin"]))
ok("lu avec des fins de ligne Windows", X.lit(t.replace("\n", "\r\n"))[1:] == (du, C2, N2))
for m in ("", "bonjour", "exchangeDigitalTimeSheet Save Data\n{", "exchangeDigitalTimeSheet Save Data\n[]", 'exchangeDigitalTimeSheet Save Data\n{"timeTables":[]}'):
    try: X.lit(m); ok("un fichier abîmé est refusé", False, m)
    except ValueError: ok("un fichier abîmé est refusé", True)
q = "/tmp" if os.path.isdir("/tmp") else os.environ.get("TEMP", "."); q = os.path.join(bpy.app.tempdir or q, "feuille.xdts")
[x.select_set(False) for x in C.selected_objects]
ok("exporter", bpy.ops.nemo_kit.feuille_xdts(do="SORT", filepath=q) == {"FINISHED"} and os.path.isfile(q))
o = F.colonnes(C)[0]; av = vu(o); a2 = num(o); F.pose(o, 0, 23, ""); ok("vidé", set(vu(o)) == {0}, vu(o))
n = len(F.colonnes(C)); ok("importer : la colonne retrouve ses dessins", bpy.ops.nemo_kit.feuille_xdts(do="ENTRE", filepath=q) == {"FINISHED"} and vu(o) == av and len(F.colonnes(C)) == n, (vu(o), av, num(o), a2))
t2 = X.ecrit("ailleurs", 40, [("Neuf", [(0, "1"), (4, "2"), (8, ""), (10, "1")])], {}); open(q, "w").write(t2); bpy.ops.nemo_kit.feuille_xdts(do="ENTRE", filepath=q)
m = next((x for x in F.colonnes(C) if x.name == "Neuf"), None); ok("une colonne inconnue fait un calque, la compo s'allonge", m and num(m) == {0: "1", 4: "2", 10: "1"} and sc.frame_end == 39, (m and num(m), sc.frame_end))
# ---- par une commande (pilotage)
C.view_layer.objects.active = m; [x.select_set(x == m) for x in C.view_layer.objects]
ok("la commande pose un numéro", bpy.ops.nemo_kit.feuille_pose(image=20, fin=22, dessin="5") == {"FINISHED"} and num(m).get(20) == "5" and cases.span[1:] == (20, 22), num(m))
ok("et une note", bpy.ops.nemo_kit.feuille_note(image=3, texte="Oh") == {"FINISHED"} and F.notes(sc)[3] == "Oh", F.notes(sc))
av = num(m); cadence.set_fps(sc, 50); ok("cadence doublée : numéros et notes gardent leur seconde", num(m) == {2 * f - sc.frame_start: t for f, t in av.items()} and F.notes(sc)[6] == "Oh", (num(m), av, F.notes(sc)))
print("FIN")
