"""Contour et remplissage d'un seul geste : le remplissage suit le contour, le pot le connaît, les copies ont le leur, un vieux projet ne change pas"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import types, numpy as np
from bl_ext.user_default.nemo_kit import anim2d, brosses as br, bucket, couleurs_dessin as cd, flybar_bulle as fbb, paint, peinture as pe, strokes2d as st, tools, trait_rempli as tr, traits_pose as tp
br.choix.name, br.choix.now, br.FILE = f"essai_brosses_{os.getpid()}.json", None, f"essai_mes_brosses_{os.getpid()}.json"
C, F, L = bpy.context, cd.FILL, cd.LINE; pres = lambda a, b, t=.002: np.allclose(a, b, atol=t); vu = lambda k: pe.read(C, k).color; nb = lambda: len(d.strokes); num = lambda i: int(d.attributes[tr.LIEN].data[i].value)
compo(480, 270, (1, 1, 1)); o = paint.new_layer(C); C.view_layer.objects.active = o; sc.ak_2d = True; q = sc.ak_flot; ok("au départ : le contour seul, comme avant", q.contour and not q.rempli and not st.held(q, "BRUSH"))
bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL"); tools.set_brush("gp_draw", "Pen"); p = sc.tool_settings.gpencil_paint; pe.write(C, L, (.1, .1, .8)); br.pick(br.PLAIN)
ok("le carré du fond est barré", vu(F) is None and vu(L) is not None, (vu(F), vu(L)))
pe.write(C, F, (.9, .5, .1)); ok("choisir un fond l'allume", q.rempli and pres(vu(F), (.9, .5, .1))); ok("le geste d'ici prend la main", st.held(q, "BRUSH") and st.held(q, "G_BOX") and not st.held(q, "G_LINE"))
pe.write(C, L, None); ok("contour barré : la forme seule", vu(L) is None and q.rempli and not q.contour); pe.write(C, F, None); ok("jamais les deux éteints", q.contour and not q.rempli, (q.contour, q.rempli)); q.contour = False; ok("ni par la case", q.rempli and not q.contour)
pe.write(C, L, (.1, .1, .8)); pe.write(C, F, None); pe.swap(C); ok("la double flèche échange aussi « aucun »", q.rempli and not q.contour and pres(vu(F), (.1, .1, .8)), (vu(F), vu(L))); pe.write(C, F, (.9, .5, .1)); pe.write(C, L, (.1, .1, .8))
d = bucket.shown(o.data.layers[0], 1); go, home = tp.plane(o, sc); a = np.linspace(0, 5.6, 60); area = types.SimpleNamespace(tag_redraw=lambda: None)
class G(st.Geste): pass
def trace(nom, dx=0, kind="BRUSH", stop=False, pas=60, r=70):
    """Un geste entier, sans souris : il commence, il s'écrit, il finit"""
    br.pick(nom); g = G(); g.kind, g.shade, g.brush, g.home, g.wide, g.r, g.k, g.fr, g.new = kind, False, p.brush, home, tp.PX, 5 / tp.PX, 1, 1, None
    g.look, g.rule, g.axes, g.closed, g.fini = br.start(p.brush), None, [], False, False; c = types.SimpleNamespace(scene=sc, object=o, area=area, window_manager=C.window_manager, view_layer=C.view_layer); g.n = nb(); g.remplit(c, d); vus = []
    if not g.look and not g.seul: d.add_strokes([1]); d.set_types(type="POLY", indices=[g.n])
    for k in range(3, pas + 1, 3): g.P = [np.array((200 + dx + r * np.cos(t), 135 + r * np.sin(t))) for t in a[:k]]; g.R, g.A, g.F, g.H = [g.r] * k, [1.0] * k, [1.0] * k, list(a[:k]); g.write(c); vus.append(nb())
    g.n0 = g.debut(); e = types.SimpleNamespace(type="ESC" if stop else "LEFTMOUSE", value="PRESS" if stop else "RELEASE"); g.modal(c, e); return g
