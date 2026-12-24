"""Zone de travail : raccourcir la compo, prélever, extraire. Clés, barres, vidéo, son, marqueurs, dossiers, dessins 2D ; image comparée au pixel"""
import os, sys, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, folders, precomp, remap, sound, units, workarea
C, A, T = bpy.context, bpy.ops.nemo_kit, units.T(); M = os.environ["S"] + "/snd/"; O = lambda n: bpy.data.objects[n]
def tri(): C.view_layer.update(); sc.frame_set(sc.frame_current)
def lay(kind, nom, a=None, b=None, x=0, s=.3):
    A.add_layer(kind=kind, color=(1, .5, 0)); o = C.object; o.name = nom; o.location.x = x; o.scale = (s, s, 1)
    if a is not None: T.give_span(o, sc); T.set_span(o, a, b)
    return o
def bouge(o, *K):
    for f, x in K: o.location.x = x; o.keyframe_insert("location", index=0, frame=f)
def zone(a, b): sc.use_preview_range = True; sc.frame_preview_start, sc.frame_preview_end = a, b
E = lambda o: tuple(T.span_of(o, sc)); X = lambda o, p="location": [round(k.co.x, 2) for k in T.curves_for(o, p)[0].keyframe_points]
def essai(f):
    try: compo(320, 180); sc.use_preview_range = False; sc.timeline_markers.clear(); sc.frame_set(0); T.pick(C, []); f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
def pts(p): return [p(x, y) for x in range(8, 320, 16) for y in range(8, 180, 16)]
def raccourcir():
    from bl_ext.user_default.nemo_kit.footage import add_image, add_sound
    sc.frame_end = 49; add_image(C, M + "clip.mp4"); v = C.object; v.name = "Clip"; v.scale = (.4, .4, 1); v.location.x = -1; add_sound(C, M + "bip.wav"); so = C.object; so.name = "Son"; a = lay("RECT", "A", 5, 40, s=.2); bouge(a, (0, -1.2), (45, 1.2)); b = lay("ELLIPSE", "B", x=1, s=.15); expr_commandes.put(b, "location", "value + [0, time*40]"); sc.timeline_markers.new("m", frame=20); b.ak_visible = False
    tri(); avant = [pts(rendu(f"a{f}", f)) for f in (12, 20, 30)]; z = v["ak_start"], so["ak_start"]; zone(12, 30); n = A.work(do="TRIM"); ok("duree : la zone de travail", (sc.frame_start, sc.frame_end, sc.use_preview_range) == (0, 18, False), (sc.frame_start, sc.frame_end)); ok("cles, barre, marqueur, video, son decales", X(a) == [-12, 33] and E(a) == (-7, 28) and sc.timeline_markers[0].frame == 8 and (v["ak_start"], so["ak_start"]) == (z[0] - 12, z[1] - 12), (X(a), E(a), v["ak_start"], so["ak_start"]))
    apres = [pts(rendu(f"b{f}", f)) for f in (0, 8, 18)]; e = [max(abs(p - q) for x, y in zip(u, w) for p, q in zip(x, y)) for u, w in zip(avant, apres)]; ok("video et cles : memes images", max(e) <= 1 and len({str(q) for q in avant}) == 3, e); ok("l'expression repart du nouveau zero, comme After", abs(exprs.post(b, "location", 10)[1] - exprs.post(b, "location", 0)[1] + .16) < 1e-3, (exprs.post(b, "location", 0), exprs.post(b, "location", 10)))
    st = next(q for q in sc.sequence_editor.strips_all if q.name == so["ak_sid"]); ok("la bande du son suit", round(st.content_start) == z[1] - 12, st.content_start)
def pixels():
    a = lay("RECT", "A", 5, 40, s=.2); bouge(a, (0, -1.2), (45, 1.2)); b = lay("ELLIPSE", "B", x=1, s=.15); b.rotation_euler.z = 0; b.keyframe_insert("rotation_euler", index=2, frame=10); b.scale = (.3, .1, 1); b.rotation_euler.z = 2; b.keyframe_insert("rotation_euler", index=2, frame=30); u = [pts(rendu(f"a{f}", f)) for f in (12, 21, 30)]; zone(12, 30); A.work(do="TRIM"); w = [pts(rendu(f"b{f}", f)) for f in (0, 9, 18)]; ok("raccourcir : memes images au pixel", u == w and len({str(q) for q in u}) == 3)
