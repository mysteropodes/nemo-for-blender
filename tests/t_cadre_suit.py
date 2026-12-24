"""Le cadre de sélection suit le calque au changement d'image, qu'il bouge par ses clés, son parent, plusieurs parents ou une expression.
On compare la vue, au pixel près, à celle d'un calque qu'on vient de choisir à la même image."""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bpy_extras.view3d_utils import location_3d_to_region_2d
from bl_ext.user_default.nemo_kit import cage, exprs, expr_commandes, multiparent as mp
C, D, Q = bpy.context, {}, []; pas = lambda *F: Q.extend(F); att = (rien,) * 3
def lay(k, n, x, y):
    with vue(): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind=k)
    o = C.object; o.name = n; o.location.x, o.location.y = x, y; o.scale = (.25, .25, 1); return o
def cles(o, p="location"): o.keyframe_insert(p, frame=1); o.location.x += 4; o.location.y += 1; o.keyframe_insert(p, frame=30)
def cree():
    for x in [x for x in S().objects if x.type != "CAMERA"]: bpy.data.objects.remove(x)
    S().frame_set(1); cles(lay("RECT", "Clés", -4, 2))
    p, e = lay("NULL", "Père", -4, 0), lay("RECT", "Fils", -4, 0); C.view_layer.update(); e.parent = p; e.matrix_parent_inverse = p.matrix_world.inverted(); cles(p)
    a, m = lay("NULL", "Mère", -4, -2), lay("RECT", "Multiple", -4, -2); C.view_layer.update()
    mp.add(m, p); mp.add(m, a)
    cles(a); D["multi"] = mp.on(m)
    print("EXPR", expr_commandes.put(lay("RECT", "Expression", 0, 2.6), "location", "[200 + time * 300, 90]")); d = lay("ELLIPSE", "Dessous", 0, -3); d.parent = O("Fils")
def pixels(n):
    shot(n)(); i = bpy.data.images.load(OUT + "/" + n + ".png", check_existing=False); w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i)
    g = G("VIEW_3D", "WINDOW"); return a.reshape(h, w, 4)[g.y + 40:g.y + g.height - 60, g.x + 60:g.x + g.width - 60, :3]
def pres(n, a, r=42):
    """Autour du calque choisi : le bord lissé d'un autre calque peut changer d'une image à l'autre, le cadre n'y est pour rien"""
    q = location_3d_to_region_2d(G("VIEW_3D", "WINDOW"), A("VIEW_3D").spaces.active.region_3d, O(n).matrix_world.translation); x, y, r = round(q.x) - 60, round(q.y) - 40, round(T.px(r)); return a[max(0, y - r):y + r, max(0, x - r):x + r]
def ecart(n, a, b): return int((np.abs(pres(n, a) - pres(n, b)).max(2) > .1).sum())
def choisit(*n): return lambda: T.pick(C, [O(q) for q in n])
def va(f): return lambda: S().frame_set(f)
def cas(*n):
    k = "_".join(n)
    pas(va(1), choisit(), rien, choisit(*n), *att, va(25), *att, lambda: D.update({k: pixels(k + "_a")}), choisit(), *att, lambda: D.update({k + "0": pixels(k + "_0")}), choisit(*n), *att, lambda: D.update({k + "1": pixels(k + "_b")}))
    def dit():
        e = lambda a, b: int((np.abs(D[a] - D[b]).max(2) > .1).sum()); ok("le cadre suit : " + ", ".join(n), e(k, k + "1") < 12 and e(k + "0", k + "1") > 100, (e(k, k + "1"), "pixels d'écart, le cadre en fait", e(k + "0", k + "1")))
    pas(dit)
pas(cree, rien, lambda: ok("plusieurs parents montés", D["multi"]), lambda: O("Clés").select_set(False))
def peinte():
    """Deux photos de suite pareilles : sans carte graphique, les calques d'un projet neuf mettent plusieurs secondes à se peindre"""
    a, D["avant"] = D.get("avant"), pixels("attente"); return a is not None and a.shape == D["avant"].shape and not (np.abs(a - D["avant"]).max(2) > .1).any()
pas(va(25), rien, quand(peinte, 2, 60), lambda: print("INFO vue peinte :", peinte()))
for n in (("Clés",), ("Fils",), ("Multiple",), ("Expression",), ("Dessous",), ("Fils", "Expression")): cas(*n)
# lecture, puis arrêt : le cadre est au bon endroit, et rien n'est écrit
def joue():
    with vue(): bpy.ops.screen.animation_play()
def compte(*_a): D["ecrit"] = D.get("ecrit", 0) + 1
def temoin(): D["maj"] = []; bpy.app.handlers.depsgraph_update_post.append(compte); D["ecrit"] = 0; [S().frame_set(f) for f in range(1, 30)]
def lue():
    f = S().frame_current; D["lu"] = pixels("lu"); ok("la lecture a avancé", f != 1, f)
pas(va(1), choisit(), choisit("Fils"), *att, joue, rien, rien, rien, joue, *att, lue, choisit(), *att, lambda: D.update(lu0=pixels("lu_0")), choisit("Fils"), *att, lambda: D.update(lu1=pixels("lu_b")),
    lambda: ok("après la lecture, le cadre est sur le calque", ecart("Fils", D["lu"], D["lu1"]) < 12 and ecart("Fils", D["lu0"], D["lu1"]) > 100, (ecart("Fils", D["lu"], D["lu1"]), "pixels d'écart, le cadre en fait", ecart("Fils", D["lu0"], D["lu1"]))))
pas(lambda: bpy.ops.wm.save_as_mainfile(filepath=OUT + "/suit.blend"), rien, temoin, *att, lambda: ok("suivre n'écrit rien dans le projet", D["ecrit"] == 0 and not bpy.data.is_dirty, (D["ecrit"], bpy.data.is_dirty)), lambda: bpy.app.handlers.depsgraph_update_post.remove(compte))
def cout():
    for i in range(200): o = O("Fils").copy(); S().collection.objects.link(o)
    T.pick(C, [o for o in S().objects if o.type == "MESH"]); C.view_layer.update(); n = len(C.view_layer.objects.selected); H = bpy.app.handlers.frame_change_post
    def temps():
        t = time.perf_counter(); [S().frame_set(f) for f in range(1, 101)]; return (time.perf_counter() - t) * 10
    temps(); L = {True: [], False: []}
    for _ in range(4):
        for avec in (False, True): (cage._moved in H) != avec and (H.append if avec else H.remove)(cage._moved); L[avec].append(temps())
    a, b = min(L[False]), min(L[True]); vite("coût par image, à la main", b - a < 2, f"{n} calques choisis : {a:.2f} ms sans, {b:.2f} ms avec")
def pendant():
    n = 2000; t = time.perf_counter(); [cage._moved() for _ in range(n)]; t = (time.perf_counter() - t) / n * 1e6; ok("coût pendant la lecture", t < 60 and any(w.screen.is_animation_playing for w in C.window_manager.windows), f"{t:.1f} millionièmes de seconde par image")
pas(cout, joue, rien, pendant, joue)
deroule(Q, .18)
