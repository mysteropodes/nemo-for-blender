"""Remappage temporel d'un dossier : tout son contenu se lit au temps du dossier, au rendu comme à l'affichage, sans toucher aux clés.
Méthode : l'image f du dossier remappé doit être, au pixel, l'image g de la compo non remappée."""
import os, sys, time; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.environ["AK_TESTS"] + "/t_precomp_lot.py").read().split("def place()")[0])
from bl_ext.user_default.nemo_kit import dossier_ouvert
import numpy as np
from bl_ext.user_default.nemo_kit import folder_time as ft, temps_lecture, exprs, expr_commandes, footage, mattes, paint, remap, source_text, switches, text_range, text_prets, units
A, C = bpy.ops.nemo_kit, bpy.context
def lin(o, p, *pts, i=None):
    for f, v in pts:
        if i is None: o.path_resolve(p) if p[0] != "[" else None; exec(f"o{p if p[0] == '[' else '.' + p} = v"); o.keyframe_insert(p, frame=f)
        else: getattr(o, p)[i] = v; o.keyframe_insert(p, index=i, frame=f)
def suite(n=40):
    D = OUT + "/suite"; os.makedirs(D, exist_ok=True)
    for f in range(1, n + 1):
        im = bpy.data.images.new("t", 32, 32); a = np.ones((32, 32, 4), np.float32); a[..., :3] = f / n; im.pixels.foreach_set(a.ravel()); im.filepath_raw = f"{D}/v_{f:03d}.png"; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    return D + "/v_001.png"
def px(n, f):
    p = R_(n, f); return np.array([p(x, y)[:3] for y in range(0, 270, 2) for x in range(0, 480, 2)], int)
def ecart(a, b): d = np.abs(a - b).max(1); return int(d.max()), int((d > 4).sum())
def cles(objs):
    out = []
    for o in objs:
        for x in (o, o.data, *[s.material for s in o.material_slots if s.material], *[s.material.node_tree for s in o.material_slots if s.material]):
            out += [(o.name, fc.data_path, fc.array_index, round(k.co.x, 4), round(k.co.y, 4), round(k.handle_right.x, 4)) for fc in T.curves_of(x) for k in fc.keyframe_points]
    return sorted(out)
def dessin(name="Dessin"):
    o = paint.new_layer(C, name); lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for f, x in ((1, -2.2), (12, -1.9), (24, -1.6), (36, -1.3)):
        dr = lay.frames.new(f).drawing; dr.add_strokes([10])
        for i, p in enumerate(dr.strokes[0].points): p.position = (x, -1.25 + i * .05, 0); p.radius = .06; p.opacity = 1
        dr.tag_positions_changed()
    if o.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    return o
