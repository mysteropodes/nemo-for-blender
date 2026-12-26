"""Sans fenêtre : les réglages exposés d'une compo. Chaque exemplaire a les siens, l'original ne bouge pas, et l'image est la même sans le kit."""
import os, sys, time, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import langue, comp, comp_layer as cl, comp_lien, comps, expose as ex, expose_habit as eh, folder_time as ft, folders, footage, fx, layers, precomp, source_text, temps_lecture, units
T = units.T(); C = bpy.context; D = bpy.data; O = D.objects
def essai(f):
    try: t = time.time(); f(); print("RESULTAT ok  duree", f.__name__, "%.1f s" % (time.time() - t), flush=True)
    except Exception: traceback.print_exc(); ok(f.__name__, False)
def va(s): C.window.scene = s; commun.sc = s; globals()["sc"] = s
def tri(s=None): s = s or C.scene; folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); C.view_layer.update()
def neuve(nom, w=480, h=270, n=50, fps=25, color=(0, 0, 0)):
    s = D.scenes.new(nom); comp.setup(s, w, h, fps, n / fps, color, "2D", 1); s.eevee.taa_render_samples = 8; va(s); return s
def vide():
    for s in list(D.scenes)[1:]: D.scenes.remove(s)
    va(D.scenes[0]); compo(); C.scene.name = "Hote"; C.scene.eevee.taa_render_samples = 8; C.scene.frame_start, C.scene.frame_end = 1, 50; return C.scene
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=.2):
    bpy.ops.nemo_kit.add_layer(kind=k, color=color); o = C.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def lin(o, path, *k, i=-1):
    for f, v in k:
        if i < 0: setattr(o, path, v) if not path.startswith("[") else o.__setitem__(path[2:-2], v)
        else: getattr(o, path)[i] = v
        o.keyframe_insert(path, index=i, frame=f)
    for fc in T.curves_of(o):
        for q in fc.keyframe_points: q.interpolation = "LINEAR"
def px(nom, f):
    tri(); s = C.scene; s.frame_set(f); T.refresh_visibility(s); im = s.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"
    s.render.filepath = os.path.join(OUT, "ex_" + nom + ".png"); bpy.ops.render.render(write_still=True)
    i = D.images.load(s.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), "f4"); i.pixels.foreach_get(a); a = np.round(a.reshape(i.size[1], i.size[0], 4) * 255); D.images.remove(i); return a
def ecart(a, b): d = np.abs(a - b).max(axis=2); return int(d.max()), int((d > 3).sum())
def membres(k, s=None): return {comp_lien.title(x): x for x in cl.every(cl.scan(s or C.scene, k))}
def rgb(o): return tuple(round(v, 3) for v in ex.raw(o, ex.COL)[:3])
def num(o, p, ax=""): v = ex.raw(o, p, ax); return round(v[0], 4) if isinstance(v, list) else round(v, 4)
def carte():
    """Une étiquette : un fond, un trait de la même couleur, un titre"""
    s = neuve("Carte"); a = lay("RECT", "Fond", (1, 0, 0), 0, 0, .3); b = lay("ELLIPSE", "Point", (1, 0, 0), 1.6, .7, .1); t = lay("TEXT", "Titre", (1, 1, 0), 0, 0, .5); t.data.body = "Bonjour"; T.prepare_opacity(a); tri(); return s
