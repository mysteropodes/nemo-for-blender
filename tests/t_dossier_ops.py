"""Chaque commande After lancée avec un dossier choisi : aucune erreur, et le résultat attendu. Puis enregistrer, rouvrir, comparer l'image."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
exec(open(os.environ["AK_TESTS"] + "/t_precomp_lot.py").read().split("def place()")[0])
from bl_ext.user_default.nemo_kit import sound, curves, footage, press, units
A = bpy.ops.nemo_kit; M = os.environ["S"] + "/snd/"
def deux():
    compo(); a = lay("RECT", "A", x=-1, y=.3, s=.2); b = lay("ELLIPSE", "B", (1, 0, 0), x=1.4, s=.2); c = folders.new(bpy.context, [a, b]); k = precomp.ctl(c); tri(); T.pick(bpy.context, [k]); return a, b, c, k
def boite(k): m = k.matrix_world; P = [m @ q for q in precomp.box(k)]; return [round(f(getattr(p, i) for p in P), 2) for i in "xy" for f in (min, max)]
def aligner():
    a, b, c, k = deux(); A.align(side="CX"); tri(); q = boite(k); ok("aligner le dossier au centre", abs(q[0] + q[1]) < .03, q); A.align(side="L"); tri(); q = boite(k); ok("a gauche", abs(q[0] + 2.4 * 4) < .1 or q[0] < -2, q)
    k.location = (1, 1, 0); A.arrange(action="CENTER"); ok("centrer", tuple(round(v, 2) for v in k.location[:2]) == (0, 0), tuple(k.location)); A.arrange(action="FIT"); tri(); q = boite(k); w, h = __import__("bl_ext.user_default.nemo_kit.comp", fromlist=["x"]).size_units(sc); ok("adapter a la compo", abs(max((q[1] - q[0]) / w, (q[3] - q[2]) / h) - 1) < .02 or min((q[1] - q[0]) / w, (q[3] - q[2]) / h) > .98, (q, w, h))
def commandes():
    for n, f in (("nudge", lambda: A.nudge(x=5, y=0)), ("3d", lambda: A.layer_3d()), ("mode", lambda: A.set_mode(mode="MULTIPLY") if hasattr(A, "set_mode") else None), ("texte anime", lambda: A.animate_text(style="UP")), ("calque suivant", lambda: A.next_layer(d=1)),
                 ("temps", lambda: A.time(do="REVERSE")), ("remap", lambda: A.time(do="REMAP")), ("dessin de trajectoire", lambda: A.trace()), ("cache dessus", lambda: A.track_matte(do="ABOVE")), ("solide", lambda: A.solid("EXEC_DEFAULT")), ("remplacer", lambda: A.replace("EXEC_DEFAULT", filepath=M + "rouge.png")), ("fx E", lambda: A.reveal_fx()), ("dupliquer", lambda: A.duplicate())):
        a, b, c, k = deux()
        try: r = f()
        except RuntimeError as e: r = str(e).strip().split("\n")[-1]
        except (TypeError, AttributeError) as e: r = "SIGNATURE " + str(e).split("\n")[0]
        tri(); ok("commande " + n, "Traceback" not in str(r) and "Error:" not in str(r) and "SIGNATURE" not in str(r), r)
def temps():
    a, b, c, k = deux(); T.give_span(a, sc); T.set_span(a, 5, 14); T.give_span(b, sc); T.set_span(b, 10, 24)
    for f, x in ((5, -1), (14, 1)): a.location.x = x; a.keyframe_insert("location", index=0, frame=f)
    A.stretch(k=200); r = lambda o: (o.ak_entree, o.ak_sortie); ok("etirer un dossier : sa barre double, son contenu ne change pas", r(a) == (5, 14) and r(b) == (10, 24) and T.span_of(k, sc) == (5, 44), (r(a), r(b), T.span_of(k, sc))); x = [q.co.x for fc in T.curves_for(a, "location", None) for q in fc.keyframe_points]; ok("cles intactes", x == [5, 14], x)
    X = lambda f: (sc.frame_set(f), round(a.evaluated_get(bpy.context.evaluated_depsgraph_get()).location.x, 3), a.hide_render)[1:]; v = [X(f) for f in (5, 23, 24, 25)]; ok("deux fois plus lent", v == [(-1, False), (1, False), (1, False), (1, True)], v)
    A.time(do="REVERSE"); v = [X(f) for f in (44, 26, 24)]; ok("inverser un dossier etire", r(a) == (5, 14) and v == [(-1, False), (1, False), (1, True)], v)
    d = lay("SOLID", "D"); T.pick(bpy.context, [d]); folders.put(sc, [d], None, c, True); T.pick(bpy.context, [d]); A.track_matte(do="ABOVE"); ok("cache = le dossier du dessus", [mattes.target(q) for q in d.ak_mattes] == [c], [mattes.target(q) for q in d.ak_mattes])
def fichier():
    a, b, c, k = deux(); fx.add(bpy.context, k, "turb"); fx.add(bpy.context, k, "shadow"); i = fx.add(bpy.context, a, "curves"); curves.shape(a, i, [(0, 0), (.5, .2), (1, .6)]); m = lay("RECT", "M", s=.6); mattes.give(bpy.context, k, m); e = lay("ELLIPSE", "E", x=1.4, s=.15); mattes.give(bpy.context, b, e, "ALPHA", True); k["ak_opacite"] = 80.0; T.give_span(k, sc); T.set_span(k, 1, 30); k.rotation_euler.z = .2; k.update_tag(); s = footage.add_sound(bpy.context, M + "bip.wav"); sound.settle(sc)
    p = R_("avant", 10); L = [p(x, y)[:3] for x in range(20, 470, 15) for y in range(20, 260, 15)]; bpy.ops.wm.save_as_mainfile(filepath=OUT + "/essai.blend"); bpy.ops.wm.open_mainfile(filepath=OUT + "/essai.blend")
    s = bpy.context.scene; globals()["sc"] = s; import commun; commun.sc = s; p = R_("apres", 10); N = [p(x, y)[:3] for x in range(20, 470, 15) for y in range(20, 260, 15)]; d = max(abs(u - v) for x, y in zip(L, N) for u, v in zip(x, y)); ok("rouvert : meme image", d <= 3 and len(set(L)) > 4, (d, len(set(L)))); sound.settle(s); ok("rouvert : une seule bande son", len(s.sequence_editor.strips_all) == 1)
    n = len(s.objects); q = [folders.settle(s) for _ in range(3)]; ok("rouvert : stable", len(s.objects) == n)
for f in (aligner, commandes, temps, fichier): essai(f)
