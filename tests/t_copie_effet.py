"""Copier un effet ou une propriété et le coller ailleurs : réglages, clés, expression, tête de lecture, plusieurs calques, autre compo, liens"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import curves, exprs, expr_commandes, expr_valeurs, fx, fx_pile, fx_clip, keylabels, links, press, text_range, text_prets, units
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T(); O = lambda n: bpy.data.objects[n]
def lay(kind, nom, x=0):
    A.add_layer(kind=kind, color=(1, .4, 0)); o = C.object; o.name = nom; o.location.x = x; return o
def tri(): C.view_layer.update(); C.scene.frame_set(C.scene.frame_current)
def choix(*L): tri(); T.pick(C, list(L)); C.view_layer.objects.active = L[0]
def cle(o, p, f, v, i=-1):
    q = fx_pile.spec(o, p)
    if q: o[p[2:-2]] = v
    elif i >= 0: getattr(o, p)[i] = v
    else: setattr(o, p, v)
    o.keyframe_insert(p, index=i, frame=f)
def K(o, p, ci=None): return [[(round(k.co.x, 2), round(k.co.y, 3)) for k in fc.keyframe_points] for fc in T.curves_for(o, p, ci)]
def essai(f):
    try: compo(640, 360); sc.frame_set(0); fx_clip.clear(); T.key_clipboard.clear() if hasattr(T.key_clipboard, "clear") else 0; f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
def effet():
    a, b, c = lay("RECT", "A"), lay("ELLIPSE", "B", 1), lay("RECT", "C", 2); i = fx.add(C, a, "blur"); p = fx.path(i, "rayon"); cle(a, p, 5, 10.0); cle(a, p, 15, 60.0)
    k = T.curves_for(a, p)[0].keyframe_points[1]; k.interpolation = "BEZIER"; k.handle_left_type = "FREE"; k.handle_left = (8, 60); keylabels.put(k, 3)
    j = fx.add(C, a, "shadow"); q = fx.path(j, "distance"); expr_commandes.put(a, q, "time*10 + 7"); a[fx.prop(j, "couleur")] = (1, 0, 0, 1); fx.rename(a, j, "Mon ombre"); fx.save(a, [[n, x, on and n != j] for n, x, on in fx.stack(a)])
    fx.add(C, b, "tint" if "tint" in fx.FX else "shadow"); choix(a); fx_clip.pick_fx(a, i); fx_clip.pick_fx(a, j, True); ok("copie", "FINISHED" in A.press(do="COPY")); sc.frame_set(20); choix(b, c); A.press(do="PASTE"); tri()
    for o in (b, c):
        S = [(n, k) for n, k, _on in fx.stack(o)][-2:]; ok(f"{o.name} : les deux effets, dans l'ordre", [k for _n, k in S] == ["blur", "shadow"], fx.stack(o)); (m, _), (n, _) = S; r = fx.path(m, "rayon")
        ok(f"{o.name} : cles a partir de la tete", K(o, r) == [[(20, 10), (30, 60)]], K(o, r)); z = T.curves_for(o, r)[0].keyframe_points[1]; ok(f"{o.name} : poignee et etiquette gardees", abs(z.handle_left.x - 23) < .01 and keylabels.get(z) == 3, (z.handle_left.x, keylabels.get(z)))
        ok(f"{o.name} : expression, couleur, nom, eteint", exprs.recs(o)[fx.path(n, "distance")]["t"] == "time*10 + 7" and tuple(o[fx.prop(n, "couleur")]) == (1, 0, 0, 1) and fx_pile.title(o, n, "shadow") == "Mon ombre" and not fx.stack(o)[-1][2])
        ok(f"{o.name} : expression calculee", abs(exprs.post(o, fx.path(n, "distance"), 25) - 17) < 1e-3, exprs.post(o, fx.path(n, "distance"), 25))
    ok("la source n'a pas bouge", K(a, p) == [[(5, 10), (15, 60)]] and len(fx.stack(a)) == 2); choix(a); fx_clip.pick_fx(a, i); A.press(do="COPY"); A.press(do="PASTE"); ok("colle sur le meme calque : un deuxieme flou", [k for _n, k, _o in fx.stack(a)] == ["blur", "shadow", "blur"], fx.stack(a))
def image():
    a, b = lay("RECT", "A", -1.5), lay("RECT", "B", 1.5); a.scale = b.scale = (.3, .3, 1); i = fx.add(C, a, "glow" if "glow" in fx.FX else "shadow"); j = fx.add(C, a, "blur"); a[fx.prop(j, "rayon")] = 20.0; choix(a); fx_clip.pick_fx(a, i); fx_clip.pick_fx(a, j, True); A.press(do="COPY"); choix(b); A.press(do="PASTE"); tri(); p = rendu("image", 0)
    e = max(abs(p(x, y)[c] - p(x + 300, y)[c]) for x in range(60, 280, 5) for y in range(60, 300, 5) for c in range(3)); ok("a l'image, les deux calques sont pareils", e <= 6 and p(170, 180)[0] > 60, (e, p(170, 180)))
def courbes():
    a, b = lay("SOLID", "A"), lay("SOLID", "B"); i = fx.add(C, a, "curves"); curves.shape(a, i, [(0, 0), (.4, .7), (1, 1)]); choix(a); fx_clip.pick_fx(a, i); A.press(do="COPY"); curves.shape(a, i, [(0, 0), (1, 1)]); choix(b); A.press(do="PASTE")
    P = curves.points(b, fx.stack(b)[0][0])[3]; ok("courbes : les points, et rien de partage", len(P) == 3 and abs(P[1][1] - .7) < 1e-4 and b[curves.key(1)] != a[curves.key(1)], P)
def lien_carte():
    a, b, m = lay("SOLID", "A"), lay("SOLID", "B"), lay("RECT", "Carte"); k = next(k for k, v in fx.FX.items() if any(q[2] == fx.L for q in v[3]) and fx_pile.fits(a, k) and fx.able(a, k, m) and k != "follow"); q = next(q for q in fx.FX[k][3] if q[2] == fx.L); i = fx.add(C, a, k); fx.set_param(a, i, q, m); choix(a); fx_clip.pick_fx(a, i); A.press(do="COPY"); choix(b); A.press(do="PASTE")
    ok(f"calque choisi dans l'effet ({k})", b[fx.prop(fx.stack(b)[-1][0], q[0])] == m)
def texte():
    a, b, c = lay("TEXT", "A"), lay("TEXT", "B"), lay("RECT", "C"); choix(a); A.animate_text(style=next(iter(text_prets.PRESETS))); S = [s for s in fx.stack(a) if s[1] == "texte"]; i = S[0][0]; choix(a); fx_clip.pick_fx(a, i); A.press(do="COPY"); choix(b, c); A.press(do="PASTE"); n = next(s[0] for s in fx.stack(b) if s[1] == "texte")
    e = {k[len(f"fx{i}_"):]: expr_valeurs.flat(a[k]) for k in a.keys() if k.startswith(f"fx{i}_")}; f = {k[len(f"fx{n}_"):]: expr_valeurs.flat(b[k]) for k in b.keys() if k.startswith(f"fx{n}_")}; ok("animateur de texte : tous ses reglages", e == f, (e, f)); ok("pas de texte sur une forme", not fx.stack(c))
def propriete():
    a, b, c = lay("RECT", "A"), lay("ELLIPSE", "B", 1), lay("TEXT", "C", 2); cle(a, "location", 3, 0.0, 0); cle(a, "location", 3, 0.0, 1); cle(a, "location", 13, 2.0, 0); cle(a, "location", 13, -1.0, 1); choix(a); q = "PROP", "A", "location", None; fx_clip.pick(q)
    for fc in T.curves_for(a, "location"):
        for k in fc.keyframe_points: k.select_control_point = True
    A.press(do="COPY"); ok("copie de la propriete, pas des cles", press._held["what"] == "CLIP"); sc.frame_set(20); choix(b, c); A.press(do="PASTE"); ok("position : cles a la tete, sur deux calques", K(b, "location", 0) == [[(20, 0), (30, 2)]] == K(c, "location", 0) and K(b, "location", 1) == [[(20, 0), (30, -1)]], (K(b, "location"), K(c, "location")))
    ok("les cles collees sont choisies", sum(k.select_control_point for o in (a, b, c) for fc in T.curves_for(o, "location", 0) for k in fc.keyframe_points) == 4)
    a.scale = (.5, .7, 1); sc.frame_set(10); choix(a); fx_clip.pick(("PROP", "A", "scale", None)); T.drop_keys(C); A.press(do="COPY"); choix(b); A.press(do="PASTE"); ok("sans cle : la valeur, sans cle", tuple(round(v, 3) for v in b.scale) == (.5, .7, 1) and not T.curves_for(b, "scale"), tuple(b.scale))
    cle(c, "scale", 0, (1, 1, 1)); choix(c); A.press(do="PASTE"); ok("sans cle, sur un calque anime : une cle ici", [x[1] for x in K(c, "scale")] == [(10, .5), (10, .7), (10, 1)], K(c, "scale"))
    a["ak_opacite"] = 40.0; choix(a); fx_clip.pick(("PROP", "A", units.OPA, None)); A.press(do="COPY"); choix(b); A.press(do="PASTE"); ok("opacite", b["ak_opacite"] == 40.0)
    a.rotation_euler.z = .3; expr_commandes.put(a, units.ROT, "value + time*30"); choix(a); fx_clip.pick(("PROP", "A", units.ROT, None)); A.press(do="COPY"); choix(b); A.press(do="PASTE"); tri(); ok("expression collee avec la valeur", abs(exprs.post(b, units.ROT, 25)[2] - exprs.post(a, units.ROT, 25)[2]) < 1e-4 and exprs.rec(b, units.ROT), (exprs.post(b, units.ROT, 25), exprs.post(a, units.ROT, 25)))
def reglage():
    a, b, c = lay("RECT", "A"), lay("RECT", "B"), lay("RECT", "C"); i = fx.add(C, a, "blur"); a[fx.prop(i, "rayon")] = 33.0; fx.add(C, b, "shadow"); j = fx.add(C, b, "blur"); choix(a); fx_clip.pick(("PROP", "A", fx.path(i, "rayon"), None)); A.press(do="COPY"); choix(b, c); A.press(do="PASTE")
    ok("reglage d'effet : dans l'effet du meme genre, sinon un nouvel effet", b[fx.prop(j, "rayon")] == 33.0 and len(fx.stack(b)) == 2 and c[fx.prop(1, "rayon")] == 33.0 and fx.stack(c)[0][1] == "blur", (fx.stack(b), fx.stack(c)))
def anciennes():
    a, b = lay("RECT", "A"), lay("ELLIPSE", "B", 1); cle(a, "location", 3, 0.0, 0); cle(a, "location", 13, 2.0, 0); cle(a, "location", 18, 3.0, 0); choix(a); T.drop_keys(C); fx_clip.pick(("PROP", "A", "location", None)); T.curves_for(a, "location")[0].keyframe_points[1].select_control_point = True
    A.press(do="COPY"); ok("une seule cle choisie : on copie la cle", press._held["what"] == "KEYS"); T.drop_keys(C); fx_clip.clear(); choix(a); n = len(sc.objects); A.press(do="COPY"); A.press(do="PASTE"); ok("sans choix : on copie le calque", len(sc.objects) == n + 1 and press._held["what"] == "LAYERS")
    i = fx.add(C, a, "blur"); choix(a); fx_clip.pick_fx(a, i); choix(b); A.press(do="COPY"); ok("un autre calque choisi : l'effet est oublie", press._held["what"] == "LAYERS")
def couper():
    a, b = lay("RECT", "A"), lay("RECT", "B"); i = fx.add(C, a, "blur"); a[fx.prop(i, "rayon")] = 12.0; choix(a); fx_clip.pick_fx(a, i); A.press(do="CUT"); choix(b); A.press(do="PASTE"); ok("couper un effet", not fx.stack(a) and b[fx.prop(1, "rayon")] == 12.0 and "A" in sc.objects)
    choix(b); fx_clip.pick_fx(b, 1)
    bpy.ops.nemo_kit.erase(); ok("Suppr : l'effet part, le calque reste", "B" in sc.objects and not fx.stack(b))
def liens():
    a, b = lay("RECT", "A"), lay("RECT", "B", 1); i = fx.add(C, a, "blur"); cle(a, fx.path(i, "rayon"), 0, 0.0); cle(a, fx.path(i, "rayon"), 25, 50.0); choix(a); fx_clip.pick_fx(a, i); A.press(do="LINK"); choix(b); A.press(do="PASTE"); tri(); r = fx.path(1, "rayon"); v = exprs.post(b, r, 25), exprs.post(a, r, 25); ok("copie avec les liens : l'effet suit l'original", abs(v[0] - v[1]) < 1e-3 and v[1] > 40, (v, exprs.recs(b)))
    choix(a); fx_clip.pick(("PROP", "A", "location", None)); A.press(do="LINK"); choix(b); A.press(do="PASTE"); a.location.x = 2.2; tri(); bpy.context.view_layer.update(); exprs.settle(); tri(); ok("position liee", abs(exprs.post(b, "location", 0)[0] - 2.2) < 1e-3, exprs.post(b, "location", 0))
    fx_clip.clear(); choix(a); A.press(do="LINK"); A.press(do="PASTE"); n = C.object; a.rotation_euler.z = .5; tri(); exprs.settle(); tri(); ok("calque lie", n != a and abs(exprs.post(n, units.ROT, 0)[2] - .5) < 1e-3 and abs(exprs.post(n, "location", 0)[0] - 2.2) < 1e-3, (n.name, exprs.recs(n)))
def pickwhip():
    a, b, m = lay("RECT", "A"), lay("RECT", "B"), lay("NULL", "M"); i = fx.add(C, a, "blur"); r = fx.path(i, "rayon"); e = links.put(a, r, None, "valeur / 10", m, "location", 0); choix(a); fx_clip.pick_fx(a, i); A.press(do="COPY"); choix(b); A.press(do="PASTE"); ok("lien du pickwhip copie", not e and bool(links.drivers(b, fx.path(1, "rayon"))), (e, links.notes(b)))
def autre_compo():
    a = lay("RECT", "A"); i = fx.add(C, a, "blur"); r = fx.path(i, "rayon"); cle(a, r, 0, 0.0); cle(a, r, 25, 50.0); choix(a); fx_clip.pick_fx(a, i); A.press(do="COPY"); s2 = bpy.data.scenes.new("Deux"); C.window.scene = s2; A.comp_settings(preset="CUSTOM", width=320, height=180, fps=50, seconds=2, color=(0, 0, 0), mode="2D"); b = lay("RECT", "B2"); T.pick(C, [b]); s2.frame_set(0); A.press(do="PASTE")
    ok("dans une compo a 50 i/s : memes secondes", K(b, r) == [[(0, 0), (50, 50)]], K(b, r)); C.window.scene = sc
    choix(a); A.press(do="LINK") if fx_clip.pick_fx(a, i) is None else 0; C.window.scene = s2; T.pick(C, [b]); A.press(do="PASTE"); ok("liens vers une autre compo : valeurs et cles, sans expression cassee", not exprs.recs(b) and len(K(b, fx.path(2, "rayon"))) == 1, exprs.recs(b)); C.window.scene = sc; bpy.data.scenes.remove(s2)
for f in (effet, image, courbes, lien_carte, texte, propriete, reglage, anciennes, couper, liens, pickwhip, autre_compo): essai(f)
