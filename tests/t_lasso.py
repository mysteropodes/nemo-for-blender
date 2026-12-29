"""Le lasso : traits et aplats coupés à son bord, rien de changé tant qu'on n'agit pas, et tout ce qu'on fait de ce qui est pris"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import time, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, bucket, couleur, lasso_coupe as lc, lasso_main as lm, lasso_traits as lt, paint, traits_pose as tp, trait_rempli as tr
C, W = bpy.context, bpy.context.window_manager; near = lambda a, b, t=.02: np.allclose(a, b, atol=t)
compo(480, 270, (1, 1, 1)); o = paint.new_layer(C); C.view_layer.objects.active = o; sc.ak_2d = True
d = lambda: bucket.shown(o.data.layers[0], sc.frame_current); go, home = tp.plane(o, sc); px = lambda dr, i: go(tp.lieux(dr, i))
def pose(L, plein=False, ferme=False, **k):
    """Des traits, ou des aplats, donnés en pixels de la compo"""
    dr, rows = d(), []
    for P in L:
        P = np.array(P, float); n = len(dr.strokes); dr.add_strokes([len(P)]); s = dr.strokes[n]; dr.set_types(type="POLY", indices=[n]); H = home(P)
        for q, xy, t in zip(s.points, H, np.linspace(0, 1, len(P))): q.position = (*xy, 0); q.radius = .02 + .02 * t; q.opacity = 1; q.vertex_color = (t, 0, 0, 1)
        s.cyclic = ferme or plein; s.material_index = paint.FILL if plein else paint.LINE; rows.append(n)
        if plein: s.fill_id = k.get("num", 1); s.fill_color = (0, .5, 1, 1); s.fill_opacity = 1; s.hide_stroke = True
    dr.tag_positions_changed(); return rows
vide = lambda: d().remove_strokes(indices=list(range(len(d().strokes))))
zone = lambda *P, plus=False: lm.entoure(C, [home(np.array(P, float))], plus)
gauche, droite = [(0, 0), (240, 0), (240, 270), (0, 270)], [(240, 0), (480, 0), (480, 270), (240, 270)]
aire = lambda dr, R: sum(lc.aire(px(dr, i)) for i in R); photo = lambda: lt.empreinte(d())
pris = lambda: [i for i, s in enumerate(d().strokes) if s.select]

# un trait et un aplat, coupés en deux
pose([[(100, 50), (380, 50)]]); pose([[(140, 100), (340, 100), (340, 200), (140, 200)]], plein=True); a = photo(); t = time.time()
p = zone(*droite); ok("entourer ne change rien au dessin", photo() == a and p is not None and len(d().strokes) == 2); ok("le cadre suit ce qui est pris", near(go(p.cadre), [(236, 200), (384, 200), (384, 46), (236, 46)], 1), go(p.cadre).round(1).tolist())
ok("rien dans la zone : rien de pris", zone((400, 210), (470, 210), (470, 260)) is None and lm.ici["prise"] is None); zone(*droite); ok("bouger", lm.fais(C, "BOUGER", x=50, y=20) == "")
s = d().strokes; T, A = [i for i in range(len(s)) if s[i].material_index == paint.LINE], [i for i in range(len(s)) if s[i].material_index == paint.FILL]; ok("un trait devient deux, un aplat aussi", (len(T), len(A)) == (2, 2), (T, A))
ok("le trait est coupé juste au bord", near(px(d(), T[0])[-1], (240, 50)) and near(px(d(), T[1]), [(290, 70), (430, 70)]), [px(d(), i).round(2).tolist() for i in T]); ok("l'aplat aussi, sans rien perdre", near(sorted(abs(lc.aire(px(d(), i))) for i in A), (10000, 10000), 3) and max(px(d(), A[0])[:, 0]) < 240.1 and near(px(d(), A[1]).min(0), (290, 120)), [px(d(), i).round(1).tolist() for i in A])
ok("l'épaisseur et la couleur se partagent à la coupe", near(s[T[0]].points[-1].radius, .03, .001) and near(s[T[1]].points[0].radius, .03, .001) and near(s[T[1]].points[0].vertex_color[0], .5, .01), s[T[1]].points[0].radius); ok("chaque morceau d'aplat a son numéro", s[A[0]].fill_id != s[A[1]].fill_id); ok("les morceaux pris restent choisis", sorted(pris()) == sorted([T[1], A[1]]) and near(lm.tenue(C).cadre, tp.plane(o, sc)[1](np.array([(286, 220), (434, 220), (434, 66), (286, 66)])), .05), pris())
lm.fais(C, "BOUGER", x=-50, y=-20); ok("remis en place : le même dessin", near(px(d(), T[1])[0], (240, 50)) and near(px(d(), A[1]).min(0), (240, 100)))
n = photo(); lm.fais(C, "BOUGER", angle=np.pi / 2); P = px(d(), T[1]); ok("tourner d'un quart, à l'heure", near(P[1] - P[0], (0, 140), .1), P.tolist()); lm.fais(C, "BOUGER", angle=-np.pi / 2); r = s[T[1]].points[0].radius; lm.fais(C, "BOUGER", scale=(2, 2)); P = px(d(), T[1]); ok("agrandir deux fois, l'épaisseur avec", near(np.ptp(P[:, 0]), 280, .2) and near(d().strokes[T[1]].points[0].radius, 2 * r, .001)); W.ak_lasso_epais = False; lm.fais(C, "BOUGER", scale=(.5, .5)); ok("ou sans l'épaisseur", near(d().strokes[T[1]].points[0].radius, 2 * r, .001)); W.ak_lasso_epais = True
lm.fais(C, "MIROIR_H"); P = px(d(), T[1]); ok("retourner", P[0][0] > P[1][0] and near(P[:, 0].min(), 240, .3), P.tolist())

# un trait fermé, un trou, une courbe de Bézier
vide(); pose([[(140, 100), (340, 100), (340, 200), (140, 200)]], ferme=True); zone(*droite); lm.fais(C, "BOUGER", x=1); ok("un trait fermé s'ouvre là où il est coupé", len(d().strokes) == 2 and not any(q.cyclic for q in d().strokes) and all(len(q.points) == 4 for q in d().strokes), [len(q.points) for q in d().strokes])
vide(); pose([[(100, 60), (380, 60), (380, 220), (100, 220)], [(180, 100), (180, 180), (300, 180), (300, 100)]], plein=True); zone(*droite); lm.fais(C, "BOUGER", x=30); ok("un aplat à trou, coupé en travers du trou", len(d().strokes) == 2 and near(sorted(abs(lc.aire(px(d(), i))) for i in (0, 1)), (17600, 17600), 5), [lc.aire(px(d(), i)) for i in range(len(d().strokes))])
vide(); pose([[(100, 60), (380, 60), (380, 220), (100, 220)], [(180, 100), (180, 180), (300, 180), (300, 100)]], plein=True); zone((160, 80), (320, 80), (320, 200), (160, 200)); lm.fais(C, "EFFACER"); ok("effacer autour du trou l'agrandit", len(d().strokes) == 2 and near(sorted(abs(lc.aire(px(d(), i))) for i in (0, 1)), (19200, 44800), 5) and len({q.fill_id for q in d().strokes}) == 1)
vide(); i = pose([[(100, 100), (240, 200), (380, 100)]])[0]; d().set_types(type="BEZIER", indices=[i])
zone(*droite); lm.fais(C, "BOUGER"); ok("une courbe de Bézier se coupe aussi", len(d().strokes) == 2 and near(px(d(), 1)[0][0], 240, .2), len(d().strokes))
vide(); i = pose([[(100, 50), (380, 50)]]); zone((0, 0), (480, 0), (480, 270), (0, 270)); lm.fais(C, "BOUGER", y=30); ok("pris en entier : il reste entier", len(d().strokes) == 1 and near(px(d(), 0), [(100, 80), (380, 80)]))

# ajouter, choisir quoi prendre
vide(); pose([[(100, 50), (380, 50)]]); zone((90, 40), (150, 40), (150, 60), (90, 60)); zone((300, 40), (390, 40), (390, 60), (300, 60), plus=True); lm.fais(C, "EFFACER"); ok("deux zones prises, le milieu reste", len(d().strokes) == 1 and near(px(d(), 0), [(150, 50), (300, 50)]), px(d(), 0).tolist())
vide(); pose([[(100, 150), (380, 150)]]); pose([[(140, 100), (340, 100), (340, 200), (140, 200)]], plein=True)
for quoi, f in (("TRAITS", paint.LINE), ("APLATS", paint.FILL)): W.ak_lasso_quoi = quoi; p = zone(*droite); lm.fais(C, "BOUGER"); ok(f"seulement : {quoi.lower()}", pris() and all(d().strokes[i].material_index == f for i in pris()), pris())
W.ak_lasso_quoi = "TOUT"

# copier, coller, ordre, couleurs
vide(); pose([[(100, 50), (380, 50)]]); zone(*droite); a = photo(); lm.fais(C, "COPIER"); ok("copier ne coupe pas l'original", photo() == a); lm.fais(C, "COLLER"); ok("coller à la même place", len(d().strokes) == 2 and near(px(d(), 1), [(240, 50), (380, 50)]) and pris() == [1])
sc.frame_set(5); anim2d.blank(o, 5); ok("sur un autre dessin, plus rien n'est pris", lm.tenue(C) is None); lm.fais(C, "COLLER"); ok("coller sur une autre image", len(d().strokes) == 1 and near(px(d(), 0), [(240, 50), (380, 50)]) and lm.tenue(C) is not None); sc.frame_set(1); ok("le premier dessin n'a pas bougé", len(d().strokes) == 2)
b = paint.new_layer(C, "Petit"); b.scale, b.location.x = (.5, .5, .5), .7; C.view_layer.update(); C.view_layer.objects.active = b; lm.fais(C, "COLLER"); e = bucket.shown(b.data.layers[0], 1); ok("coller sur un calque plus petit : même place, même épaisseur", near(tp.plane(b, sc)[0](tp.lieux(e, 0)), [(240, 50), (380, 50)], .05) and near(e.strokes[0].points[-1].radius, .08, .002)); C.view_layer.objects.active = o
vide(); pose([[(100, 50), (380, 50)]]); pose([[(100, 90), (380, 90)]]); zone(*[(x, min(y, 60)) for x, y in droite]); lm.fais(C, "DEVANT"); ok("mettre devant", pris() == [2] and near(px(d(), 2)[0], (240, 50))); lm.fais(C, "DERRIERE"); ok("mettre derrière", pris() == [0] and near(px(d(), 0)[0], (240, 50)))
from bl_ext.user_default.nemo_kit import peinture as pe, couleurs_dessin as cd
import bpy; bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); pe.write(C, cd.LINE, (.9, .2, .1)); bpy.ops.object.mode_set(mode="OBJECT"); lm.fais(C, "CONTOUR"); ok("donner la couleur de contour", near(d().strokes[0].points[0].vertex_color[:3], cd.read(C, cd.LINE), .01) and d().strokes[1].points[0].vertex_color[0] < .6, tuple(d().strokes[0].points[0].vertex_color))
n = len(d().strokes); lm.fais(C, "DUPLIQUER", x=0, y=40); ok("dupliquer, décalé", len(d().strokes) == n + 1 and near(px(d(), n)[0], (252, 90), .1), px(d(), n).tolist())
before = {x.name for x in sc.objects}; anim2d.blank(o, 9); lm.fais(C, "CALQUE"); q = next(x for x in sc.objects if x.name not in before); e = bucket.shown(q.data.layers[0], 1); ok("sur un nouveau calque, le temps de ce dessin", len(d().strokes) == n and len(e.strokes) == 1 and anim2d.keys(q) == {0: "FULL", 5: "EMPTY"}, anim2d.keys(q)); C.view_layer.objects.active = o

# le pot
vide(); pose([[(140, 100), (340, 100), (340, 200), (140, 200)]], ferme=True); fait, mot = bucket.pour(C, o, tuple(home(np.array([[240., 150.]]))[0])); ok("un aplat du pot", fait and len(bucket.groups(d())) == 1, mot); zone((0, 0), (480, 0), (480, 270), (0, 270)); lm.fais(C, "BOUGER", x=60); ok("pris avec son trait, le pot le connaît toujours", len(bucket.groups(d())) == 1 and near(bucket.look_of(d(), next(iter(bucket.groups(d()).values()))[0])[bucket.SEED][0], home(np.array([[300., 150.]]))[0][0], .3)); P = [px(d(), i) for i in range(len(d().strokes))]; bucket.refresh(C, o, 1); ok("et ne le change pas", len(P) == len(d().strokes) and all(near(a.min(0), px(d(), i).min(0), 1) and near(a.max(0), px(d(), i).max(0), 1) for i, a in enumerate(P)))
zone(*droite); lm.fais(C, "BOUGER", y=40); P = [px(d(), i) for i in range(len(d().strokes))]; bucket.refresh(C, o, 1); ok("coupé, il garde sa forme pour toujours", not bucket.groups(d()) and all(near(a, px(d(), i)) for i, a in enumerate(P))); at = tuple(home(np.array([[280., 185.]]))[0]); sc.tool_settings.gpencil_paint.brush.color = b = (.1, .8, .3); fait, mot = bucket.pour(C, o, at); ok("le pot repeint un morceau coupé", fait and sum(near(q.fill_color[:3], b[:3]) for q in d().strokes if q.material_index == paint.FILL) == 1, (fait, mot, b[:3], [tuple(q.fill_color) for q in d().strokes if q.material_index == paint.FILL], [px(d(), i).round().tolist()[:6] for i in range(len(d().strokes))]))

# trait et remplissage liés ; calque de couleur ; intermédiaire
vide(); i, j = pose([[(140, 100), (340, 100), (340, 200), (140, 200)]], plein=True) + pose([[(140, 100), (340, 100), (340, 200), (140, 200)]], ferme=True); [tr._note(d(), tr.LIEN, r, 3) for r in (i, j)]; tr.recale(d()); zone(*droite); lm.fais(C, "BOUGER", x=30); ok("coupés, trait et remplissage ne se suivent plus", not tr.paires(d()) and not tr.suit(d()))
vide(); [pose([[(140, 100), (340, 100), (340, 200), (140, 200)]], plein=q, ferme=True) for q in (True, False)]; [tr._note(d(), tr.LIEN, r, 3) for r in (0, 1)]; tr.recale(d()); zone((0, 0), (480, 0), (480, 270), (0, 270)); lm.fais(C, "BOUGER", angle=.5); ok("pris ensemble, ils restent liés et en place", len(tr.paires(d())) == 1 and not tr.suit(d())); lm.fais(C, "DUPLIQUER"); ok("la copie a son lien à elle", len(tr.paires(d())) == 2)
vide(); pose([[(100, 50), (380, 50)]]); c = couleur.create(C, o); e = c.data.layers[0].frames.new(1).drawing if bucket.shown(c.data.layers[0], 1) is None else bucket.shown(c.data.layers[0], 1); n = len(e.strokes); e.add_strokes([4]); e.set_types(type="POLY", indices=[n]); z = e.strokes[n]; z.cyclic, z.material_index, z.fill_id, z.fill_color, z.fill_opacity = True, paint.FILL, 1, (1, 0, 0, 1), 1; H = home(np.array([(140, 20), (340, 20), (340, 80), (140, 80)], float))
for q, xy in zip(z.points, H): q.position = (*xy, 0)
e.tag_positions_changed(); C.view_layer.update(); zone(*droite); lm.fais(C, "BOUGER", x=40); e = bucket.shown(c.data.layers[0], 1); ok("le calque de couleur est coupé avec son trait", len(d().strokes) == 2 and len(e.strokes) == n + 2 and near(px(d(), 1)[0][0], 280) and near(min(px(e, n + 1)[:, 0]), 280, .1), (len(d().strokes), len(e.strokes)))
ok("dessin changé entre-temps : on le dit, et rien ne casse", (zone(*droite), d().remove_strokes(indices=[0]), lm.fais(C, "EFFACER"))[2] != "" and len(d().strokes) == 1)

# les commandes, à la souris comme au terminal
vide(); pose([[(100, 50), (380, 50)]]); r = bpy.ops.nemo_kit.lasso_zone(points="240,0 480,0 480,270 240,270"); ok("une zone donnée par ses points", r == {"FINISHED"}); r = bpy.ops.nemo_kit.lasso_fait(do="BOUGER", x=10, y=5, angle=0, scale=100); ok("agir par commande", r == {"FINISHED"} and near(px(d(), 1)[0], (250, 55))); ok("une zone mal écrite est refusée", bpy.ops.nemo_kit.lasso_zone(points="12 a,b") == {"CANCELLED"})
vide(); g = np.random.default_rng(1); pose([np.cumsum(g.normal(size=(200, 2)) * 4, 0) + (240, 135) for _ in range(300)]); t = time.time(); zone(*[(240 + 80 * np.cos(q), 135 + 80 * np.sin(q)) for q in np.linspace(0, 6.2, 200)]); t1 = time.time() - t; lm.fais(C, "BOUGER", x=5); t2 = time.time() - t - t1; ok("60 000 points restent sous la main", t1 < 1.5 and t2 < 1.5, (round(t1, 2), round(t2, 2)))
print("FIN")
