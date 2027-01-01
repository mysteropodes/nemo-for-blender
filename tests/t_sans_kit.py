"""Un projet Nemo Kit ouvert dans un Blender nu (ni kit, ni timeline, scripts non autorisés) : chaque fonction rend-elle les mêmes images ?"""
import os, sys, subprocess, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import folders, precomp, fx, layers, exprs, expr_commandes, units, source_text, index, rig, press, traj
C, A = bpy.context, bpy.ops.nemo_kit; F = (0, 12, 30); D = OUT + "/sans_kit"; os.makedirs(D, exist_ok=True); T = units.T(); cas = {}
def tri(): folders.settle(sc); layers.sync_stack(sc); T.refresh_visibility(sc); C.view_layer.update()
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=1):
    bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind=k, color=color); o = C.object; o.name = name; o.location.x += x; o.location.y += y; o.scale = (s, s, 1); return o
def cles(o, p, *K):
    for f, v in K: setattr(o, p, v); o.keyframe_insert(p, frame=f)
def cles_id(o, q, *K):
    for f, v in K: o[q] = v; o.keyframe_insert(f'["{q}"]', frame=f)
def essai(f): cas[f.__name__] = f; return f
@essai
def cles_simples(): o = lay("RECT", "a", (1, 0, 0), s=.3); cles(o, "location", (0, (-1, 0, 0)), (30, (1, .3, 0))); T.ensure_opacity(o); o["ak_opacite"] = 100.0; o.keyframe_insert(units.OPA, frame=0); o["ak_opacite"] = 20.0; o.keyframe_insert(units.OPA, frame=30)
@essai
def entree_sortie(): o = lay("RECT", "a", (1, 0, 0), s=.3); o.ak_entree, o.ak_sortie, o.ak_duree = 10, 20, True
@essai
def cache_oeil(): lay("RECT", "a", (1, 0, 0), s=.3); o = lay("RECT", "b", (0, 1, 0), x=1, s=.2); o.ak_visible = False
@essai
def cache_matte(): b = lay("SOLID", "b", (0, 1, 0)); a = lay("ELLIPSE", "a", s=.4); cles(a, "location", (0, (-1, 0, 0)), (30, (1, 0, 0))); a.ak_entree, a.ak_sortie, a.ak_duree = 5, 40, True; tri(); T.pick(C, [b]); print("MATTE", A.track_matte(do="ABOVE"))
@essai
def masques_dessines():   # des masques animés, sur une forme et sur un dossier entier
    from bl_ext.user_default.nemo_kit import fx_pile, masques, mattes, tl_data
    o = lay("RECT", "o", (1, .8, 0), x=-.7, s=.35); a, b = lay("RECT", "m1", x=-.9, s=.25), lay("ELLIPSE", "m2", x=-.4, s=.25); mattes.give(C, o, a, op="ADD", dessin=True); mattes.give(C, o, b, op="DIFF", dessin=True); p = fx_pile.prop(masques.effect(b), "doux"); cles_id(b, p, (0, 0.0), (30, 60.0)); tl_data.ensure_opacity(a); cles_id(a, "ak_opacite", (0, 100.0), (30, 30.0)); cles(o, "location", (0, (-.7, 0, 0)), (30, (-.4, .2, 0)))
    c = folders.new(C, [lay("RECT", "x", (0, .6, 1), x=.8, s=.15), lay("ELLIPSE", "y", (0, 1, .4), x=1.1, s=.2)]); k = precomp.ctl(c); m = lay("ELLIPSE", "m3", x=.9, s=.15); mattes.give(C, k, m, op="SUB", dessin=True); mattes.settle(sc)
@essai
def dossier(): a, b = lay("RECT", "a", (1, 0, 0), x=-1, s=.2), lay("ELLIPSE", "b", (0, 0, 1), x=1, s=.2); c = folders.new(C, [a, b]); k = precomp.ctl(c); T.ensure_opacity(k); k["ak_opacite"] = 40.0; cles(k, "rotation_euler", (0, (0, 0, 0)), (30, (0, 0, 1))); fx.add(C, k, "shadow")
@essai
def effets(): o = lay("RECT", "a", (1, .4, 0), s=.3); [fx.add(C, o, k) for k in ("blur", "shadow", "wave", "rough", "hue")]
@essai
def boite():      # l'effet Boîte : par mot, découpe, tracé rond, ombre, et une arrivée
    from bl_ext.user_default.nemo_kit import boite_ui, boite_anim, text_suivi
    for n, (y, k, v) in enumerate(((1.5, "bulle", {}), (.4, "troue", {}), (-.7, "mots", {"cache": 3}), (-1.7, "surligneur", {"oopa": 60}))):
        o = lay("TEXT", f"b{n}", (1, 1, 1), y=y, s=.6); o.data.body = "Un mot en boite"; i = fx.add(C, o, "boite"); boite_ui.model(o, i, k); [o.__setitem__(fx.prop(i, q), float(z)) for q, z in v.items()]; fx.rebuild(o); sc.frame_set(1); boite_anim.arrive(C, o, i, "0" if n else "REBOND")
@essai
def souligne():   # l'effet Soulignement : trois allures, un mot choisi, et le trait qui se dessine
    from bl_ext.user_default.nemo_kit import souligne_anim, souligne_pose
    for y, k, mots in ((1.2, "simple", ""), (0, "points", "2"), (-1.2, "vague", "")):
        o = lay("TEXT", k, (1, 1, 1), y=y, s=.8); o.data.body = "Un joyeux voyage"; i = fx.add(C, o, "souligne"); souligne_pose.dress(o, i, k); o[fx.prop(i, "lesquels")] = mots; fx.rebuild(o); sc.frame_set(1); souligne_anim.trace(C, o, i)
