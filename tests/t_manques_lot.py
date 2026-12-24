"""Son, copier-coller, remplacement, courbes : sans fenêtre, sur de petits rendus."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
src = open(os.environ["AK_TESTS"] + "/t_precomp_lot.py").read().split("def place()")[0]
exec(src)
from bl_ext.user_default.nemo_kit import sound, press, curves, footage, remap, fx, layers, aplats, mattes, folders, precomp
M = os.environ["S"] + "/snd/"
C = bpy.context
def bande(o): return sc.sequence_editor.strips_all.get(o["ak_sid"])
def son():
    compo(); sc.frame_start, sc.frame_end = 1, 100; sc.frame_set(5); o = footage.add_sound(C, M + "bip.wav"); tri(); x = bande(o)
    ok("son = calque", o.name in O and x and (round(x.content_start), x.left_handle, x.right_handle) == (5, 5, 105) and (o.ak_entree, o.ak_sortie) == (5, 104), (x.content_start, x.left_handle, x.right_handle, o.ak_entree, o.ak_sortie))
    T.move_span(o, 10, True); sound.settle(sc); ok("deplacer le calque deplace le son", (round(x.content_start), x.left_handle) == (15, 15), (x.content_start, x.left_handle))
    T.set_span(o, 30, 60); sound.settle(sc); ok("couper le calque coupe le son", (round(x.content_start), x.left_handle, x.right_handle) == (15, 30, 61), (x.content_start, x.left_handle, x.right_handle))
    o.ak_visible = False; sound.settle(sc); ok("oeil = muet", x.mute); o.ak_visible = True; sound.settle(sc); ok("rallume", not x.mute)
    c = folders.new(C, [o]); k = precomp.ctl(c); T.give_span(k, sc); T.set_span(k, 40, 50); sound.settle(sc); ok("la duree du dossier coupe le son", (x.left_handle, x.right_handle) == (40, 51), (x.left_handle, x.right_handle)); c.ak_hide = True; sound.settle(sc); ok("dossier cache = muet", x.mute); c.ak_hide = False
    T.pick(C, [k]); from bl_ext.user_default.nemo_kit.commands import copy_whole; copy_whole(C); sound.settle(sc); L = [q for q in sc.objects if q.get("ak_son")]; ok("copie : deux bandes", len({q["ak_sid"] for q in L}) == 2 and len(sc.sequence_editor.strips_all) == 2, [q["ak_sid"] for q in L])
    T.pick(C, [k]); T.erase(None, C); sound.settle(sc); ok("supprimer le calque retire la bande", len(sc.sequence_editor.strips_all) == 1)
def niveau():
    import aud, numpy as np
    compo(); sc.frame_start, sc.frame_end = 1, 60; sc.frame_set(1); o = footage.add_sound(C, M + "bip.wav"); sound.settle(sc)
    for f, v in ((1, 0), (50, -48)): o["ak_db"] = float(v); o.keyframe_insert(sound.PATH, frame=f)
    sc.render.resolution_x = sc.render.resolution_y = 64; sc.render.image_settings.media_type = "VIDEO"; sc.render.ffmpeg.format = "MPEG4"; sc.render.ffmpeg.audio_codec = "AAC"; sc.render.filepath = OUT + "/son.mp4"
    bpy.ops.render.render(animation=True); a = aud.Sound(OUT + "/son.mp4").data(); r = 48000; v = [round(float(np.abs(a[int(t * r):int((t + .2) * r)]).max()), 3) for t in (.05, 1.05, 2.05)]; ok("niveau anime dans le rendu", v[0] > .08 and .002 < v[1] < v[0] / 6 and v[2] < .001, v)
    sound._todo.append((M + "bip.wav", os.path.getmtime(M + "bip.wav"))); sound._measure(); q = sound.peaks(M + "bip.wav"); ok("forme d'onde", q and abs(len(q[1]) / q[0] - 4) < .05 and q[1][10] > .08 and q[1][120] < .02, q and (q[0], len(q[1]), float(q[1][10]), float(q[1][120]))); sc.render.image_settings.media_type = "IMAGE"
def video():
    compo(); sc.frame_set(3); o = footage.add_image(C, M + "clip.mp4"); tri(); x = bande(o); ok("une video vient avec son son", x and round(x.content_start) == 3, x and x.content_start)
    T.move_span(o, 4, True); sound.settle(sc); ok("son et video ensemble", o["ak_start"] == 7 and round(x.content_start) == 7, (o["ak_start"], x.content_start)); w = o.dimensions.x; o.scale = (2, 2, 2); fx.add(C, o, "invert")
    r = footage.swap(o, M + "rouge.png", sc); tri(); n = aplats.color_source(o) if False else None; from bl_ext.user_default.nemo_kit.blending import image_node
    ok("video remplacee par une image", not r and image_node(o).image.name.startswith("rouge") and tuple(round(v, 2) for v in o.scale) == (2, 2, 2) and "ak_son" not in o and [s[1] for s in fx.stack(o)] == ["invert"], (r, image_node(o).image.name, tuple(o.scale))); b = [max(v.co[i] for v in o.data.vertices) * 2 * 100 for i in (0, 1)]; ok("aux dimensions du nouveau media", abs(b[0] - 200) < 1 and abs(b[1] - 400) < 1, b)
    r = footage.swap(o, M + "clip.mp4", sc); tri(); ok("puis par une video", not r and "ak_son" in o and image_node(o).image.source == "MOVIE" and len(sc.sequence_editor.strips_all) == 1, r); a = lay("RECT", "A"); ok("refus poli", bool(footage.swap(a, M + "rouge.png", sc)))
def presse():
    compo(); a = lay("RECT", "A", x=-1, s=.2); b = lay("ELLIPSE", "B", (1, 0, 0), x=1, s=.2); m = lay("RECT", "M", s=.5); c = folders.new(C, [a, b]); k = precomp.ctl(c); fx.add(C, k, "invert"); mattes.give(C, a, m); tri(); p1 = R_("presse_a")
    T.pick(C, [k]); n = len(sc.objects); ok("copier", press.copy(C) == 1 and len(sc.objects) == n); folders_n = len(sc.collection.children); press.paste(C); tri(); cs = list(sc.collection.children); ok("coller le dossier", len(cs) == folders_n + 1, [x.name for x in cs]); T.erase(None, C); tri()
    s2 = sc.copy() if False else bpy.data.scenes.new("Autre"); from bl_ext.user_default.nemo_kit import comp
    s2["ak_compo"] = sc["ak_compo"]; s2.render.fps = sc.render.fps; W = C.window; old = W.scene if W else None
    with C.temp_override(scene=s2, view_layer=s2.view_layers[0]):
        press.paste(bpy.context); L = [o.name for o in s2.objects if not precomp.inner(o)]; ok("coller dans une autre compo", len(L) == 2 and len(s2.collection.children) == 1, L); q = next(o for o in s2.objects if o.name.startswith("A")); ok("cache reste dans l'autre compo : oublie", len(q.ak_mattes) == 0); ok("effet du dossier colle avec", [z[1] for z in fx.stack(precomp.ctl(s2.collection.children[0]))] == ["invert"])
    T.pick(C, [a]); press.copy(C); bpy.data.objects.remove(a, do_unlink=True); tri(); press.paste(C); tri(); ok("coller apres suppression", any(o.name.startswith("A") for o in sc.objects)); bpy.data.scenes.remove(s2)
def courbe():
    compo(); g = lay("SOLID", "G", (.214, .214, .214)); p0 = R_("courbe0")(240, 135); i = fx.add(C, g, "curves"); tri(); p = R_("courbe1")(240, 135); ok("courbe droite : rien ne change", abs(p[0] - p0[0]) <= 2, (p0, p))
    curves.shape(g, i, [(0, 0), (.5, .8), (1, 1)]); p = R_("courbe2")(240, 135); ok("point tire vers le haut", 195 < p[0] < 215, p); curves.shape(g, i, [(0, 0), (.5, .2), (1, 1)], 0); p = R_("courbe3")(240, 135); ok("rouge seul", p[0] < p[1] - 40, p)
    n = precomp.twin_object(g, {}); ok("copie independante", n["ak_crb%d" % i] != g["ak_crb%d" % i]); bpy.data.objects.remove(n); fx.set_param(g, i, fx.FX["curves"][3][0], 0); p = R_("courbe4")(240, 135); ok("quantite 0", abs(p[0] - p0[0]) <= 2, p); fx.save(g, []); fx.drop(g, i); ok("effet retire", not [k for k in g.keys() if k.startswith("ak_crb")])
    c = folders.new(C, [g]); k = precomp.ctl(c); i = fx.add(C, k, "curves"); curves.shape(k, i, [(0, 0), (.5, .8), (1, 1)]); tri(); p = R_("courbe5")(240, 135); ok("courbes sur un dossier", 195 < p[0] < 215, p)
    z = fx.adjust_layer(C); fx.save(k, []); tri(); i = fx.add(C, z, "curves"); curves.shape(z, i, [(0, 0), (.5, .8), (1, 1)]); tri(); p = R_("courbe6")(240, 135); ok("courbes sur un calque d'effets", 190 < p[0] < 220, p)
for f in (son, niveau, video, presse, courbe): essai(f)