def calques(): [lay("RECT", n, a, b) for n, a, b in (("Avant", 0, 5), ("Chevauche", 3, 15), ("Dedans", 12, 18), ("Fin", 15, 35), ("Apres", 30, 40), ("Long", 2, 45))]; [o.select_set(False) for o in sc.objects]
def prelever():
    L = calques(); bouge(O("Long"), (2, -1), (45, 1)); zone(10, 20); A.work(do="LIFT"); D = {o.name: E(o) for o in sc.objects if o.type == "CURVE"}; n = next(k for k in D if k.startswith("Long") and k != "Long")
    ok("prelever : le trou reste", D.get("Avant") == (0, 5) and D.get("Chevauche") == (3, 9) and "Dedans" not in D and D.get("Fin") == (21, 35) and D.get("Apres") == (30, 40) and D["Long"] == (2, 9) and D[n] == (21, 45), D); ok("prelever : les cles restent dans les deux moities", X(O("Long")) == [2, 45] == X(O(n)), (X(O("Long")), X(O(n)))); ok("la compo garde sa duree", sc.frame_end == 49)
def extraire():
    calques(); bouge(O("Long"), (2, -1), (45, 1)); u = [pts(rendu(f"x{f}", f)) for f in (4, 9, 21, 32)]; zone(10, 20); A.work(do="EXTRACT"); D = {o.name: E(o) for o in sc.objects if o.type == "CURVE"}; n = next(k for k in D if k.startswith("Long") and k != "Long")
    ok("extraire : la suite avance de 11 images", D.get("Avant") == (0, 5) and D.get("Chevauche") == (3, 9) and "Dedans" not in D and D.get("Fin") == (10, 24) and D.get("Apres") == (19, 29) and D["Long"] == (2, 9) and D[n] == (10, 34), D); ok("extraire : les cles suivent", X(O(n)) == [-9, 34], X(O(n))); w = [pts(rendu(f"y{f}", f)) for f in (4, 9, 10, 21)]; ok("extraire : memes images de part et d'autre", u == w, [a == b for a, b in zip(u, w)])
def choisis():
    a, b = lay("RECT", "A", 0, 40), lay("RECT", "B", 0, 40); zone(10, 20); T.pick(C, [a]); A.work(do="LIFT"); ok("seulement le calque choisi", E(b) == (0, 40) and E(a) == (0, 9) and sum(o.type == "CURVE" for o in sc.objects) == 3); b.hide_select = True; T.pick(C, []); [o.select_set(False) for o in sc.objects]; n = len(sc.objects); A.work(do="LIFT"); ok("un calque verrouille ne bouge pas", E(b) == (0, 40), E(b))
def dossier():
    a, b = lay("RECT", "A", 0, 40, -1), lay("ELLIPSE", "B", 25, 40, 1); bouge(a, (0, -1), (40, 0)); c = folders.new(C, [a, b]); k = precomp.ctl(c); T.give_span(k, sc); T.set_span(k, 0, 40); tri(); u = [pts(rendu(f"d{f}", f)) for f in (5, 21, 30)]; T.pick(C, [k]); zone(10, 20); A.work(do="EXTRACT"); K = [o for o in sc.objects if precomp.is_ctl(o)]
    ok("un dossier se coupe en deux dossiers", sorted(E(o) for o in K) == [(0, 9), (10, 29)], [E(o) for o in K]); w = [pts(rendu(f"e{f}", f)) for f in (5, 10, 19)]; ok("dossier extrait : memes images", u == w, [x == y for x, y in zip(u, w)])
def dessins():
    g = bpy.data.grease_pencils.new("G"); y = g.layers.new("l")
    for f in (0, 10, 25):
        q = y.frames.new(f).drawing; q.add_strokes([2])
    o = bpy.data.objects.new("Dessin", g); sc.collection.objects.link(o); zone(10, 30); A.work(do="TRIM"); ok("les dessins 2D changent d'image aussi", sorted(f.frame_number for f in y.frames) == [-10, 0, 15], [f.frame_number for f in y.frames])
    T.give_span(o, sc); T.set_span(o, 12, 20); T.pick(C, [o]); avant = sorted(f.frame_number for f in y.frames); zone(2, 6); A.work(do="EXTRACT"); ok("extraire avant un calque 2D : ses dessins avancent une fois", sorted(f.frame_number for f in y.frames) == [f - 5 for f in avant], (avant, sorted(f.frame_number for f in y.frames)))
def rien(): lay("RECT", "A"); ok("sans zone de travail : rien", A.work(do="TRIM") == {"CANCELLED"} and sc.frame_end == 49)
def son():
    from bl_ext.user_default.nemo_kit.footage import add_sound
    add_sound(C, M + "bip.wav"); o = C.object; z, r = o["ak_start"], E(o); zone(10, 20); A.work(do="EXTRACT"); L = sorted((q.left_handle, q.right_handle, round(q.content_start)) for q in sc.sequence_editor.strips_all if not q.mute); ok("son extrait : deux bandes bout a bout", len(L) == 2 and L[0][1] == L[1][0] == 10 and L[1][2] == L[0][2] - 11, (L, z, r))
for f in (raccourcir, pixels, prelever, extraire, choisis, dossier, dessins, rien, son): essai(f)
