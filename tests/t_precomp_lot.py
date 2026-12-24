"""Sans fenêtre : dossier-précomp (place, opacité, effets) et caches, vérifiés au pixel."""
import os, sys, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import folders, folders_ops, precomp, mattes, fx, layers
from bl_ext.user_default.nemo_kit import units
T = units.T(); O = bpy.data.objects
def tri(): folders.settle(sc); layers.sync_stack(sc); T.refresh_visibility(sc); bpy.context.view_layer.update()
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=1):
    bpy.ops.nemo_kit.add_layer(kind=k, color=color); o = bpy.context.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def R_(n, f=1): tri(); return rendu(n, f)
W, K = (255, 255, 255), (0, 0, 0)
def essai(f):
    try: t = time.time(); f(); print("RESULTAT ok  duree", f.__name__, "%.1f s" % (time.time() - t), flush=True)
    except Exception: import traceback; traceback.print_exc(); ok(f.__name__, False)
def place():
    compo(); a = lay("RECT", "A", x=-1, s=.25); b = lay("RECT", "B", x=1, s=.25); tri()
    avant = [o.matrix_world.copy() for o in (a, b)]; c = folders.new(bpy.context, [a, b]); k = precomp.ctl(c); tri()
    ok("ranger ne deplace rien", all((o.matrix_world.translation - m.translation).length < .02 for o, m in zip((a, b), avant)) and a.parent == k)
    k.location.y = .5; k.scale = (2, 2, 1); p = R_("dossier_place")
    ok("dossier deplace et agrandi", p(40, 185)[:3] == W and p(440, 185)[:3] == W and max(p(240, 185)[0], p(155, 185)[0]) < 5, [p(x, 185) for x in (40, 155, 240, 440)])
    k["ak_opacite"] = 50.0; k.update_tag(); p = R_("dossier_opacite"); ok("opacite du dossier", 100 < p(40, 185)[0] < 200, p(40, 185))
    d = folders.new(bpy.context, [c], "Grand"); kd = precomp.ctl(d); tri(); ok("dossier dans un dossier", k.parent == kd and c.name in d.children, k.parent); kd["ak_opacite"] = 50.0; kd.update_tag(); q = R_("dossier_double"); ok("opacites multipliees", q(40, 185)[0] < p(40, 185)[0] - 20, q(40, 185))
    folders_ops.ungroup(sc, d); folders_ops.ungroup(sc, c); tri(); ok("degrouper garde la place", a.parent is None and abs(a.matrix_world.translation.x + 2) < .02 and abs(a.scale.x - .5) < .01 and not [o for o in sc.objects if precomp.inner(o)], (a.matrix_world.translation, a.scale))
def effet(k, kind, **v):
    i = fx.add(bpy.context, k, kind)
    for n, x in v.items(): fx.set_param(k, i, next(q for q in fx.FX[kind][3] if q[0] == n), x)
    k.update_tag(); return i
def effets():
    compo(color=(.2, .2, .2)); a = lay("RECT", "A", (1, 0, 0), -1, 0, .4); b = lay("TEXT", "B", (0, 0, 1), 1, 0, .8); c = folders.new(bpy.context, [a, b]); k = precomp.ctl(c); r0 = R_("fx_base")
    for kind, v in (("fill", dict(couleur=(0, 1, 0, 1))), ("hue", dict(teinte=120)), ("invert", {}), ("bright", dict(lum=80)), ("tint", dict(noir=(1, 1, 0, 1))), ("levels", dict(ow=120)), ("ramp", {}), ("wipe", dict(fin=50)), ("radial", dict(fin=50)), ("fractal", {}), ("blur", dict(rayon=20)), ("turb", {}), ("wave", {}), ("twirl", dict(angle=120)), ("bulge", {}), ("shadow", dict(couleur=(0, 0, 0, 1), distance=20, lissage=8)), ("glow", dict(rayon=30)), ("stroke", dict(largeur=8)), ("repeat", dict(n=3, x=20, y=-20))):
        i = effet(k, kind, **v); p = R_("fx_" + kind); diff = sum(abs(x - y) for X in range(4, 480, 8) for Y in range(4, 270, 8) for x, y in zip(p(X, Y)[:3], r0(X, Y)[:3])); ok("effet de dossier " + kind, diff > 3000, diff)
        fx.save(k, []); fx.drop(k, i)
    p = R_("fx_retire"); ok("effets retires : comme avant", all(proche(p(x, y), r0(x, y)) for x in range(4, 480, 16) for y in range(4, 270, 16)))