def expo(s, *L, nom=""): e, why = ex.add(s, [(o, p, i) for o, p, i in L], nom); return e if not why else print("REFUS", why) or e
def met(k, e, v): eh.give(k, e, v); C.view_layer.update(); tri()
def base():
    A = vide(); B = carte(); va(B); ref = px("orig", 10); va(A); k, q = cl.place(C, B), cl.place(C, B); q.location.y = .1; tri()
    et, ec, eo = expo(B, (O["Titre"], ex.TXT, None)), expo(B, (O["Fond"], ex.COL, None), (O["Point"], ex.COL, None), nom="Couleur"), expo(B, (O["Fond"], ex.OPA, None))
    ok("exposés : numéros, noms, genres", [(e.num, e.nom, e.genre) for e in B.ak_expose] == [(1, "Titre", "TXT"), (2, "Couleur", "COL"), (3, eo.nom, "NUM")], [(e.num, e.nom, e.genre, e.unite) for e in B.ak_expose])
    e2, why = ex.add(B, [(O["Titre"], ex.TXT, None)]); ok("deux fois le même : un seul réglage", why and e2.num == 1 and len(B.ak_expose) == 3, why)
    tri(); ok("chaque exemplaire a ses valeurs, celles de l'original", k["ak_rg1"] == "Bonjour" and list(k["ak_rg2"])[:3] == [1, 0, 0] and abs(k["ak_rg3"] - 100) < 1e-6 and not any(eh.changed(k, e) for e in B.ak_expose), [k.get("ak_rg1"), list(k.get("ak_rg2", ())), k.get("ak_rg3")])
    ok("rien à faire : rien ne bouge", not cl.settle(A) and not cl.owed(A))
    precomp.folder(q, A).ak_hide = True; r = ecart(px("pose", 10), ref); ok("exposer ne change pas l'image", r[1] == 0, r); precomp.folder(q, A).ak_hide = False
    et, ec, eo = B.ak_expose
    met(k, et, "Coucou"); met(k, ec, [0, .5, 1, 1]); met(k, eo, 40.0); m, n = membres(k), membres(q)
    ok("l'exemplaire réglé", (m["Titre"].data.body, rgb(m["Fond"]), rgb(m["Point"]), num(m["Fond"], ex.OPA)) == ("Coucou", (0, .5, 1), (0, .5, 1), 40), (m["Titre"].data.body, rgb(m["Fond"]), rgb(m["Point"]), num(m["Fond"], ex.OPA)))
    ok("l'autre et l'original n'ont pas bougé", all((z["Titre"].data.body, rgb(z["Fond"]), num(z["Fond"], ex.OPA)) == ("Bonjour", (1, 0, 0), 100) for z in (n, {t: O[t] for t in ("Titre", "Fond")})), [z["Titre"].data.body for z in (n, O)])
    ok("marqués « modifié »", all(eh.changed(k, e) for e in B.ak_expose) and not any(eh.changed(q, e) for e in B.ak_expose)); ok("stable", not cl.settle(A) and not cl.owed(A))
    q["ak_rg2"], q["ak_rg3"] = (1, 0, 0, 1), 60; tri(); n = membres(q); ok("des entiers écrits par un script restent des réglages", rgb(n["Fond"]) == (1, 0, 0) and num(n["Fond"], ex.OPA) == 60 and isinstance(q["ak_rg3"], float) and not cl.settle(A), (rgb(n["Fond"]), num(n["Fond"], ex.OPA), q["ak_rg3"])); eh.reset(q, eo); tri(); m, n = membres(k), membres(q)
    va(B); f = px("orig2", 10); ok("l'image de l'original est la même", ecart(f, ref)[1] == 0); O["Titre"].data.body = "Coucou"; sv = [rgb(O["Fond"]), 100.0]
    for t in ("Fond", "Point"): ex.put(O[t], ex.COL, "", [0, .5, 1, 1])
    O["Fond"]["ak_opacite"] = 40.0; veut = px("voulu", 10)
    O["Titre"].data.body = "Bonjour"; [ex.put(O[t], ex.COL, "", [1, 0, 0, 1]) for t in ("Fond", "Point")]; O["Fond"]["ak_opacite"] = 100.0; va(A); tri(); precomp.folder(q, A).ak_hide = True
    r = ecart(px("regle", 10), veut); ok("même image que si l'original avait ces valeurs", r[1] == 0, r); precomp.folder(q, A).ak_hide = False
    va(B); O["Titre"].data.size *= 1.5; O["Titre"].data.body = "Salut"; ex.put(O["Point"], "location", "0", [1.2]); O["Fond"].scale.x = .5; va(A); tri(); m, n = membres(k), membres(q)
    ok("l'original change : le non modifié suit", (n["Titre"].data.body, q["ak_rg1"], m["Titre"].data.body) == ("Salut", "Salut", "Coucou"), (n["Titre"].data.body, q["ak_rg1"], m["Titre"].data.body))
    ok("le style, la place et le reste suivent partout", all(abs(z["Titre"].data.size - O["Titre"].data.size) < 1e-6 and abs(z["Point"].location.x - 1.2) < 1e-5 and abs(z["Fond"].scale.x - .5) < 1e-5 for z in (m, n)) and rgb(m["Fond"]) == (0, .5, 1) and num(m["Fond"], ex.OPA) == 40, [z["Titre"].data.size for z in (m, n, O)])
    eh.reset(k, et); eh.reset(k, ec); tri(); m = membres(k); ok("retour à l'original", (m["Titre"].data.body, rgb(m["Fond"]), rgb(m["Point"])) == ("Salut", (1, 0, 0), (1, 0, 0)) and not eh.changed(k, et), (m["Titre"].data.body, rgb(m["Fond"]), rgb(m["Point"])))
    ex.drop(B, eo); tri(); m = membres(k); ok("réglage retiré : l'exemplaire reprend l'original", num(m["Fond"], ex.OPA) == 100 and "ak_rg3" not in k, (num(m["Fond"], ex.OPA), list(k.keys())))
    e = expo(B, (O["Point"], "location", 0)); ok("un numéro ne resservira pas", e.num == 4, e.num); tri(); x = (1.2 + 480 / 200) * 100; ok("en pixels, depuis le coin", abs(k["ak_rg4"] - x) < 1e-3, (k["ak_rg4"], x)); met(k, e, 40.0); ok("la place écrite", abs(membres(k)["Point"].location.x - (.4 - 2.4)) < 1e-5 and abs(membres(q)["Point"].location.x - 1.2) < 1e-5, membres(k)["Point"].location.x)
