"""Cmd+D et Suppr sur un effet ou un masque, œil, solo et cadenas en groupe, retourner un calque"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import caches, cases_groupe, dossier, dossiers_lus as dl, expr_commandes, exprs, fx, fx_clip, groupes_3d, masque_vif, masques, masques_ui, pen, pen_points, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T()
def lay(kind, nom, x=0):
    A.add_layer(kind=kind, color=(1, .4, 0)); o = C.object; o.name = nom; o.location.x = x; return o
def choix(*L): C.view_layer.update(); T.pick(C, list(L)); C.view_layer.objects.active = L[0]
def essai(f):
    try: compo(640, 360); sc.frame_set(0); fx_clip.clear(); f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
S = lambda o: [k for _n, k, _on in fx.stack(o)]
def effet():
    a = lay("RECT", "A"); i, j, k = (fx.add(C, a, q) for q in ("blur", "shadow", "glow")); p = fx.path(i, "rayon")
    for f, v in ((5, 10.0), (15, 60.0)): a[p[2:-2]] = v; a.keyframe_insert(p, frame=f)
    expr_commandes.put(a, fx.path(j, "distance"), "time*10 + 7"); fx.rename(a, j, "Mon ombre"); n = len(sc.objects); choix(a); sc.frame_set(9)
    fx_clip.pick_fx(a, i); A.duplicate(); q = fx.stack(a)[1][0]; ok("Cmd+D : l'effet, pas le calque", len(sc.objects) == n and S(a) == ["blur", "blur", "shadow", "glow"], S(a))
    K = [[(round(k.co.x), round(k.co.y)) for k in fc.keyframe_points] for fc in T.curves_for(a, fx.path(q, "rayon"))]; ok("ses cles sont aux memes images", K == [[(5, 10), (15, 60)]], K); ok("le double est choisi", [x[2] for x in fx_clip.chosen(C)] == [q])
    fx_clip.pick_fx(a, j); A.duplicate(); q = fx_clip.picked[0][2]; ok("l'expression est copiee", exprs.recs(a)[fx.path(q, "distance")]["t"] == "time*10 + 7" and S(a) == ["blur", "blur", "shadow", "shadow", "glow"], S(a))
    fx_clip.pick_fx(a, i); fx_clip.pick_fx(a, k, True); A.duplicate(); ok("deux effets choisis : deux doubles, chacun apres le sien", S(a) == ["blur", "blur", "blur", "shadow", "shadow", "glow", "glow"], S(a))
    fx_clip.clear(); A.duplicate(); ok("sans effet choisi : le calque", len(sc.objects) == n + 1)
    choix(a); fx_clip.pick_fx(a, i); A.duplicate(calque=True); ok("un script double toujours le calque", len(sc.objects) == n + 2 and len(S(a)) == 7)
def masque():
    a = lay("SOLID", "A"); choix(a); forme(a, -.5); forme(a, .5); choix(a)
    masques_ui.take(C, a, 0); ok("le masque clique est vif", masque_vif.vif(C) == (a, 0), masque_vif.vif(C)); A.duplicate(); L = [q.nom for _i, q in caches.drawn(a)]; ok("Cmd+D : le masque, pas le calque", len(L) == 3 and masques.chosen(a)[0] == 1, (L, masques.chosen(a)[0]))
    A.erase(); ok("Suppr : le double part, le calque reste", "A" in sc.objects and len(caches.drawn(a)) == 2, len(caches.drawn(a)))
    fx_clip.clear(); m = T.picked_layers(C); A.duplicate(); ok("apres un clic ailleurs : le calque", len(T.picked_layers(C)) == 1 and T.picked_layers(C) != m, T.picked_layers(C))
    A.erase(); ok("et Suppr l'enleve", "A" in sc.objects)
def cases():
    a, b, c = lay("RECT", "A", -1), lay("RECT", "B"), lay("RECT", "C", 1); choix(b, c); A.folder(do="NEW", name="D"); d = dl.picked(C)[0]; e = lay("RECT", "E")
    B = cases_groupe.bascule; choix(a, e); B(C, a, "ak_visible"); ok("oeil : les calques choisis ensemble", not a.ak_visible and not e.ak_visible and b.ak_visible); B(C, e, "ak_visible"); ok("et ils reviennent", a.ak_visible and e.ak_visible)
    k = dossier.ctl(d); choix(a, k); B(C, a, "ak_visible"); ok("oeil : un calque et un dossier choisis", not a.ak_visible and d.ak_hide and e.ak_visible, (a.ak_visible, d.ak_hide)); B(C, d, "ak_visible"); ok("depuis le dossier aussi", a.ak_visible and not d.ak_hide)
    B(C, e, "ak_solo"); ok("un calque qui n'est pas choisi : lui seul", e.ak_solo and not a.ak_solo and not d.ak_solo); B(C, a, "ak_solo"); ok("solo de tout ce qui est choisi", a.ak_solo and d.ak_solo and e.ak_solo)
    B(C, a, "ak_solo", True); ok("Alt+solo : lui seul", a.ak_solo and not d.ak_solo and not e.ak_solo); B(C, a, "ak_solo", True); ok("encore : plus de solo", not any(x.ak_solo for x in (a, d, e)))
    choix(a, e); B(C, a, "hide_select"); ok("cadenas : les deux, et plus choisis", a.hide_select and e.hide_select and not a.select_get() and not e.select_get()); B(C, a, "hide_select"); ok("un verrouille seul se rouvre seul", not a.hide_select and e.hide_select)
def miroir():
    a = lay("TEXT", "A"); a.data.body = "F"; A.arrange(action="ANCHOR"); A.arrange(action="CENTER"); p = rendu("droit"); choix(a); A.layer_flip(axe="X"); q = rendu("miroir"); L = [(x, y) for x in range(200, 440, 4) for y in range(80, 280, 4)]
    e = sum(abs(p(x, y)[0] - q(639 - x, y)[0]) > 60 for x, y in L); d = sum(abs(p(x, y)[0] - q(x, y)[0]) > 60 for x, y in L); ok("a l'image : le miroir de l'image d'avant", e < len(L) * .01 and d > 20, (e, d, len(L)))
    ok("echelle negative en X seulement", a.scale.x < 0 < a.scale.y and not a.ak_scale_free, tuple(a.scale)); A.layer_flip(axe="X"); ok("deux fois : comme avant", a.scale.x > 0)
    for f, s in ((0, 1.0), (10, 2.0)): a.scale = (s, s, 1); a.keyframe_insert("scale", frame=f)
    choix(a); A.layer_flip(axe="Y"); sc.frame_set(5); K = [[round(k.co.y, 2) for k in fc.keyframe_points] for fc in T.curves_for(a, "scale")][:2]; ok("toutes les cles suivent, le mouvement reste", K == [[1, 2], [-1, -2]] and abs(a.scale.x + a.scale.y) < 1e-4, (K, tuple(a.scale)))
    b = lay("RECT", "B"); expr_commandes.put(b, "scale", "[50, 50]"); choix(b); s = tuple(b.scale); r = None
    try: r = A.layer_flip(axe="X")
    except RuntimeError as e: r = str(e)
    ok("echelle commandee par une expression : rien ne change", "FINISHED" not in r and tuple(b.scale) == s, r)
def forme(o, x):
    c = pen_points.new_layer(C, o); groupes_3d.attache(c, o); m = o.matrix_world.inverted()
    pen_points.write(c.data, [{"closed": True, "pts": [[(m @ Vector((x + dx, dy, 0)))] * 3 + [False] for dx, dy in ((-.3, -.3), (.3, -.3), (.3, .3), (-.3, .3))]}])
    pen.cut(type("R", (), {"report": lambda *a: None})(), C, o, c)
for f in (effet, cases, miroir, masque): essai(f)