def monde():
    """Un dossier qui contient de tout, et un calque dehors"""
    compo(); sc.frame_start, sc.frame_end = 1, 50; L = {}
    a = L["a"] = lay("RECT", "Bouge", (1, 0, 0), s=.12); lin(a, "location", (1, -2), (20, 0), (45, 2), i=0); lin(a, "rotation_euler", (1, 0), (45, 2), i=2); a.location.y = 1.05
    b = L["b"] = lay("ELLIPSE", "Fond", (0, 1, 0), x=1.9, y=.3, s=.15); b["ak_opacite"] = 0.0; b.keyframe_insert('["ak_opacite"]', frame=5); b["ak_opacite"] = 100.0; b.keyframe_insert('["ak_opacite"]', frame=40)
    e = L["e"] = lay("RECT", "Effets", (0, 0, 1), x=-1.8, y=.3, s=.15); i = fx.add(C, e, "wave"); j = fx.add(C, e, "twirl"); q = fx.prop(j, "angle"); e[q] = 0.0; e.keyframe_insert(fx.path(j, "angle"), frame=1); e[q] = 200.0; e.keyframe_insert(fx.path(j, "angle"), frame=45)
    t = L["t"] = lay("TEXT", "Texte", (1, 1, 1), y=-.45, s=.25); T.pick(C, [t]); sc.frame_set(3); text_prets.animate(C, t, "UP"); text_prets.animate(C, t, "SHAKE")
    x = L["x"] = lay("RECT", "Expression", (1, 1, 0), x=0, y=.4, s=.08); C.view_layer.update(); r = expr_commandes.put(x, units.ROT, "time * 100"); L["err"] = r
    s = L["s"] = lay("RECT", "Entre", (1, 0, 1), x=.9, y=.5, s=.1); T.give_span(s, sc); T.set_span(s, 10, 22)
    v = L["v"] = footage.add_image(C, suite(), True); v.name = "Suite"; v.ak_scale_free = True; v.scale = (1.5, 1.5, 1); v.location = (1.9, -.9, 0); remap.bind(v, sc)
    L["g"] = dessin()
    m = L["m"] = lay("RECT", "Couleur", (1, 1, 1), x=.9, y=-.95, s=.1); n = next(n for n in m.active_material.node_tree.nodes if n.type == "RGB"); n.outputs[0].default_value = (1, 0, 0, 1); n.outputs[0].keyframe_insert("default_value", frame=1); n.outputs[0].default_value = (0, 1, 1, 1); n.outputs[0].keyframe_insert("default_value", frame=45)
    k0 = lay("ELLIPSE", "Dedans", (1, .5, 0), s=.08, x=-.9, y=-.2); sub = folders.new(C, [k0], "Sous-dossier"); ks = precomp.ctl(sub); lin(ks, "location", (1, 0), (40, .8), i=1); L["k0"], L["ks"], L["sub"] = k0, ks, sub
    c = folders.new(C, [o for n, o in L.items() if isinstance(o, bpy.types.Object) and n not in {"k0", "ks"}] + [sub], "Dossier"); L["c"], L["k"] = c, precomp.ctl(c)
    L["out"] = lay("RECT", "Dehors", (.5, .5, .5), s=.05, y=-1.2); lin(L["out"], "location", (1, -2), (50, 2), i=0)
    tri(); T.pick(C, [L["k"]]); C.view_layer.objects.active = L["k"]; return L
G = (4, 11, 16, 27, 38)
def cles_du(k, pts):
    fc = next(iter(T.curves_for(k, ft.PATH))); P = fc.keyframe_points
    while len(P) > len(pts): P.remove(P[-1])
    for p, (f, g) in zip(P, pts): p.co = f, (g - 1) / 25; p.interpolation = "LINEAR"
    fc.update(); C.view_layer.update(); ft.sync(sc)
