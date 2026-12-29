"""Sans fenêtre : une compo posée dans une autre. Même image que l'origine, un temps à chaque utilisation, un changement visible partout."""
import os, sys, time, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, comp_lien, comps, folders, dossiers_lus, folder_time as ft, temps_lecture, fx, layers, mattes, precomp, units
T = units.T(); C = bpy.context; D = bpy.data; O = D.objects
def essai(f):
    try: t = time.time(); f(); print("RESULTAT ok  duree", f.__name__, "%.1f s" % (time.time() - t), flush=True)
    except Exception: traceback.print_exc(); ok(f.__name__, False)
def va(s): C.window.scene = s; commun.sc = s; globals()["sc"] = s
def tri(s=None): s = s or C.scene; folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); C.view_layer.update()
def veille():
    """Ce que fait l'interface un instant après chaque action"""
    while cl.follow(): pass
    r = cl.settle(C.scene); cl.log(); C.view_layer.update(); return r
def neuve(nom, w=480, h=270, n=50, fps=25, color=(0, 0, 0)):
    s = D.scenes.new(nom); comp.setup(s, w, h, fps, n / fps, color, "2D", 1); s.eevee.taa_render_samples = 8; va(s); return s
def vide():
    for s in list(D.scenes)[1:]: D.scenes.remove(s)
    va(D.scenes[0]); compo(); C.scene.name = "Hote"; C.scene.eevee.taa_render_samples = 8; C.scene.frame_start, C.scene.frame_end = 1, 50; return C.scene
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=.2):
    bpy.ops.nemo_kit.add_layer(kind=k, color=color); o = C.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def lin(o, path, *k, i=-1):
    for f, v in k:
        if i < 0: setattr(o, path, v)
        else: getattr(o, path)[i] = v
        o.keyframe_insert(path, index=i, frame=f)
    for fc in T.curves_of(o):
        for q in fc.keyframe_points: q.interpolation = "LINEAR"
def px(nom, f):
    tri(); s = C.scene; s.frame_set(f); T.refresh_visibility(s); im = s.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"
    s.render.filepath = os.path.join(OUT, "cp_" + nom + ".png"); bpy.ops.render.render(write_still=True)
    i = D.images.load(s.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), "f4"); i.pixels.foreach_get(a); a = np.round(a.reshape(i.size[1], i.size[0], 4) * 255); D.images.remove(i); return a
def ecart(a, b): d = np.abs(a - b).max(axis=2); return int(d.max()), int((d > 3).sum())
def logo(**k):
    s = neuve("Logo", **k); a = lay("RECT", "Carré", (1, 0, 0), -1, 0, .15); lin(a, "location", (1, -1.5), (50, 1.5), i=0); b = lay("ELLIPSE", "Rond", (0, .5, 1), 1, .6, .15); t = lay("TEXT", "Mot", (1, 1, 0), 0, -.8, .5); lin(t, "rotation_euler", (1, 0), (50, 1), i=2); T.give_span(b, s); T.set_span(b, 10, 30); tri(); return s
def membres(k, s=None): return {comp_lien.title(x): x for x in cl.every(cl.scan(s or C.scene, k))}
def base():
    A = vide(); B = logo(); ref = {f: px(f"ref{f}", f) for f in (1, 9, 10, 25, 30, 31, 45)}; va(A)
    t = time.perf_counter(); k = cl.place(C, B); dt = (time.perf_counter() - t) * 1000; tri()
    ok("posée", k is not None and cl.comp_of(k) == B and set(membres(k)) == {"Carré", "Rond", "Mot"}, f"{dt:.0f} ms {list(membres(k))}")
    ok("au début : rien à piloter", temps_lecture.neutral(k, A) and not any(temps_lecture.ghost(d) for o in cl.every(cl.scan(A, k)) if o.animation_data for d in o.animation_data.drivers))
    r = {f: ecart(px(f"pose{f}", f), ref[f]) for f in ref}; ok("même image que l'origine", all(v[1] == 0 for v in r.values()), r)
    k2 = cl.place(C, B, frame=11); tri(); D.collections["Logo"].ak_hide = True; r = {f: ecart(px(f"dec{f}", f + 10), ref[f]) for f in (1, 9, 10, 25, 30, 31)}; ok("deuxième utilisation, 10 images plus tard", all(v[1] == 0 for v in r.values()), r)
    r = px("avant", 5); ok("rien avant son entrée", r[..., :3].max() <= 1, int(r[..., :3].max())); D.collections["Logo"].ak_hide = False
    T.pick(C, [k2]); bpy.ops.nemo_kit.time(do="REVERSE"); D.collections["Logo"].ak_hide = True; a, b = T.span_of(k2, A); r = {f: ecart(px(f"env{f}", a + b - (f + 10)), ref[f]) for f in (9, 25, 31)}; ok("à l'envers", all(v[1] == 0 for v in r.values()), r)
    bpy.ops.nemo_kit.time(do="REMAP"); ok("le réglage du temps se montre", ft.PATH in T.shown(k2)); bpy.ops.nemo_kit.time(do="REMAP"); r = ecart(px("norm", 35), ref[25]); ok("puis se cache, vitesse normale", r[1] == 0 and ft.PATH not in T.shown(k2), r)
    bpy.ops.nemo_kit.stretch(k=200); r = ecart(px("lent", 11 + 2 * 24), ref[25]) if C.scene.frame_end >= 59 else None; A.frame_end = 120; r = ecart(px("lent", 11 + 48), ref[25]); ok("étirée à 200 %", r[1] == 0, r)
    A.frame_set(20); bpy.ops.nemo_kit.time(do="FREEZE"); r = ecart(px("fige", 90 if T.span_of(k2, A)[1] >= 90 else 60), px("fige0", 20)); ok("figée", r[1] == 0, r)