def place():
    """Changé directement sur le calque de l'exemplaire : c'est le réglage de l'exemplaire, pas l'original"""
    A = vide(); B = carte(); va(A); k, q = cl.place(C, B), cl.place(C, B); tri(); et, ec, ep = expo(B, (O["Titre"], ex.TXT, None)), expo(B, (O["Fond"], ex.COL, None), (O["Point"], ex.COL, None)), expo(B, (O["Point"], "location", None)); tri()
    et, ec, ep = B.ak_expose; m, n = membres(k), membres(q)
    ok("chaque exemplaire a son propre texte", len({m["Titre"].data, n["Titre"].data, O["Titre"].data}) == 3)
    m["Titre"].data.body = "Tapé"; ex.put(m["Fond"], ex.COL, "", [0, 1, 0, 1]); m["Point"].location.x = -1; m["Point"].update_tag(); C.view_layer.update(); tri(); m, n = membres(k), membres(q)
    ok("tapé, peint, déplacé sur place", (k["ak_rg1"], [round(v, 3) for v in k["ak_rg2"]][:3], round(k["ak_rg3"][0], 2)) == ("Tapé", [0, 1, 0], 140.0), (k["ak_rg1"], list(k["ak_rg2"]), list(k["ak_rg3"])))
    ok("la couleur partagée suit sur l'autre calque", rgb(m["Point"]) == (0, 1, 0), rgb(m["Point"])); ok("ni l'original ni l'autre", all((z["Titre"].data.body, rgb(z["Fond"]), round(z["Point"].location.x, 3)) == ("Bonjour", (1, 0, 0), 1.6) for z in (n, O)), [(z["Titre"].data.body, rgb(z["Fond"]), z["Point"].location.x) for z in (n, O)])
    m["Point"].location.x = .5; m["Point"].scale.x = .3; m["Titre"].data.size = 2.0; m["Fond"].location.y = .2; [z.update_tag() for z in m.values()]; C.view_layer.update(); tri(); m, n = membres(k), membres(q)
    ok("ce qui n'est pas exposé remonte toujours", all(abs(z["Point"].scale.x - .3) < 1e-5 and abs(z["Titre"].data.size - 2) < 1e-6 and abs(z["Fond"].location.y - .2) < 1e-5 for z in (m, n, O)), [(z["Point"].scale.x, z["Titre"].data.size, z["Fond"].location.y) for z in (m, n, O)])
    ok("et l'exposé reste ici", abs(m["Point"].location.x - .5) < 1e-5 and abs(O["Point"].location.x - 1.6) < 1e-5 and m["Titre"].data.body == "Tapé" and O["Titre"].data.body == "Bonjour" and rgb(O["Fond"]) == (1, 0, 0), (O["Point"].location.x, O["Titre"].data.body, rgb(O["Fond"]))); ok("stable", not cl.settle(A) and not cl.owed(A))
    m["Titre"].name = "Accroche"; tri(); m = membres(k); ok("renommé : l'habit reste", "Accroche" in m and m["Accroche"].data.body == "Tapé" and O["Accroche"].data.body == "Bonjour" and not cl.settle(A), (list(m), m.get("Accroche") and m["Accroche"].data.body))
    c = precomp.folder(k, A); folders.put(A, [m["Fond"]], c, m["Accroche"]); tri(); m = membres(k); ok("ordre changé : l'habit reste", [comp_lien.title(x) for x in cl.every(cl.scan(B))][:1] == ["Fond"] and rgb(m["Fond"]) == (0, 1, 0) and rgb(O["Fond"]) == (1, 0, 0), ([comp_lien.title(x) for x in cl.every(cl.scan(B))], rgb(m["Fond"])))
    T.pick(C, [k]); a = set(O); bpy.ops.nemo_kit.duplicate(); tri(); w = [x for x in cl.uses(A) if x not in (k, q)]; m = membres(w[0]) if w else {}; ok("exemplaire dupliqué : mêmes réglages, à lui", len(w) == 1 and m["Accroche"].data.body == "Tapé" and rgb(m["Fond"]) == (0, 1, 0), (len(w), list(m)))
    met(w[0], B.ak_expose[0], "Trois"); ok("indépendant", (membres(k)["Accroche"].data.body, membres(w[0])["Accroche"].data.body) == ("Tapé", "Trois"))
    O.remove(O["Point"]); tri(); ok("calque effacé dans l'original : son réglage ne se montre plus", [e.num for e in ex.listed(B)] == [1, 2] and "Point" not in membres(k), [e.num for e in ex.listed(B)])
