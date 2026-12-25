"""Sans fenêtre : précomposer en laissant les attributs ici. L'image est la même avant et après, ce qui était réglé ou animé est sur la compo posée, et ceux qui visaient le calque visent la compo posée."""
import os, sys, time, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, comp_lien, expr_commandes, expr_notes, exprs, folders, folder_time as ft, footage, fx, fx_pile, layers, mattes, multiparent, parents_lus, precomp, precomp_attributs as pa, precomp_choix as pc, temps_lecture, tlinks, units
T = units.T(); C = bpy.context; D = bpy.data; O = D.objects; S = os.environ["S"]
OPA = '["ak_opacite"]'
def essai(f):
    try: t = time.time(); f(); print("RESULTAT ok  duree", f.__name__, "%.1f s" % (time.time() - t), flush=True)
    except Exception: traceback.print_exc(); ok(f.__name__, False)
def va(s): C.window.scene = s; commun.sc = s; globals()["sc"] = s
def tri(s=None): s = s or C.scene; folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); C.view_layer.update()
def vide(mode="2D", color=(.1, .1, .12)):
    va(D.scenes[0])
    for s in list(D.scenes)[1:]: comp.drop_scene(s)
    for c in list(D.collections): D.collections.remove(c)
    compo(color=color, mode=mode); s = C.scene; s.name = "Hote"; s.eevee.taa_render_samples = 8; s.frame_start, s.frame_end = 1, 50; s.frame_set(1); return s
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=.2):
    bpy.ops.nemo_kit.add_layer(kind=k, color=color); o = C.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def lin(o, path, *k, i=-1):
    for f, v in k:
        if path[0] == "[": o[path[2:-2]] = v
        elif i < 0: setattr(o, path, v)
        else: getattr(o, path)[i] = v
        o.keyframe_insert(path, index=i, frame=f)
    for fc in T.curves_of(o):
        for q in fc.keyframe_points: q.interpolation = "LINEAR"