def partout():
    A = vide(); B = logo(); va(A); k, q = cl.place(C, B), cl.place(C, B, frame=8); q.location.x = 1; tri(); m, n = membres(k), membres(q)
    m["Rond"].location.y = -.4; m["Rond"].update_tag(); C.view_layer.update(); tri(); m, n = membres(k), membres(q)
    ok("bougé sur place : l'origine et l'autre suivent", all(abs(x.location.y + .4) < 1e-5 for x in (O["Rond"], m["Rond"], n["Rond"])), [x.location.y for x in (O["Rond"], m["Rond"], n["Rond"])])
    va(B); O["Mot"].data.body = "Salut"; b = O["Carré"]; b.scale.x = .4; tri(); mt = O["Rond"].active_material; next(z for z in mt.node_tree.nodes if z.type == "RGB").outputs[0].default_value = (0, 1, 0, 1); x = lay("RECT", "Neuf", (1, 0, 1), 0, 0, .1); ref = px("b_change", 20)
    va(A); tri(); m, n = membres(k), membres(q); rgb = lambda o: tuple(round(v, 2) for v in next(z for z in o.active_material.node_tree.nodes if z.type == "RGB").outputs[0].default_value)
    ok("changé dans l'origine : partout", all(z["Mot"].data.body == "Salut" and abs(z["Carré"].scale.x - .4) < 1e-5 and rgb(z["Rond"]) == (0, 1, 0, 1) and "Neuf" in z for z in (m, n)), [[z["Mot"].data.body, round(z["Carré"].scale.x,3), rgb(z["Rond"]), list(z)] for z in (m, n)] + [rgb(O["Rond"])])
    precomp.folder(q, A).ak_hide = True; r = ecart(px("a_change", 20), ref); ok("même image après les changements", r[1] == 0, r); precomp.folder(q, A).ak_hide = False
    fc = T.curves_for(m["Carré"], "location")[0]; fc.keyframe_points[1].co.y = 2.2; m["Carré"].update_tag(); C.view_layer.update(); tri(); y = {z.name: T.curves_for(z, "location")[0].keyframe_points[1].co.y for z in (O["Carré"], n["Carré"])}; ok("clé changée sur place", all(abs(v - 2.2) < 1e-5 for v in y.values()), y)
    A.frame_set(20); a = n["Carré"].matrix_world.translation.x - q.matrix_world.translation.x; d = T.curves_for(O["Carré"], "location")[0].evaluate(13); C.view_layer.update(); a = n["Carré"].evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.x - 1; ok("lue à l'heure de chacune", abs(a - d) < 1e-4, (a, d))
    # ordre, suppression, ajout, dossier, sur place
    c = precomp.folder(k, A); folders.put(A, [m["Mot"]], c, m["Neuf"]); tri(); L = lambda s, z=None: [comp_lien.title(x) for x in cl.every(cl.scan(s, z))]; ok("ordre changé sur place", L(B)[0] == "Mot" and L(A, q) == L(B) == L(A, k), (L(B), L(A, q)))
    m = membres(k); O.remove(m["Neuf"]); tri(); ok("supprimé sur place : partout", "Neuf" not in L(B) and L(A, q) == L(B) and "Neuf" not in O, L(B))
    e = lay("ELLIPSE", "Dehors", s=.1); tri(); folders.put(A, [e], c); tri(); ok("rangé dedans : partout", "Dehors" in L(B) and L(A, q) == L(B) == L(A, k), (L(B), L(A, k), L(A, q)))
    m = membres(k); folders.put(A, [m["Dehors"]], None); tri(); ok("ressorti : retiré de l'origine", "Dehors" not in L(B) and L(A, q) == L(B) and cl.OF not in O["Dehors"], (L(B), [o.name for o in A.objects]))
    m = membres(k); dd = folders.new(C, [m["Carré"], m["Rond"]], "Duo"); tri(); ok("dossier fait dedans : partout", any(x.name.startswith("Duo") for x in B.collection.children_recursive) and L(A, q) == L(B) == L(A, k), (L(B), L(A, k), L(A, q)))
    m = membres(k); m["Mot"].name = "Titre"; tri(); ok("renommé sur place : l'origine et les autres", "Titre" in L(B) and L(A, q) == L(B) == L(A, k), (L(B), L(A, k)))
    va(B); ref = px("b_fin", 20); va(A); precomp.folder(q, A).ak_hide = True; O["Dehors"].ak_visible = False; r = ecart(px("a_fin", 20), ref); ok("même image à la fin", r[1] == 0, r)
    t = time.perf_counter(); cl.settle(A); ok("rien à faire : rien ne bouge", not cl.settle(A), f"{(time.perf_counter() - t) * 1000:.1f} ms")