def anime():
    """Des clés sur l'exemplaire, à l'heure de ce qui le contient ; des clés dans l'original"""
    A = vide(); B = carte(); va(B); lin(O["Point"], "location", (1, -1.5), (50, 1.5), i=0); tri(); va(A); k, q = cl.place(C, B), cl.place(C, B, frame=11); tri()
    O["Fond"].ak_scale_free = False; ep, ex_, ec = expo(B, (O["Point"], "location", 0)), expo(B, (O["Fond"], "scale", None)), expo(B, (O["Fond"], ex.COL, None)); tri(); ep, ex_, ec = B.ak_expose; X = lambda o, f: (A.frame_set(f), C.view_layer.update(), o.evaluated_get(C.evaluated_depsgraph_get()).location.x)[2]
    ok("l'original animé : l'exemplaire suit", abs(X(membres(q)["Point"], 35) - T.curves_for(O["Point"], "location")[0].evaluate(25)) < 1e-4 and not any(eh.changed(q, e) for e in B.ak_expose)); A.frame_set(20); ok("une autre image : rien ne bouge", not cl.settle(A))
    met(q, ep, 300.0); v = [X(membres(q)["Point"], f) for f in (12, 35)]; ok("une valeur fixe remplace les clés", all(abs(a - .6) < 1e-4 for a in v) and abs(X(membres(k)["Point"], 25) - T.curves_for(O["Point"], "location")[0].evaluate(25)) < 1e-4, v)
    eh.reset(q, ep); tri(); ok("retour : les clés de l'original, à son heure", abs(X(membres(q)["Point"], 35) - T.curves_for(O["Point"], "location")[0].evaluate(25)) < 1e-4, X(membres(q)["Point"], 35))
    lin(q, '["ak_rg3"]', (1, [1.0, 0, 0, 1]), (41, [0, 0, 1.0, 1])); tri(); r = px("anime", 21); m = membres(q); C.view_layer.update(); g = m["Fond"].active_material.node_tree.evaluated_get(C.evaluated_depsgraph_get()); w = ex.raw(m["Fond"], ex.COL)
    ok("couleur animée sur l'exemplaire, à l'heure de la compo qui le contient", eh.changed(q, ec) and all(abs(a - b) < .01 for a, b in zip(w, (.5, 0, .5))), w)
    lin(q, '["ak_rg2"]', (1, 10.0), (21, 50.0)); tri(); A.frame_set(11); C.view_layer.update(); m = membres(q)["Fond"]; ok("échelle liée : les deux axes ensemble", ex_.genre == "NUM" and all(abs(v - .3) < 1e-4 for v in list(m.evaluated_get(C.evaluated_depsgraph_get()).scale)[:2]), (ex_.genre, list(m.scale))); ok("stable", not cl.settle(A) and not cl.owed(A))
    r = px("anim11", 31); cl.free(A, q); tri(); r2 = px("detache", 31); d = ecart(r, r2); ok("détachée : même image", d[1] == 0, d)
    q = cl.place(C, B); tri(); lin(q, '["ak_rg3"]', (1, [1.0, 0, 0, 1]), (41, [0, 0, 1.0, 1])); met(q, ep, 100.0); m = membres(q); r = px("neutre", 21); cl.free(A, q); tri(); r2 = px("neutre2", 21); d = ecart(r, r2)
    n = m["Fond"].active_material.node_tree; ok("détachée au début : clés à elle, plus de pilote", d[1] == 0 and not (n.animation_data and len(n.animation_data.drivers)) and len(T.curves_of(n)) >= 3 and "ak_rg3" not in q and not T.curves_of(O["Fond"].active_material.node_tree), (d, len(T.curves_of(n)), list(q.keys())))
