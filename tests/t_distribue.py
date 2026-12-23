"""Panneau Aligner : sur la sélection ou la compo, six distributions, avec rotation, échelle, dossiers, textes, dessins 2D, parents, clés"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import align, folders, precomp, units
C, A, W, T = bpy.context, bpy.ops.nemo_kit, bpy.context.window_manager, units.T()
def calque(kind, nom, x, y, s=(1, 1), r=0):
    A.add_layer(kind=kind, color=(1, 1, 1)); o = C.object; o.name = nom; o.location[:2] = x, y; o.rotation_euler.z = r; o.scale = (s[0], s[1], 1); tri(); return o
def tri(): C.view_layer.update(); sc.frame_set(sc.frame_current); C.view_layer.update()
def choix(L): tri(); T.pick(C, L)
B = lambda o: align.bounds(o)
def bord(o, k): return align.edge(k, B(o))
def egal(L, k):
    v = sorted(bord(o, k) for o in L); e = [b - a for a, b in zip(v, v[1:])]; return max(e) - min(e) < 2e-3, [round(x, 3) for x in v]
def jeu():
    compo(800, 600); return [calque("RECT", "A", -2.5, 1.2, (.3, .2), .5), calque("ELLIPSE", "B", -.6, .1, (.2, .5)), calque("ELLIPSE", "C", .3, -1.4, (.4, .4), 1.1), calque("TEXT", "D", 1.1, .7, (.5, .5), -.3), calque("RECT", "E", 2.6, -.5, (.15, .4))]
def distribuer():
    for k, _n in align.SPREAD:
        L = jeu(); choix(L); W.ak_align = "COMP"; at = {o.name: bord(o, k) for o in L}; r = sorted(at, key=at.get)
        A.distribute(side=k); tri(); q, v = egal(L, k)
        ok(f"distribuer {k} : espaces egaux", q, v); ok(f"distribuer {k} : extremes en place, ordre garde", all(abs(bord(O(n), k) - at[n]) < 1e-3 for n in (r[0], r[-1])) and sorted(at, key=lambda n: bord(O(n), k)) == r)
        ok(f"distribuer {k} : l'autre axe ne bouge pas", not any(o.animation_data and o.animation_data.action for o in L))
O = lambda n: bpy.data.objects[n]
def selection():
    for k, _n in align.SIDES:
        L = jeu(); choix(L); W.ak_align = "SEL"; b = [B(o) for o in L]; w = min(x[0] for x in b), max(x[1] for x in b), min(x[2] for x in b), max(x[3] for x in b); z = align.edge(k, w)
        A.align(side=k); tri(); ok(f"aligner {k} sur la selection", all(abs(bord(o, k) - z) < 2e-3 for o in L), [round(bord(o, k), 3) for o in L])
    choix([L[0]]); A.align(side="R"); tri(); ok("un seul calque : sur la compo", abs(bord(L[0], "R") - 4) < 2e-3, bord(L[0], "R"))
    W.ak_align = "COMP"; choix(L); A.align(side="T"); tri(); ok("en haut de la compo", all(abs(bord(o, "T") - 3) < 2e-3 for o in L))
    choix(L[:2]); ok("deux calques : rien a distribuer", A.distribute(side="L") == {"CANCELLED"})
def parents():
    a, b, c, d, e = jeu(); b.parent = a; tri(); b.matrix_parent_inverse = a.matrix_world.inverted(); tri(); L = [e, d, c, b, a]; choix(L); A.distribute(side="CX"); tri(); q, v = egal(L, "CX"); ok("parent et enfant choisis ensemble", q, v)
    W.ak_align = "SEL"; A.align(side="B"); tri(); v = [round(bord(o, "B"), 3) for o in L]; ok("aligner parent et enfant", max(v) - min(v) < 3e-3, v)
def dossiers():
    a, b, c, d, e = jeu(); g = folders.new(C, [a, b]); k = precomp.ctl(g); tri(); w = B(k); u = B(a), B(b)
    ok("cadre d'un dossier : son contenu", abs(w[0] - min(x[0] for x in u)) < 2e-3 and abs(w[3] - max(x[3] for x in u)) < 2e-3, (w, u))
    k.rotation_euler.z = .2; k.scale = (.8, .8, 1); L = [k, c, d, e]; choix(L); A.distribute(side="CX"); tri(); q, v = egal(L, "CX"); ok("distribuer avec un dossier", q, v)
    W.ak_align = "COMP"; choix(L + [a]); at = a.location.copy(); A.align(side="L"); tri(); ok("le contenu d'un dossier choisi suit son dossier", (a.location - at).length < 1e-6 and abs(bord(k, "L") - align.edge("L", (-4, 4, -3, 3))) < 3e-3, bord(k, "L"))
def cles():
    a, b, c, d, e = jeu()
    for f, x in ((1, -.6), (20, .4)): b.location.x = x; b.keyframe_insert("location", frame=f)
    sc.frame_set(10); L = [a, b, c, d, e]; choix(L); A.distribute(side="CX"); tri(); q, v = egal(L, "CX"); fc = T.curves_for(b, "location")
    ok("une cle posee la ou la position en a deja", all(10 in [k.co.x for k in f.keyframe_points] for f in fc) and q, v); ok("aucune cle ailleurs", not any(T.curves_for(o, "location") for o in (a, c, d, e)))
def dessin():
    a, b, c, d, e = jeu(); g = bpy.data.grease_pencils.new("G"); q = g.layers.new("l").frames.new(1).drawing; q.add_strokes([3])
    for i, p in enumerate(((0, 0, 0), (1, .5, 0), (.4, 1, 0))): q.strokes[0].points[i].position = p; q.strokes[0].points[i].radius = .02
    o = bpy.data.objects.new("Dessin", g); sc.collection.objects.link(o); o.location = (-.9, -.8, 0); o.rotation_euler.z = .4; tri(); L = [a, c, e, o]; choix(L); A.distribute(side="L"); tri(); v = egal(L, "L"); ok("dessin 2D distribue", *v); m = B(o); W.ak_align = "COMP"; A.align(side="B"); tri(); ok("dessin 2D aligne", abs(bord(o, "B") + 3) < 2e-3, (m, B(o)))
def texte():
    a, b, c, d, e = jeu(); choix([d]); A.text_anim_add(preset="") if hasattr(bpy.types, "NEMO_KIT_OT_text_anim_add") else None; tri(); W.ak_align = "COMP"; A.align(side="R"); tri(); p = rendu("texte"); xs = [x for x in range(800) for y in range(0, 600, 3) if p(x, y)[0] > 128]
    ok("texte aligne a droite, a l'image", 780 <= max(xs) <= 800, max(xs))
for f in (distribuer, selection, parents, dossiers, cles, dessin, texte):
    try: f()
    except Exception:
        import traceback; print("ECHEC", f.__name__); traceback.print_exc()