def photo(name="Photo", w=200, h=120, x=0, y=0):
    """Une image à motifs : un décalage d'un pixel s'y voit"""
    p = os.path.join(os.environ["AK_OUT"], name + ".png")
    v, u = np.mgrid[0:h, 0:w]; a = np.ones((h, w, 4), "f4"); a[..., 0], a[..., 1], a[..., 2] = u / w, v / h, ((u // 10 + v // 10) % 2) * .8; i = D.images.new("tmp", w, h); i.pixels.foreach_set(a.ravel()); i.filepath_raw, i.file_format = p, "PNG"; i.save(); D.images.remove(i)
    o = footage.add_image(C, p); o.name = name; o.location.x, o.location.y = x, y; return o
def film(name="film", n=40, fps=25, w=160, h=90):
    """Une vidéo dont chaque image est différente : une barre avance, la couleur change. Fabriquée ici, dans sa propre scène"""
    p = os.path.join(os.environ["AK_OUT"], f"{name}_{fps}.mp4")
    if os.path.isfile(p): return p
    s0 = C.scene; s = D.scenes.new("Tournage"); comp.setup(s, w, h, fps, n / fps, (0, 0, 0), "2D", 1); va(s); s.frame_start, s.frame_end = 1, n
    a = lay("RECT", "Barre", (1, 1, 1), 0, 0, .1); lin(a, "location", (1, -.75), (n, .75), i=0); b = lay("RECT", "Haut", (1, .3, 0), 0, .3, .1); lin(b, "scale", (1, .01), (n, .6), i=0); tri(s)
    s.eevee.taa_render_samples = 1; im = s.render.image_settings; im.media_type = "VIDEO"; g = s.render.ffmpeg; g.format, g.codec, g.constant_rate_factor, g.gopsize = "MPEG4", "H264", "PERC_LOSSLESS", 1; s.render.filepath = p; bpy.ops.render.render(animation=True); va(s0)
    comp.drop_scene(s); [O.remove(x) for x in (a, b) if x.name in O]; return p
def px(nom, f):
    tri(); s = C.scene; s.frame_set(f); T.refresh_visibility(s); im = s.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"
    s.render.filepath = os.path.join(OUT, "pc_" + nom + ".png"); bpy.ops.render.render(write_still=True)
    i = D.images.load(s.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), "f4"); i.pixels.foreach_get(a); a = np.round(a.reshape(i.size[1], i.size[0], 4) * 255); D.images.remove(i); return a
def ecart(a, b): d = np.abs(a - b).max(axis=2); return int(d.max()), int((d > 3).sum())
def pose(o, name="Precomp", att="LEAVE", **k):
    """Précompose ce calque → le contrôle de la compo posée"""
    T.pick(C, o if isinstance(o, list) else [o]); r = bpy.ops.nemo_kit.comp(do="NEW", name=name, attributes=att, **k); tri()
    return next((x for x in O if precomp.is_ctl(x) and cl.comp_of(x) == D.scenes.get(name)), None) if r == {"FINISHED"} else None
def meme(nom, F, o, dit=True, **k):
    """Image comparée avant et après → (contrôle, {image: (plus grand écart, nombre de points différents)})"""
    ref = {f: px(f"{nom}_{f}a", f) for f in F}; x = pose(o, **k); r = {f: ecart(px(f"{nom}_{f}b", f), ref[f]) for f in F}; n = int((np.abs(ref[F[0]] - ref[F[-1]]).max(axis=2) > 3).sum()) if len(F) > 1 else -1
    if dit: ok(f"{nom} : même image", x is not None and all(v[1] == 0 for v in r.values()), f"{r} | ce qui bouge entre la première et la dernière : {n} points")
    return x, r
def dedans(k): return cl.every(cl.scan(C.scene, k))[0]
def kinds(o): return [q[1] for q in fx_pile.stack(o)]


# ---------------------------------------------------------------- les six cas de la règle d'or
def image():
    s = vide(); lay("RECT", "Dessous", (0, .4, .2), 1, .3, .5); o = photo(); C.view_layer.objects.active = o
    lin(o, "location", (1, (-1, -.4, 0)), (40, (1.2, .5, 0))); lin(o, "rotation_euler", (1, 0), (40, .9), i=2); lin(o, OPA, (1, 100.0), (30, 40.0))
    for i, v in ((0, .6), (1, .9)): o.scale[i] = v
    for kind, kv in (("ramp", {"melange": 60}), ("hue", {"teinte": 70})):
        i = fx.add(C, o, kind)
        for q in fx.FX[kind][3]:
            if q[0] in kv: fx.set_param(o, i, q, kv[q[0]])
    k, r = meme("image animée avec effets", (1, 13, 25, 40), o); x = dedans(k); z = cl.comp_of(k)
    print("DIT contenu", [(d.data_path, d.array_index) for d in x.animation_data.drivers] if x.animation_data else [], [c.data_path for c in T.curves_of(x)], kinds(x))
    ok("image : la compo a sa taille", (z.render.resolution_x, z.render.resolution_y) == (200, 120), (z.render.resolution_x, z.render.resolution_y))
    ok("image : tout est sur la compo posée", len(T.curves_of(k)) >= 5 and kinds(k) == ["ramp", "hue"] and not kinds(x) and not T.curves_of(x) and x["ak_opacite"] == 100, (len(T.curves_of(k)), kinds(k), kinds(x), len(T.curves_of(x))))
def video():
    s = vide(); s.frame_set(5); o = footage.add_image(C, film()); o.name = "Film"; T.pick(C, [o]); bpy.ops.nemo_kit.stretch(k=230); o.scale.x = o.scale.y = .8; lin(o, "location", (5, 0), (45, 1), i=0)
    print("DIT vidéo", {n: o[n] for n in o.keys() if n.startswith("ak_") and isinstance(o[n], (int, float))}, T.span_of(o, s))
    k, r = meme("vidéo ralentie", (5, 6, 7, 17, 28, 39, 50), o); z = cl.comp_of(k); x = dedans(k)
    ok("vidéo : toute la vidéo dans la compo, à sa vitesse", (z.render.resolution_x, z.frame_end - z.frame_start + 1) == (160, 40) and x["ak_stretch"] == 100, (z.render.resolution_x, z.frame_start, z.frame_end, x["ak_stretch"], k["ak_etire"]))
    s = vide(); o = footage.add_image(C, film(fps=24)); o.name = "Film"; T.pick(C, [o]); bpy.ops.nemo_kit.time(do="REMAP"); fc = T.curves_for(o, '["ak_remap"]')[0]; fc.keyframe_points[0].co.y = 1.5; fc.keyframe_points[-1].co = (30, .2); fc.update(); s.frame_end = 50; T.set_span(o, 1, 50)
    k, r = meme("vidéo remappée, à l'envers puis figée", (1, 8, 17, 29, 44), o); ok("vidéo remappée : la courbe est dehors", k and len(T.curves_for(k, ft.PATH)) == 1 and "ak_remap" not in dedans(k))
    s = vide(); s.frame_set(5); o = footage.add_image(C, film()); o.name = "Film"; T.pick(C, [o]); bpy.ops.nemo_kit.stretch(k=200); T.set_span(o, 11, 30)
    k, r = meme("vidéo ralentie, durée réglée", (11, 12, 20, 30), o, fit=True); z = cl.comp_of(k); ok("vidéo : la compo ne garde que ce qui se voit", (z.frame_start, z.frame_end) == (1, 10), (z.frame_start, z.frame_end))
def forme():
    s = vide(); p = lay("RECT", "Parent", (.2, .2, .6), -.5, 0, .3); lin(p, "rotation_euler", (1, 0), (40, 1), i=2); o = lay("ELLIPSE", "Forme", (1, .5, 0), .8, .3, .4); tri()
    T.pick(C, [o]); w = o.matrix_world.copy(); o.parent = p; o.matrix_parent_inverse = p.matrix_world.inverted(); C.view_layer.update()
    m = lay("RECT", "Masque", (1, 1, 1), .9, .4, .25); lin(m, "location", (1, .6), (40, 1.3), i=0); pb = mattes.give(C, o, m); lin(o, "scale", (1, (.4, .4, 1)), (40, (.7, .3, 1)))
    e = lay("RECT", "Enfant", (1, 1, 0), 1.5, -.6, .08); C.view_layer.update(); e.parent = o; e.matrix_parent_inverse = o.matrix_world.inverted()
    k, r = meme("forme avec un masque et un parent", (1, 14, 27, 40), o); x = dedans(k)
    ok("forme : masque, parent et enfant sur la compo posée", not pb and k.parent == p and len(k.ak_mattes) == 1 and k.ak_mattes[0].obj == m and not len(x.ak_mattes) and e.parent == k, (pb, k.parent, len(k.ak_mattes), e.parent))
def texte():
    s = vide(); o = lay("TEXT", "Titre", (1, 1, 1), -.2, .1, .8); o.data.body = "Bonjour"; C.view_layer.update(); T.pick(C, [o]); bpy.ops.nemo_kit.arrange(action="ANCHOR"); lin(o, "rotation_euler", (1, -.3), (40, .4), i=2); lin(o, "location", (1, -.5), (40, .5), i=0)
    k, r = meme("texte", (1, 20, 40), o); z = cl.comp_of(k); w, h = z.render.resolution_x, z.render.resolution_y; b = np.array(dedans(k).bound_box) * 100; b = b.max(0) - b.min(0); ok("texte : la compo à sa boîte", 0 <= w - b[0] < 1.1 and 0 <= h - b[1] < 1.1, (w, h, b.round(2)))
    s = vide(); o = lay("TEXT", "Titre", (1, 1, 1), -.2, .1, .8); o.data.body = "Bonjour"; i = fx.add(C, o, "stroke"); fx.add(C, o, "ramp"); k, r = meme("texte avec un contour", (1,), o); print("DIT contour", kinds(k), kinds(dedans(k)))
def trois_d():
    s = vide("3D"); cam = s.camera; f = lay("SOLID", "Fond", (.1, .1, .3), s=1); a = lay("RECT", "Devant", (0, .8, .3), 1, .5, .2)
    o = photo(); layers.set_3d(s, [o], True); o.location = (.2, .1, 1); o.scale = (.8, .8, .8); lin(o, "rotation_euler", (1, (0, 0, 0)), (40, (.5, 1.1, .3))); lin(o, "location", (1, (.2, .1, 1)), (40, (-.5, .2, 3)))
    lin(cam, "location", (1, tuple(cam.location)), (40, (cam.location.x + 1.5, cam.location.y, cam.location.z)))
    k, r = meme("calque 3D sous caméra", (1, 14, 27, 40), o); W = {}
    for f in (1, 20, 40): s.frame_set(f); C.view_layer.update(); x = dedans(k); W[f] = max(abs(v) for a, b in zip(x.matrix_world, k.matrix_world) for v in (a - b))
    ok("3D : le contenu reste dans le plan de la compo posée", k.get("ak_3d") and max(W.values()) < 1e-5, W)
def produit():
    s = vide(color=(.8, .7, .3)); lay("RECT", "Dessous", (.2, .9, .5), .5, .2, .6); o = photo(); o.active_material.ak_mode = "MULTIPLY"; lin(o, "location", (1, -.6), (40, .8), i=0); lin(o, OPA, (1, 100.0), (40, 50.0))
    k, r = meme("mode Produit", (1, 20, 40), o); c = precomp.folder(k); ok("Produit : le mode est sur la compo posée", c.ak_mode == "MULTIPLY" and dedans(k).active_material.ak_mode == "NORMAL", (c.ak_mode, dedans(k).active_material.ak_mode))


# ---------------------------------------------------------------- ceux qui visaient le calque, et les réglages de la fenêtre
def duree(o, a, b): T.give_span(o, C.scene); T.set_span(o, a, b)
def vise(o): return {o.name: [round(v, 4) for r in o.matrix_world for v in r]}
def liens():
    s = vide(); o = lay("ELLIPSE", "Source", (1, .5, 0), -1, .3, .4); lin(o, "location", (1, (-1, .3, 0)), (40, (1.2, -.4, 0))); lin(o, OPA, (1, 100.0), (40, 20.0)); C.view_layer.objects.active = o
    g = fx.add(C, o, "hue"); fx.set_param(o, g, fx.FX["hue"][3][0], 40.0)
    suit = lay("RECT", "Suiveur", (0, 1, 1), 0, -1, .1); expr_commandes.put(suit, "location", 'thisComp.layer("Source").transform.position + [0, 60]')
    pale = lay("RECT", "Pâle", (1, 1, 1), 1.5, 1, .1); expr_commandes.put(pale, OPA, "thisComp.layer('Source').transform.opacity")
    haut = lay("RECT", "Mesure", (1, 0, 1), -2, -1, .1); expr_commandes.put(haut, "rotation_euler", 'thisComp.layer("Source").sourceRectAtTime().height')
    lui = o; expr_commandes.put(lui, "rotation_euler", "time * 20")
    cache = lay("RECT", "Caché", (1, 1, 0), .2, 0, .5); mattes.give(C, cache, o); fils = lay("RECT", "Fils", (0, 0, 1), -1, .8, .1); C.view_layer.update(); T.attach(fils, o)
    deux = lay("RECT", "Deux parents", (.5, 1, .5), .5, -.8, .1); C.view_layer.update(); multiparent.add(deux, suit); multiparent.add(deux, o); duree(o, 3, 45); duree(fils, 3, 20); tlinks.link(s, fils, o, "in", "in"); C.view_layer.update()
    qui = (suit, pale, haut, fils, deux); F = (3, 15, 28, 40); av = {f: (s.frame_set(f), [vise(x) for x in qui], pale[OPA[2:-2]])[1:] for f in F}
    k, r = meme("liens", F, o); ap = {f: (s.frame_set(f), [vise(x) for x in qui], pale[OPA[2:-2]])[1:] for f in F}; w = max(abs(p - q) for f in F for a, b in zip(av[f][0], ap[f][0]) for p, q in zip(*a.values(), *b.values()))
    ok("liens : mêmes matrices et opacités", w < 1e-3 and all(abs(av[f][1] - ap[f][1]) < 1e-3 for f in F), (w, [(av[f][1], ap[f][1]) for f in F])); c = precomp.folder(k)
    ok("liens : cache, enfant, second parent et durée visent la compo posée", cache.ak_mattes[0].coll == c and fils.parent == k and k in [q.parent for q in multiparent_attaches(deux)] and fils.ak_tl_in.coll == c, (cache.ak_mattes[0].coll, fils.parent, fils.ak_tl_in.coll))
    E = {x.name: next(iter(expr_notes.recs(x).values()), {}) for x in (suit, pale, haut, k)}; ok("expressions : elles visent la compo posée, sauf ce qui se lit dans le dessin", 'layer("Precomp")' in E["Suiveur"]["t"] and 'layer("Precomp")' in E["Pâle"]["t"] and 'comp("Precomp").layer("Source")' in E["Mesure"]["t"] and E[k.name].get("t") == "time * 20" and not any(q.get("err") for q in E.values()), {n: (q.get("t"), q.get("err")) for n, q in E.items()})
    k.location.x += 0; fc = T.curves_for(k, "location")[0]; fc.keyframe_points[0].co.y += 1; fc.update(); exprs.settle(s); s.frame_set(3); C.view_layer.update(); a = suit.matrix_world.translation.x; tri(); s.frame_set(3); ok("expressions : bouger la compo posée déplace ceux qui la suivent", abs(suit.matrix_world.translation.x - av[3][0][0]["Suiveur"][3] - .95) < .06, (suit.matrix_world.translation.x, av[3][0][0]["Suiveur"][3], a))
def multiparent_attaches(o): H = o.get("ak_mp"); return [H[n] for n in H.keys() if isinstance(H[n], bpy.types.Object)] if H else []
def durees():
    def scene(): s = vide(); a = lay("RECT", "Un", (1, 0, 0), -1, 0, .2); lin(a, "location", (8, -1), (30, 1), i=0); duree(a, 10, 25); b = lay("ELLIPSE", "Deux", (0, 1, 0), 1, .3, .2); duree(b, 18, 38); lin(b, "scale", (18, (.2, .2, 1)), (38, (.5, .5, 1))); return s, a, b
    s, a, b = scene(); k, r = meme("deux calques, durée réglée", (9, 10, 17, 25, 26, 38, 39), [a, b], att="MOVE", fit=True); z = cl.comp_of(k); ok("durée réglée : la compo commence au premier calque et finit avec le dernier", (z.frame_start, z.frame_end) == (10, 38) and T.span_of(k, s) == (10, 38), (z.frame_start, z.frame_end, T.span_of(k, s)))
    ok("déplacer : la compo a la taille de celle-ci", (z.render.resolution_x, z.render.resolution_y) == (480, 270)); s, a, b = scene(); k, r = meme("deux calques, sans option", (9, 10, 17, 25, 26, 38, 39), [a, b], att="MOVE"); z = cl.comp_of(k); ok("sans option : la durée de celle-ci", (z.frame_start, z.frame_end) == (s.frame_start, s.frame_end), (z.frame_start, z.frame_end))
    s, a, b = scene(); k, r = meme("un calque, attributs ici, durée réglée", (9, 10, 17, 25, 26), a, fit=True); z = cl.comp_of(k); ok("attributs ici : la durée du calque", (z.frame_start, z.frame_end) == (10, 25) and T.span_of(k, s) == (10, 25), (z.frame_start, z.frame_end, T.span_of(k, s)))
    s, a, b = scene(); k, r = meme("un calque, attributs ici, sans durée", (9, 10, 17, 25, 26), a); z = cl.comp_of(k); ok("attributs ici : la compo dure comme celle-ci, le calque garde sa durée", (z.frame_start, z.frame_end) == (1, 50) and T.span_of(k, s) == (10, 25), (z.frame_start, z.frame_end, T.span_of(k, s)))
def empreinte(s):
    """Tout ce qui compte dans une compo : objets, places, courbes, pilotes, réglages"""
    val = lambda v: v.to_list() if hasattr(v, "to_list") else str(sorted(v.to_dict())) if hasattr(v, "to_dict") else getattr(v, "name", v)
    return {o.name: (o.type, [round(q, 5) for r in o.matrix_world for q in r], o.parent and o.parent.name, sorted((c.data_path, c.array_index, len(c.keyframe_points)) for c in T.curves_of(o)), sorted((d.data_path, d.array_index) for d in (o.animation_data.drivers if o.animation_data else ())), sorted((n, str(val(o[n]))) for n in o.keys())) for o in s.objects}
def avant():
    """Un appel sans ces options : le même résultat que les deux gestes d'avant, dossier puis conversion"""
    V = []
    for neuf in (True, False):
        s = vide(); a = photo(); lin(a, "location", (1, -1), (30, 1), i=0); C.view_layer.objects.active = a; fx.add(C, a, "hue"); b = lay("TEXT", "Mot", (1, 1, 0), .5, .5, .5); T.pick(C, [a, b])
        if neuf: bpy.ops.nemo_kit.comp(do="NEW", name="Bloc")
        else: c = folders.new(C, [a, b], "Bloc"); cl.convert(C, c, "Bloc"); c.ak_ouvert = False; folders.focus(C, c)
        tri(); z = D.scenes["Bloc"]; V.append((empreinte(s), empreinte(z), (z.frame_start, z.frame_end, z.render.resolution_x, z.render.resolution_y), C.scene.name))
    sans = lambda e: {n: (*v[:5], [q for q in v[5] if q[0] not in ("ak_uid", "ak_sid", "ak_cp_vu")]) for n, v in e.items()}
    d = [(n, x, y) for i in (0, 1) for n in V[0][i] for x, y in zip(sans(V[0][i])[n], sans(V[1][i]).get(n, ())) if x != y]; ok("sans option : exactement comme avant", V[0][2:] == V[1][2:] and set(V[0][0]) == set(V[1][0]) and set(V[0][1]) == set(V[1][1]) and not d, d[:3])
def gestes():
    s = vide(); o = photo(); lin(o, "location", (1, -1), (30, 1), i=0); k = pose(o, enter=True); ok("ouvrir : la nouvelle compo est à l'écran", C.scene.name == "Precomp", C.scene.name); va(s); tri()
    k.location.y += .3; k.update_tag(); x = dedans(k); ref = {f: px(f"g_{f}", f) for f in (1, 15, 30)}
    p = os.path.join(os.environ["AK_OUT"], "choix.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); globals()["O"] = D.objects; va(D.scenes["Hote"]); r = {f: ecart(px(f"g_{f}b", f), ref[f]) for f in ref}; ok("enregistré puis rouvert : même image", all(v[1] == 0 for v in r.values()), r)
    s = C.scene; k = cl.uses(s)[0]; T.pick(C, [k]); bpy.ops.nemo_kit.comp(do="PLAIN"); tri(); r = {f: ecart(px(f"g_{f}c", f), ref[f]) for f in ref}; ok("reconvertie en dossier : même image", all(v[1] == 0 for v in r.values()), r)
    s = vide(); o = photo(); lin(o, "location", (1, -1), (30, 1), i=0); C.view_layer.objects.active = o; fx.add(C, o, "hue"); ref = {f: px(f"u_{f}", f) for f in (1, 30)}; T.pick(C, [o]); bpy.ops.ed.undo_push(message="avant"); bpy.ops.nemo_kit.comp(do="NEW", name="Precomp", attributes="LEAVE"); tri(); bpy.ops.ed.undo_push(message="apres"); bpy.ops.ed.undo(); globals()["O"] = D.objects; va(C.scene); tri()
    r = {f: ecart(px(f"u_{f}b", f), ref[f]) for f in ref}; o = O["Photo"]; ok("annuler : le calque retrouve tout", "Precomp" not in D.scenes and len(T.curves_of(o)) == 1 and kinds(o) == ["hue"] and all(v[1] == 0 for v in r.values()), (r, [q.name for q in D.scenes], len(T.curves_of(o)), kinds(o)))
def tenue():
    """Étiquette, marqueurs, interrupteurs, verrous, contrainte, second exemplaire : tout est sur la compo posée, rien sur le contenu"""
    from bl_ext.user_default.nemo_kit import marques_calque as mc
    s = vide(); n = lay("NULL", "Cible", x=.4, y=.3); o = photo(); mc.add(o, 12, "Ici"); o.ak_teinte, o.ak_teinte_choisie = (.9, .2, .4, 1)[:len(o.ak_teinte)], True; o.ak_flou, o.ak_shy, o.lock_rotation[2] = True, True, True; g = o.constraints.new("COPY_LOCATION"); g.target = n; g.influence = .5
    k, r = meme("tenue du calque", (1, 30), o); c, x = precomp.folder(k), dedans(k)
    ok("étiquette, marqueurs, interrupteurs, verrou et contrainte : sur la compo posée", [m["t"] for m in mc.of(k)] == ["Ici"] and abs(c.ak_teinte[0] - .9) < 1e-5 and k.ak_flou and c.ak_shy and k.lock_rotation[2] and [q.target for q in k.constraints if q.type == "COPY_LOCATION"] == [n], (mc.of(k), tuple(c.ak_teinte), k.ak_flou, c.ak_shy, k.lock_rotation[2], [q.type for q in k.constraints]))
    ok("rien de tout cela sur le contenu", not mc.of(x) and not x.ak_shy and not x.lock_rotation[2] and not [q for q in x.constraints if q.type == "COPY_LOCATION"], (mc.of(x), x.ak_shy, x.lock_rotation[2], [q.type for q in x.constraints]))
    q = cl.place(C, D.scenes["Precomp"], frame=s.frame_start); q.location.x = -1.2; tri(); u = px("deux_exemplaires", 1); ok("la nouvelle compo se pose une seconde fois", ecart(u, px("deux_seul", 1))[1] == 0 and len(cl.uses(s)) == 2, len(cl.uses(s)))
def refus():
    s = vide(); a, b, n = photo(), lay("RECT", "B"), lay("NULL", "Nul"); d = lay("RECT", "Rangé"); c = folders.new(C, [d], "Dossier"); e = lay("ADJUST", "Effets") if "ADJUST" in str(bpy.ops.nemo_kit.add_layer.get_rna_type().properties["kind"].enum_items.keys()) else None
    say = {q: pc.why(L) for q, L in (("deux", [a, b]), ("nul", [n]), ("dossier", [c]), ("effets", [e] if e else []), ("un", [a]))}; ok("grisé avec sa raison", all(say[q] for q in ("deux", "nul", "dossier", "effets")) and not say["un"] and len(set(say.values())) == 5, say)
    N = len(D.scenes); r = pose([a, b]); ok("par script, un choix impossible ne fait rien", r is None and len(D.scenes) == N)
    k = pose(a); say = pc.why([precomp.folder(k)]), pc.why([dedans(k)]); ok("compo posée et son contenu : une raison à chacun", all(say) and say[0] != say[1], say)


# ---------------------------------------------------------------- quels effets peuvent sortir
def regle(o, i, q):
    """Des réglages différents les uns des autres, pour que l'effet se voie et ne soit pas symétrique"""
    for n, z in enumerate(fx.FX[q][3]):
        if z[2] != fx.F or (q, z[0]) in fx_pile.STILL: continue
        if (q, z[0]) in fx_pile.CHOICE: fx.set_param(o, i, z, 1)
        elif abs(z[3]) < 1e-6: fx.set_param(o, i, z, min(25 + 11 * n, z[5] if z[5] is not None else 1e9))
def compare(Q):
    """Chaque pile d'effets, sur une image, une forme, un texte et un texte qui grandit : même image, que l'effet sorte ou reste. En majuscules : animé"""
    faux, dehors, muets, bords = {}, {}, [], {}
    for L in Q:
        n, B = "+".join(L), {}
        for genre in ("image", "forme", "texte", "vivant"):
            try:
                if genre == "vivant" and len(L) > 1: continue
                s = vide(); lay("RECT", "Dessous", (0, .4, .2), 1, .3, .5)
                o = photo() if genre == "image" else lay("ELLIPSE" if genre == "forme" else "TEXT", "Sujet", (1, .5, .1), 0, 0, .5)
                o.location.x, o.location.y, o.rotation_euler.z = .3, .2, .3
                if genre == "forme": o.scale.x *= 1.4
                if genre == "vivant": lin(o.data, "size", (1, o.data.size), (40, o.data.size * .5))
                C.view_layer.objects.active = o; F = (20, 35) if genre == "vivant" or n != n.lower() else (1,); nu = [px("x_nu", f) for f in F]
                for q in L:
                    if not fx_pile.fits(o, q.lower()): raise LookupError
                    i = fx.add(C, o, q.lower())
                    if q not in ("stroke", "warp", "texte"): regle(o, i, q.lower())
                    if q == "TURB": lin(o, f'["fx{i}_evolution"]', (1, 0.0), (40, 700.0)); lin(o, f'["fx{i}_quantite"]', (1, 0.0), (40, 90.0))
                C.view_layer.update(); ref = [px(f"x_{n}_{genre}_{f}a", f) for f in F]; vu = min(ecart(a, b)[1] for a, b in zip(ref, nu)); k = pose(o); r = max((ecart(px(f"x_{n}_{genre}_{f}b", f), a) for f, a in zip(F, ref)), key=lambda e: e[1])
                B[genre] = (*r, vu, "/".join(kinds(dedans(k))))
                if r[1] > 30 and r[0] > 4: faux[n, genre] = r           # jusqu'à 4 sur 255 : un dégradé sous un flou, dont le halo a son propre cadre
                elif r[1]: bords[n, genre] = r
                if not kinds(dedans(k)): dehors.setdefault(genre, []).append(n)
                if not vu: muets.append((n, genre))
            except LookupError: B[genre] = "sans objet"
            except Exception as e: traceback.print_exc(); faux[n, genre] = str(e).strip().splitlines()[-1][:80]
        print("MESURE", n, B, flush=True)
    print("DIT tout dehors", dehors); print("DIT sans effet visible", muets); print("DIT petits écarts", bords); ok("effets : même image, dehors ou dedans", not faux, faux)
def tous(): from bl_ext.user_default.nemo_kit.dossier_effets import SPREAD, UNDER; return sorted({*SPREAD, *UNDER})
# coupé en parts : sans carte graphique, une machine Windows rend une douzaine d'effets en une demi-heure
for k_ in range(6): globals()[f"effets{k_ + 1}"] = lambda k=k_: compare([(q,) for q in tous()[k::6]])
PILES = ([(q, w) for q in ("ramp", "quatre", "radial", "wipe", "pin", "bend", "bezier") for w in ("turb", "TURB")] + [("stroke", q) for q in ("ramp", "pin", "wipe")] + [("texte", q) for q in ("turb", "pin", "ramp")] + [("ramp", "stroke"), ("ramp", "shadow"), ("warp", "ramp"), ("pin", "bezier"), ("WARP",), ("blur", "ramp"), ("glow", "hue")])
def piles1(): compare(PILES[::2])
def piles2(): compare(PILES[1::2])


AK_Q = os.environ.get("AK_Q") or os.environ.get("PARTIE")
for f in ([globals()[q] for q in AK_Q.split(",")] if AK_Q else (image, video, forme, texte, trois_d, produit)): essai(f)