def niveaux():
    """Une compo dans une compo dans une compo"""
    A = vide(); C_ = carte(); expo(C_, (O["Titre"], ex.TXT, None)), expo(C_, (O["Fond"], ex.COL, None)); B = neuve("Milieu"); k2, k3 = cl.place(C, C_), cl.place(C, C_); tri(); met(k3, C_.ak_expose[0], "Trois")
    va(A); k, q = cl.place(C, B), cl.place(C, B); tri()
    def T_(z, s=None): return [x.data.body for x in cl.every(cl.scan(s or A, z)) if x.type == "FONT"]
    ok("les réglages du milieu arrivent en haut", sorted(T_(k)) == sorted(["Bonjour", "Trois"]), T_(k)); kk = [x for x in cl.every(cl.scan(A, k)) if cl.comp_of(x) and comp_lien.source(x) == k2][0]
    ok("le réglage se voit sur l'exemplaire du milieu, vu d'en haut", kk.get("ak_rg1") == "Bonjour", list(kk.keys())); kk["ak_rg1"] = "Deux"; kk.update_tag(); C.view_layer.update(); tri(); k2, k3 = cl.uses(B)
    ok("changé d'en haut : le milieu change, donc partout", k2["ak_rg1"] == "Deux" and sorted(T_(k)) == sorted(T_(q)) == ["Deux", "Trois"] and O["Titre"].data.body == "Bonjour", (k2["ak_rg1"], T_(k), T_(q), O["Titre"].data.body)); ok("stable", not cl.settle(A) and not cl.owed(A))
    tg = ex.handed(k2, '["ak_rg1"]'); e, why = ex.add(B, tg, "Titre de gauche"); tri(); ok("exposé à son tour", e and why == "" and k["ak_rg1"] == "Deux", (why, k.get("ak_rg1"), len(tg)))
    met(k, B.ak_expose[0], "En haut"); ok("réglé tout en haut : ni le milieu ni l'autre", sorted(T_(k)) == sorted(["En haut", "Trois"]) and sorted(T_(q)) == ["Deux", "Trois"] and k2["ak_rg1"] == "Deux", (T_(k), T_(q), k2["ak_rg1"])); ok("stable aussi", not cl.settle(A) and not cl.owed(A))
    va(B); met(k2, C_.ak_expose[0], "Autre"); va(A); tri(); ok("le milieu change : le réglé reste, l'autre suit", sorted(T_(k)) == sorted(["En haut", "Trois"]) and sorted(T_(q)) == sorted(["Autre", "Trois"]), (T_(k), T_(q)))
    k2 = next(x for x in cl.uses(B) if x["ak_rg1"] == "Autre"); lin(k2, '["ak_rg2"]', (1, [1.0, 0, 0, 1]), (41, [0, 0, 1.0, 1])); va(B); tri(); va(A); tri(); A.frame_set(21); C.view_layer.update(); f = [ex.raw(x, ex.COL) for x in cl.every(cl.scan(A, k)) if comp_lien.title(x) == "Fond"]; ok("clés du milieu, lues en haut", any(all(abs(a - b) < .01 for a, b in zip(v, (.5, 0, .5))) for v in f), f)