def niveaux():
    A = vide(); B = logo(); M = neuve("Milieu"); k1 = cl.place(C, B, frame=6); f = lay("SOLID", "Fond", (.1, .1, .3), s=1); folders.put(M, [f], None, None); tri(); ref = {f: px(f"mil{f}", f) for f in (8, 20, 33)}
    va(A); k = cl.place(C, M, frame=4); tri(); r = {f: ecart(px(f"niv{f}", f + 3), ref[f]) for f in ref}; ok("trois niveaux", all(v[1] == 0 for v in r.values()), r)
    ok("boucles refusées", cl.place(C, A) is None and cl.loops(B, A) and cl.loops(B, M) and cl.loops(M, A) and not cl.loops(A, B)); va(B); ok("boucle refusée, directe et indirecte", cl.place(C, A) is None and cl.place(C, M) is None and cl.place(C, B) is None); va(A)
    seul = cl.place(C, A2 := D.scenes["Logo"]); c = precomp.folder(k, A); kk = next(x for x in cl.every(cl.scan(A, k)) if precomp.is_ctl(x)); c2 = precomp.folder(kk, A); u = cl.place(C, M, frame=1); folders.put(A, [precomp.folder(u, A)], c2); ok("boucle refusée en rangeant", precomp.folder(u, A).name in A.collection.children); precomp.wipe(A, precomp.folder(u, A)); precomp.wipe(A, precomp.folder(seul, A)); tri()
    r = next(x for x in cl.every(cl.scan(A, k)) if comp_lien.title(x) == "Rond"); r.location.x = -.7; r.update_tag(); tri(); ok("réglé tout au fond : remonte jusqu'à l'origine", abs(O["Rond"].location.x + .7) < 1e-5 and all(abs(o.location.x + .7) < 1e-5 for o in O if comp_lien.title(o) == "Rond"), [(o.name, round(o.location.x, 2)) for o in O if comp_lien.title(o) == "Rond"])
    va(B); O["Carré"].scale.y = .3; tri(); va(A); tri(); ok("changé tout au fond : redescend partout", all(abs(o.scale.y - .3) < 1e-5 for o in O if comp_lien.title(o) == "Carré"), [(o.name, round(o.scale.y, 2)) for o in O if comp_lien.title(o) == "Carré"])
    va(M); ref = px("mil_b", 20); va(A); r = ecart(px("niv_b", 23), ref); ok("trois niveaux, après", r[1] == 0, r)
DIT = []
_tr = cl._transfer
def _note(nodes, ts, home, link, ch, *a): DIT.append((ts.name, a[1].name, a[0], [x.name for x in ch])); return _tr(nodes, ts, home, link, ch, *a)
cl._transfer = _note
def cadre():
    A = vide(); B = neuve("Petite", 240, 130); lay("SOLID", "Fond", (1, 1, 1), s=1); a = lay("ELLIPSE", "Bord", (1, 0, 0), 1.2, 0, .5); tri(); ref = px("petite", 20); va(A); k = cl.place(C, B); tri(); p = px("cadre", 20); r = ecart(p[72:198, 122:358], ref[2:128, 2:238])
    ok("taille différente : rognée au cadre", r[1] == 0, r); p[69:201, 119:361] = 0
    ok("rien hors du cadre", p[..., :3].max() <= 1, p[..., :3].max())
    k.rotation_euler.z = .5; k.scale = (1.4, 1.4, 1); k.location.x = .3; k.update_tag(); p = px("cadre_tourne", 20); n = int((p[..., :3].max(axis=2) > 128).sum()); ok("le cadre tourne et grandit avec elle", abs(n - 240 * 130 * 1.96) / (240 * 130 * 1.96) < .02, n / (240 * 130 * 1.96))
    T.pick(C, [k]); bpy.ops.nemo_kit.arrange(action="ANCHOR"); q = px("cadre_ancre", 20); ok("point d'ancrage déplacé : même image", ecart(p, q)[1] < 30, ecart(p, q))
    k.rotation_euler.z = 0; k.scale = (1, 1, 1); k.location = (0, 0, k.location.z); va(B); O["Fond"].hide_render = False; tri(); va(A); tri()
    B2 = neuve("Grande", 960, 540); lay("SOLID", "FondG", (0, 1, 0), s=1); va(A); g = cl.place(C, B2); tri(); ok("plus grande que la compo : rien à rogner", not list(g[cl.CROP] or ()) and px("grande", 5)[5, 5, 1] == 255, (list(g[cl.CROP] or ()), px("grande", 5)[5, 5]))
    lin(g, "scale", (1, (1, 1, 1)), (50, (.25, .25, 1))); T.curves_of(g); p = px("grande_anim", 50); ok("animée : rognée", len(g[cl.CROP]) == 2 and p[5, 5, 1] == 0 and p[135, 240, 1] == 255, list(g[cl.CROP]))
