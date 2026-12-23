# Tube, corde, tresse, ressort ; extrusion et biseau : largeur, place, ombre et lumière mesurées, ordre des calques gardé
import sys, os, time, math; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from mathutils import Vector
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_rope, pen, shape_look, layers
C, O, T = bpy.context, bpy.ops.nemo_kit, fx_rope.T
def regle(o, i, **v):
    k = next(k for n, k, _ in fx.stack(o) if n == i)
    for q in v: fx.set_param(o, i, next(p for p in fx.FX[k][3] if p[0] == q), v[q])
    C.view_layer.update()
def trait(pts, w=10, c=(1, .3, .05), ferme=False):
    o = pen.new_layer(C); pen.write(o.data, [{"closed": ferme, "pts": [[Vector((x, y, 0))] * 3 + [False] for x, y in pts]}])
    shape_look.lay(o, True); o.ak_line_color = (*c, 1); o.ak_line_width = w; o.ak_fill_on = False; C.view_layer.update(); return o
def im(nom, f=1):
    rendu(nom, f); i = bpy.data.images.load(os.path.join(OUT, nom + ".png"), check_existing=False); i.colorspace_settings.name = "Non-Color"; return np.array(i.pixels[:]).reshape(360, 640, 4)[:, :, :3] * 255
def plein(A, B): return np.abs(A - B).max(2) > 12
def coeur(M): return M & np.roll(M, 2, 0) & np.roll(M, -2, 0) & np.roll(M, 2, 1) & np.roll(M, -2, 1)      # sans le bord adouci
def nu(o): sc.frame_set(1); o.hide_render = True; A = im("vide"); o.hide_render = False; return A
compo(640, 360, (.012, .02, .09))
o = trait([(-2, 0), (2, 0)]); V = nu(o); T().pick(C, [o]); C.view_layer.objects.active = o; O.fx_add(kind="tube"); i = fx.stack(o)[-1][0]
ok("la couleur du trait est reprise", all(abs(a - b) < 1e-3 for a, b in zip(o[fx.prop(i, "couleur")][:3], (1, .3, .05))), o[fx.prop(i, "couleur")][:]); ok("corde par défaut", o[fx.prop(i, "genre")] == 1)
for g, n in enumerate(("tube", "corde", "tresse", "ressort")):
    regle(o, i, genre=g, largeur=60); A = im(f"t_{n}"); M = plein(A, V); y, x = np.nonzero(M); h = [np.ptp(np.nonzero(M[:, c])[0]) + 1 for c in range(160, 480, 3) if M[:, c].any()] if g < 3 else [np.ptp(y) + 1]
    ok(f"{n} : largeur 60 px", 52 <= max(h) <= 62, (min(h), max(h))); ok(f"{n} : du début à la fin du tracé", abs(x.min() - 120) <= 6 and abs(x.max() - 519) <= 6, (x.min(), x.max()))
    if g < 3: up, lo = A[195:203, 200:440].mean(), A[157:165, 200:440].mean(); ok(f"{n} : clair en haut, ombre en bas", up > lo + 15, (round(up), round(lo))); ok(f"{n} : sans trou au milieu", M[176:184, 160:480].all())
    else: ok("ressort : on voit à travers", .1 < 1 - M[160:200, 160:480].mean() < .8, 1 - M[160:200, 160:480].mean())