def divers():
    """Image à remplacer, menus, refus, limites, copie d'une compo, enregistrer et rouvrir"""
    A = vide(); B = neuve("Fiche"); a = D.images.new("a", 40, 20); a.pixels = [1, 0, 0, 1] * 800; b = D.images.new("b", 20, 40); b.pixels = [0, 1, 0, 1] * 800
    for i in (a, b): i.filepath_raw = os.path.join(OUT, f"ex_src_{i.name}.png"); i.file_format = "PNG"; i.save()
    p = footage.add_image(C, os.path.join(OUT, "ex_src_a.png")); p.name = "Photo"; p.scale = (4, 4, 1); t = lay("TEXT", "Mot", s=.4); T.pick(C, [p]); tri(); va(A); k, q = cl.place(C, B), cl.place(C, B); tri()
    ei = expo(B, (O["Photo"], ex.IMG, None)); tri(); ei = B.ak_expose[0]; ok("image exposée", ei.genre == "IMG" and k["ak_rg1"] == footage.image_node(O["Photo"]).image if hasattr(footage, "image_node") else ei.genre == "IMG", k.get("ak_rg1"))
    im, _p = footage.load(os.path.join(OUT, "ex_src_b.png")); k["ak_rg1"] = im; k.update_tag(); tri(); m, n = membres(k)["Photo"], membres(q)["Photo"]; dim = lambda o: [round(2 * max(v.co[i] for v in o.data.vertices) * o.scale[i], 3) for i in (0, 1)]; O["Mot"].hide_render = True; O["Mot"].ak_visible = False; tri()
    ok("remplacée, entière dans la place", dim(m) == [.4, .8] and dim(n) == [1.6, .8], (dim(m), dim(n), dim(O["Photo"]))); ok("stable", not cl.settle(A) and not cl.owed(A))
    precomp.folder(q, A).ak_hide = True; r = px("photo", 5); g = (r[..., 1] > 200) & (r[..., 0] < 50); ok("on la voit", 2500 < g.sum() < 3700, int(g.sum()))
    ei.remplir = True; tri(); r = px("photo2", 5); g = (r[..., 1] > 200) & (r[..., 0] < 50); ok("ou en remplissant la place", dim(membres(k)["Photo"]) == [1.6, .8] and 11000 < g.sum() < 13500, (dim(membres(k)["Photo"]), int(g.sum()))); ei.remplir = False; tri(); precomp.folder(q, A).ak_hide = False
    footage.swap(membres(q)["Photo"], os.path.join(OUT, "ex_src_b.png"), A); tri(); ok("média remplacé sur l'exemplaire : pas dans l'original", q["ak_rg1"] == im and dim(O["Photo"]) == [1.6, .8] and dim(membres(q)["Photo"]) == [.4, .8], (q["ak_rg1"], dim(O["Photo"]), dim(membres(q)["Photo"])))
    eh.reset(k, ei); tri(); ok("retour à l'image de l'original", dim(membres(k)["Photo"]) == [1.6, .8] and membres(k)["Photo"].data == O["Photo"].data, dim(membres(k)["Photo"]))
    e = expo(B, (O["Photo"], ex.OPA, None)); ok("limites de l'opacité", e.borne and (e.bas, e.haut) == (0, 100)); tri(); ui = k.id_properties_ui("ak_rg2").as_dict(); ok("connues du champ", (ui["min"], ui["max"]) == (0, 100), ui)
    O["Mot"].ak_visible = True; source_text.key(O["Mot"], 1, "Un"); source_text.key(O["Mot"], 20, "Deux"); va(B); tri(); va(A); et = expo(B, (O["Mot"], ex.TXT, None)); tri(); A.frame_set(25); tri(); tx = lambda z: membres(z)["Mot"].data.body; ok("texte à clés : l'exemplaire suit", tx(k) == "Deux", tx(k)); A.frame_set(5); ok("à chaque image", tx(k) == "Un", tx(k))
    et = B.ak_expose[2]; met(k, et, "Fixe"); A.frame_set(25); ok("un texte fixe remplace ses clés", tx(k) == "Fixe" and tx(q) == "Deux", (tx(k), tx(q))); eh.reset(k, et); tri(); A.frame_set(5); A.frame_set(25); ok("puis les retrouve", tx(k) == "Deux", tx(k))
    s2 = comps.twin(C, B); ok("compo dupliquée : ses réglages visent ses calques", [c.calque.name in s2.objects for e in s2.ak_expose for c in e.cibles] == [True] * 3 and len(ex.listed(s2)) == 3, [c.calque and c.calque.name for e in s2.ak_expose for c in e.cibles]); va(A)
    met(k, B.ak_expose[1], 30.0); path_ = os.path.join(OUT, "expose.blend"); ref = px("avant", 25); bpy.ops.wm.save_as_mainfile(filepath=path_); bpy.ops.wm.open_mainfile(filepath=path_); globals()["sc"] = C.scene; A = C.scene; r = ecart(px("apres", 25), ref); k = cl.uses(A)[0]; ok("enregistré, rouvert : pareil et stable", r[1] == 0 and not cl.settle(A), r)
