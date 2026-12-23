"""Pastilles Fond et Contour : ce qu'elles montrent de la sélection, ce qu'elles changent, l'échange, « aucune », les clés, et rien de choisi"""
import bpy, os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
from bl_ext.user_default.nemo_kit import couleurs, fond_contour as fc, layers, peinture as P, teintes, tools, units
C = bpy.context; W = C.window_manager; T = units.T(); F, L = P.FILL, P.LINE
def calque(k, **m): bpy.ops.nemo_kit.add_layer(kind=k, **m); return C.object
def choisir(*Q):
    for o in C.scene.objects: o.select_set(False)
    for o in Q: o.select_set(True)
    if Q: C.view_layer.objects.active = Q[0]
def pres(a, b): return a is not None and b is not None and teintes.close(a, b)
R_, V, B, N = (1, 0, 0), (0, 1, 0), (0, 0, 1), (.8, .8, .8)
compo(); a = calque("RECT", color=R_); b = calque("TEXT", color=V); s = calque("SOLID", color=B); n = calque("NULL")
choisir(a); q = P.read(C, F); ok("montre le fond de la forme", pres(q.color, R_) and not q.mixed and q.layers == 1, q); ok("pas de contour : aucune", P.read(C, L).color is None)
choisir(b, a); q = P.read(C, F); ok("couleurs différentes : le calque pris en dernier, et la marque", pres(q.color, V) and q.mixed and q.layers == 2, q)
print("peints", P.write(C, F, B)); ok("une couleur va à toute la sélection", all(pres(P.color(o, F), B) for o in (a, b)) and not P.read(C, F).mixed)
P.write(C, L, R_); ok("le contour s'allume sur les deux", all(pres(P.color(o, L), R_) for o in (a, b)))
P.widen(C, 14); ok("épaisseur sur les deux", all(fc.value(o, "largeur") == 14 for o in (a, b)) and P.width(C) == 14)
P.swap(C); ok("échange", all(pres(P.color(o, F), R_) and pres(P.color(o, L), B) for o in (a, b)), [(P.color(o, F), P.color(o, L)) for o in (a, b)])
P.write(C, F, None); ok("fond : aucune", all(P.color(o, F) is None and pres(P.color(o, L), B) for o in (a, b)))
P.swap(C); ok("échange avec « aucune » : le contour devient le fond", all(pres(P.color(o, F), B) and P.color(o, L) is None for o in (a, b)), [(P.color(o, F), P.color(o, L)) for o in (a, b)])
P.swap(C); ok("et retour", all(P.color(o, F) is None and pres(P.color(o, L), B) for o in (a, b)))
P.write(C, L, None); ok("ni fond ni contour : le fond revient, le calque ne disparaît pas", all(P.color(o, F) is not None and P.color(o, L) is None for o in (a, b)))
choisir(s); ok("solide : un fond, pas de contour", pres(P.read(C, F).color, B) and P.read(C, L).color is None and P.read(C, L).layers == 0)
P.write(C, L, R_); P.write(C, F, V); ok("solide : seul le fond change", pres(P.color(s, F), V) and not fc.stroke(s)); P.write(C, F, None); ok("solide sans fond : refusé", pres(P.color(s, F), V))
choisir(s, a); P.write(C, F, R_); ok("solide et forme ensemble", pres(P.color(s, F), R_) and pres(P.color(a, F), R_))
# matière partagée : seul le calque choisi change
d = b.copy(); d.data = b.data.copy(); C.collection.objects.link(d); choisir(b); P.write(C, F, V); ok("copie : l'autre garde sa couleur", pres(P.color(b, F), V) and not pres(P.color(d, F), V), P.color(d, F))
# rien à peindre : les prochains
choisir(n); W.ak_new_fill, W.ak_new_color, W.ak_new_stroke, W.ak_new_line, W.ak_new_width = True, V, False, R_, 9
ok("un nul seul : couleurs des prochains", pres(P.read(C, F).color, V) and P.read(C, L).color is None); choisir(); P.write(C, F, B); P.write(C, L, R_); ok("rien de choisi : aucun calque ne change", pres(P.color(b, F), V) and pres(P.color(a, F), R_))
o = tools.new_shape(C, "STAR"); ok("la prochaine forme les prend", pres(P.color(o, F), B) and pres(P.color(o, L), R_) and fc.value(o, "largeur") == 9, (P.color(o, F), P.color(o, L)))
choisir(); o = calque("TEXT"); ok("le prochain texte aussi", pres(P.color(o, F), B) and pres(P.color(o, L), R_)); o = calque("TEXT", color=V); ok("une couleur demandée par un script reste", pres(P.color(o, F), V) and P.color(o, L) is None)
o = calque("SOLID"); ok("le prochain solide prend le fond", pres(P.color(o, F), B)); choisir(); P.write(C, F, None); o = calque("SOLID"); ok("fond « aucune » : un solide garde une couleur", P.color(o, F) is not None)
choisir(); P.write(C, L, None); ok("jamais les deux à « aucune »", P.read(C, F).color is not None or P.read(C, L).color is not None)
W.ak_new_fill, W.ak_new_color, W.ak_new_stroke = True, N, False
# clés
sc = C.scene; choisir(a); m = teintes.color_source(a); p = m.outputs[0].path_from_id("default_value"); sc.frame_set(1); P.write(C, F, B); ok("pas de chronomètre : pas de clé", not T.curves_of(m.id_data))
m.id_data.keyframe_insert(p, frame=1); sc.frame_set(20); P.write(C, F, V); K = sorted({k.co.x for c in T.curves_of(m.id_data) for k in c.keyframe_points}); sc.frame_set(1); x = P.color(a, F); sc.frame_set(20)
ok("fond animé : une clé à la tête de lecture", K == [1, 20] and pres(x, B) and pres(P.color(a, F), V), (K, x))
P.write(C, L, R_); q = units.T().curves_for; from bl_ext.user_default.nemo_kit import fx; h = fx.path(fc.stroke(a)[0], "couleur"); sc.frame_set(1); a.keyframe_insert(h, frame=1); sc.frame_set(20); P.write(C, L, B); ok("contour animé : une clé aussi", sorted({k.co.x for c in q(a, h) for k in c.keyframe_points}) == [1, 20])
# les réglages du sélecteur et du volet Caractère : la même donnée que Propriétés, sur toute la sélection
compo(); sc = C.scene; a = calque("TEXT", color=R_); b = calque("TEXT", color=V); choisir(a, b)
sc.ak_peint_fond = B; ok("fond des deux textes", all(pres(P.color(o, F), B) for o in (a, b)) and pres(sc.ak_peint_fond, B)); sc.ak_peint_contour_on = True; sc.ak_peint_contour = V; sc.ak_peint_largeur = 5
ok("contour et épaisseur : Propriétés montre pareil", all(o.ak_line_on and pres(o.ak_line_color, V) and o.ak_line_width == 5 for o in (a, b)), [(o.ak_line_on, tuple(o.ak_line_color)) for o in (a, b)])
a.ak_line_color = (*R_, 1); ok("changé dans Propriétés : le volet le montre", pres(sc.ak_peint_contour, R_) and P.read(C, L).mixed)
sc.ak_peint_contour_on = False; sc.ak_peint_contour_on = True; ok("éteindre puis rallumer : chacun garde sa couleur", pres(P.color(a, L), R_) and pres(P.color(b, L), V), (P.color(a, L), P.color(b, L)))
sc.ak_peint_fond_on = False; ok("fond éteint", not a.ak_fill_on and not b.ak_fill_on and not sc.ak_peint_fond_on); sc.ak_peint_fond_on = True; ok("fond rallumé : sa couleur", all(pres(P.color(o, F), B) for o in (a, b)))
sc.ak_peint_fond_hexa = "#3c78d8"; ok("six chiffres", couleurs.hexa(P.color(a, F)) == "3C78D8" and sc.ak_peint_fond_hexa == "#3C78D8", sc.ak_peint_fond_hexa)
for faux in ("", "bleu", "12", "3C78D", "#ZZZZZZ"): sc.ak_peint_fond_hexa = faux
ok("tapé de travers : rien ne change", couleurs.hexa(P.color(a, F)) == "3C78D8", couleurs.hexa(P.color(a, F))); sc.ak_peint_fond_hexa = "f00"; ok("trois chiffres", pres(P.color(b, F), R_))
# ce qui se voit au rendu
compo(); o = calque("SOLID", color=R_); choisir(o); P.write(C, F, couleurs.from_hex("3C78D8")); px = rendu("solide"); ok("au rendu : la couleur demandée", proche(px(240, 135)[:3], (60, 120, 216), 2), px(240, 135))
