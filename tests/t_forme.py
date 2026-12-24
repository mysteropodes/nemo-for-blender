"""Forme réglable : l'effet part de la forme dessinée sans la changer, puis branches, rayons, arrondis et rotation se règlent et s'animent"""
import sys, os, math, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_forme, fx_pile, tools
C, A = bpy.context, bpy.ops.nemo_kit


def forme(genre, w=2.0, h=1.6):
    compo()
    o = tools.new_shape(C, genre)
    tools.write_shape(o.data, genre, w, h)
    for x in C.view_layer.objects: x.select_set(x == o)
    C.view_layer.objects.active = o
    return o


def image(nom, f=1):
    rendu(nom, f)
    i = bpy.data.images.load(sc.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"
    a = np.empty(480 * 270 * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i)
    return a.reshape(270, 480, 4)[..., 0]


def pose(o, **k):
    i = next(n for n, g, _on in fx_pile.stack(o) if g == "forme")
    for q in fx.FX["forme"][3]:
        if q[0] in k: fx.set_param(o, i, q, k[q[0]])
    C.view_layer.update()
    return i


def coins(a):
    """Nombre de pointes : passages du noir au blanc sur un cercle proche du bord"""
    y, x = np.nonzero(a > .5); cx, cy = 239.5, 134.5
    R = np.hypot(x - cx, y - cy).max() * .86
    t = np.linspace(0, 2 * math.pi, 2000, endpoint=False)
    v = a[np.rint(cy + R * np.sin(t)).astype(int), np.rint(cx + R * np.cos(t)).astype(int)] > .5
    v = np.mean([np.roll(v, k) for k in range(-6, 7)], 0) > .5            # un bord en escalier ne compte pas pour deux
    return int((v & ~np.roll(v, 1)).sum())


try:
    for g, sorte in (("STAR", 3), ("POLYGON", 2), ("ELLIPSE", 1), ("RECT", 0)):
        o = forme(g)
        a = image("f_" + g)
        A.fx_add(kind="forme")
        i = pose(o)
        b = image("f_" + g + "_e")
        ok(g + " : la forme ne bouge pas", abs(a - b).mean() < .0006 and a.mean() > .02, f"{abs(a - b).mean():.5f} sur {a.mean():.3f}")
        ok(g + " : reconnue", int(o[fx_pile.prop(i, "genre")]) == sorte, dict(fx_forme.values(o, i)))
    # une étoile à huit branches, puis à trois
    o = forme("STAR", 2.0, 2.0); A.fx_add(kind="forme")
    ok("cinq branches", coins(image("n5")) == 5, coins(image("n5")))
    pose(o, branches=8); ok("huit branches", coins(image("n8")) == 8, coins(image("n8")))
    pose(o, branches=3); ok("trois branches", coins(image("n3")) == 3)
    pose(o, branches=5, creux=90); fort = image("c90").mean(); pose(o, creux=20); ok("rayon intérieur", fort > image("c20").mean() * 2, fort)
    pose(o, creux=45); net = image("r0").mean(); pose(o, rond=100); ok("pointes arrondies", image("r100").mean() > net * 1.05, (net, image("r100").mean()))
    pose(o, rond=0, rot=180); a = image("rot"); pose(o, rot=0); ok("rotation de 180", abs(a[::-1] - image("rot0")).mean() < .01)
    # clés sur les branches
    i = pose(o)
    p = fx_pile.path(i, "branches")
    o[p[2:-2]] = 4.0; o.keyframe_insert(p, frame=1); o[p[2:-2]] = 9.0; o.keyframe_insert(p, frame=21)
    ok("branches animées", (coins(image("k1", 1)), coins(image("k2", 21))) == (4, 9), (coins(image("k1", 1)), coins(image("k2", 21))))
    # au-dessus d'un contour et d'un arrondi
    o = forme("RECT", 2.0, 1.0); A.fx_add(kind="corner"); A.fx_add(kind="forme"); pose(o, largeur=100, hauteur=100)
    a = image("coin"); ok("l'arrondi suit la nouvelle taille", a[134, 239] > .5 and a[134 + 47, 239 + 47] < .1 and a[134, 239 + 47] > .5 and a[134, 239 + 55] < .1)
    # retouchée à la plume : une étoile de la même taille
    o = forme("ELLIPSE"); o.data.splines[0].bezier_points[0].co.x += .5
    ok("tracé retouché : pas reconnu", fx_forme.read(o) is None)
    A.fx_add(kind="forme"); ok("il devient une étoile", int(o[fx_pile.prop(pose(o), "genre")]) == 3)
    # sans effet : les réglages du volet redessinent le tracé
    from bl_ext.user_default.nemo_kit import forme_vive as V
    o = forme("STAR", 2.4, 1.6); o.data.splines[0].bezier_points[0].co.x += 0
    for p in o.data.splines[0].bezier_points: p.co.x += .3; p.handle_left.x += .3; p.handle_right.x += .3
    lieu = [sum(p.co[k] for p in o.data.splines[0].bezier_points) / 10 for k in (0, 1)]
    ok("étoile lue", (o.ak_forme_n, round(o.ak_forme_creux), round(o.ak_forme_rond)) == (5, 45, 0), (o.ak_forme_n, o.ak_forme_creux, o.ak_forme_rond))
    o.ak_forme_n = 6; o.ak_forme_creux = 60; o.ak_forme_rond = 80; o.ak_forme_rondi = 30; o.ak_forme_n = 9
    ok("réglages gardés d'un geste à l'autre", (o.ak_forme_n, round(o.ak_forme_creux, 1), round(o.ak_forme_rond, 1), round(o.ak_forme_rondi, 1)) == (9, 60, 80, 30), (o.ak_forme_n, o.ak_forme_creux, o.ak_forme_rond, o.ak_forme_rondi))
    P = o.data.splines[0].bezier_points
    ok("dix-huit points, au même endroit, sans effet", len(P) == 18 and not fx_pile.stack(o) and all(abs(sum(p.co[k] for p in P) / 18 - lieu[k]) < .002 for k in (0, 1)))
    a = image("vif"); sc.frame_set(1); A.forme_chrono(key="branches")
    ok("le chronomètre pose l'effet sans changer l'image", abs(a - image("vif2")).mean() < .0008 and o.animation_data and len(fx_pile.stack(o)) == 1, abs(a - image("vif2")).mean())
    sc.frame_set(11); o.ak_forme_n = 4; sc.frame_set(1); n1 = o.ak_forme_n; sc.frame_set(11)
    ok("régler plus loin pose une clé", (n1, o.ak_forme_n) == (9, 4), (n1, o.ak_forme_n))
    o = forme("STAR"); o.ak_forme_rond = 60; seul = not fx_pile.stack(o); o.ak_forme_rondi = -80
    ok("un tracé qui se recoupe passe par l'effet", seul and len(fx_pile.stack(o)) == 1 and round(o.ak_forme_rondi) == -80 and round(o.ak_forme_rond) == 60 and image("vrille")[134, 239] > .5)
    import time; o = forme("STAR"); o.ak_forme_n = 100; t = time.perf_counter()
    for k in range(20): o.ak_forme_creux = 40 + k
    t = (time.perf_counter() - t) / 20 * 1000; vite("glisser un réglage", t < 12, f"{t:.1f} ms")
    o = forme("POLYGON"); o.ak_forme_n = 3; ok("un triangle, et retour", o.ak_forme_n == 3 and V.of(o)["genre"] == 2); o.ak_forme_n = 6
    ok("rectangle et ellipse : rien à régler ici", V.of(forme("RECT")) is None and V.of(forme("ELLIPSE")) is None)
    # sortie vectorielle
    from bl_ext.user_default.nemo_kit import export_svg
    o = forme("STAR", 2.0, 2.0); A.fx_add(kind="forme"); pose(o, branches=7)
    f = OUT + "/forme.svg"
    A.svg("EXEC_DEFAULT", True, filepath=f, suite=False, link=False)
    t = open(f).read() if os.path.exists(f) else ""
    ok("export vectoriel : un vrai tracé, pas une image", "<path" in t and "<image" not in t, t[:300])
except Exception:
    traceback.print_exc(); ok("sans erreur", False)