def ensemble():
    A = vide(); B = logo(); va(A); f = lay("SOLID", "Fond", (.2, .2, .2), s=1); k = cl.place(C, B, frame=6); q = cl.place(C, B); q.location.y = .7; tri(); r0 = px("ens0", 20)
    k["ak_opacite"] = 50.0; k.update_tag(); p = px("ens_opa", 20); ok("opacité à elle", ecart(p, r0)[1] > 300 and all(abs(o.get("ak_opacite", 100) - 100) < 1e-5 for o in B.objects if "ak_opacite" in o)); k["ak_opacite"] = 100.0; k.update_tag()
    i = fx.add(C, k, "fill"); k.update_tag(); p = px("ens_fx", 20); ok("effet sur l'ensemble", ecart(p, r0)[1] > 300 and not fx.stack(q)); va(B); ok("l'origine n'a pas l'effet", ecart(px("ens_src", 15), px("ens_src2", 15))[1] == 0 and not any(fx.stack(o) for o in B.objects)); va(A); fx.save(k, []); fx.drop(k, i); p = px("ens_fx0", 20); ok("effet retiré : comme avant", ecart(p, r0)[1] == 0, ecart(p, r0))
    m = lay("RECT", "Cache", s=.3); r = mattes.give(C, k, m); p = px("ens_cache", 20); ok("cache sur l'ensemble", not r and ecart(p, r0)[1] > 100, r); mattes.free(k); m.ak_visible = False; r = mattes.give(C, f, precomp.folder(q, A)); p = px("ens_sert", 20); ok("la compo posée sert de cache", not r and ecart(p, r0)[1] > 100, r); mattes.free(f); O.remove(m); precomp.folder(q, A).ak_hide = False
    precomp.folder(k, A).ak_mode = "ADD"; tri(); p = px("ens_mode", 20); ok("mode de fusion sur l'ensemble", ecart(p, r0)[1] > 100, ecart(p, r0)); precomp.folder(k, A).ak_mode = "NORMAL"; p = px("ens_fin", 20); ok("tout retiré : comme avant", ecart(p, r0)[1] == 0, ecart(p, r0))
    w = {n: o.matrix_world.copy() for n, o in membres(k).items()}; k.rotation_euler.x = .7; k.update_tag(); C.view_layer.update(); ok("tournée en 3D, en bloc", all((o.matrix_world.translation - w[n].translation).length > 0 or n == "Carré" for n, o in membres(k).items()) and abs(membres(q)["Mot"].matrix_world.to_euler().x) < 1e-5); k.rotation_euler.x = 0
