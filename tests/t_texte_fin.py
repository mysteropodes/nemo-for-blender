"""Sans fenêtre : l'écart entre deux lettres, exposant, indice, petites majuscules, retraits de paragraphe. Mesuré sur les vraies lettres, et sur l'image"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from expose_commun import *
from bl_ext.user_default.nemo_kit import lettres, lettres_fines as lf, paragraphes, text_range, explode, formes_coupe
X = bpy.ops.nemo_kit
def texte(body, w=0.0, align="LEFT"):
    s = neuve("T", 640, 360); bpy.ops.nemo_kit.add_layer(kind="TEXT"); o = C.object; o.name = "Mots"; d = o.data; d.body, d.size, d.align_x = body, .6, align; d.text_boxes[0].width = w; tri(); T.pick(C, [o]); return o
def mesure(o):
    """{rang: (x min, y min, x max, y max)} des lettres dessinées"""
    C.view_layer.update(); g = o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry(); me = g.mesh; n = len(me.vertices); v = np.empty(n * 3, "f4"); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); r = np.empty(n, "i4"); me.attributes["ak_l0"].data.foreach_get("value", r)
    return {int(k): (*v[r == k][:, :2].min(0), *v[r == k][:, :2].max(0)) for k in np.unique(r)}
def brut(o):
    """Le même texte, dont chaque lettre est marquée sans que rien ne bouge"""
    lettres.replace(o, [(None, 100.0, None, (0.0, 0.0, 0)), (None, 100.01, None, (0.0, 0.0, 0))], [2] + [0] * (len(o.data.body) - 1)); lettres.replace(o, [], [0] * len(o.data.body))
    X.letters_gap(first=1, gap=.02); return mesure(o)
pres = lambda a, b, e=2e-3: abs(a - b) < e
def paires():
    o = texte("AVA TA\nVA"); a = brut(o); X.letters_gap(first=2, gap=-200); b = mesure(o); ok("la suite de la ligne se rapproche", all(pres(b[i][0] - a[i][0], -.12) for i in (2, 4, 5)) and all(pres(b[i][0], a[i][0]) for i in (0, 1, 7, 8)), {i: round(float(b[i][0] - a[i][0]), 4) for i in a})
    X.letters_gap(first=6, gap=500); c = mesure(o); ok("après la dernière lettre d'une ligne : rien", all(pres(c[i][0], b[i][0]) for i in b)); o.data.align_x = "CENTER"; tri(); lettres.dress(o, [5], gap=0); tri(); c = mesure(o); L = [c[i] for i in (0, 1, 2, 4, 5)]; ok("centré : la ligne reste au milieu", pres(L[0][0] + L[-1][2], a[7][0] * 0 + (c[7][0] + c[8][2]), .06), (L[0][0] + L[-1][2], c[7][0] + c[8][2]))
    o.data.body = "xAVA TA\nVA"; tri(); ok("retapé : l'écart suit sa lettre", lettres.styles(o)[lettres.marks(o)[2] - 1][3][1] == -200, lettres.marks(o)); w = C.window_manager; w.ak_paire = 2; ok("le champ lit la paire", w.ak_ecart == -200, w.ak_ecart); w.ak_ecart = 0; ok("remis à zéro", w.ak_ecart == 0); X.letters_pair(step=1); ok("paire suivante", w.ak_paire == 5, w.ak_paire)
def hauteur():
    o = texte("m2 H2O"); a = brut(o); X.letters_fine(do="SUP", first=2); X.letters_fine(do="SUB", first=5); b = mesure(o); h = lambda m, i: m[i][3] - m[i][1]
    ok("exposant : 58,3 % de la taille, un tiers plus haut", pres(h(b, 1) / h(a, 1), .583, .01) and pres(b[1][1] - a[1][1], .333 * .6, .004), (h(b, 1) / h(a, 1), b[1][1] - a[1][1])); ok("indice : sous la ligne", pres(h(b, 4) / h(a, 4), .583, .01) and b[4][1] < a[4][1] - .03, b[4][1] - a[4][1]); ok("les autres sur leur ligne", all(pres(b[i][1], a[i][1]) for i in (0, 3, 5)))
    X.letters_fine(do="SUP", first=2); ok("un second clic l'enlève", pres(h(mesure(o), 1), h(a, 1))); X.letters_fine(do="SUP", first=2)
    P = formes_coupe.cut(C, o, "LINE"); ok("coupé en lignes : toujours une seule", len(P) == 1, [p[0] for p in P]); P = formes_coupe.cut(C, o, "WORD"); ok("en mots : deux", [p[0] for p in P] == ["m2", "H2O"], [p[0] for p in P]); a = px("fin_a", 1); n = explode.text(C, o, "LETTER", True, "Morceaux"); o.ak_visible = False; d = ecart_(px("fin_b", 1), a); ok("en formes : même image", d[1] < 60, d)
def ecart_(a, b): d = np.abs(a - b).max(axis=2); return int(d.max()), int((d > 60).sum())
def majuscules():
    o = texte("Nemo Kit ß"); n = texte("NEMO KIT ß"); lettres.dress(n, [1, 2, 3, 6, 7], size=75); fx.rebuild(n); b = mesure(n); va(o.users_scene[0]); T.pick(C, [o]); X.letters_fine(do="CAPS"); a = mesure(o); ok("les minuscules : des majuscules à 75 %", a.keys() == b.keys() and all(pres(a[i][j], b[i][j]) for i in a for j in range(4)), (a.get(1), b.get(1))); ok("les mots ne changent pas", o.data.body == "Nemo Kit ß")
    va(o.users_scene[0]); P = os.path.join(OUT, "caps.blend"); v = px("caps", 3); bpy.ops.wm.save_as_mainfile(filepath=P); bpy.ops.wm.open_mainfile(filepath=P); d = ecart(px("caps2", 3), v); ok("rouvert : même image", d[1] == 0, d)
def retraits():
    long_ = "Un texte assez long pour tenir sur plusieurs lignes dans son cadre\nUn autre paragraphe qui se coupe aussi en deux"
    o = texte(long_, 3.0); o.data.size, o.data.align_y = .3, "TOP_BASELINE"; tri(); a = brut(o); lettres.replace(o, [], [0] * len(long_)); fx.rebuild(o); j = long_.index("\n") + 1
    X.paragraph(first=50); b = mesure(o); ok("première ligne : 50 px, dans les deux paragraphes", pres(b[0][0] - a[0][0], .5) and pres(b[j][0] - a[j][0], .5), (b[0][0] - a[0][0], b[j][0] - a[j][0])); ok("mêmes lettres, mêmes numéros", a.keys() == b.keys()); ok("rien ne dépasse du cadre", max(q[2] for q in b.values()) <= a[0][0] + 3.02, max(q[2] for q in b.values()) - a[0][0])
    X.paragraph(first=-30); b = mesure(o); ok("au-dessous de zéro : elle dépasse à gauche", pres(b[0][0] - a[0][0], -.3) and pres(b[j][0] - a[j][0], -.3))
    X.paragraph(left=40, right=60); b = mesure(o); ok("les deux bords", pres(b[0][0] - a[0][0], .4) and max(q[2] for q in b.values()) <= a[0][0] + 2.42, max(q[2] for q in b.values()) - a[0][0]); X.paragraph(before=25); b = mesure(o); ok("entre les paragraphes", pres(b[0][1], a[0][1]) and pres(b[j][1] - a[j][1], -.25), b[j][1] - a[j][1]); o.data.align_y = "CENTER"; tri(); c = mesure(o); X.paragraph(); lettres.dress(o, [0], gap=.02); fx.rebuild(o); e = mesure(o); ok("au milieu du cadre : il y reste", pres(c[0][1] - e[0][1], .125) and pres(c[j][1] - e[j][1], -.125), (c[0][1] - e[0][1], c[j][1] - e[j][1])); lettres.replace(o, [], [0] * len(long_))
    X.paragraph(); ok("tout à zéro : le texte ordinaire revient", text_range.FIRST not in o.modifiers and not [k for k in o.keys() if k.startswith("ak_par")], [m.name for m in o.modifiers])
    o.data.align_x = "JUSTIFY"; tri(); X.paragraph(first=.001 + 1e-3); a = mesure(o); X.paragraph(first=60); b = mesure(o); R = max(q[2] for q in a.values()); k = [i for i in b if b[i][1] > b[0][1] - .15]; ok("justifié : la première ligne va toujours au bord droit", pres(b[0][0] - a[0][0], .6, .01) and pres(max(b[i][2] for i in k), R, .03), (b[0][0] - a[0][0], max(b[i][2] for i in k), R))
    X.paragraph(first=60, before=20); T.pick(C, [o]); i = fx.add(C, o, "texte"); o[f"fx{i}_t_y"] = 40.0; o.update_tag(); tri(); c = mesure(o); ok("avec un animateur", c.keys() == a.keys() and pres(c[0][0], b[0][0], .02), (c[0], b[0])); bpy.ops.nemo_kit.letters_fine(do="SUP", first=4, last=8); d = mesure(o); ok("et des exposants", d.keys() == a.keys()); s = C.scene; h = neuve("Haut", 640, 360); k = cl.place(C, s); tri(); va(s); v = px("par", 5); va(h); d = ecart_(px("par2", 5), v); ok("posée dans une autre compo : pareil", d[1] == 0, d)
lance(globals(), (paires, hauteur, majuscules, retraits))
