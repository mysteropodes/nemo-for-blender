import sys, os, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import fx, text_range as tr, text_prets
compo()
def ink(f, x0=0, x1=480, k=0): return sum(v for v in (f(x, y)[k] for x in range(x0, x1, 2) for y in range(20, 250, 2)) if v > 8) / 255
g = lambda f: (round(ink(f, 0, 240)), round(ink(f, 240, 480)))
def neuf(body="MOTION", size=1.0):
    for o in [o for o in sc.objects if o.type == "FONT"]: bpy.data.objects.remove(o)
    sc.frame_set(1); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = bpy.context.object; o.data.body = body; o.data.size = size; bpy.context.view_layer.update(); return o
o = neuf(); ref = rendu("texte_ref"); n0 = len(sc.objects)
bpy.ops.nemo_kit.animate_text(style="UP", by="0", out="IN")
ok("reste le meme calque", bpy.context.object == o and len(sc.objects) == n0 and o.type == "FONT")
i = tr.animators(o)[0][0]; P = lambda k: fx.path(i, k); t = tr.T(); fcs = t.curves_for(o, P("t_decalage"))
ok("deux cles de decalage visibles dans la timeline", len(fcs) == 1 and len(fcs[0].keyframe_points) == 2 and P("t_decalage") in t.shown(o), t.shown(o))
fin = int(fcs[0].keyframe_points[1].co.x); mid = 1 + round((fin - 1) * .28)
a, b, c = rendu("texte_01", 1), rendu("texte_mid", mid), rendu("texte_fin", fin)
print("ENCRE", g(ref), g(a), g(b), g(c), fin)
ok("invisible au depart", sum(g(a)) < 2, g(a)); ok("lettres de gauche en avance", g(b)[0] > g(b)[1] * 1.3, g(b))
ok("fin = texte d'origine", abs(sum(g(c)) - sum(g(ref))) < .03 * sum(g(ref)), (g(ref), g(c)))
o.data.body = "BONJOUR"; bpy.context.view_layer.update(); d = rendu("texte_retape", fin); m = o.modifiers[tr.FIRST]
ok("retape : l'animation suit", tr.inputs(m)["Texte"].value == "BONJOUR" and sum(g(d)) > sum(g(c)) * 1.02, (g(c), g(d)))
o.data.align_x = "CENTER"; o.data.size = .6; bpy.context.view_layer.update(); I = tr.inputs(m); ok("aligne et retaille suivi", I["Aligner X"].value == "Center" and abs(I["Taille"].value - .6) < 1e-5, (I["Aligner X"].value, I["Taille"].value))
# même place que le texte nu
o = neuf("Ligne une\nDeux", .8); o.data.align_x = "CENTER"; bpy.context.view_layer.update(); nu = rendu("nu"); bpy.ops.nemo_kit.animator(do="NEW", key="t_y"); an = rendu("anime_neutre")
diff = max(abs(p - q) for x in range(0, 480, 3) for y in range(0, 270, 3) for p, q in zip(nu(x, y)[:3], an(x, y)[:3])); ok("animateur neutre : meme image", diff < 40, diff)
# mot, ligne
def poids(style, by, body="MMM MMM", **kw):
    o = neuf(body, .8)
    if style == "WEIGHT": o.data.body, o.data.font = "TOITOI", bpy.data.fonts.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "police_variable.ttf"))      # elle n'anime qu'une police variable ; une autre, voir t_axes
    bpy.ops.nemo_kit.animate_text(style=style, by=by, out=kw.get("out", "IN")); i = tr.animators(o)[-1][0]; k = t.curves_for(o, fx.path(i, "t_decalage")) or t.curves_for(o, fx.path(i, "t_debut")); return o, i, (min(int(k[0].keyframe_points[1].co.x), sc.frame_end) if k else 30)