def gestes():
    """Les commandes : proposer, exposer d'un clic, revenir, envoyer vers l'original, ranger, variantes"""
    from bl_ext.user_default.nemo_kit import dims, expose_ops as eo, expose_propose as pr, expose_ui as eu, expose_variantes as va_, fx, fx_pile, valeurs_choisies
    X = bpy.ops.nemo_kit; A = vide(); B = carte(); va(B); h = lay("RECT", "Caché", (1, 0, 0), 0, 0, .1); h.ak_visible = False; tri(); L = pr.proposals(B)
    ok("proposés : le texte, et la couleur que deux calques partagent", [(k, n, len(t)) for k, n, t in L] == [("TXT", "Titre", 1), ("COL", "Rouge", 2)], [(k, n, len(t)) for k, n, t in L]); ok("noms de couleur", [pr.color_name(c) for c in ((0, 0, 0), (1, 1, 1), (.2, .2, .2), (1, .3, 0), (0, .05, 1), (.1, .03, .01), (0, .6, .1))] == ["Noir", "Blanc", "Gris", "Orange", "Bleu", "Marron", "Vert"])
    for _k, _n, data in list(eu.proposed(B)): X.expose(many=data)
    ok("exposés d'un clic", [(e.nom, len(e.cibles)) for e in B.ak_expose] == [("Titre", 1), ("Rouge", 2)] and not pr.proposals(B)); va(A); k, q = cl.place(C, B), cl.place(C, B); tri(); T.pick(C, [k])
    m = membres(k); X.expose(layer=m["Fond"].name, path=ex.OPA); ok("clic droit sur le calque d'un exemplaire : exposé dans l'original", len(B.ak_expose) == 3 and B.ak_expose[2].cibles[0].calque == O["Fond"] and len(A.ak_expose) == 0, [(e.nom, e.cibles[0].calque.name) for e in B.ak_expose]); tri()
    X.expose(layer=membres(k)["Point"].name, path="location", ci=0); tri(); et, ec, eo_, ep = B.ak_expose; ok("un seul axe", (ep.genre, ep.cibles[0].axes) == ("NUM", "0"), (ep.genre, ep.cibles[0].axes))
    T.pick(C, [k]); eh.give(k, et, "Coucou"); eh.give(k, ec, [0, .1, 1, 1]); tri(); X.expose_line(do="PUSH", num=2); tri(); ok("couleur envoyée vers l'original : partout", rgb(O["Fond"]) == rgb(O["Point"]) == rgb(membres(q)["Fond"]) == (0, .1, 1) and not eh.changed(k, ec) and O["Titre"].data.body == "Bonjour", [rgb(O["Fond"]), rgb(membres(q)["Fond"])])
    X.expose_line(do="RESET", num=1); tri(); ok("retour à l'original", membres(k)["Titre"].data.body == "Bonjour")
    X.expose_line(do="UP", num=3); X.expose_line(do="UP", num=3); ok("rangés", [e.num for e in ex.listed(B)] == [3, 1, 2, 4], [e.num for e in ex.listed(B)]); g = {e.num: e for e in B.ak_expose}; g[2].groupe = g[3].groupe = "Fond"; ok("groupes", [(n, [e.num for e in L]) for n, L in ex.groups(B)] == [("Fond", [3, 2]), ("", [1, 4])], [(n, [e.num for e in L]) for n, L in ex.groups(B)])
    X.expose_line(do="DOWN", num=2); ok("en bas du groupe : le groupe descend", [n for n, L in ex.groups(B)] == ["", "Fond"], [n for n, L in ex.groups(B)]); E = {e.num: e for e in B.ak_expose}
    # variantes
    eh.give(k, E[1], "Coucou"); tri(); X.variante("EXEC_DEFAULT", do="KEEP", name="Anglais"); eh.give(k, E[2], [0, 1, 0, 1]); tri(); X.variante("EXEC_DEFAULT", do="KEEP", name="Vert"); V = B.ak_variantes; ok("deux variantes, chacune ne retient que le sien", [(v.nom, [z.num for z in v.valeurs]) for v in V] == [("Anglais", [1]), ("Vert", [2])], [(v.nom, [z.num for z in v.valeurs]) for v in V])
    T.pick(C, [q]); X.variante(do="WEAR", i=0); tri(); ok("posée sur l'autre", membres(q)["Titre"].data.body == "Coucou" and rgb(membres(q)["Fond"]) == (0, .1, 1) and va_.active(q, V[0]) and not va_.active(q, V[1])); X.variante(do="WEAR", i=1); tri(); ok("les deux se cumulent", membres(q)["Titre"].data.body == "Coucou" and rgb(membres(q)["Fond"]) == (0, 1, 0))
    X.variante(do="WEAR", i=0); tri(); ok("un second clic la retire", membres(q)["Titre"].data.body == "Bonjour" and rgb(membres(q)["Fond"]) == (0, 1, 0)); eh.give(q, E[2], [1, 1, 0, 1]); tri(); X.variante(do="UPDATE", i=1); tri(); ok("mise à jour : celui qui la portait suit", rgb(membres(k)["Fond"]) == (1, 1, 0), rgb(membres(k)["Fond"])); X.variante(do="BARE"); tri(); ok("Original : tout est rendu", not any(eh.changed(q, e) for e in B.ak_expose) and rgb(membres(q)["Fond"]) == (0, .1, 1)); X.variante("EXEC_DEFAULT", do="RENAME", i=1, name="Jaune"); X.variante(do="DROP", i=0); ok("renommée, supprimée", [v.nom for v in V] == ["Jaune"])
    # la timeline et les champs
    p = '["ak_rg4"]'; ok("lignes de la timeline", fx_pile.label(k, '["ak_remap"]') == "Remappage temporel" and [ex.named(k, z) for z in T.base_props(k) if z.startswith(ex.HEAD)] == [e.nom for e in ex.listed(B) if e.genre != "TXT"] and fx_pile.label(k, p) == f"{'Point'} : {'Position X'}" and fx_pile.swatch(k, '["ak_rg2"]') and not fx_pile.swatch(k, p), [fx_pile.label(k, z) for z in T.base_props(k)]); T.write_value(k, p, None, 100.0); ok("valeur lue et écrite", T.read_value(k, p, None) == 100 and T.value_cells(k, p) == [(None, f"{100:.1f}" if langue.EN else "100,0")], T.value_cells(k, p)); tri(); ok("arrivée au calque", abs(membres(k)["Point"].location.x + 1.4) < 1e-5)
    X.stopwatch.poll(); valeurs_choisies.chrono(C, k, p); ok("chronomètre", len(T.curves_for(k, p)) == 1 and eh.changed(k, E[4])); T.pick(C, [k]); X.expose_line(do="PUSH", num=4); ok("des clés ne s'envoient pas", abs(O["Point"].location.x - 1.6) < 1e-5); valeurs_choisies.chrono(C, k, p); ok("éteint", not T.curves_for(k, p))
    e = ex.add(B, [(O["Titre"], "location", None)])[0]; tri(); r = ex.why_not(O["Fond"], '["fx1_rien"]'); ok("ce qui n'existe pas ne s'expose pas", bool(r), r)
    fx.add(C, O["Titre"], "stroke") if False else None
    va(B); T.pick(C, [O["Fond"]]); i = fx.add(C, O["Fond"], "blur"); tri(); P = fx.paths(O["Fond"]); X.expose(layer="Fond", path=P[0]); e = B.ak_expose[-1]; va(A); tri(); n = ex.key(e); ok("réglage d'effet exposé", e.genre == "NUM" and n in k, (e.nom, e.genre, e.unite)); eh.give(k, e, 33.0); tri(); ok("un effet par exemplaire", num(membres(k)["Fond"], P[0]) != num(membres(q)["Fond"], P[0]) and num(O["Fond"], P[0]) == num(membres(q)["Fond"], P[0]), [num(z, P[0]) for z in (membres(k)["Fond"], membres(q)["Fond"], O["Fond"])]); ok("stable", not cl.settle(A) and not cl.owed(A))
AK_Q = os.environ.get("AK_Q") or os.environ.get("PARTIE")
for f in ([globals()[q] for q in AK_Q.split(",")] if AK_Q else (base, place, anime, niveaux, divers, gestes)): essai(f)      # une partie par Blender (liste.txt) : « divers » rouvre un fichier