def gestes():
    A = vide(); B = logo(); va(A); op = bpy.ops.nemo_kit; op.comp(do="PLACE", name="Logo"); tri(); k = cl.uses(A)[0]; c = precomp.folder(k, A); ok("posée par le menu, choisie", c.name.startswith("Logo") and k.select_get() and dossiers_lus.chosen(C) == c, (c.name, k.select_get(), dossiers_lus.chosen(C), C.selected_objects))
    T.pick(C, [k]); op.duplicate(); tri(); U = cl.uses(A); q = next(x for x in U if x != k); ok("dupliquée : une utilisation de plus", len(U) == 2 and cl.comp_of(q) == B and set(membres(q)) == {"Mot", "Rond", "Carré"} and len(cl.every(cl.scan(B))) == 3 and all(x.animation_data.action == O[comp_lien.title(x)].animation_data.action for x in cl.every(cl.scan(A, q)) if x.animation_data and x.animation_data.action), [precomp.folder(u, A).name for u in U])
    m = membres(k); T.pick(C, [m["Rond"]]); op.duplicate(); tri(); L = [comp_lien.title(x) for x in cl.every(cl.scan(B))]; ok("calque dupliqué dedans : partout", len(L) == 4 and [comp_lien.title(x) for x in cl.every(cl.scan(A, q))] == L == [comp_lien.title(x) for x in cl.every(cl.scan(A, k))], L)
    T.pick(C, [k]); A.frame_set(20); op.comp(do="OPEN"); ok("ouverte dans son onglet, à la même image", C.window.scene == B and B.frame_current == 20, B.frame_current); op.comp(do="BACK"); ok("retour à la parente", C.window.scene == A); commun.sc = A
    T.pick(C, [k]); op.folder(do="ENTER"); ok("double-clic (Ouvrir seul) : son onglet", C.window.scene == B and not A.ak_dans); op.comp(do="BACK")
    B.name = "Marque"; tri(); ok("compo renommée : le calque suit", sorted(precomp.folder(u, A).name for u in cl.uses(A))[0].startswith("Marque"), [precomp.folder(u, A).name for u in cl.uses(A)])
    m = membres(k); C.view_layer.objects.active = m["Mot"]; op.layer_rename(new_name="Titre"); tri(); ok("renommé dedans par le menu", "Titre" in B.objects and comp_lien.title(membres(q)["Titre"]) == "Titre", list(membres(k)))
    n = len(O); T.pick(C, [q]); op.folder(do="DELETE"); tri(); ok("supprimée : l'origine reste, sans restes", len(cl.uses(A)) == 1 and len(cl.every(cl.scan(B))) == 4 and len(O) == n - 6, (n, len(O)))
    r0 = px("ges0", 25); T.pick(C, [k]); op.comp(do="PLAIN"); tri(); c = dossiers_lus.chosen(C); r = ecart(px("ges1", 25), r0); ok("en dossier : même image, plus de lien", r[1] == 0 and not cl.uses(A) and cl.HERE not in A and not any(x in o for o in A.objects for x in cl.LINKS) and ft.KEY not in precomp.ctl(c), r)
    x = next(o for o in c.all_objects if o.name.startswith("Rond")); y0 = O["Rond"].location.y; x.location.y += .3; T.curves_for(next(o for o in c.all_objects if o.name.startswith("Carré")), "location")[0].keyframe_points[0].co.y = -9; tri(); ok("dossier détaché : l'origine ne bouge plus", O["Rond"].location.y == y0 and T.curves_for(B.objects["Carré"], "location")[0].keyframe_points[0].co.y > -2)
    D.scenes.remove(B); tri(); ok("sans la compo d'origine : rien ne casse", len(c.all_objects) > 3)
def origine():
    A = vide(); B = logo(); va(A); k = cl.place(C, B, frame=5); tri(); r0 = px("ori0", 25); D.scenes.remove(B); tri(); r = ecart(px("ori1", 25), r0); ok("compo d'origine effacée : un dossier, même image", r[1] == 0 and not cl.uses(A), r)
def convertir():
    A = vide(); A.ak_timeline = True; a = lay("RECT", "A", (1, 0, 0), -1, .2, .2); lin(a, "location", (1, -1.5), (50, 1), i=0); b = lay("ELLIPSE", "B", (0, 1, 0), 1, 0, .2); t = lay("TEXT", "C", (1, 1, 0), 0, -.8, .4); z = lay("SOLID", "Fond", (.1, .1, .2), s=1); folders.put(A, [z], None); t.parent = b; fx.add(C, a, "glow" if "glow" in fx.FX else "invert"); T.give_span(t, A); T.set_span(t, 5, 40); tri(); R0 = {f: px(f"conv{f}", f) for f in (3, 20, 45)}
    T.pick(C, [a, b, t]); bpy.ops.nemo_kit.comp(do="NEW", name="Bloc"); tri(); s = D.scenes.get("Bloc"); r = {f: ecart(px(f"conv_b{f}", f), R0[f]) for f in R0}; ok("précomposer en vraie compo : même image", s is not None and len(cl.uses(A)) == 1 and all(v[1] == 0 for v in r.values()), r)
    ok("la compo a les calques, noms propres, même timeline", s.ak_timeline == A.ak_timeline and {o.name for o in cl.every(cl.scan(s))} == {"A", "B", "C"} and s.frame_end == A.frame_end and s.render.resolution_x == A.render.resolution_x, [o.name for o in cl.every(cl.scan(s))]); z.ak_visible = False; tri(); r1 = {f: px(f"conv_h{f}", f) for f in R0}; va(s); r = {f: ecart(px(f"conv_s{f}", f), r1[f]) for f in R0}; ok("même image une fois ouverte", all(v[1] == 0 for v in r.values()), r); va(A); z.ak_visible = True
    k = cl.uses(A)[0]; k.location.x = .5; k.scale = (.8, .8, 1); k.update_tag(); r0 = px("conv_p", 20); T.pick(C, [k]); bpy.ops.nemo_kit.comp(do="PLAIN"); r = ecart(px("conv_q", 20), r0); ok("compo vers dossier", r[1] == 0 and not cl.uses(A), r); c = dossiers_lus.chosen(C); bpy.ops.nemo_kit.comp(do="MAKE"); r = ecart(px("conv_r", 20), r0); ok("dossier vers compo, place gardée", r[1] == 0 and len(cl.uses(A)) == 1, r)
    m = lay("RECT", "Dehors", s=.1); e = lay("ELLIPSE", "E", s=.1); e.parent = m; c = folders.new(C, [e], "Lié"); s2, n = cl.convert(C, c); ok("lien vers dehors : compté", n == 1, n)
    g = folders.new(C, [lay("RECT", "G", s=.1)], "Temps"); kg = precomp.ctl(g); T.pick(C, [kg]); bpy.ops.nemo_kit.time(do="REMAP"); T.curves_for(kg, ft.PATH)[0].keyframe_points[1].co.y /= 2; lin(O["G"], "location", (1, -1), (50, 1), i=0); tri(); r0 = px("conv_t", 40); T.pick(C, [kg]); bpy.ops.nemo_kit.comp(do="MAKE"); r = ecart(px("conv_u", 40), r0); ok("dossier déjà ralenti : son temps est gardé", r[1] == 0, r)