o, i, e = poids("FADE", "1"); f = rendu("mot", 1 + round((e - 1) * .3)); h = rendu("mot_fin", e); ok("par mot : le premier avant le second", g(f)[0] > 1.5 * g(f)[1] and g(h)[1] > 10, (g(f), g(h)))
o, i, e = poids("FADE", "1", out="OUT"); f, h = rendu("sortie0", 1), rendu("sortie1", e); ok("disparition", sum(g(f)) > 20 > 2 > sum(g(h)), (g(f), g(h)))
for st in text_prets.PRESETS:
    o, i, e = poids(st, "0", "MOTION"); q = max(2, 1 + round((e - 1) * .4)); a, b = rendu("st_" + st, q), rendu("st_%s_fin" % st, e if st != "SHAKE" else 17)
    n = sum(abs(a(x, y)[0] - b(x, y)[0]) + abs(a(x, y)[2] - b(x, y)[2]) for x in range(0, 480, 4) for y in range(0, 270, 4)); ok("style " + st, n > 1500 and sum(g(b)) > 20, (round(n), g(a), g(b)))
# couleur, approche
o = neuf("MOTION", .8); bpy.ops.nemo_kit.animator(do="NEW", key="t_couleur"); i = tr.animators(o)[0][0]; f = rendu("couleur"); ok("couleur orange", ink(f) > 3 * ink(f, k=2), (ink(f), ink(f, k=2)))
fx.set_param(o, i, tr.SPEC["t_fin"], 50); f = rendu("couleur50"); ok("moitie orange, moitie blanche", ink(f, 0, 200) > 2 * ink(f, 0, 200, 2) and ink(f, 300, 480) < 1.15 * ink(f, 300, 480, 2) + 1, (ink(f, 0, 200), ink(f, 0, 200, 2), ink(f, 300, 480), ink(f, 300, 480, 2)))
o = neuf("MOTION", .5); o.data.align_x = "CENTER"; bpy.ops.nemo_kit.animator(do="NEW", key="t_approche"); i = tr.animators(o)[0][0]
def span(f): L = [x for x in range(0, 480) for y in range(100, 170, 4) if f(x, y)[0] > 60]; return min(L), max(L)
a = span(rendu("app0")); fx.set_param(o, i, tr.SPEC["t_approche"], 20); b = span(rendu("app20")); ok("approche : s'ecarte autour du centre", b[0] < a[0] - 5 and b[1] > a[1] + 5 and abs((b[0] + b[1]) - (a[0] + a[1])) < 8, (a, b))
# avec les autres effets, l'opacite du calque
o, i, e = poids("FADE", "0", "MOTION"); q = 1 + round((e - 1) * .35); base = rendu("fx_nu", q)
for kind in ("stroke", "shadow", "glow", "blur", "turb", "mask"):
    j = fx.add(bpy.context, o, kind); f = rendu("fx_" + kind, q); h = rendu("fx_%s_fin" % kind, e); G = g(f), g(h); ok("avec " + kind, G[0][0] > G[0][1] and sum(G[1]) > sum(G[0]) * 1.1, G); bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=j)
o["ak_opacite"] = 0.0; o.update_tag(); ok("opacite du calque", sum(g(rendu("texte_op0", e))) < 2); o["ak_opacite"] = 100.0
# propriétés, retrait, copie, deuxième animateur
n = len(tr.animators(o)); bpy.ops.nemo_kit.animator(do="PROP", i=i, key="t_rot"); ok("propriete ajoutee", "t_rot" in tr.used(o, i)); o[fx.prop(i, "t_rot")] = 20.0; o.keyframe_insert(P2 := fx.path(i, "t_rot"), frame=3)
bpy.ops.nemo_kit.animator(do="UNPROP", i=i, key="t_rot"); ok("propriete enlevee avec ses cles", "t_rot" not in tr.used(o, i) and not t.curves_for(o, P2))
bpy.ops.nemo_kit.animate_text(style="FADE", by="0", out="OUT"); ok("deuxieme animateur", len(tr.animators(o)) == n + 1)
o.data.body = "Une longue phrase pour mesurer le temps que prend ce calque de texte anime sur deux ou trois lignes, comme dans un vrai film"; bpy.context.view_layer.update()
t0 = time.time(); [sc.frame_set(f) for f in range(1, 31)]; print("TEMPS par image, 120 lettres : %.1f ms" % ((time.time() - t0) / 30 * 1000))
bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=tr.animators(o)[0][0]); bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=tr.animators(o)[0][0]); ok("tout enleve : texte nu", tr.FIRST not in o.modifiers and tr.LAST not in o.modifiers, [m.name for m in o.modifiers])