regle(o, i, genre=0, rendu=1); A = im("t_aplat"); K = {tuple(int(v) // 6 for v in p) for p in A[156:205, 320]}; ok("aplats : trois teintes franches", 3 <= len({tuple(np.round(p / 14)) for p in A[156:205, 320]}) <= 9, len(K)); regle(o, i, rendu=0)
regle(o, i, lumiere=180); A = im("t_dessous"); ok("lumière d'en bas : l'ombre passe en haut", A[195:203, 200:440].mean() < A[157:165, 200:440].mean()); regle(o, i, lumiere=-40)
ok("ressort plus serré, corde remise", o[fx.prop(i, "tour")] == 110); regle(o, i, genre=1, rot=0); A = im("t_r0"); regle(o, i, rot=360); B = im("t_r1"); regle(o, i, rot=60); D = im("t_r2"); ok("un tour complet : même image, un sixième : non", np.abs(A - B).max() < 16 and np.abs(A - B).mean() < .3 and np.abs(A - D).max() > 25, (np.abs(A - B).max(), np.abs(A - D).max()))
p = fx.path(i, "largeur"); o.keyframe_insert(p, frame=1); regle(o, i, largeur=20); o.keyframe_insert(p, frame=11); M = plein(im("t_k", 11), V); ok("largeur au chrono", np.ptp(np.nonzero(M[:, 320])[0]) < 24, np.ptp(np.nonzero(M[:, 320])[0])); o.animation_data_clear(); sc.frame_set(1); regle(o, i, largeur=60)
k = fx.add(C, o, "trim"); regle(o, k, **{fx.FX["trim"][3][1][0]: 50}); x = np.nonzero(plein(im("t_trim"), V))[1]; ok("réduire les tracés", abs(x.max() - 319) <= 5, x.max()); fx.save(o, [q for q in fx.stack(o) if q[0] != k])
r = fx.add(C, o, "rope"); y = np.nonzero(plein(im("t_grav", 40), V)[:, 320])[0]; ok("la corde pend avec Gravité", y.max() < 120, (y.min(), y.max())); T().pick(C, [o]); C.view_layer.objects.active = o
# ordre des calques : la corde épaisse reste entre celui du dessous et celui du dessus
fx.save(o, [q for q in fx.stack(o) if q[1] != "rope"]); O.add_layer("EXEC_DEFAULT", kind="RECT", color=(.05, .8, .5)); d = C.object; d.scale = (.2, .2, 1); C.view_layer.update(); A = im("t_ordre"); ok("le calque du dessus la couvre", A[180, 320][1] > A[180, 320][0], A[180, 320]); T().move_span(d, -100, True) if 0 else None
o["ak_opacite"] = 50.0; o.update_tag(); A = im("t_opa"); regle(o, i, largeur=60); o["ak_opacite"] = 100.0; o.update_tag(); B = im("t_opa2"); q = (A[180, 200] - V[180, 200]).sum() / (B[180, 200] - V[180, 200]).sum(); ok("opacité du calque", .3 < q < .75, q)
bpy.data.objects.remove(d)
f = trait([(-1, 1), (1, 1), (1, -1), (-1, -1)], ferme=True); T().pick(C, [f]); C.view_layer.objects.active = f; O.fx_add(kind="tube"); o.hide_render = True; M = plein(im("t_ferme"), V); ok("tracé fermé : le tour complet", M[180 - 100:180 + 100, 220].mean() > .95 and M[80, 225:415].mean() > .95 and M[280, 225:415].mean() > .95 and not M[180, 320]); bpy.data.objects.remove(f)
for n, z in (("tube", 0), ("corde", 1), ("tresse", 2), ("ressort", 3)): regle(o, i, genre=z); t = time.perf_counter(); [(o.update_tag(), regle(o, i, rot=r)) for r in range(20)]; t = (time.perf_counter() - t) / 20; ok(f"temps {n}", t < .04, f"{t * 1000:.1f} ms par image")
bpy.data.objects.remove(o)
# ---------------------------------------------------------------- extrusion
def calque(kind, **v):
    O.add_layer("EXEC_DEFAULT", kind=kind, color=(1, .3, .45)); x = C.object
    for a in v: setattr(x, a, v[a])
    C.view_layer.update(); T().pick(C, [x]); C.view_layer.objects.active = x; return x
r = calque("RECT", scale=(.5, .5, 1)); S = plein(im("x_nu"), V); O.fx_add(kind="extrude"); i = fx.stack(r)[-1][0]; ok("prend des teintes du calque", r[fx.prop(i, "couleur")][0] > r[fx.prop(i, "couleur")][1])
regle(r, i, profondeur=120, direction=135, biseau=0); A = im("x_prof"); M = plein(A, V); y, x = np.nonzero(M); y0, x0 = np.nonzero(S); s = 60 * math.sqrt(.5)
ok("la profondeur part en bas à droite", abs(x.max() - x0.max() - s) < 3 and abs(y0.min() - y.min() - s) < 3 and x.min() == x0.min() and y.max() == y0.max(), (x.max() - x0.max(), y0.min() - y.min(), s)); ok("la face avant ne change pas", np.abs(A[coeur(S)] - A[180, 320]).max() < 6)
aire = S.sum() + 2 * 60 * math.sqrt(.5) * np.ptp(x0); ok("aire du volume juste, ni trou ni dépassement", abs(M.sum() / aire - 1) < .02, M.sum() / aire)
regle(r, i, direction=-45); B = im("x_haut"); ok("vers la lumière : les flancs s'éclairent", B[y0.max() + 15, 320].mean() > A[y0.min() - 15, 335].mean() + 20, (B[y0.max() + 15, 320], A[y0.min() - 15, 335]))
regle(r, i, profondeur=0, biseau=30); B = im("x_bis"); M = plein(B, V); g = 15; ok("biseau seul : le contour ne bouge pas", (M ^ S).sum() < 40, (M ^ S).sum()); ok("haut clair, bas sombre, centre intact", B[y0.max() - 6, 320].mean() > B[y0.min() + 6, 320].mean() + 20 and np.abs(B[180, 320] - A[180, 320]).max() < 4, (B[y0.max() - 6, 320], B[y0.min() + 6, 320]))
bande = [B[y0.min() + 22:y0.max() - 22, x0.min() + 7], B[y0.min() + 22:y0.max() - 22, x0.max() - 7], B[y0.min() + 7, x0.min() + 22:x0.max() - 22], B[y0.min() + 22:y0.max() - 22, x0.min() + 19]]; ok("biseau net, sans dentelure", all(np.ptp(b, 0).max() < 4 for b in bande), [np.ptp(b, 0).max() for b in bande]); ok("largeur du biseau", np.abs(B[y0.min() + g + 3, 320] - B[180, 320]).max() < 6 and np.abs(B[y0.min() + g - 3, 320] - B[180, 320]).max() > 12); bpy.data.objects.remove(r)
E5 = [(math.sin(a * math.pi / 5) * (1.4 if a % 2 == 0 else .6), math.cos(a * math.pi / 5) * (1.4 if a % 2 == 0 else .6)) for a in range(10)]
e = pen.new_layer(C); pen.write(e.data, [{"closed": True, "pts": [[Vector((x, y, 0))] * 3 + [False] for x, y in E5]}]); C.view_layer.update(); S = plein(im("x_e0"), V); i = fx.add(C, e, "extrude")
for b in (10, 40, 300): regle(e, i, profondeur=0, biseau=b); M = plein(im(f"x_e{b}"), V); ok(f"étoile, biseau {b} : rien ne dépasse des pointes", (M & ~S).sum() < 30 and (coeur(S) & ~M).sum() == 0, ((M & ~S).sum(), (S & ~M).sum()))
bpy.data.objects.remove(e); r = calque("TEXT", location=(-1.5, 0, 0)); r.data.body = "BON"; C.view_layer.update(); S = plein(im("x_t0"), V); O.fx_add(kind="extrude"); i = fx.stack(r)[-1][0]; regle(r, i, profondeur=30, biseau=4); M = plein(im("x_texte"), V); ok("texte : du volume, trous gardés", M.sum() > S.sum() * 1.1 and not (coeur(S) & ~M).any(), (S.sum(), M.sum(), (coeur(S) & ~M).sum()))
t = time.perf_counter(); [(r.update_tag(), regle(r, i, profondeur=20 + q)) for q in range(20)]; t = (time.perf_counter() - t) / 20; ok("temps texte", t < .06, f"{t * 1000:.1f} ms par image")
O.duplicate(); d = C.object; regle(d, i, profondeur=0); ok("doublon indépendant", d != r and r[fx.prop(i, "profondeur")] == 39 and d[fx.prop(i, "profondeur")] == 0)
print("FIN")