def reglages():
    A = vide(); B = logo(); b = O["Rond"]; from bl_ext.user_default.nemo_kit import multiparent; va(A); k = cl.place(C, B); q = cl.place(C, B, frame=11); tri()
    comps.set_fps(B, 50); tri(); n = [round(T.curves_for(x, "location")[0].keyframe_points[1].co.x) for x in (O["Carré"], membres(k)["Carré"])]; ok("cadence de l'origine changée", n == [100, 100] or n[0] == n[1], (n, B.frame_end)); ref = px_de(B, "fps_ref", 41); va(A); precomp.folder(q, A).ak_hide = True; r = ecart(px("fps_pose", 21), ref); ok("elle garde sa vitesse", r[1] < 60, r)
    p0 = T.curves_for(O["Carré"], "location")[0].keyframe_points[1].co.x; comps.set_fps(A, 50); tri(); ok("cadence de la parente changée : l'origine ne bouge pas", T.curves_for(O["Carré"], "location")[0].keyframe_points[1].co.x == p0)
    s = comps.twin(C, A); va(s); tri(); ok("compo dupliquée : montre la même origine", len(cl.uses(s)) == 2 and all(cl.comp_of(x) == B and len(cl.every(cl.scan(s, x))) == 3 for x in cl.uses(s)), len(cl.uses(s)))