for nom in (br.PLAIN, "Encre", "Crayon", "Crayon d'animation", "Pinceau rond", "Marqueur", *[n for n in br.every() if br.every()[n]["sorte"] in {"HAIRS", "DOTS"}][:3]):
    if nom != br.PLAIN and nom not in br.every(): continue
    n = nb(); g = trace(nom); f = d.strokes[n]; P = tr.points(d, n); ok(f"{nom} : un remplissage, puis son contour", nb() >= n + 2 and f.material_index == paint.FILL and all(s.material_index == paint.LINE for s in d.strokes[n + 1:]) and f.hide_stroke, nb() - n)
    ok(f"{nom} : la couleur du fond, la forme du geste", pres(tuple(f.fill_color)[:3], (.9, .5, .1)) and pres(np.ptp(go(np.c_[P, P[:, 0] * 0]), axis=0), (140, 140), 9), np.ptp(go(np.c_[P, P[:, 0] * 0]), axis=0)); ok(f"{nom} : reliés", len({num(i) for i in range(n, nb())}) == 1 and num(n))
    c0 = P.mean(0); [setattr(x, "position", (x.position[0] + .3, x.position[1] - .2, 0)) for s in d.strokes[n + 1:] for x in s.points]; ok(f"{nom} : il suit son trait", tr.suit(d) and pres(tr.points(d, n).mean(0) - c0, (.3, -.2), .001), tr.points(d, n).mean(0) - c0); ok(f"{nom} : et ne bouge plus ensuite", not tr.suit(d))
n = nb(); trace("Aplat"); ok("un aplat reste un aplat", nb() == n + 1, nb() - n); n = nb(); trace("Encre", stop=True); ok("Échap retire les deux", nb() == n, nb() - n)
q.contour = False; trace("Encre"); ok("contour éteint : la forme seule, sans trait", nb() == n + 1 and d.strokes[n].material_index == paint.FILL, nb() - n); q.contour = True
q.rempli = False; n = nb(); trace("Encre"); ok("fond éteint : un trait, comme avant", nb() == n + 1 and d.strokes[n].material_index == paint.LINE and not num(n)); q.rempli = True
q.sym, q.smode, q.extend = True, "V", True; d.remove_strokes(indices=list(range(nb()))); trace("Encre", dx=-110, r=50); ok("symétrie : chaque copie a son remplissage à elle", nb() == 4 and len({s.fill_id for s in d.strokes if s.fill_id}) == 2 and num(0) == num(1) != num(2) == num(3), [(s.fill_id, num(i)) for i, s in enumerate(d.strokes)]); q.sym = False
d.remove_strokes(indices=list(range(nb()))); trace("Encre"); br.pick("Crayon"); br.dress(d, [1], go, home, tp.PX); ok("changer la brosse d'un trait garde son remplissage", nb() >= 2 and num(0) == num(1) != 0, [num(i) for i in range(nb())])
src = tp.take(d, range(nb())); m = nb(); tp.add(d, src); X = tr.paires(d); ok("deux copies à la main se séparent", len(X) == 2 and len({num(i) for i, _l in X}) == 2 and d.strokes[0].fill_id != d.strokes[m].fill_id, X)
d.remove_strokes(indices=list(range(nb()))); trace("Encre"); at = tuple(home(np.array([[200., 135.]]))[0]); fait, mot = bucket.pour(C, o, at); ok("le pot peint par-dessus le remplissage, sous le trait", fait and d.strokes[-1].material_index == paint.LINE and nb() in (2, 3), (fait, mot, nb()))
ok("sans le kit : des aplats et des traits de Blender", {x.name for x in d.attributes} >= {"fill_id", "fill_color", "hide_stroke"})
V = (0, 0, 800, 600); z = fbb.place(200, 790, 500, V, float); ok("la bulle est au-dessus, et dans la vue", z[1] > 500 and z[2] <= 800 and z[3] - z[1] == fbb.HAUT, z)
from bl_ext.user_default.nemo_kit import flybar as fb; ok("chaque bouton de la barre a sa phrase", all(fbb.phrase(("tile", k), False) for k in fb.NAMES), [k for k in fb.NAMES if not fbb.phrase(("tile", k), False)]); ok("rien sur les réglages ouverts", not fbb.phrase(("add", "size", 1), False) and not fbb.phrase(None, False))
print("FIN")
