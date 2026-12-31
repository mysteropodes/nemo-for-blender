"""Les brosses à texture, sans fenêtre : les images du kit, la pose le long du trait, le rendu, une image à soi, donner la brosse, copier, une compo posée, les fichiers de brosses"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import base64, copy, json, tempfile, types, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, comp_layer as cl, comp, fichiers, paint, traits_pose as tp, brosses as br, brosses_rayon as ra, brosse_trait as bt, brosse_texture as tx, brosse_motifs as mo
C, s = bpy.context, sc; F = fichiers.store(br.FILE, None)[0]; avant = open(F).read() if os.path.exists(F) else None
br.choix.name, br.choix.now = f"essai_brosses_{os.getpid()}.json", copy.deepcopy(br.choix.start); br._etat["mes"] = {}
brush = types.SimpleNamespace(color=(0, 0, 1), strength=1.0); BLANC, BLEU = (255, 255, 255), (0, 0, 255); LIGNE = lambda y, a=40, b=440: np.c_[np.linspace(a, b, 120), np.full(120, float(y))]


def neuf():
    compo(480, 270, (1, 1, 1)); s.view_settings.view_transform = "Standard"; s.frame_set(1); o = paint.new_layer(C); C.view_layer.update(); return o


def dessin(o): return bucket.shown(o.data.layers[0], s.frame_current)


def geste(o, Q, r=12, **k):
    go, home = tp.plane(o, s); scale = abs(o.matrix_world.to_2x2().determinant()) ** .5; d = dessin(o); n = len(d.strokes)
    g = types.SimpleNamespace(P=list(Q), F=[1.0] * len(Q), H=list(np.arange(len(Q)) * .01), r=r / tp.PX / scale, wide=tp.PX * scale, home=home, kind="BRUSH", closed=False)
    if k: br.pick("Encre")
    t = br.start(brush); t.b = {**bt.DE_BASE, **k} if k else t.b; t.write(d, n, g, True); anim2d.touch(o); C.view_layer.update(); return range(n, len(d.strokes))


def lire(o, nom): a = dessin(o).attributes.get(nom); return [] if a is None else [q.value if hasattr(q, "value") else tuple(q.vector) for q in a.data]


def bande(px, y, a=40, b=440): return np.array([[px(x, 269 - (y + dy))[:3] for x in range(a, b)] for dy in range(-10, 11)], float)      # y vers le bas


def encre(B): return (B[..., 0] < 128).mean()


# ---- les images du kit
for n in (*mo.MATIERES, *mo.MOTIFS):
    e = mo.encre(n); w = np.abs(np.diff(e, axis=1)).mean(0); ok(f"{n} : de 0 à 1, sans couture", e.min() >= 0 and e.max() <= 1 and .15 < e.mean() < .95 and np.abs(e[:, 0] - e[:, -1]).mean() <= w.max() * 1.2 + .01, (round(float(e.mean()), 2), round(float(np.abs(e[:, 0] - e[:, -1]).mean()), 3), round(float(w.max()), 3)))
# ---- un dessin sans texture garde l'affichage d'avant
o = neuf(); br.pick(br.PLAIN); br.pick("Encre"); geste(o, LIGNE(40)); g = o.modifiers[paint.MOD].node_group.name
ok("sans texture : rien de neuf dans le dessin ni dans le projet", paint.ENCRE not in o and tx.NUM not in dessin(o).attributes and paint.GROUP in g and not [i for i in bpy.data.images if tx.CLE in i], g)
# ---- sur le trait
L = {}
for i, n in enumerate(("chevrons", "perles", "craie", "hachures")): L[n] = geste(o, LIGNE(80 + 40 * i), image=n)
k = lire(o, tx.NUM); I = [i for i in bpy.data.images if tx.CLE in i]
ok("un numéro par texture, rangé avec le trait", k[0] == 0 and len(set(k)) == 5 and sorted(i[tx.CLE] for i in I) == sorted(k[1:]), k); ok("les images sont dans le projet", all(i.packed_file for i in I), len(I))
pas = lire(o, tx.POSE)[L["chevrons"][0]][0] * tp.PX * abs(o.matrix_world.to_2x2().determinant()) ** .5; ok("un motif garde son pas, quelle que soit la longueur du trait", abs(pas - 24) < .02, pas)
rond = np.linspace(0, 2 * np.pi, 200); rond = np.c_[np.cos(rond), np.sin(rond)] * 70; q = tx.poses([(rond, np.full(200, 12.0))], bt.modele("Chevrons"), 1.0, 3)[0][0][0]; ok("sur un tracé fermé, il tient un nombre entier de fois", abs(440 / q - round(440 / q)) < .05 and 20 < q < 28, q)
m = o.data.materials[0].node_tree; ok("la matière lit chacune, une seule fois", len([n for n in m.nodes if n.name.startswith(tx.STAGE)]) == 4, [n.name for n in m.nodes if n.name.startswith(tx.STAGE)]); anim2d.touch(o); ok("et n'en rajoute pas", len([n for n in m.nodes if n.name.startswith(tx.STAGE)]) == 4)
px = rendu("bt_traits"); B = {n: bande(px, 80 + 40 * i) for i, n in enumerate(L)}
ok("le trait simple reste plein", encre(bande(px, 40, 160, 300)) == 1, encre(bande(px, 40, 160, 300))); ok("les creux laissent voir le fond", all(.12 < encre(B[n]) < .9 for n in B), {n: round(float(encre(B[n])), 2) for n in B})
ok("la couleur du pinceau", all(proche(np.median(B[n][B[n][..., 0] < 60], axis=0), BLEU, 6) for n in ("chevrons", "perles")), np.median(B["perles"][B["perles"][..., 0] < 60], axis=0))
c = B["perles"][10, :, 0] < 128; ok("autant de perles que de pas", abs(np.diff(c.astype(int)).clip(0).sum() + int(c[0]) - round(400 / pas)) <= 1, int(np.diff(c.astype(int)).clip(0).sum())); d = B["chevrons"][..., 0] < 128; ok("les chevrons pointent dans le sens du trait", d[10].argmin() > d[1].argmin() or d[10].argmax() > d[1].argmax(), (int(d[10].argmin()), int(d[1].argmin())))
ok("bouts : ronds pour une matière, francs pour un motif", px(33, 269 - 160)[0] < 250 or px(32, 269 - 157)[0] < 250 or px(34, 269 - 163)[0] < 250, px(33, 269 - 160)); ok("et rien ne dépasse", all(px(34, 269 - y)[0] >= 250 for y in (80, 120, 200)), [px(34, 269 - y) for y in (80, 120, 200)])
# ---- réglages
o = neuf(); br.pick("Encre")
for y, k in ((40, {"image_long": 300}), (80, {"image_etire": 1}), (120, {"image_force": 0}), (160, {"image_inverse": 1}), (200, {})): geste(o, LIGNE(y), image="perles", **k)
P = [q[0] * tp.PX * abs(o.matrix_world.to_2x2().determinant()) ** .5 for q in lire(o, tx.POSE)]; ok("longueur du motif, et étirée d'un bout à l'autre", 60 < P[0] < 80 and abs(P[1] - 400) < .5 and P[4] < 28, P)
px = rendu("bt_reglages"); ok("force à 0 : trait plein", encre(bande(px, 120, 60, 420)) == 1); a, b = encre(bande(px, 160)), encre(bande(px, 200)); ok("inversée", abs(a + b - 1) < .16 and .1 < a < .5 < b, (a, b))
# ---- un trait qui s'affine découpe la matière sans la pincer
def tenue(**k):
    o = neuf(); geste(o, LIGNE(60), r=40, debut=40, fin=40, **k); G = o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry(); me = G.mesh; R, V, N = (np.array([getattr(q, w) if w == "value" else tuple(q.vector) for q in me.attributes[m].data]) for m, w in (("ak_r", "value"), ("ak_uv", "vector"), ("ak_v", "value")))
    i = (np.abs(N) > .9) & (R > R.max() * .05); q = np.abs(V[i, 1] - .5) / R[i]; return R[i].max() / R[i].min(), q.max() / q.min()
a, b = tenue(image="soies"), tenue(image="chaine"); ok("la matière garde sa taille où le trait s'affine, le motif suit son épaisseur", a[0] > 3 and a[1] < 1.01 and abs(b[1] / b[0] - 1) < .01, (a, b))
from bl_ext.user_default.nemo_kit import brosses_encre as en
for n in ("soies", "chaine"): v = {**bt.DE_BASE, "image": n}; X = en._toile([(LIGNE(60), np.linspace(2, 20, 120), np.ones(120)), (LIGNE(90)[:1], np.array([9.0]), np.ones(1))], v, .25, 5); ok(f"la feuille d'essai pose {n}", all(np.isfinite(q).all() for q in X[:3]) and X[3].max() < len(X[0]) == len(X[1]) == len(X[2]), [q.shape for q in X])
# ---- points
o = neuf(); z = geste(o, LIGNE(60), sorte="DOTS", image="chevrons", espace=130); u = geste(o, np.c_[np.full(60, 240.0), np.linspace(100, 250, 60)], sorte="DOTS", image="chevrons", espace=130); w = geste(o, LIGNE(60, 40, 200), sorte="DOTS", image="craie", image_tourne=100, espace=130)
P = lire(o, tx.POSE); ok("un tampon par point, tourné dans le sens du trait", len(z) > 10 and all(abs(P[i][2]) < .01 for i in z) and all(abs(abs(P[i][2]) - np.pi / 2) < .01 for i in u), (P[z[0]], P[u[0]])); ok("tourné au hasard", np.std([P[i][2] for i in w]) > .6, np.std([P[i][2] for i in w]))
px = rendu("bt_points"); ok("les tampons se voient", .3 < encre(bande(px, 60, 210, 440)) < .8, encre(bande(px, 60, 210, 440)))
# ---- donner la brosse, copier
br.pick("Chevrons"); C.view_layer.objects.active = o; bpy.ops.nemo_kit.brosse(do="GIVE"); k = lire(o, tx.NUM); ok("donner la brosse donne sa texture", len(set(k)) == 1 and k[0], set(k)); br.pick("Encre"); r = bpy.ops.nemo_kit.brosse(do="GIVE"); ok("une brosse sans texture l'enlève", set(lire(o, tx.NUM)) == {0}, set(lire(o, tx.NUM)))
o = neuf(); geste(o, LIGNE(60), image="corde"); T = tp.take(dessin(o), [0]); o2 = paint.new_layer(C); C.view_layer.update(); tp.add(dessin(o2), T); anim2d.touch(o2); ok("collé dans un autre dessin, le trait garde sa texture", o2.get(paint.ENCRE) == tx.GROUP and tx.GROUP in o2.modifiers[paint.MOD].node_group.name and len([n for n in o2.data.materials[0].node_tree.nodes if n.name.startswith(tx.STAGE)]) == 1)
# ---- une compo posée suit
o = neuf(); geste(o, LIGNE(60), image="corde"); B_ = s; o = o.name; A = bpy.data.scenes.new("Film"); comp.setup(A, 480, 270, 25, 2, (1, 1, 1), "2D", 1); A.view_settings.view_transform = "Standard"; C.window.scene = A; k = cl.place(C, B_, frame=1); cl.settle(A)
def film(nom): global sc; import commun; commun.sc = A; px = rendu(nom, 1); commun.sc = s; return px
a = encre(bande(film("bt_film"), 60)); C.window.scene = B_; o = bpy.data.objects[o]; geste(o, LIGNE(140), image="perles"); C.window.scene = A; cl.settle(A); px = film("bt_film2"); b = encre(bande(px, 60)), encre(bande(px, 140))
ok("dans une compo posée, et une texture ajoutée après", .6 < a < .97 and abs(a - b[0]) < .02 and .4 < b[1] < .8, (a, b)); C.window.scene = B_
# ---- une image à soi
t = tempfile.mkdtemp(); q = np.zeros((40, 80, 4), np.float32); q[..., 3] = 1; q[:, 40:] = 1; q[:, :40, 0] = 1; i = tx._image("x", q); i.filepath_raw, i.file_format = os.path.join(t, "Mon é/tampon".replace("/", " ") + ".png"), "PNG"; i.save()
n = tx.garde(i.filepath_raw); m = tx.garde(i.filepath_raw); ok("ajoutée sous son nom, sans en écraser une autre", n == "@Mon é tampon" and m == "@Mon é tampon 2" and set(tx.miennes()) >= {n[1:], m[1:]}, (n, m)); tx.oublie(m); ok("enlevée", m[1:] not in tx.miennes())
o = neuf(); geste(o, LIGNE(60), image=n); geste(o, LIGNE(120), image=n, image_couleur=1); px = rendu("bt_mienne"); a, b = bande(px, 60), bande(px, 120)
ok("ses parties sombres portent l'encre", .4 < encre(a[:, 20:380]) < .85, encre(a[:, 20:380])); ok("ou elle garde ses couleurs", ((b[..., 0] > 200) & (b[..., 2] < 60)).mean() > .3 and ((b < 60).all(-1)).mean() < .05, ((b[..., 0] > 200) & (b[..., 2] < 60)).mean())
e = br.add("Mon tampon", {**bt.DE_BASE, "image": n}); f = os.path.join(t, "lot" + ra.PACK); ra.pack(f, [e]); tx.oublie(n); br._etat["mes"] = {}; ok("image enlevée : la brosse marche encore, sans elle", tx.pixels({**bt.DE_BASE, "image": n}) is None and geste(o, LIGNE(200), image=n))
L = ra.unpack(f); v = br.every()[L[0]]; ok("une brosse donnée emporte son image", v["image"] in ("@" + x for x in tx.miennes()) and tx.pixels(v) is not None, v["image"]); L2 = ra.unpack(f); ok("reçue deux fois : une seule image", br.every()[L2[0]]["image"] == v["image"])
d = json.load(open(f)); d["images"] = {n: base64.b64encode(b"pas une image").decode()}; json.dump(d, open(f, "w")); L = ra.unpack(f); ok("une image piégée ne casse rien", br.every()[L[0]]["image"] == "", br.every()[L[0]]["image"])
for x in tx.miennes(): tx.oublie("@" + x)
# ---- les réglages, l'aperçu
w = br.held(); br.pick("Corde"); ok("le modèle porte sa texture", w.image == "corde" and br.on() and not br.changed()); w.image_long = 250; ok("un réglage changé se voit", br.changed()); v = br.clean({"image": 5, "image_long": 9e9, "sorte": "X"}); ok("un fichier abîmé est remis d'aplomb", (v["image"], v["image_long"], v["sorte"]) == ("", 1000, "LINE"), v)
a, b = (bt.apercu(v, 160, 80, image=tx.apercu(v)) for v in (bt.modele("Encre"), {**bt.modele("Encre"), "image": "chevrons"})); ok("l'aperçu montre la texture", .2 < b.sum() / a.sum() < .8 and tx.apercu(bt.modele("Encre")) is None, b.sum() / a.sum())
br._etat["mes"] = {}; br.pick(br.PLAIN); open(F, "w").write(avant) if avant else os.path.exists(F) and os.remove(F)
print("FIN")
