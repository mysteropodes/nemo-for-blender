"""Les animations de texte composées : cachées au départ, le texte d'origine à la fin, l'inverse en disparition. Mesuré sur les lettres, sans rendu"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import fx, fx_pile, reperes, text_prets as tp, text_range as tr, text_recettes as R
compo(960, 540); C, T = bpy.context, reperes.T()
def neuf(body="MOTION"):
    for o in [o for o in sc.objects if o.type == "FONT"]: bpy.data.objects.remove(o)
    sc.frame_set(1); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = body; o.data.size = 1; C.view_layer.update(); return o
def lettres(o, f):
    """Une ligne par lettre : milieu x et y, hauteur, opacité, part de couleur, largeur"""
    sc.frame_set(f); C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); me = e.to_mesh(); lu = lambda n: np.array([d.value for d in me.attributes[n].data]); co = np.array([v.co[:2] for v in me.vertices]); w, op, te = lu("ak_l0"), lu("ak_lettre"), np.array([d.color[3] for d in me.attributes["ak_lcoul"].data]); out = []
    for i in sorted(set(w)): q = co[w == i]; lo, hi = q.min(0), q.max(0); out.append([*(lo + hi) / 2, hi[1] - lo[1], op[w == i].mean(), te[w == i].mean(), hi[0] - lo[0]])
    e.to_mesh_clear(); return np.array(out)
def pose(style, by="0", out="IN", body="MOTION"):
    o = neuf(body); assert bpy.ops.nemo_kit.animate_text(style=style, by=by, out=out) == {"FINISHED"}; K = [k.co.x for fc in T.curves_of(o) for k in fc.keyframe_points]
    for i, kind, _on in list(fx_pile.stack(o)):
        if kind == "blur": V = [k.co.y for k in T.curves_for(o, fx_pile.path(i, "rayon"))[0].keyframe_points]; ok(f"{style} {out} : le flou s'en va, ou vient", (V[0] > 40 and V[-1] == 0) == (out == "IN") and (V[-1] > 40 and V[0] == 0) == (out == "OUT"), V); bpy.ops.nemo_kit.fx_edit(do="TOGGLE", i=i)      # le flou passe sur tout le mot d'un bloc : sans lui, on relit les lettres
        if kind == "frappe": bpy.ops.nemo_kit.fx_edit(do="TOGGLE", i=i)      # le curseur est une lettre de plus : voir t_curseur_frappe
    return o, round(max(K, default=50))
def vu(L): return float((L[:, 3] * (L[:, 2] > .02)).max())
o = neuf(); bpy.ops.nemo_kit.animator(do="NEW", key="t_y"); NU = lettres(o, 1); egal = lambda L, t=.004: L.shape == NU.shape and np.abs(L - NU).max() < t
ok("chaque recette a son bouton, son rayon et un nom à elle", set(R.RECIPES) <= set(tp.PRESETS) and sorted(k for _g, L in tp.GROUPS for k in L) == sorted(tp.PRESETS) and len({v[0] for v in tp.PRESETS.values()}) == len(tp.PRESETS))
for k, (nom, rayon, _d, pistes) in R.RECIPES.items():
    o, fin = pose(k); n = len(fx_pile.stack(o)); a, z = lettres(o, 1), lettres(o, fin); M = [lettres(o, f) for f in range(2, fin, 3)]; bouge = max(np.abs(m - NU).max() for m in M)
    if rayon == R.LOOP: ok("%s : bouge sans fin" % k, n == len(pistes) and bouge > .1 and np.abs(lettres(o, 60) - lettres(o, 70)).max() > .02, bouge); continue
    ok("%s : finit sur le texte d'origine" % k, n == len(pistes) and bouge > .1 and (egal(z) if k != "KARAOKE" else z[:, 4].min() > .99 and egal(z * (1, 1, 1, 1, 0, 1))), (bouge, np.abs(z - NU).max()))
    if rayon in R.ACTS: continue
    ok("%s : cachée au départ" % k, vu(a) < .03, vu(a)); o, fin = pose(k, out="OUT"); a, z = lettres(o, 1), lettres(o, fin); ok("%s : part du texte et disparaît" % k, egal(a) and vu(z) < .03, (np.abs(a - NU).max(), vu(z)))
# les rebonds dépassent leur place, puis y reviennent
o, fin = pose("SPRING"); Y = [lettres(o, f)[0, 1] - NU[0, 1] for f in range(1, fin + 1)]; ok("ressort : vient d'en bas, dépasse, repasse dessous", min(Y) < -1 and max(Y) > .2 and min(Y[Y.index(max(Y)):]) < -.05, (min(Y), max(Y)))
o, fin = pose("BOUNCE"); Y = [lettres(o, f)[0, 1] - NU[0, 1] for f in range(1, fin + 1)]; ok("rebond : ne passe jamais sous sa ligne", min(Y) > -.005 and max(Y) > 2, (min(Y), max(Y)))
o, fin = pose("ELASTIC"); H = [lettres(o, f)[0, 2] / NU[0, 2] for f in range(1, fin + 1)]; ok("élastique : dépasse sa taille puis se tasse", max(H) > 1.2 and min(H[H.index(max(H)):]) < .95, max(H))
# l'ordre : le centre d'abord, les bords d'abord, la première lettre d'abord dans les deux sens
for k, w in (("CENTER", True), ("EDGES", False)): o, fin = pose(k); L = lettres(o, 1 + (fin - 1) // 2)[:, 3]; ok(k + " : dans le bon ordre", (L[2] + L[3] > L[0] + L[5] + 1) == w and abs(L[2] + L[3] - L[0] - L[5]) > 1, L.round(2))
for s, sens in (("IN", 1), ("OUT", -1)): o, fin = pose("ZOOM", out=s); L = lettres(o, 1 + round((fin - 1) * .55))[:, 3]; ok("première lettre d'abord : " + s, sens * (L[0] - L[5]) > .8, L.round(2))
# mots, une seule lettre, texte retapé, plus de place
o, fin = pose("SPRING", by="1", body="UN DEUX"); L = lettres(o, 1 + round(fin * .3)); ok("mot par mot : les lettres d'un mot ensemble", abs(L[0, 1] - L[1, 1]) < .01 and abs(L[0, 1] - L[-1, 1]) > .1, L[:, 1].round(2))
for k in ("BOUNCE", "CENTER", "GATHER"): o, fin = pose(k, body="A"); a, z = lettres(o, 1), lettres(o, fin); ok("une seule lettre : " + k, vu(a) < .2 and z[0, 3] > .99, (vu(a), z[0, 3]))
o, fin = pose("ELASTIC"); o.data.body = "UN AUTRE TITRE"; C.view_layer.update(); L = lettres(o, fin); ok("retapé : l'animation suit", len(L) == 14 - 2 and L[:, 3].min() > .99, len(L))
o = neuf(); [fx.add(C, o, "slider") for _ in range(fx.SLOTS - 2)]; ok("pas assez de places : rien n'est posé à moitié", tp.animate(C, o, "BOUNCE") is None and len(fx_pile.stack(o)) == fx.SLOTS - 2)
o, _f = pose("LOOPWAVE"); ok("la vague boucle par un modificateur natif", any(m.type == "CYCLES" for fc in T.curves_of(o) for m in fc.modifiers))