@essai
def ecrire():     # l'effet Écriture : un texte qui s'écrit, ses numéros, deux lignes ensemble
    from bl_ext.user_default.nemo_kit import ecrire_anim
    for y, mot, v in ((1.2, "Bonjour", {}), (-.4, "Rag", {"reperes": 2, "doux": 0}), (-1.4, "oui\nnon", {"ordre": 2})):
        o = lay("TEXT", mot[:3], (1, 1, 1), y=y, s=.7); o.data.body = mot; i = fx.add(C, o, "ecrire"); [o.__setitem__(fx.prop(i, k), float(z)) for k, z in v.items()]; o.update_tag(); C.view_layer.update(); sc.frame_set(1); ecrire_anim.write_keys(C, o, i)
@essai
def effets_08():      # un rang de formes et une image, un ou deux effets de la 0.8 chacun, dont un animé
    for n, K in enumerate((("warp", "bw"), ("mirror", "vib"), ("bend", "rramp"), ("polar",), ("kaleido",), ("iris", "sweep"), ("blocks", "flare"), ("hatch", "transfo"))):
        o = lay("RECT", f"f{n}", (1, .4, 0), x=-3 + n * .85, s=.12); I = [fx.add(C, o, k) for k in K]
        if n == 5: cles_id(o, fx.prop(I[0], "rayon"), (0, 0.0), (30, 60.0))
        if n == 6: cles_id(o, fx.prop(I[0], "fin"), (0, 0.0), (30, 80.0))
        if n == 0: cles_id(o, fx.prop(I[0], "force"), (0, -80.0), (30, 80.0))
@essai
def reglage_08():
    lay("RECT", "a", (1, .4, 0), s=.3); q = lay("ADJUST", "e"); I = [fx.add(C, q, k) for k in ("mirror", "cartoon", "rays", "transfo", "bolt")]; cles_id(q, fx.prop(I[0], "angle"), (0, 0.0), (30, 90.0)); cles_id(q, fx.prop(I[3], "rot"), (0, 0.0), (30, 40.0))