def px_de(s, nom, f): va(s); return px(nom, f)
def fichier():
    A = vide(); B = logo(); M = neuve("Milieu", 240, 135); cl.place(C, B, frame=4); va(A); k = cl.place(C, M, frame=3); q = cl.place(C, B, frame=11); q.location.x = .6; tri(); r0 = {f: px(f"fic{f}", f) for f in (12, 30)}; p = os.path.join(OUT, "comps.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    bpy.ops.wm.open_mainfile(filepath=p); globals()["O"] = bpy.data.objects; va(D.scenes["Hote"]); DIT.clear(); ok("rouvert : rien à refaire", not cl.settle(C.scene), DIT); r = {f: ecart(px(f"fic_r{f}", f), r0[f]) for f in r0}; ok("même image après réouverture", all(v[1] == 0 for v in r.values()), r)
    b = O["Rond"]; b.location.y = -.5; tri(); ok("toujours liée", all(abs(o.location.y + .5) < 1e-5 for o in O if comp_lien.title(o) == "Rond"))
def annule():
    A = vide(); B = logo(); va(A); bpy.ops.ed.undo_push(message="base"); bpy.ops.nemo_kit.comp("EXEC_DEFAULT", True, do="PLACE", name="Logo"); n = len(cl.uses(C.scene)); bpy.ops.ed.undo(); a = len(cl.uses(C.scene)); bpy.ops.ed.redo(); ok("annuler, rétablir la pose", (n, a, len(cl.uses(C.scene))) == (1, 0, 1), (n, a, len(cl.uses(C.scene))))
    veille(); y = lambda: (round(D.objects["Rond"].location.y, 3), round(membres(cl.uses(C.scene)[0])["Rond"].location.y, 3)); V = [y()]
    for v in (-.9, .1, .4):                                                  # trois réglages faits dedans, chacun suivi de son accord
        q = membres(cl.uses(C.scene)[0])["Rond"]; q.location.y = v; q.update_tag(); C.view_layer.update(); bpy.ops.ed.undo_push(message="bouge"); veille(); V.append(y())
    ok("réglé dedans, trois fois", V == [(.6, .6), (-.9, -.9), (.1, .1), (.4, .4)], V); r = []
    for _ in range(3): bpy.ops.ed.undo(); veille(); r.append(y())
    ok("un seul Annuler par réglage", r == V[2::-1], r); r = []
    for _ in range(3): bpy.ops.ed.redo(); veille(); r.append(y())
    ok("un seul Rétablir par réglage", r == V[1:], r)
    bpy.ops.ed.undo(); veille(); bpy.ops.ed.undo(); veille(); q = membres(cl.uses(C.scene)[0])["Rond"]; q.location.y = -.2; q.update_tag(); C.view_layer.update(); bpy.ops.ed.undo_push(message="bouge"); veille(); bpy.ops.ed.undo(); veille(); ok("annuler, régler, annuler", y() == V[1], y())
    for _ in range(2): bpy.ops.ed.undo(); veille()
    ok("jusqu'avant la pose", not cl.uses(C.scene), len(cl.uses(C.scene)))
    globals()["O"] = bpy.data.objects; va(C.scene)                             # annuler refait la base : les raccourcis de cet essai sont périmés
def nouveau08():
    """Ce que la 0.8 a apporté, dans une compo posée : calques guides, manettes, nouveaux effets"""
    A = vide(); B = logo(); va(B); g = lay("SOLID", "Repère", (0, 1, 0), s=1); ref0 = px("n8_avec", 20); g.ak_guide = True; ref = px("n8_sans", 20); ok("guide : absent du rendu de l'origine", ecart(ref, ref0)[1] > 1000)
    va(A); k = cl.place(C, B); tri(); m = membres(k); r = ecart(px("n8_g", 20), ref); ok("guide dans une compo posée : transmis, ni au rendu ni dans la vue", m["Repère"].ak_guide and m["Repère"].hide_viewport and r[1] == 0, (m["Repère"].ak_guide, m["Repère"].hide_viewport, r))
    va(B); g.ak_guide = False; tri(); va(A); tri(); r = ecart(px("n8_g2", 20), ref0); ok("guide éteint dans l'origine : revient partout", not membres(k)["Repère"].ak_guide and r[1] == 0, r)
    m = membres(k)["Repère"]; m.ak_guide = True; m.update_tag(); C.view_layer.update(); tri(); ok("guide allumé sur place : remonte à l'origine", O["Repère"].ak_guide)
    va(B); T.pick(C, [O["Rond"], O["Mot"]]); bpy.ops.nemo_kit.folder("EXEC_DEFAULT", do="NEW", name="Duo"); tri(); d = precomp.folder(next(o for o in B.objects if precomp.is_ctl(o)), B); d.ak_guide = True; ref = px("n8_d", 20)
    va(A); tri(); r = ecart(px("n8_d2", 20), ref); ok("dossier guide dans l'origine : pareil une fois posé", r[1] == 0 and any(c.ak_guide for c in A.collection.children_recursive), r)
    # une manette dans l'origine mène ses reflets
    from bl_ext.user_default.nemo_kit import poses as Q
    A = vide(); B = logo(); va(B); b = O["Rond"]
    for f, v in zip((1, 11, 21, 31, 41), ((0, 0), (1.5, 0), (-1.5, 0), (0, .8), (0, -.8))):
        b.location.x, b.location.y = v; b.keyframe_insert("location", index=0, frame=f); b.keyframe_insert("location", index=1, frame=f)
    T.pick(C, [b]); ok("manette créée", bpy.ops.nemo_kit.poses(kind="JOY") == {"FINISHED"}); h = C.object; h.location.x = .8; h.update_tag(); C.view_layer.update(); ref = px("n8_m", 20); va(A); k = cl.place(C, B); tri(); r = ecart(px("n8_m2", 20), ref); ok("manette posée : même image", r[1] == 0, r)
    va(B); h = next(o for o in B.objects if Q.KIND in o and o.parent and Q.KIND in o.parent); h.location.x = -.6; h.update_tag(); C.view_layer.update(); ref = px("n8_m3", 20); va(A); tri(); r = ecart(px("n8_m4", 20), ref); ok("manette tirée dans l'origine : la compo posée suit", r[1] == 0, r)
    L = [x for x in cl.every(cl.scan(A, k)) if Q.KIND in x and x.parent and Q.KIND in x.parent]; hm = L[0] if L else None; ok("le reflet du manche est à lui", len(L) == 1 and hm is not h and next(t.id for d in membres(k)["Rond"].animation_data.drivers for v in d.driver.variables for t in v.targets if t.id and Q.KIND in t.id) is hm)
    if hm: hm.location.x = .3; hm.update_tag(); C.view_layer.update(); tri(); h = next(o for o in B.objects if Q.KIND in o and o.parent and Q.KIND in o.parent); ok("manette tirée sur place : remonte à l'origine", abs(h.location.x - .3) < 1e-5, h.location.x)
def bords():
    """Contour, ombre, lueur et ombre de dossier : rien ne dépasse du cadre d'une compo plus petite"""
    A = vide(); B = neuve("Petite", 240, 130); a = lay("ELLIPSE", "Bord", (1, 0, 0), 1.1, 0, .4)
    for q, L in (("stroke", (("largeur", 30), ("couleur", (1, 1, 0, 1)))), ("shadow", (("distance", 40), ("direction", 90), ("lissage", 10), ("couleur", (0, 1, 0, 1)), ("opacite", 100))), ("glow", (("rayon", 50),))):
        i = fx.add(C, a, q); [fx.set_param(a, i, next(p for p in fx.FX[q][3] if p[0] == n), v) for n, v in L]
    b = lay("RECT", "Dossier", (0, 0, 1), -1.1, 0, .1); T.pick(C, [b]); bpy.ops.nemo_kit.folder("EXEC_DEFAULT", do="NEW", name="Rangé"); tri(); d = next(o for o in B.objects if precomp.is_ctl(o)); i = fx.add(C, d, "shadow"); [fx.set_param(d, i, next(p for p in fx.FX["shadow"][3] if p[0] == n), v) for n, v in (("distance", 40), ("direction", 270), ("couleur", (1, 0, 1, 1)), ("opacite", 100))]
    tri(); ref = px("bords0", 5); va(A); k = cl.place(C, B); tri(); p = px("bords", 5); r = ecart(p[71:199, 121:359], ref[1:-1, 1:-1]); q = p.copy(); q[69:201, 119:361] = 0
    ok("contour, ombre, lueur : rien hors du cadre", q[..., :3].max() <= 1, q[..., :3].max()); ok("et la même image dedans, au lissage du bord près", r[1] == 0, r)
    i = fx.add(C, k, "shadow"); [fx.set_param(k, i, next(p for p in fx.FX["shadow"][3] if p[0] == n), v) for n, v in (("distance", 40), ("direction", 90), ("couleur", (1, 1, 1, 1)), ("opacite", 100))]; tri(); p = px("bords_ombre", 5); ok("l'ombre de la compo elle-même, elle, en sort", p[70:200, 362:400, :3].max() > 100, p[70:200, 362:400, :3].max())
def effets08a(): effets08(0, 3)
def effets08b(): effets08(1, 3)
def effets08c(): effets08(2, 3)
def effets08(m=0, n=1):
    """Les effets arrivés avec la 0.8 : même image, posés ou non. Par tiers : d'un bloc, plus d'une demi-heure sous Windows sans carte graphique"""
    from bl_ext.user_default.nemo_kit import fx_plus
    neufs = sorted(q for q in {*fx_plus.TONE, *fx_plus.LIGHT, *fx_plus.CUT, *fx_plus.BEND, *fx_plus.FOLD, *fx_plus.UV} - fx_plus.ONLY if q in fx.FX); neufs = neufs[m::n]
    faux, muets = {}, []
    for q in neufs:
        A = vide(); B = logo(); O["Rond"].scale = (.3, .2, 1); nu = px("e8_nu", 20); C.view_layer.objects.active = O["Rond"]
        i = fx.add(C, O["Rond"], q)
        if i is None: faux[q] = "pas posé"; continue
        for z in fx.FX[q][3]:                           # un nombre à zéro ne montre rien : on le pousse
            if z[2] == fx.F and abs(z[3]) < 1e-6: fx.set_param(O["Rond"], i, z, 35)
        C.view_layer.update(); ref = px("e8_" + q, 20); muets += [q] if ecart(ref, nu)[1] == 0 else []; va(A); k = cl.place(C, B); tri(); r = ecart(px("e8_" + q + "_p", 20), ref)
        if r[1]: faux[q] = r
    print("DIT effets essayés", neufs, "sans effet visible à leurs réglages de départ", muets); ok("effets de la 0.8 : même image une fois posés", not faux and set(muets) <= {"cards", "swap", "balance", "etire", "sansnoir"}, (faux, muets))      # ceux-là attendent une avancée, une couleur présente ou du noir
AK_Q = os.environ.get("AK_Q") or os.environ.get("PARTIE")
for f in ([globals()[q] for q in AK_Q.split(",")] if AK_Q else (base, partout, niveaux, cadre, ensemble, gestes, origine, convertir, reglages, fichier, annule, nouveau08, bords, effets08)): essai(f)
