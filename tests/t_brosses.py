"""Les brosses du dessin, sans fenêtre : le calcul, les traits posés, l'aplat, donner la brosse, les modèles gardés, le rendu"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import json, types, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, paint, strokes2d as st, traits_pose as tp, brosses as br, brosse_trait as bt, couleurs_dessin as cd, fichiers
compo(480, 270, (1, 1, 1)); s = bpy.context.scene; s.frame_set(1); rng = np.random.default_rng(3)
F = fichiers.store(br.FILE, None)[0]; avant = open(F).read() if os.path.exists(F) else None
P = np.c_[np.linspace(60, 420, 120), 135 + 60 * np.sin(np.linspace(0, 6, 120))]; U = np.ones(120); Z = np.zeros(120)
# calcul
for n in bt.MODELES:
    b = bt.modele(n); L = bt.habille(P, U, Z, 10, 1, b, 5); M = bt.habille(P, U, Z, 10, 1, b, 5)
    ok(f"{n} : le même tirage redonne le même trait", all(np.array_equal(a[0], c[0]) and np.array_equal(a[1], c[1]) for a, c in zip(L, M)) and all(np.isfinite(q).all() and len(q) == len(r) == len(o) for q, r, o in L), len(L))
b = bt.modele("Crayon"); a, c = (bt.habille(P[:n], U[:n], Z[:n], 10, 1, {**b, "debut": 0, "fin": 0}, 5)[0][0] for n in (60, 90)); ok("ce qui est déjà tracé ne bouge plus", np.allclose(a[:-12], c[:len(a) - 12]))
b = bt.modele("Éclaboussures"); a, c = (np.concatenate([q[0] for q in bt.habille(P[:n], U[:n], Z[:n], 10, 1, b, 5)]) for n in (60, 90)); ok("les taches déjà posées non plus", np.allclose(a[:-3], c[:len(a) - 3], atol=1.5) and len(c) > len(a), (len(a), len(c)))
R = bt.habille(P, U, Z, 10, 1, bt.modele("Encre"), 5)[0][1]; ok("encre : fine aux deux bouts", R[0] < 1 and R[-1] < 1 and max(R) > 9, (R[0], max(R), R[-1]))
h = np.c_[np.linspace(0, 300, 50), Z[:50]]; v = h[:, ::-1]; k = {**bt.DE_BASE, "plat": 80, "angle": 0}; r = lambda q: float(np.median(bt.habille(q, U[:50], Z[:50], 10, 1, k, 1)[0][1])); ok("plume plate : fine à l'horizontale, pleine à la verticale", r(h) < 2.5 and r(v) > 9.5, (r(h), r(v)))
k = {**bt.DE_BASE}; r = lambda f, **m: float(np.median(bt.habille(P, U * f, Z, 10, 1, {**k, **m}, 1)[0][1])); ok("pression : suivie, coupée, main légère", abs(r(.5) - 5) < .2 and r(.5, pression=0) == 10 and r(.5, reponse=80) > 7, (r(.5), r(.5, reponse=80)))
r = lambda x: float(np.median(bt.habille(P, U, Z + x, 10, 1, {**k, "vitesse": 100}, 1)[0][1])); ok("vite, le trait s'affine", r(1) < 3 and r(0) == 10, (r(1), r(0)))
for q in (P[:1], P[:2], np.repeat(P[:1], 5, 0)): ok(f"{len(q)} points : rien ne casse", all(np.isfinite(x).all() for n in bt.MODELES for t in bt.habille(q, U[:len(q)], Z[:len(q)], 10, 1, bt.modele(n), 1) for x in t))
# choisir, garder, retrouver
br.pick("Encre"); w = br.held(); ok("prendre une brosse", br.on() and w.fin == 34 and not br.changed()); w.fin = 60; ok("réglage changé, vu", br.changed())
n = br.save("Encre"); ok("un modèle du kit ne s'écrase pas", n == "Encre 2" and br.every()["Encre"]["fin"] == 34 and br.every()[n]["fin"] == 60 and br.mine(n), n)
br.pick("Pinceau sec"); br.pick(n); w.fin = 5; br.load(); ok("la brosse se retrouve au lancement", w.nom == n and w.fin == 60, (w.nom, w.fin))
d = json.load(open(F)); d["mes"]["abîmée"] = {"fin": 9999, "sorte": "RIEN", "plat": "x"}; json.dump(d, open(F, "w")); br.load(); q = br.every()["abîmée"]; ok("un fichier abîmé est remis d'aplomb", q["fin"] == 100 and q["sorte"] == "LINE" and q["plat"] == 0, q)
br.drop(n); br.drop("abîmée"); ok("supprimer", n not in br.every() and not br.on())
# ranger, renommer, donner
from bl_ext.user_default.nemo_kit import brosses_rayon as ra
import copy, tempfile
br.choix.name, br.choix.now = f"essai_brosses_{os.getpid()}.json", copy.deepcopy(br.choix.start); br._etat["mes"] = {}
ok("chaque modèle est dans une famille, une seule fois", sorted(n for q in bt.FAMILLES.values() for n in q) == sorted(bt.MODELES)); a = br.add("Mon encre", {**bt.modele("Encre"), "fin": 77}); d = ra.new_dir("BD"); ra.move(a, d); br.choix.turn("fav", a); br.pick(a)
c = br.rename(a, "Encre"); ok("renommée sans prendre un nom du kit, son dossier et son étoile suivent", c == "Encre 2" and br.held().nom == c and ra.home(c) == "BD" and c in br.choix.all()["fav"] and a not in br.every(), (c, br.choix.all())); w.fin = 12; br.write(); ok("enregistrer écrit dans la brosse", br.every()[c]["fin"] == 12 and not br.changed())
f = os.path.join(tempfile.mkdtemp(), "lot" + ra.PACK); n = ra.pack(f, list(br.store())); br._etat["mes"] = {}; br.choix.now = copy.deepcopy(br.choix.start); br.pick(br.PLAIN); L = ra.unpack(f); ok("données puis reçues, avec leur dossier", n == 1 and L == ["Encre 2"] and ra.home(L[0]) == "BD" and br.every()[L[0]]["fin"] == 12, (n, L)); ok("reçues deux fois : rien n'est écrasé", ra.unpack(f) == [L[0] + " 2"], list(br.store()))
json.dump({"brosses": [{"nom": "../../x", "dossier": 4, "reglages": {"fin": 1e9}}, 3, {"nom": 5}]}, open(f, "w")); L = ra.unpack(f); ok("un fichier abîmé ou piégé ne casse rien", len(L) == 1 and br.every()[L[0]]["fin"] == 100, L); ra.name_dir("BD", "Bulles"); ok("dossier renommé, ses brosses suivent", ra.dirs() == ["Bulles"] and len(ra.inside("Bulles")) == 2, br.choix.all()); ra.drop_dir("Bulles"); ok("dossier supprimé, ses brosses restent", len(br.store()) == 3 and len(ra.inside("")) == 3)
br._etat["mes"] = {}; br.choix.now = copy.deepcopy(br.choix.start); br.pick(br.PLAIN)
# poser dans un vrai dessin
o = paint.new_layer(bpy.context); lay = o.data.layers[0]; bpy.context.view_layer.update(); dr = lambda: bucket.shown(lay, 1); go, home = tp.plane(o, s); scale = abs(o.matrix_world.to_2x2().determinant()) ** .5
brush = types.SimpleNamespace(color=(.8, .1, .1), strength=.9)
def geste(Q, r=9, kind="BRUSH", last=True):
    d = dr(); n = len(d.strokes); g = types.SimpleNamespace(P=list(Q), F=[1.0] * len(Q), H=list(np.arange(len(Q)) * .01), r=r / tp.PX / scale, wide=tp.PX * scale, home=home, kind=kind, closed=False)
    t = br.start(brush); t.write(d, n, g, False); t.write(d, n, g, last); return n, len(d.strokes)
for n in ("Encre", "Pinceau sec", "Pointillé", "Éclaboussures", "Crayon"):
    br.pick(n); a, z = geste(P); d = dr(); L = [go(st.flat(d, i)) for i in range(a, z)]; q = np.concatenate(L)
    ok(f"{n} : posée à sa place, réécrite et non empilée", z > a and np.abs(q.min(0) - P.min(0)).max() < 45 and np.abs(q.max(0) - P.max(0)).max() < 45 and all(d.strokes[i].material_index == paint.LINE for i in range(a, z)), (z - a, q.min(0), q.max(0)))
cd.write(bpy.context, cd.FILL, (.1, .3, .9)); br.pick("Aplat"); a, z = geste(np.c_[240 + 80 * np.cos(np.linspace(0, 6, 60)), 135 + 60 * np.sin(np.linspace(0, 6, 60))]); d = dr(); q = d.strokes[a]
ok("aplat : une surface fermée, sans trait", z == a + 1 and q.cyclic and q.material_index == paint.FILL and q.hide_stroke and np.allclose(tuple(q.fill_color)[:3], (.1, .3, .9), atol=.01), (z - a, tuple(q.fill_color))); ok("le pot n'y touche pas", not bucket.groups(d))
s.ak_flot.sym, s.ak_flot.smode = True, "V"; n = len(d.strokes); st.finish(bpy.context, o, n - 1); ok("l'aplat a sa copie en miroir", len(dr().strokes) == n + 1 and dr().strokes[n].material_index == paint.FILL); s.ak_flot.sym = False
# donner la brosse à des traits posés
bpy.context.view_layer.objects.active = o; o.select_set(True)
dr().remove_strokes(indices=list(range(len(dr().strokes)))); d = dr(); br.pick(br.PLAIN)
for y, c in ((80, (1, 0, 0)), (180, (0, 0, 1))): tp.write(d, len(d.strokes), [(np.c_[P[:, 0], Z + y], Z + .02, U * .8)], home, [c])
br.pick("Pinceau sec"); w.valeur = 0; r = bpy.ops.nemo_kit.brosse(do="GIVE"); d = dr(); y = [float(go(st.flat(d, i))[:, 1].mean()) for i in range(len(d.strokes))]; c = [tuple(q.points[0].vertex_color)[:3] for q in d.strokes]
ok("donner la brosse : chacun garde sa place, son rang et sa couleur", r == {"FINISHED"} and len(d.strokes) == 24 and all(abs(v - 80) < 12 for v in y[:12]) and all(abs(v - 180) < 12 for v in y[12:]) and np.allclose(c[0], (1, 0, 0), atol=.01) and np.allclose(c[-1], (0, 0, 1), atol=.01), (len(d.strokes), y[0], y[-1]))
# rendu
dr().remove_strokes(indices=list(range(len(dr().strokes))))
for k, n in enumerate(("Encre", "Calligraphie", "Crayon", "Pinceau sec", "Pointillé", "Éclaboussures")): br.pick(n); geste(np.c_[np.linspace(40, 440, 160), 30 + 42 * k + 12 * np.sin(np.linspace(0, 9, 160))], 7)
p = rendu("brosses"); ok("toutes se voient au rendu", all(any(p(x, 270 - (30 + 42 * k) + dy)[1] < 150 for x in range(60, 420, 4) for dy in range(-20, 21, 4)) for k in range(6)))
br.pick(br.PLAIN); open(F, "w").write(avant) if avant else os.path.exists(F) and os.remove(F)
print("FIN")