@essai
def effets_09():      # la 0.9 : tout est calculé à partir de l'heure, donc sans l'extension aussi
    import wave
    def P(o, i, **v): [fx.set_param(o, i, q, v[q[0]]) for k in [next(k for n, k, _a in fx.stack(o) if n == i)] for q in fx.FX[k][3] if q[0] in v]
    a = lay("RECT", "a", (1, .4, 0), x=-2.4, s=.25); P(a, fx.add(C, a, "shatter"), depart=0, taille=120); b = lay("ELLIPSE", "b", (0, .5, 1), y=-.5, s=.1); cles(b, "location", (0, (-1, -.8, 0)), (30, (1, -.8, 0))); P(b, fx.add(C, b, "particles"), debit=40, turb=40, taille=40)
    c = lay("TEXT", "c", (1, 1, 1), x=1.6, y=-.8, s=.4); P(c, fx.add(C, c, "choke"), quantite=-8); d = lay("RECT", "d", (.3, 1, .3), x=2.4, y=.6, s=.15); P(d, fx.add(C, d, "bezier"), hgy=-80, bgy=80)
    t = np.arange(88200) / 44100; w = wave.open(D + "/s.wav", "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes((np.sin(t * 2 * np.pi * (200 + 900 * t)) * 26000).astype("<i2").tobytes()); w.close()
    from bl_ext.user_default.nemo_kit import footage, sound
    x = footage.add_sound(C, D + "/s.wav"); sound.settle(sc); e = lay("RECT", "e", s=.2, y=.8); P(e, fx.add(C, e, "spectrum"), ax=-600, bx=0); g = lay("RECT", "g", s=.2, y=.8); P(g, fx.add(C, g, "scope"), ax=100, bx=700); print("SON", e.get("fx1_carte"), g.get("fx1_carte"))
@essai
def effets_nemo():      # la 0.8.2 : formes, texte, et un effet animé par son réglage
    def P(o, k, **v): i = fx.add(C, o, k); [fx.set_param(o, i, q, v[q[0]]) for q in fx.FX[k][3] if q[0] in v]; return i
    for n, K in enumerate(("inner", "relief", "photo", "balance", "lens", "haze", "ondes", "caustic", "reseau")): P(lay("ELLIPSE" if n % 2 else "RECT", f"n{n}", (1, .4, 0), x=-3 + n * .75, s=.12), K)
    t = lay("TEXT", "t", (1, 1, 1), y=.9, s=.5); P(t, "relief"); P(lay("RECT", "m", (.2, .8, .5), y=-1, s=.2), "maille", points=(0, 0, 60, -60, -30, 0, 0, 40) * 4); i = P(t, "haze"); cles_id(t, fx.prop(i, "quantite"), (0, 0.0), (30, 20.0))
@essai
def reglage_nemo():
    lay("RECT", "a", (1, .4, 0), s=.3); q = lay("ADJUST", "e"); I = [fx.add(C, q, k) for k in ("photo", "balance", "lens", "haze", "minmax", "ondes", "caustic", "aqua")]; cles_id(q, fx.prop(I[2], "force"), (0, -60.0), (30, 60.0))
@essai
def effets_085():      # la 0.8.5 : formes, texte et image, une clé sur un réglage
    from bl_ext.user_default.nemo_kit import footage
    def P(o, k, **v): i = fx.add(C, o, k); [fx.set_param(o, i, q, v[q[0]]) for q in fx.FX[k][3] if q[0] in v]; return i
    for n, k in enumerate(("mixer", "palette", "trame", "tramage", "ascii", "crt", "glitch", "ripple", "boil", "cells", "speed", "stars", "fluide", "brule")): P(lay("ELLIPSE" if n % 2 else "RECT", f"n{n}", (1, .4, 0), x=-2.7 + n % 7 * .9, y=1 - n // 7 * .8, s=.14), k, **({"fin": 45} if k == "brule" else {}))
    t = lay("TEXT", "t", (1, 1, 1), y=-.9, x=-1.4, s=.5); i = P(t, "boil"); P(t, "fluide"); cles_id(t, fx.prop(i, "quantite"), (0, 0.0), (30, 12.0))
    y, x = np.mgrid[0:90, 0:160]; m = bpy.data.images.new("m", 160, 90); m.pixels.foreach_set(np.dstack([x / 160, y / 90, (x // 20 % 2) * 1., x * 0 + 1.]).astype(np.float32).ravel()); m.filepath_raw = D + "/m.png"; m.file_format = "PNG"; m.save()
    for n, K in enumerate((("rvb", "cannele"), ("etire", "glitch"), ("ascii",))): footage.add_image(C, D + "/m.png"); o = C.object; o.location = (.4 + n * 1.0, -.95, o.location.z); o.scale = (.5, .5, 1); [P(o, k, **({"longueur": 40} if k == "etire" else {})) for k in K]
@essai
def reglage_085():
    lay("RECT", "a", (1, .4, 0), s=.3); q = lay("ADJUST", "e"); I = [fx.add(C, q, k) for k in ("etire", "ripple", "boil", "cannele", "glitch", "rvb", "tramage", "mixer", "vhs", "crt")]; cles_id(q, fx.prop(I[0], "longueur"), (0, 0.0), (30, 60.0))
@essai
def reglage_085b():
    lay("RECT", "a", (1, .4, 0), s=.3); q = lay("ADJUST", "e"); [fx.add(C, q, k) for k in ("palette", "stars", "speed", "trame")]; q = lay("ADJUST", "g"); i = fx.add(C, q, "ascii"); cles_id(q, fx.prop(i, "taille"), (0, 16.0), (30, 40.0))
@essai
def gestes_088():      # la 0.8.8 : le noir enlevé, et la butée d'un os que ses clés dépassent
    from mathutils import Vector
    from bl_ext.user_default.nemo_kit import footage, maille_butee, maille_calque, maille_outil
    for n, k in enumerate(("RECT", "ELLIPSE")): o = lay(k, k, (.6, .1, .05), x=-1.2 + n * .7, s=.15); i = fx.add(C, o, "sansnoir"); cles_id(o, fx.prop(i, "total"), (0, 0.0), (30, 100.0))
    footage.add_image(C, os.environ["AK_TESTS"] + "/maille/cactus.png"); o = C.object; A.maille(do="TRACE"); maille_outil.typed(C, "CHAIN"); C.view_layer.update(); lo, hi = Vector(o.bound_box[0]), Vector(o.bound_box[6])
    for y in (.05, .5, .9): maille_outil.add(C, o, Vector(((lo.x + hi.x) / 2, lo.y + (hi.y - lo.y) * y, 0)))
    x = maille_calque.armature(o); p = x.pose.bones[1]; maille_butee.met(x, p); cles(p, "rotation_euler", (0, (0, 0, 0)), (30, (0, 0, 2)))
@essai
def encre_088():      # hachures et craie : un dessin fixe, un dessin qui se retrace, une forme, un texte, une image, un calque d'effets
    from bl_ext.user_default.nemo_kit import footage
    y, x = np.mgrid[0:90, 0:160]; m = bpy.data.images.new("m", 160, 90, alpha=True); m.pixels.foreach_set(np.dstack([x / 160, y / 90, x * 0 + .4, (x > 20) * 1.]).astype(np.float32).ravel()); m.filepath_raw = D + "/decoupe.png"; m.file_format = "PNG"; m.save(); bpy.data.images.remove(m)
    for n, k in enumerate(("croise", "craie")): o = lay("ELLIPSE", k, (.3, .3, .3), x=-1.3 + n * .9, y=.5, s=.25); i = fx.add(C, o, k); o[fx.prop(i, "tenue")] = 3.0 * n; cles_id(o, fx.prop(i, "angle"), (0, 0.0), (30, 90.0))
    o = lay("TEXT", "t", (.1, .1, .1), x=.9, y=.5, s=.6); fx.add(C, o, "craie"); footage.add_image(C, D + "/decoupe.png"); o = C.object; o.location = (-.6, -.6, o.location.z); i = fx.add(C, o, "croise"); o[fx.prop(i, "tenue")] = 2.0
@essai
def pluie_090():      # la pluie sur une vitre : sur une image, l'angle et le vent animés ; sur un calque d'effets, l'essuie-glace
    from bl_ext.user_default.nemo_kit import footage
    y, x = np.mgrid[0:90, 0:160]; m = bpy.data.images.new("m", 160, 90); m.pixels.foreach_set(np.dstack([x / 160, y / 90, x * 0 + .4, x * 0 + 1.]).astype(np.float32).ravel()); m.filepath_raw = D + "/m.png"; m.file_format = "PNG"; m.save()
    footage.add_image(C, D + "/m.png"); o = C.object; i = fx.add(C, o, "pluie"); cles_id(o, fx.prop(i, "incline"), (0, 90.0), (30, 30.0)); cles_id(o, fx.prop(i, "vent"), (0, 0.0), (30, 120.0))
@essai
def pluie_reglage_090():
    lay("RECT", "a", (.4, .4, .4), s=.3); q = lay("ADJUST", "e"); i = fx.add(C, q, "pluie"); q[fx.prop(i, "essuie")] = 40.0; cles_id(q, fx.prop(i, "buee"), (0, 0.0), (30, 80.0))
@essai
def feu_090():      # deux feux calculés : au bord d'un texte, et sur un calque qui bouge, le feu derrière lui ; leurs images voyagent avec le projet
    from bl_ext.user_default.nemo_kit import fx_feu_pose
    sc.frame_end = 30; o = lay("TEXT", "t", (.2, .8, 1), x=-1, s=.6); o.data.body = "Feu"; q = lay("RECT", "a", (.4, .4, .4), x=.7, y=-.4, s=.12); cles(q, "location", (0, (.4, -.4, 0)), (30, (1.2, -.4, 0)))
    for n, z in enumerate((o, q)): i = fx.add(C, z, "feu"); z[fx.prop(i, "finesse")] = 0.0; z[fx.prop(i, "avance")] = .4; z[fx.prop(i, "couche")] = float(n); cles_id(z, fx.prop(i, "eclat"), (0, 60.0), (30, 130.0)); fx.rebuild(z); fx_feu_pose.calcule(z, i)
@essai
def fractales_plates():      # Mandelbrot en zoom profond, Julia qui se promène, Newton, Lyapounov, cercles, flocon : clés sur le zoom, les étapes et la coupe
    sc.frame_end = 30
    for n, (k, c, a, b, v) in enumerate((("fractale", "zoom", 3.0, 15.0, dict(lieu=2)), ("fractale", "danse", 0.0, 200.0, dict(julia=1, couleurs=1)), ("newton", "nx", 0.0, 3.0, dict(relief=1)), ("lyapunov", "zoom", -1.0, 1.0, {}), ("apollon", "coupe", 0.0, 90.0, {}), ("fracgeo", "etapes", 1.0, 5.0, dict(figure=6)))):
        o = lay("TEXT" if n == 1 else "RECT", f"f{n}", (.7, .4, .1), x=-1.6 + n % 3 * 1.6, y=.5 - n // 3, s=.25); i = fx.add(C, o, k)
        for q, w in v.items(): o[fx.prop(i, q)] = w
        cles_id(o, fx.prop(i, c), (0, a), (30, b)); fx.rebuild(o)
@essai
def fractales_volume():      # un volume qui tourne, et un bruit qui boucle mélangé à son calque
    sc.frame_end = 30
    for n, (k, c, a, b, v) in enumerate((("frac3d", "tourne", 0.0, 90.0, dict(finesse=0)), ("bruit", "evolution", 0.0, 90.0, dict(melange=4, vitesse=100.0, boucle=1.0)))):
        o = lay("RECT", f"f{n}", (.7, .4, .1), x=-.9 + n * 1.8, s=.35); i = fx.add(C, o, k)
        for q, w in v.items(): o[fx.prop(i, q)] = w
        cles_id(o, fx.prop(i, c), (0, a), (30, b)); fx.rebuild(o)
@essai
def encre_reglage_088():
    lay("RECT", "a", (.4, .4, .4), s=.3); q = lay("ADJUST", "e"); i = fx.add(C, q, "craie"); q[fx.prop(i, "tenue")] = 4.0; fx.add(C, q, "croise"); cles_id(q, fx.prop(i, "contraste"), (0, 0.0), (30, 80.0))
def effets_090(PART):      # les vingt-cinq effets de la 0.9 sur des formes, un texte et une image découpée, avec des clés sur ce qui les anime
    from bl_ext.user_default.nemo_kit import footage, fx_table_090 as T
    y, x = np.mgrid[0:90, 0:160]; m = bpy.data.images.new("m", 160, 90, alpha=True); m.pixels.foreach_set(np.dstack([x / 160, y / 90, x * 0 + .4, ((x - 80) ** 2 + (y - 45) ** 2 < 1600) * 1.]).astype(np.float32).ravel()); m.filepath_raw = D + "/rond.png"; m.file_format = "PNG"; m.save(); bpy.data.images.remove(m)
    K = [k for k in T.FX if "F" in T.FX[k][2]][PART::4]; J = [k for k in T.FX if "I" in T.FX[k][2]][PART::4]
    for n, k in enumerate(K): o = lay("TEXT" if n % 3 == 1 else "ELLIPSE", k, (.7, .4, .1), x=-1.7 + n % 4 * 1.1, y=.8 - n // 4 * .7, s=.15); i = fx.add(C, o, k); q = next(q for q in fx.FX[k][3] if q[2] == "nombre" and (k, q[0]) not in fx.CHOICE); cles_id(o, fx.prop(i, q[0]), (0, float(q[3]) * .4), (30, float(q[3])))
    for n, k in enumerate(J): bpy.ops.object.select_all(action="DESELECT"); footage.add_image(C, D + "/rond.png"); o = C.object; o.scale = (.5,) * 3; o.location = (-2 + n % 5, .9 - n // 5 * .8, o.location.z); i = fx.add(C, o, k); q = next(q for q in fx.FX[k][3] if q[2] == "nombre" and (k, q[0]) not in fx.CHOICE); cles_id(o, fx.prop(i, q[0]), (0, float(q[3]) * .4), (30, float(q[3])))
def reglage_090(PART):
    from bl_ext.user_default.nemo_kit import fx_table_090 as T
    lay("RECT", "a", (1, .4, 0), s=.3); lay("TEXT", "t", (.1, .6, .9), x=-1, s=.4)
    for k in [k for k in T.FX if "A" in T.FX[k][2]][PART::4]: q = lay("ADJUST", k); fx.add(C, q, k)
for n_ in range(4): cas[f"effets_090_{n_}"], cas[f"reglage_090_{n_}"] = lambda n_=n_: effets_090(n_), lambda n_=n_: reglage_090(n_)
@essai
def decalage_09():      # une vidéo lue à plusieurs moments
    import subprocess
    from bl_ext.user_default.nemo_kit import footage
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=480x270:r=25:d=2", "-pix_fmt", "yuv420p", D + "/v.mp4"], check=True); footage.add_image(C, D + "/v.mp4"); fx.add(C, C.object, "shift")
@essai
def cycle_10():      # dessins liés, aller-retour et calque de couleur
    from bl_ext.user_default.nemo_kit import bucket, couleur, paint, repetes, tween
    o = paint.new_layer(C, "Dessin"); L = o.data.layers[0]; [L.frames.remove(f) for f in [q.frame_number for q in L.frames]]; t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    for k, x, y in ((0, -1, -.3), (8, 0, .4), (16, 1, -.3)):
        dr = L.frames.new(k).drawing; dr.add_strokes([40]); q = dr.strokes[0]; q.cyclic = True; q.material_index = 0
        for p, a in zip(q.points, t): p.position, p.radius, p.opacity = (x + .35 * np.cos(a), y + .3 * np.sin(a), 0), .03, 1
        dr.tag_positions_changed()
    tween.apply([(o, 0, 8), (o, 8, 16)], {}); repetes.back(o, 0, 16, True); sc.ak_pot.apart = True; sc.frame_set(0); r = bucket.pour(C, o, (-1, -.3)); couleur.check(C, o, None); print("NOTE", r)
@essai
def tremble_11():      # le trait qui tremble et sa couleur
    from bl_ext.user_default.nemo_kit import tremble
    cycle_10(); o = C.scene.objects["Dessin"]; tremble.put(o); o["ak_tremble_force"] = 9.0; o.update_tag()
@essai
def bouches_12():      # une suite de bouches posée d'après une voix : des images clés ordinaires
    import numpy as np
    from bl_ext.user_default.nemo_kit import anim2d, bouches, paint, planche
    o = paint.new_layer(C, "Bouches"); [o.data.layers[0].frames.remove(q) for q in [q.frame_number for q in o.data.layers[0].frames]]
    for i, h in enumerate((.02, .5, 1)):
        dr = o.data.layers[0].frames.new(i).drawing; dr.add_strokes([24]); dr.strokes[0].cyclic = True
        for k, p in enumerate(dr.strokes[0].points): p.position, p.radius, p.opacity = (np.cos(k / 12 * np.pi), np.sin(k / 12 * np.pi) * h, 0), .04, 1
    for r, c in zip(("CLOSED", "SMALL", "WIDE"), planche.cards(o)): bouches.choose(o, r, c, r)
    bouches.lay(o, [(f, r) for f, r in zip(range(0, 40, 4), ("CLOSED", "WIDE", "SMALL") * 4)], 0, 39)
@essai
def calque_effets(): lay("RECT", "a", (1, .4, 0), s=.3); q = lay("ADJUST", "e"); fx.add(C, q, "blur"); fx.add(C, q, "vignette"); q.ak_entree, q.ak_sortie, q.ak_duree = 10, 20, True
@essai
def expression(): o = lay("RECT", "a", (1, 0, 0), s=.3); print("EXPR", expr_commandes.put(o, "location", "[thisComp.width/2 + time*100, thisComp.height/2]"), expr_commandes.put(o, units.ROT, "wiggle(3, 40)"))
@essai
def texte(): lay("TEXT", "t", s=.8)
@essai
def texte_source(): o = lay("TEXT", "t", s=.8); source_text.key(o, 0, "UN"); source_text.key(o, 12, "DEUX"); source_text.key(o, 30, "TROIS")
@essai
def texte_compteur(): o = lay("TEXT", "t", s=.8); print("EXPR", expr_commandes.put(o, exprs.TEXT, 'Math.round(time * 60) + " €"'))
@essai
def texte_volume(): o = lay("TEXT", "t", (1, .4, 0), s=.6); o.data.shear = .4; o.data.extrude = .1; fx.add(C, o, "shadow"); source_text.key(o, 0, "UN"); source_text.key(o, 12, "Deux\nlignes"); source_text.key(o, 30, "TROIS")
@essai
def texte_cles_lettres(): o = lay("TEXT", "t", s=.8); LET(o); source_text.key(o, 0, "UN"); source_text.key(o, 12, "DEUX"); source_text.key(o, 30, "TROIS")
@essai
def texte_styles():
    from bl_ext.user_default.nemo_kit import lettres
    for n, (y, F) in enumerate(((.45, None), (-.45, bpy.data.fonts.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts", "DejaVuSansMono.woff2"), check_existing=True)))):
        o = lay("TEXT", f"t{n}", y=y, s=.8); source_text.key(o, 0, "UN DEUX"); source_text.key(o, 12, "Trois mots ici"); source_text.key(o, 30, "Fin"); sc.frame_set(0); C.view_layer.update()
        lettres.dress(o, (0, 1), color=(1, .1, .1), size=150); lettres.dress(o, (3,), color=(.1, 1, .2), face=F or 0); fx.rebuild(o); C.view_layer.update(); sc.frame_set(12); C.view_layer.update(); lettres.dress(o, (0, 5), color=(.2, .4, 1), size=70); fx.rebuild(o); C.view_layer.update()
@essai
def police_variable():      # la graisse du calque animée, une vague lettre par lettre, et un texte source à clés
    from bl_ext.user_default.nemo_kit import axes, text_prets
    F = bpy.data.fonts.load(os.path.join(os.environ["AK_TESTS"], "police_variable.ttf"))
    for y, mots in ((.8, "TOI ITO"), (-.6, "OTITO")):
        o = lay("TEXT", mots, (1, .8, .3), y=y, s=.7); o.data.body, o.data.font = mots, F; axes.regle(o, ["wght", "wdth"]); fx.rebuild(o); cles_id(o, "ak_axe_wdth", (0, 60.0), (30, 180.0))
        if y > 0: text_prets.animate(C, o, "WEIGHT")
        else: source_text.key(o, 0, "TOI"); source_text.key(o, 12, "OTI TI"); source_text.key(o, 30, "I")
@essai
def lettres_3d():
    from bl_ext.user_default.nemo_kit import text_prets
    for y, t, V in ((.9, "Bascule", {"t_rx": 50, "t_ry": 70, "t_z": 500}), (0, "Flou", {"t_flou": 25}), (-.9, "Hasard", {"t_hasard": 100})):
        o = lay("TEXT", t, s=.6, y=y); o.data.body = t; i = fx.add(C, o, "texte"); text_prets.set_use(o, i, V)
        for k, v in V.items(): o[fx.prop(i, k)] = float(v)
        fx.rebuild(o); cles_id(o, fx.prop(i, "t_debut"), (0, 0.0), (30, 60.0))
@essai
def lettres_etirees():      # des lettres étirées d'un seul côté, avec leur traînée, un curseur, un dégradé granuleux
    from bl_ext.user_default.nemo_kit import text_prets
    for y, t, V in ((.9, "Large", {"t_ex": 160, "t_ey": 60}), (0, "File", {"t_tire": 220})):
        o = lay("TEXT", t, s=.6, y=y); o.data.body = t; i = fx.add(C, o, "texte"); text_prets.set_use(o, i, V)
        for k, v in V.items(): o[fx.prop(i, k)] = float(v)
        fx.rebuild(o); cles_id(o, fx.prop(i, "t_debut"), (0, 0.0), (30, 60.0))
    o = lay("TEXT", "Tape", s=.6, y=-.9); o.data.body = "Tape"; T.pick(C, [o]); text_prets.animate(C, o, "CARET")
    o = lay("RECT", "g", (1, 0, 0), x=1.4, s=.15); i = fx.add(C, o, "degrade"); o[fx.prop(i, "gforce")] = 100.0; fx.rebuild(o)
@essai
def media_lu():        # une image et une vidéo fondues dans du noir, corrigées, sous des effets qui les relisent
    import subprocess
    from bl_ext.user_default.nemo_kit import footage, media_lu as M
    for n, (f, x, a, e) in enumerate((("m.png", -.8, "NOIR", "blur"), ("m.mov", .8, "INVERSE", "shift"))):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=240x135:r=25:d=2,format=argb,geq=r='r(X,Y)*X/W':g='g(X,Y)*X/W':b='b(X,Y)*X/W':a='255*X/W'", *(("-frames:v", "1") if n == 0 else ("-c:v", "qtrle")), D + "/" + f], check=True)
        footage.add_image(C, D + "/" + f); o = C.object; o.location.x = x; o.scale = (2.5, 2.5, 1); M.regle(M.media(o), "sRGB", a); fx.add(C, o, e); fx.rebuild(o)
@essai
def texte_lettres(): o = lay("TEXT", "t", s=.8); print("LETTRES", LET(o))
@essai
def fusion(): lay("SOLID", "f", (.2, .4, .8)); [setattr(lay("ELLIPSE", "e" + m, (1, .5, .1), x=x, s=.25).active_material, "ak_mode", m) for m, x in (("MULTIPLY", -1.2), ("SCREEN", 0), ("ADD", 1.2))]
@essai
def rang(): lay("RECT", "a", (1, 0, 0), s=.3); b = lay("RECT", "b", (0, 1, 0), s=.2); tri(); index.key(b, 0, 1); index.key(b, 20, 2)
@essai
def trainee(): o = lay("RECT", "a", (1, 0, 0), s=.2); cles(o, "location", (0, (-1, 0, 0)), (30, (1, .3, 0))); fx.add(C, o, "echo")
@essai
def flou_mouvement(): o = lay("RECT", "a", (1, 0, 0), s=.2); cles(o, "location", (0, (-1.5, 0, 0)), (30, (1.5, 0, 0))); o.ak_flou = True; sc.render.use_motion_blur = True
def _deux():
    from bl_ext.user_default.nemo_kit import comp, comp_layer as cl
    A = C.scene; B = bpy.data.scenes.new("Posee"); comp.setup(B, 240, 140, 25, 2, (0, 0, 0), "2D", 1); C.window.scene = B
    a = lay("RECT", "pa", (1, .3, 0), y=.2, s=.12); cles(a, "location", (1, (-.8, .2, 0)), (30, (.8, .2, 0))); b = lay("ELLIPSE", "pb", (0, .5, 1), x=.6, y=-.5, s=.18); layers.sync_stack(B); C.window.scene = A; return A, B, cl
@essai
def compo_posee(): lay("SOLID", "f", (.1, .15, .3)); A, B, cl = _deux(); k = cl.place(C, B, frame=1); k.scale = (.6, .6, 1); q = cl.place(C, B, frame=9); q.location.x, q.rotation_euler.z = .7, .5; cl.settle(A)
@essai
def compo_reglee(): lay("SOLID", "f", (.1, .15, .3)); A, B, cl = _deux(); k = cl.place(C, B, frame=1); T.ensure_opacity(k); k["ak_opacite"] = 50.0; k.update_tag(); C.scene.frame_set(1); T.pick(C, [k]); A_ = bpy.ops.nemo_kit.time(do="REVERSE"); cl.settle(A)
@essai
def compo_niveaux(): A, B, cl = _deux(); from bl_ext.user_default.nemo_kit import comp; M = bpy.data.scenes.new("Milieu"); comp.setup(M, 300, 170, 25, 2, (0, 0, 0), "2D", 1); C.window.scene = M; cl.place(C, B, frame=4); C.window.scene = A; k = cl.place(C, M, frame=3); k.scale = (.8, .8, 1); cl.settle(A)
@essai
def compo_exposee():      # réglages exposés : un texte, une couleur et une place animés sur l'exemplaire, plus tard que l'original
    from bl_ext.user_default.nemo_kit import expose as ex, expose_habit as eh
    lay("SOLID", "f", (.1, .15, .3)); A, B, cl = _deux(); C.window.scene = B; t = lay("TEXT", "titre", (1, 1, 0), s=.5); r = next(o for o in B.objects if o.type in {"MESH", "CURVE"} and ex.raw(o, ex.COL)); C.window.scene = A; T.prepare_opacity(r)
    for o, p, i in ((t, ex.TXT, None), (r, ex.COL, None), (t, "location", 1), (r, ex.OPA, None)): print("EXPOSE", ex.add(B, [(o, p, i)])[1])
    k = cl.place(C, B, frame=1); q = cl.place(C, B, frame=9); q.location.x = .6; cl.settle(A); q["ak_rg1"] = "Autre"; k["ak_rg4"] = 40.0
    for f, c, y in ((1, (1, 0, 0, 1), 20.0), (30, (0, .3, 1, 1), 120.0)): q["ak_rg2"] = c; q["ak_rg3"] = y; q.keyframe_insert('["ak_rg2"]', frame=f); q.keyframe_insert('["ak_rg3"]', frame=f)
    cl.settle(A); print("HABITS", [len(eh.worn(m)["e"]) for m in cl.every(cl.scan(A, q)) if eh.worn(m)])
@essai
def petits_manques():      # écart, exposant, petites majuscules et retraits ; un tableau lu dans une expression ; une vidéo échangée sur un exemplaire
    import subprocess
    from bl_ext.user_default.nemo_kit import expose as ex, expose_habit as eh, footage
    a = lay("TEXT", "fin", y=.52, s=.12); a.data.body = "12 m2 AVA\nUn alinea"; C.view_layer.update(); T.pick(C, [a]); print("FIN", A.letters_fine(do="SUP", first=5, last=5), A.letters_fine(do="CAPS", first=11, last=19), A.letters_gap(first=7, gap=-200), A.paragraph(first=60, left=20, right=0, before=40))
    with open(D + "/prix.csv", "w") as f: f.write("Nom,Prix\nThe,3\nCafe,12\n")
    print("TABLEAU", A.import_footage(filepath=D + "/prix.csv")); b = lay("TEXT", "prix", y=-.08, s=.12); print("EXPR", expr_commandes.put(b, exprs.TEXT, 'footage("prix.csv").sourceData[time < .5 ? 0 : 1].Nom + " " + footage("prix.csv").dataValue([1, 1])'))
    for n, c in (("un", "testsrc=s=160x90:r=25:d=2"), ("deux", "testsrc2=s=160x90:r=50:d=2")): subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", c, "-c:v", "mjpeg", "-q:v", "2", D + f"/{n}.mov"], check=True)
    P, B, cl = _deux(); C.window.scene = B; sc.frame_set(1); footage.add_image(C, D + "/un.mov"); m = C.object; layers.sync_stack(B); e, non = ex.add(B, [(m, "IMG", None)]); print("EXPOSE", non); C.window.scene = P; k, q = cl.place(C, B, frame=1), cl.place(C, B, frame=1); k.location.x, k.location.y, q.location.x, q.location.y = -.8, -.6, .8, -.6; k.scale = q.scale = (.6, .6, 1); cl.settle(P)
    i, _ = footage.load(D + "/deux.mov", False); eh.give(q, e, i); C.view_layer.update(); cl.settle(P)
@essai
def compo_attributs():      # précomposer en laissant les attributs ici : effets, cache, clés, et une suite d'images ralentie
    from bl_ext.user_default.nemo_kit import mattes
    sc.frame_set(1); bpy.ops.nemo_kit.import_footage(directory=OUT + "/src/seq/", files=[{"name": "s_%04d.png" % i} for i in range(10, 20)], sequence=True); v = C.object; bpy.ops.nemo_kit.stretch(k=250); v.scale = (.5, .5, 1); v.location.x = -.8
    o = lay("ELLIPSE", "a", (1, .4, 0), s=.3); cles(o, "location", (0, (-.5, 0, 0)), (30, (1, .3, 0))); [fx.add(C, o, k) for k in ("ramp", "turb", "hue")]; m = lay("RECT", "m", x=.3, s=.35); mattes.give(C, o, m)
    for q, n in ((v, "Suite"), (o, "Rond")): T.pick(C, [q]); print("LAISSE", A.comp(do="NEW", name=n, attributes="LEAVE", fit=n == "Rond"), [s.name for s in bpy.data.scenes])
@essai
def media_repete():       # une suite d'images à une autre cadence, lue trois fois
    s0 = OUT + "/src/seq/"; sc.frame_set(1); bpy.ops.nemo_kit.import_footage(directory=s0, files=[{"name": "s_%04d.png" % i} for i in range(10, 20)], sequence=True)
    bpy.ops.nemo_kit.lecture_media(cadence=20.0, tours=3); print("LU", C.object.ak_sortie)
@essai
def brosses_textures():   # une matière, un motif, des tampons et une mine de crayon : l'image est dans le projet, les nœuds sont ceux de Blender
    import types, numpy as np
    from bl_ext.user_default.nemo_kit import anim2d, bucket, paint, brosses as br, brosse_trait as bt, traits_pose as tp
    o = paint.new_layer(C); C.view_layer.update(); go, home = tp.plane(o, sc); sc.frame_set(1); br.pick("Encre")
    for i, k in enumerate(({"image": "craie"}, {"image": "chevrons"}, {"image": "eponge", "sorte": "DOTS", "image_tourne": 80}, {"image": "mine_tendre"})):
        d = bucket.shown(o.data.layers[0], 1); g = types.SimpleNamespace(P=list(np.c_[np.linspace(30, 290, 60), 26 + 42 * i + 8 * np.sin(np.linspace(0, 6, 60))]), F=[1.0] * 60, H=list(np.arange(60) * .01), r=14 / tp.PX, wide=tp.PX, home=home, kind="BRUSH", closed=False)
        t = br.start(types.SimpleNamespace(color=(1, .5, .1), strength=.9)); t.b = {**bt.DE_BASE, **k}; t.write(d, len(d.strokes), g, True)
    anim2d.touch(o); br.pick(br.PLAIN); print("ENCRE", o.modifiers[paint.MOD].node_group.name)
@essai
def decor():      # une pièce en perspective, un dessin tenu à son mur, l'horizon bougé, les cadres de caméra : rien d'autre que le dessin ne se rend
    from bl_ext.user_default.nemo_kit import anim2d, bucket, guides2d, guides_decor as gd, paint, traits_pose as tp
    o = paint.new_layer(C); C.view_layer.update(); _go, home = tp.plane(o, sc); sc.frame_set(1); sc.ak_perspective.kind = "ROOM"; d = bucket.shown(o.data.layers[0], 1)
    for i, Q in enumerate(([(170, 60), (290, 50), (290, 120), (170, 112), (170, 60)], [(120, 160), (160, 172), (200, 160)])):
        d.add_strokes([len(Q)]); d.set_types(type="POLY", indices=[i]); gd_ = home(np.array(Q, float))
        for p, xy in zip(d.strokes[i].points, gd_): p.position, p.radius, p.opacity = (*xy, 0), .03, 1
        gd.tient(sc, o, d, [i], 1)
    f = sc.ak_flot; vieux = guides2d.prise(f); guides2d.rend(f, vieux); guides2d.move(f, "horizon", 0, 12); guides2d.lache(f, vieux, False); sc.ak_regard.plongee = -12; sc.ak_regard.penche = 8; f.cadre = True; anim2d.touch(o); print("FACES", [a.value for a in d.attributes["ak_face"].data])
def LET(o):
    from bl_ext.user_default.nemo_kit import text_range as tr
    fx.add(C, o, "texte"); i, k, _o = fx.stack(o)[-1]; q = fx.prop(i, "t_debut"); cles_id(o, q, (0, 0.0), (30, 100.0)); return k
R = {}; cas = {k: v for k, v in cas.items() if k in os.environ.get("PARTIE", k).split(",")}
for n, f in cas.items():
    try:
        compo(320, 180, (.02, .02, .02)); sc.render.use_motion_blur = False; f(); tri(); exprs.settle()
        im = sc.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"; sc.render.resolution_percentage = 100
        p = f"{D}/{n}.blend"
        for q in F: sc.frame_set(q); sc.render.filepath = f"{D}/{n}_kit_{q}.png"; bpy.ops.render.render(write_still=True)
        bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); R[n] = p
    except Exception: traceback.print_exc(); print("RESULTAT ECHEC", n, "montage")
nu = f"""import bpy
for n in {list(R)!r}:
    bpy.ops.wm.open_mainfile(filepath='{D}/'+n+'.blend', use_scripts=False); s = next(s for s in bpy.data.scenes if s.name == {sc.name!r}); bpy.context.window.scene = s
    for q in {F!r}: s.frame_set(q); s.render.filepath = '{D}/'+n+'_nu_'+str(q)+'.png'; bpy.ops.render.render(write_still=True, scene=s.name)
"""
env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = D + "/vide"; os.makedirs(D + "/vide", exist_ok=True); open(D + "/nu.py", "w").write(nu)
x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", D + "/nu.py"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=240 * 2 * float(os.environ.get("LENT", 1))); open(D + "/nu.log", "w").write(x.stdout + x.stderr)
if "texte_volume" in R:
    n0 = (len(bpy.data.objects), len(bpy.data.node_groups), len(bpy.data.curves)); t0 = __import__("time").time(); bpy.ops.wm.save_as_mainfile(filepath=D + "/x.blend", copy=True); dt = __import__("time").time() - t0
    ok("rien ne reste apres l'enregistrement", n0 == (len(bpy.data.objects), len(bpy.data.node_groups), len(bpy.data.curves)), n0)
    for n in [n for n in ("texte_volume", "texte_cles_lettres", "texte_compteur") if n in R]:
        bpy.ops.wm.open_mainfile(filepath=R[n]); q = bpy.context.scene; o = q.objects["t"]; q.frame_set(12); ok("rouvert avec le kit : " + n, "ak_texte_n" not in o and "AK Sans kit" not in o.modifiers and not [x for x in bpy.data.objects if x.name.startswith("AK Sans kit")] and not [g for g in bpy.data.node_groups if any(i.name == "Numéro" for i in g.interface.items_tree)], (o.data.body, [m.name for m in o.modifiers]))
        q.render.filepath = f"{D}/{n}_re.png"; bpy.ops.render.render(write_still=True)
def lu(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.array(i.pixels[:]).reshape(-1, 4); bpy.data.images.remove(i); return v[:, :3] * v[:, 3:]
for n in R:
    a = [lu(f"{D}/{n}_kit_{q}.png") for q in F]; b = [lu(f"{D}/{n}_nu_{q}.png") for q in F]; e = [round(float(np.abs(u - v).max(1).mean() * 255), 2) for u, v in zip(a, b)]; plat = [float(np.ptp(u)) < .02 for u in a]
    ok(n, max(e) < .5, (e, "image vide aux images", [q for q, z in zip(F, plat) if z]))
for n in R:
    if os.path.exists(f"{D}/{n}_re.png"): e = float(np.abs(lu(f"{D}/{n}_re.png") - lu(f"{D}/{n}_kit_12.png")).max(1).mean() * 255); ok("rouvert avec le kit, meme image : " + n, e < .5, e)
print("FIN")