def tout():
    L = monde(); k, c = L["k"], L["c"]; ok("expression posée", not L["err"], L["err"]); L["out"].hide_render = True; L["out"].ak_visible = False; tri()
    objs = list(c.all_objects); avant, ref = cles(objs), {g: px(f"ref_{g}", g) for g in G}; ok("le contenu bouge", all(ecart(ref[a], ref[b])[1] > 300 for a, b in zip(G, G[1:])), [ecart(ref[a], ref[b]) for a, b in zip(G, G[1:])])
    ok("dossier dans dossier", L["ks"].parent == k)
    A.time(do="REMAP"); fc = T.curves_for(k, ft.PATH); ok("une clé à chaque bout", len(fc) == 1 and [(q.co.x, round(q.co.y, 3)) for q in fc[0].keyframe_points] == [(1, 0), (50, 1.96)], [(q.co.x, round(q.co.y, 3)) for f in fc for q in f.keyframe_points])
    ok("ligne ouverte dans la timeline", ft.PATH in T.shown(k)); r = {g: ecart(px(f"id_{g}", g), ref[g]) for g in G}; ok("allumé : rien ne change", all(v[1] == 0 for v in r.values()), r)
    # deux fois plus vite puis à l'envers : f → 1 + 2(f-1)
    cles_du(k, [(1, 1), (25, 49)]); r = {g: ecart(px(f"vite_{g}", (g + 1) // 2), ref[g]) for g in G if g % 2}; ok("deux fois plus vite", all(v[1] == 0 for v in r.values()), r)
    cles_du(k, [(1, 50), (50, 1)]); r = {g: ecart(px(f"env_{g}", 51 - g), ref[g]) for g in G}; ok("à l'envers", all(v[1] == 0 for v in r.values()), r)
    ok("les clés du contenu n'ont pas bougé", [q for q in cles(objs) if q[1] != ft.PATH] == avant)
    # une clé du contenu change : le dossier suit
    p = next(f for f in T.curves_for(L["a"], "location") if f.array_index == 0).keyframe_points[1]; y = p.co.y; p.co.y = 2.5; C.view_layer.update(); L["a"].update_tag(); C.view_layer.update(); sc.frame_set(31); x = L["a"].evaluated_get(C.evaluated_depsgraph_get()).location.x; ok("une clé retouchée se voit aussitôt", abs(x - 2.5) < .01, x); p.co.y = y; L["a"].update_tag(); C.view_layer.update()
    # ouvert seul : son temps à lui
    dossier_ouvert.enter(C, c); r = ecart(px("dedans", 27), ref[27]); ok("ouvert seul : son propre temps, sans pilotes", r[1] == 0 and not any(temps_lecture.ghost(d) for d in L["a"].animation_data.drivers), r); dossier_ouvert.enter(C, None); r = ecart(px("dehors", 51 - 27), ref[27]); ok("refermé : le temps du dossier", r[1] == 0, r)
    # enregistré, rouvert
    T.pick(C, [k]); A.time(do="REMAP"); ok("coupé : plus de propriété ni de pilote", "ak_remap" not in k and ft.FLAG not in sc and not any(temps_lecture.ghost(d) for o in objs if o.animation_data for d in o.animation_data.drivers) and temps_lecture.GP not in L["g"].modifiers and not any(g.get("ak_de") for g in bpy.data.node_groups), [g.name for g in bpy.data.node_groups if g.get("ak_de")])
    r = {g: ecart(px(f"off_{g}", g), ref[g]) for g in G}; ok("coupé : comme avant, au pixel", all(v[1] == 0 for v in r.values()) and cles(objs) == avant and not k.ak_duree, r)
def commandes():
    L = monde(); k, c = L["k"], L["c"]; ref = {g: px(f"cref_{g}", g) for g in (1, 9, 16, 27, 42)}; dehors = lambda f: None
    L["out"].ak_visible = False; tri(); ref = {g: px(f"cref_{g}", g) for g in ref}; T.pick(C, [k])
    A.time(do="REVERSE"); r = {g: ecart(px(f"rev_{g}", 51 - g), ref[g]) for g in (9, 27)}; ok("inverser", all(v[1] == 0 for v in r.values()), r); A.time(do="REVERSE"); r = ecart(px("rev2", 27), ref[27]); ok("deux fois : à l'endroit", r[1] == 0, r); A.time(do="REMAP")
    sc.frame_set(16); A.time(do="FREEZE"); r = [ecart(px(f"fige_{f}", f), ref[16]) for f in (2, 16, 45)]; ok("figer", all(v[1] == 0 for v in r), r); A.time(do="REMAP"); r = ecart(px("defige", 27), ref[27]); ok("plus figé", r[1] == 0, r)
    A.stretch(k=200); r = {g: ecart(px(f"lent_{g}", 2 * g - 1), ref[g]) for g in (1, 9, 16)}; ok("étirer à 200 % : deux fois plus lent", all(v[1] == 0 for v in r.values()) and T.span_of(k, sc) == (1, 100), (r, T.span_of(k, sc))); A.stretch(k=50); r = {g: ecart(px(f"rev3_{g}", g), ref[g]) for g in (9, 27)}; ok("puis 50 % : comme avant", all(v[1] == 0 for v in r.values()) and T.span_of(k, sc) == (1, 50), (r, T.span_of(k, sc)))
    T.move_span(k, 8, True); sc.frame_end = 60; r = ecart(px("decale", 35), ref[27]); ok("déplacer la barre du dossier emmène tout", r[1] == 0, r); T.move_span(k, -8, True)
    # un dossier remappé dans un dossier remappé
    T.pick(C, [L["ks"]]); A.time(do="FREEZE"); T.pick(C, [k]); A.time(do="REVERSE"); tri(); f = L["ks"][ft.NOW]; ok("remappages imbriqués", ft.on_(L["ks"]) and ft.sources(sc)[L["k0"]] == L["ks"] and ft.sources(sc)[L["ks"]] == k, f)
    bpy.ops.wm.save_as_mainfile(filepath=OUT + "/remap.blend"); a = px("sauve", 20); bpy.ops.wm.open_mainfile(filepath=OUT + "/remap.blend"); s = bpy.context.scene; globals()["sc"] = s; import commun; commun.sc = s; b = px("rouvert", 20); ok("rouvert : même image", ecart(a, b)[1] == 0, ecart(a, b))
def reste():
    """Écho, grain, trajectoire courbe, texte source, tracé animé, paliers, cache, calque d'effets, effets du dossier, matière partagée"""
    from bl_ext.user_default.nemo_kit import blur, fx_time, trace, traj
    compo(color=(.1, .1, .1)); sc.frame_start, sc.frame_end = 1, 50; L = {}
    def boite(n, col, x, y, s=.1): o = lay("RECT", n, col, x, y, s); L[n] = o; return o
    a = boite("Echo", (1, 0, 0), -1.8, .9); lin(a, "location", (1, -1.8), (45, 0), i=0); fx.add(C, a, "echo")
    b = boite("Courbe", (0, 1, 0), 0, 0, .08); [(setattr(b, "location", (x, y, 0)), b.keyframe_insert("location", frame=f)) for f, x, y in ((1, .5, .3), (20, 1.2, 1), (45, 2, .3))]; traj.set_tangents(b, 20, C=None); traj.adopt(b)
    t = lay("TEXT", "Source", (1, 1, 1), -1, -.2, .25); L["Source"] = t; t.data.body = "Un"; source_text.key(t, 1); t.data.body = "Deux"; source_text.key(t, 15); t.data.body = "Trois"; source_text.key(t, 30)
    d = boite("Trace", (0, .5, 1), -1.5, -.8, .2); trace.key(d, 1); p = d.data.splines[0].bezier_points[0]; p.co.x += 1.5; p.handle_left.x += 1.5; p.handle_right.x += 1.5; trace.key(d, 40)
    g = boite("Grain", (.5, .5, .5), 0, -.9, .2); fx.add(C, g, "grain")
    e = boite("Paliers", (1, 1, 0), 1, -.3, .08); lin(e, "location", (1, .4), (45, 2.2), i=0); i = fx.add(C, e, "poster"); fx.set_param(e, i, fx.FX["poster"][3][0], 5.0)
    m = boite("Cache", (1, 0, 1), 1.6, -.9, .2); n = boite("Forme", (1, 1, 1), 1.2, -.9, .12); lin(n, "location", (1, 1.2), (45, 2), i=0); T.give_span(n, sc); T.set_span(n, 6, 40); mattes.give(C, m, n)
    c = folders.new(C, list(L.values()), "Dossier"); k = precomp.ctl(c); i = fx.add(C, k, "hue"); q = fx.prop(i, "teinte"); k[q] = 0.0; k.keyframe_insert(fx.path(i, "teinte"), frame=1); k[q] = 100.0; k.keyframe_insert(fx.path(i, "teinte"), frame=50)
    fx_time.settle(); tri(); D = lay("RECT", "Meme matiere", s=.06, x=-2, y=0); D.active_material = L["Echo"].active_material; mt = D.active_material.node_tree; r = next(z for z in mt.nodes if z.type == "RGB"); r.outputs[0].keyframe_insert("default_value", frame=1); r.outputs[0].default_value = (0, 0, 1, 1); r.outputs[0].keyframe_insert("default_value", frame=45); D.ak_visible = False
    tri(); G_ = (4, 11, 16, 28, 38); ref = {g: px(f"r_ref_{g}", g) for g in G_}; ok("le reste bouge", all(ecart(ref[a], ref[b])[1] > 100 for a, b in zip(G_, G_[1:])))
    T.pick(C, [k]); A.time(do="REMAP"); r = {g: ecart(px(f"r_id_{g}", g), ref[g]) for g in G_}; ok("reste, allumé : rien ne change", all(v[1] == 0 for v in r.values()), r)
    ok("matière partagée avec un calque dehors : chacun la sienne", D.active_material != L["Echo"].active_material and not any(temps_lecture.ghost(d) for d in D.active_material.node_tree.animation_data.drivers))
    fc = T.curves_for(k, fx.path(i, "teinte"))[0]; fc.mute = True; k[q] = 0.0; k.update_tag(); C.view_layer.update(); cles_du(k, [(1, 50), (50, 1)]); vu = {g: px(f"r_env_{g}", 51 - g) for g in G_}; fc.mute = False
    T.pick(C, [k]); A.time(do="REMAP"); fc = T.curves_for(k, fx.path(i, "teinte"))[0]; fc.mute = True; k[q] = 0.0; k.update_tag(); tri(); ref0 = {g: px(f"r_ref0_{g}", g) for g in G_}; r = {g: ecart(vu[g], ref0[g]) for g in G_}; ok("reste, à l'envers", all(v[1] == 0 for v in r.values()), r)
    # l'effet du dossier, lui, est dans le temps du dossier vu de dehors : ses clés suivent la compo
def sons():
    from bl_ext.user_default.nemo_kit import sound
    compo(); sc.frame_start, sc.frame_end = 1, 100; sc.frame_set(10); s = footage.add_sound(C, os.environ["S"] + "/snd/bip.wav"); sound.settle(sc); a = lay("RECT", "A", s=.1); c = folders.new(C, [s, a], "Son"); k = precomp.ctl(c); tri(); sound.settle(sc); T.give_span(k, sc); T.set_span(k, 1, 60)
    x = lambda: next(q for q in sc.sequence_editor.strips_all if q.name == s["ak_sid"]); z = (round(x().content_start), x().mute); T.pick(C, [k]); A.time(do="REMAP"); sound.settle(sc); ok("son : allumé, rien ne change", (round(x().content_start), x().mute) == z and not z[1], z)
    T.move_span(k, 12, True); sound.settle(sc); ok("son : décalé avec le dossier", (round(x().content_start), x().mute) == (z[0] + 12, False), (round(x().content_start), x().mute)); T.move_span(k, -12, True)
    A.time(do="REVERSE"); sound.settle(sc); ok("son : muet à l'envers", x().mute); A.time(do="REMAP"); sound.settle(sc); ok("son : revient", (round(x().content_start), x().mute) == z, (round(x().content_start), x().mute, z))
def film():
    """La vidéo remappée garde son son tant que sa vitesse est normale"""
    from bl_ext.user_default.nemo_kit import sound
    compo(); sc.frame_start, sc.frame_end = 1, 100; sc.frame_set(5); o = footage.add_image(C, os.environ["S"] + "/snd/clip.mp4"); tri(); sound.settle(sc); x = lambda: next(q for q in sc.sequence_editor.strips_all if q.name == o["ak_sid"]); z = round(x().content_start); T.pick(C, [o])
    A.time(do="REMAP"); sound.settle(sc); ok("vidéo remappée sans rien changer : le son reste", (round(x().content_start), x().mute) == (z, False), (round(x().content_start), x().mute, z)); A.time(do="REVERSE"); sound.settle(sc); ok("à l'envers : muet", x().mute and sound.hushed(sc, [o])); A.time(do="REMAP"); sound.settle(sc); ok("coupé : le son revient", (round(x().content_start), x().mute) == (z, False)); A.stretch(k=150); sound.settle(sc); ok("étirée : muette", x().mute)
def cout():
    compo(); sc.frame_start, sc.frame_end = 1, 50; O_ = []
    for n in range(40):
        o = lay("RECT", f"R{n}", (n / 40, .5, 1), s=.05); lin(o, "location", (1, -3), (25, n / 20), (50, 3), i=0); lin(o, "location", (1, -2), (50, n / 20), i=1); lin(o, "rotation_euler", (1, 0), (50, 3), i=2); lin(o, "scale", (1, .02), (50, .08), i=0); O_.append(o)
    c = folders.new(C, O_, "Gros"); k = precomp.ctl(c); tri()
    def lis():
        t = time.perf_counter()
        for f in range(1, 51): sc.frame_set(f)
        return (time.perf_counter() - t) / 50 * 1000
    lis(); a = lis(); T.pick(C, [k]); A.time(do="REMAP"); lis(); b = lis(); t = time.perf_counter(); ft.sync(sc); d = (time.perf_counter() - t) * 1000
    ok("coût par image", b < a + 12, f"40 calques, 160 courbes : {a:.1f} ms sans, {b:.1f} ms avec ; remise à jour {d:.1f} ms")
for f in ([globals()[q] for q in os.environ["AK_Q"].split(",")] if os.environ.get("AK_Q") else (tout, commandes, reste, sons, film, cout)): essai(f)