def caches():
    compo(); im = O.new("img", None)
    e = lay("ELLIPSE", "Rond", s=.5); a = lay("SOLID", "Fond", (1, 0, 0)); r = mattes.give(bpy.context, a, e); p = R_("cache_rond"); ok("cache forme", not r and proche(p(240, 135), (255, 0, 0, 255)) and p(60, 60)[:3] == K and not e.ak_visible, (r, p(240, 135), p(60, 60)))
    a.ak_mattes[0].invert = True; p = R_("cache_inverse"); ok("inverse", p(240, 135)[:3] == K and p(60, 60)[0] == 255, (p(240, 135), p(60, 60))); a.ak_mattes[0].invert = False
    t = lay("TEXT", "Mot", s=.9, x=1); mattes.give(bpy.context, a, t); p = R_("cache_deux"); n1 = sum(p(x, y)[0] > 128 for x in range(0, 480, 3) for y in range(0, 270, 3)); a.ak_mattes[1].op = "ADD"; p = R_("cache_ajoute"); n2 = sum(p(x, y)[0] > 128 for x in range(0, 480, 3) for y in range(0, 270, 3)); ok("deux caches : croise puis ajoute", 0 < n1 < 900 and n2 > n1 + 1000, (n1, n2))
    e["ak_opacite"] = 50.0; e.update_tag(); a.ak_mattes.remove(1); p = R_("cache_opacite"); ok("opacite du cache", 100 < p(240, 135)[0] < 200, p(240, 135)); e["ak_opacite"] = 100.0; e.update_tag()
    T.give_span(e, sc); T.set_span(e, 5, 10); p = R_("cache_hors", 2); q = R_("cache_dans", 6); ok("cache hors de sa duree : rien", p(240, 135)[:3] == K and q(240, 135)[0] == 255, (p(240, 135), q(240, 135)))
    T.set_span(e, 1, 50); sc.frame_set(1); fx.add(bpy.context, e, "blur"); p = R_("cache_flou"); v = [p(x, 135)[0] for x in range(100, 380, 4)]; ok("cache flou", max(v) > 250 and sum(20 < x < 235 for x in v) > 4, v[:30])
def images():
    compo(); D = os.path.join(OUT, "src"); from bl_ext.user_default.nemo_kit.footage import add_image
    f = lay("SOLID", "Fond", (0, 1, 0)); im = add_image(bpy.context, D + "/mire.png"); im.name = "Mire"
    mattes.give(bpy.context, f, im); p = R_("cache_image"); ok("cache image, alpha", p(180, 135)[1] > 250 and p(300, 135)[1] == 0 and p(20, 20)[1] == 0, [p(180, 135), p(300, 135)])
    f.ak_mattes[0].mode = "LUMA"; p = R_("cache_luma"); ok("cache image, luminance", 40 < p(180, 135)[1] < 215, p(180, 135))
    g = lay("GRADIENT", "Degrade", (1, 1, 1)); mattes.free(f); mattes.give(bpy.context, f, g, "LUMA"); p = R_("cache_degrade"); ok("cache degrade en luminance", p(240, 250)[1] > p(240, 20)[1] + 60, (p(240, 250), p(240, 20)))
    mattes.free(f); im.ak_visible = True; g.ak_visible = False; f.ak_visible = False
    e = lay("ELLIPSE", "Rond", s=.3, x=-.6); mattes.give(bpy.context, im, e); p = R_("cache_sur_image"); ok("image decoupee, couleurs intactes", proche(p(180, 135), (200, 40, 10, 255), 6) and p(122, 77)[:3] == K, (p(180, 135), p(122, 77)))
    for k in ("shadow", "stroke"): fx.add(bpy.context, im, k)
    R_("cache_effets")
def dossier():
    compo(); nb = len(sc.collection.children) + 1; a = lay("RECT", "A", x=-1.2, s=.3); b = lay("ELLIPSE", "B", x=1.2, s=.3); c = folders.new(bpy.context, [a, b]); f = lay("SOLID", "Fond", (1, .5, 0)); r = mattes.give(bpy.context, f, c); p = R_("cache_dossier")
    ok("un dossier sert de cache", not r and p(120, 135)[0] > 250 and p(360, 135)[0] > 250 and p(240, 135)[0] == 0 and c.ak_hide, (r, p(120, 135), p(240, 135)))
    ok("pas de boucle", bool(mattes.give(bpy.context, a, f)))
    tops, tw = precomp.clone([["COLL", c, [["OBJ", a], ["OBJ", b]]]], sc.collection); precomp.redo(sc, tw); tri(); ok("copie du dossier", len(tops) == 1 and tw[a].parent == precomp.ctl(tops[0]) != precomp.ctl(c)); precomp.wipe(sc, tops[0]); ok("dossier efface", tops[0:] and c.name in sc.collection.children and len(sc.collection.children) == nb)
