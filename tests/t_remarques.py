"""Les commentaires à l'image : écrire, répondre, cocher, réunir deux listes, et ne rien perdre en annulant"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import remarques as R, remarques_compo as C, remarques_ui, remarques_vue as V
compo(1280, 720); s = bpy.context.scene; vus = []; C.CHANGE.append(lambda q, L: vus.append((q, [r["id"] for r in L])))
# réunir : l'ordre ne compte pas, les réponses des deux côtés restent, un effacé ne revient pas
a = R.neuf("un", 12, "Ana"); b = R.repond(a, "Ben", "vu"); c = R.repond(R.change(a, fait=True), "Cléo", "moi aussi")
ok("deux versions réunies dans les deux sens", R.reunis([b], [c]) == R.reunis([c], [b]) and len(R.reunis([b], [c])[0]["reponses"]) == 2 and R.reunis([b], [c])[0]["fait"])
ok("un commentaire effacé ne revient pas", R.visibles(R.reunis([R.change(a, efface=True)], [b])) == [])
# ce qui arrive d'ailleurs est remis en forme
sale = {"id": "x" * 900, "texte": "a\x00b" + "z" * 9000, "image": float("nan"), "teinte": "rouge", "place": [9e9, "a"], "traits": [{"points": [0, 1, 2]}, 5, {"points": "abc"}], "reponses": 7, "fait": "oui", "code": "import os"}
p = R.propre(sale)
ok("un commentaire mal formé est rogné, pas refusé en bloc", len(p["id"]) == 64 and "\x00" not in p["texte"] and len(p["texte"]) <= R.TEXTE and p["image"] is None and p["teinte"] == "3F6BF5" and p["traits"][0]["points"] == [0, 1] and p["reponses"] == [] and p["fait"] is False and "code" not in p, p)
ok("une liste abîmée est vide", R.lit("{[") == [] and R.lit('["a", 3]') == [])
# dans la compo
s.frame_set(20)
V.essai.update(traits=[{"teinte": "E5484D", "epais": .005, "points": [.1, .1, .4, .5]}], place=None)
bpy.ops.nemo_kit.remarque_ecrit("EXEC_DEFAULT", texte="Plus lent ici", qui="Ana")
L = V.numeros(s); r = L[0][1]
ok("écrit à l'image affichée, avec son dessin et son auteur", len(L) == 1 and r["image"] == 20 and r["auteur"] == "Ana" and len(r["traits"]) == 1 and V.essai["traits"] == [], r)
ok("ceux qui travaillent avec nous sont prévenus", vus and vus[-1][1] == [r["id"]])
bpy.ops.nemo_kit.remarque_ecrit("EXEC_DEFAULT", but=r["id"], do="REPOND", texte="D'accord")
bpy.ops.nemo_kit.remarque_ecrit("EXEC_DEFAULT", but=r["id"], do="REPREND", texte="Bien plus lent")
bpy.ops.nemo_kit.remarque_fait(but=r["id"], do="FAIT")
q = C.trouve(s, r["id"])
ok("réponse, reprise et coche", q["texte"] == "Bien plus lent" and q["fait"] and [x["texte"] for x in q["reponses"]] == ["D'accord"], q)
s.frame_set(0); V.choisi[0] = None
ok("coché, il ne se montre plus sur l'image", V.ici(s) == [])
bpy.ops.nemo_kit.remarque_fait(but=r["id"], do="VA")
ok("on va à son image, et il se montre", s.frame_current == 20 and [x["id"] for _n, x in V.ici(s)] == [r["id"]])
bpy.ops.nemo_kit.remarque_fait(but=r["id"], do="FAIT"); s.frame_set(30); bpy.ops.nemo_kit.remarque_fait(do="AVANT")
ok("au commentaire précédent", s.frame_current == 20)
C.remplace(s, "kitsu", [R.neuf("de Kitsu", 5)]); C.remplace(s, "kitsu", [R.neuf("autre", 6)])
ok("une source se remplace sans toucher aux autres", [x["texte"] for x in R.visibles(C.de(s))] == ["autre", "Bien plus lent"], [x["texte"] for x in C.de(s)])
ok("ce qui n'y est plus reste noté effacé", sum(x["efface"] for x in C.de(s)) == 1)
# annuler un geste garde les commentaires ; le projet les emporte
bpy.ops.ed.undo_push(message="avant"); bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.ed.undo_push(message="calque")
bpy.ops.nemo_kit.remarque_ecrit("EXEC_DEFAULT", texte="Pendant ce temps")
bpy.ops.ed.undo(); s = bpy.context.scene
ok("annuler ne les efface pas", "Pendant ce temps" in [x["texte"] for x in C.de(s)], [x["texte"] for x in C.de(s)])
f = os.path.join(OUT, "remarques.blend"); bpy.ops.wm.save_as_mainfile(filepath=f); bpy.ops.wm.open_mainfile(filepath=f)
ok("enregistrés dans le projet", len(R.visibles(C.de(bpy.context.scene))) == 3)
bpy.ops.nemo_kit.remarque_fait(but=r["id"], do="EFFACE")
ok("effacé, il n'est plus montré", r["id"] not in [x["id"] for _n, x in V.numeros(bpy.context.scene)])
from bl_ext.user_default.nemo_kit import dispositions as D
d = D.tidy({}); ok("le panneau est caché au départ", "AK_PT_commentaires" in d["hidden"] and D.find(d, "AK_PT_commentaires") is None, d["hidden"])
D.ramene(d, "AK_PT_commentaires"); d = D.tidy(d); ok("demandé, il vient et reste", D.find(d, "AK_PT_commentaires") is not None and "AK_PT_commentaires" not in D.tidy(d)["hidden"])
# une compo renommée, ou une neuve qui reprend un nom : chacune ses commentaires
s = bpy.context.scene; C.pose(s, R.neuf("avant", 1, "Ana")); bpy.ops.ed.undo_push(message="a"); s.name = "Renommée"; bpy.ops.ed.undo_push(message="nom"); C.pose(s, R.neuf("après", 1, "Ana")); bpy.ops.ed.undo_push(message="c"); bpy.ops.ed.undo(); bpy.ops.ed.undo(); s = bpy.context.scene
T = [r["texte"] for r in C.de(s) if not r["efface"]]; ok("renommer puis annuler garde les commentaires", {"avant", "après"} <= set(T), T)
k = bpy.data.scenes.new("Jumelle"); C.pose(k, R.neuf("ancienne", 1, "Ana")); bpy.data.scenes.remove(k); k = bpy.data.scenes.new("Jumelle"); C._annule(); ok("une compo neuve du même nom n'en reçoit pas", not C.de(k), C.de(k))
