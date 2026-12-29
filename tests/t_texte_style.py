"""Copier le style d'un texte, le coller sur d'autres : les mots, la place et l'animation restent. Et la recherche des changements de plan, sur des images fabriquées"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import coupe_plans, fx, fx_pile, lettres, reperes, teintes, text_prets, texte_style as S
compo(960, 540); C, N, T = bpy.context, bpy.ops.nemo_kit, reperes.T()
def texte(t, c): N.add_layer(kind="TEXT", color=c); o = C.object; o.data.body = t; return o
f = bpy.data.fonts.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts", "DejaVuSansMono.woff2")); S._garde.clear()
a, b, c = texte("Modèle", (1, .2, .1)), texte("Autre", (1, 1, 1)), texte("Encore", (0, 0, 1)); a.data.font = f; a.data.size, a.data.space_character, a.data.space_line = 1.7, 1.3, .8; i = fx.add(C, a, "stroke"); fx.set_param(a, i, next(q for q in fx.FX["stroke"][3] if q[0] == "largeur"), 21.0); fx.rebuild(a)
T.pick(C, [b]); ok("rien de copié : rien ne change", N.texte_style(do="PASTE") == {"CANCELLED"} and b.data.font != f)
text_prets.animate(C, b, "UP"); b.location.x = 2; b.data.align_x = "RIGHT"; lettres.dress(b, [1], color=(0, 1, 0)); fx.rebuild(b); T.pick(C, [a]); ok("copié", N.texte_style(do="COPY") == {"FINISHED"}); T.pick(C, [b, c]); ok("collé", N.texte_style(do="PASTE") == {"FINISHED"})
for o in (b, c): ok(f"{o.data.body} : police, taille, espacements, couleur", o.data.font == f and abs(o.data.size - 1.7) < 1e-5 and abs(o.data.space_character - 1.3) < 1e-5 and abs(o.data.space_line - .8) < 1e-5 and teintes.close(teintes.get(o, "fond"), teintes.get(a, "fond"))); k = S.contour(o); ok(f"{o.data.body} : le contour aussi", k and o[fx.prop(k, "largeur")] == 21)
ok("les mots, la place, l'alignement et l'animation restent", b.data.body == "Autre" and b.location.x == 2 and b.data.align_x == "RIGHT" and any(k == "texte" for _i, k, _o in fx_pile.stack(b)) and T.curves_of(b)); ok("les lettres habillées prennent le nouveau style", not lettres.on(b)); ok("le modèle n'a pas bougé", a.data.body == "Modèle" and a.data.size == b.data.size)
d = texte("Nu", (1, 1, 1)); T.pick(C, [d]); N.texte_style(do="COPY"); T.pick(C, [c]); N.texte_style(do="PASTE"); ok("un modèle sans contour l'enlève", S.contour(c) is None and c.data.font == d.data.font)
# changements de plan
g = np.random.default_rng(5); plan = lambda: np.kron(g.uniform(0, 255, (9, 16, 3)), np.ones((12, 12, 1))).astype(np.float32); A, B, D = plan(), plan(), plan(); V = [np.roll(A, 2 * i, 1) for i in range(6)] + [np.roll(B, i, 0) for i in range(5)] + [D] * 4
def coupes(V, L):
    q = coupe_plans.cherche(lambda n: V[n], L); vus = []
    while True:
        try: vus.append(next(q))
        except StopIteration as e: return e.value, vus
r, vus = coupes(V, list(range(15))); ok("deux changements, à la bonne image", r == [6, 11], r); ok("l'avancement va jusqu'au bout", vus == sorted(vus) and vus[-1] == 1); r, _v = coupes(V, [i // 2 for i in range(30)]); ok("vidéo ralentie : à la première image du nouveau plan", r == [12, 22], r)
r, _v = coupes([A * (1 - i / 9) + B * (i / 9) for i in range(10)], list(range(10))); ok("un fondu ne se coupe pas", r == [], r); r, _v = coupes([A * (1 - i / 9) for i in range(10)], list(range(10))); ok("un fondu au noir non plus", r == [], r); r, _v = coupes([A * (i / 9) for i in range(10)], list(range(10))); ok("ni une ouverture au noir", r == [], r)
r, _v = coupes([A] * 5 + [A * 0] * 5 + [B] * 5, list(range(15))); ok("une vraie coupe vers le noir, puis hors du noir, se coupe", r == [5, 10], r)