def cache_de_dossier():
    compo(); a = lay("RECT", "A", x=-1.2, s=.4); b = lay("ELLIPSE", "B", (1, 0, 0), x=1.2, s=.4); c = folders.new(bpy.context, [a, b]); k = precomp.ctl(c); m = lay("RECT", "M", s=.5); r = mattes.give(bpy.context, k, m); p = R_("dossier_cache")
    ok("un dossier est decoupe", not r and p(170, 135)[0] > 250 and p(310, 135)[0] > 250 and max(p(130, 135)[0], p(360, 135)[0], p(240, 135)[0]) < 5, (r, [p(x, 135) for x in (130, 170, 240, 310, 360)]))
    e = lay("ELLIPSE", "E", x=-1, s=.2); mattes.give(bpy.context, a, e); p = R_("dossier_cache2"); ok("cache du calque et du dossier", len(mattes.live(a)) == 2 and len(mattes.live(b)) == 1 and p(160, 135)[0] > 250 and max(p(190, 135)[0], p(110, 135)[0]) < 5, (p(110, 135), p(160, 135), p(190, 135)))
    ok("pas de boucle dossier", bool(mattes.give(bpy.context, k, a)) and bool(mattes.give(bpy.context, m, c))); mattes.free(k); p = R_("dossier_libre"); ok("cache du dossier retire", p(360, 135)[0] > 250 and m.ak_visible, p(360, 135))
    T.give_span(k, sc); T.set_span(k, 10, 20); m2 = lay("SOLID", "Fond", (0, 1, 0)); mattes.free(a); mattes.give(bpy.context, m2, c); p, q = R_("hors", 5), R_("dans", 12); ok("dossier-cache hors de sa duree", p(60, 135)[1] < 5 and q(60, 135)[1] > 250, (p(60, 135), q(60, 135)))
def ancre():
    compo(); a = lay("RECT", "A", x=2, y=1, s=.25); c = folders.new(bpy.context, [a]); k = precomp.ctl(c); tri(); w = a.matrix_world.translation.copy(); T.pick(bpy.context, [k]); bpy.ops.nemo_kit.arrange(action="ANCHOR"); tri()
    ok("point d'ancrage du dossier au milieu", abs(k.location.x - 2) < .01 and (a.matrix_world.translation - w).length < .001, (tuple(k.location), tuple(a.matrix_world.translation)))
def ordre():
    compo(); a = lay("RECT", "A", s=.2); T.pick(bpy.context, [a])
    for f, x, y in ((1, 0, 0), (11, 2, 0), (21, 2, 2)): a.location.x, a.location.y = x, y; a.keyframe_insert("location", frame=f)
    for fc in T.curves_for(a, "location", None):
        for q in fc.keyframe_points: q.interpolation = "LINEAR"
    bpy.ops.nemo_kit.switch(do="ORIENT"); v = []
    for f in (5, 15, 40): sc.frame_set(f); v.append(round(a.delta_rotation_euler.z, 2))
    ok("orientation auto", v == [0, 1.57, 1.57], v); bpy.ops.nemo_kit.switch(do="ORIENT"); ok("orientation retiree", a.delta_rotation_euler.z == 0)
def coupe():
    compo(); a = lay("RECT", "A", x=-1, s=.2); b = lay("RECT", "B", x=1, s=.2); c = folders.new(bpy.context, [a, b]); k = precomp.ctl(c); tri(); T.pick(bpy.context, [k]); sc.frame_set(20); n = len(T.layers(bpy.context)); r = T.split(None, bpy.context); tri()
    D = [precomp.ctl(x) for x in sc.collection.children if x.ak_hide is False and precomp.ctl(x)]; ok("couper un dossier", r == {"FINISHED"} and sorted((d.ak_entree, d.ak_sortie) for d in D) == [(sc.frame_start, 19), (20, sc.frame_end)], [(d.name, d.ak_entree, d.ak_sortie) for d in D])
    p, q = R_("coupe_a", 10), R_("coupe_b", 30); ok("les deux moities se relaient", p(144, 135)[0] > 250 and q(144, 135)[0] > 250, (p(144, 135), q(144, 135))); T.pick(bpy.context, [k]); T.erase(None, bpy.context); tri(); ok("Suppr efface le dossier entier", "A" not in O and "B" not in O and len(T.layers(bpy.context)) == n, [o.name for o in sc.objects])
for f in (place, effets, caches, images, dossier, cache_de_dossier, ancre, ordre, coupe): essai(f)
