"""L'effet Particules : naissances, trajectoires, chocs, enfants, modèles, panneau, vitesse"""
import sys, os, time, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import curves, fx, fx_clip, fx_grains_table as table, fx_grains_trace as trace, fx_grains_ui as ui, fx_grains_vie as vie, fx_groupes, fx_groupes_ui, fx_pile, tl_data
C, A = bpy.context, bpy.ops.nemo_kit
part, PX = os.environ.get("PARTIE", ""), 100


def essai(nom):
    def d(f):
        if part and part not in nom:
            return
        try:
            f()
        except Exception:
            traceback.print_exc()
            ok(nom, False, "exception")
    return d


def pose(size=(1920, 1080), **v):
    compo(*size, (0, 0, 0))
    sc.frame_end = 100
    A.add_layer(kind="RECT", color=(1, 1, 1))
    o = C.object
    i = fx.add(C, o, "grains")
    regle(o, i, **{"dessin": 4, "hvie": 0, "htaille": 0, "hrot": 0, "helan": 0, "relief": 0, **v})
    return o, i


def regle(o, i, **v):
    for q in table.PARAMS:
        if q[0] in v:
            o[fx.prop(i, q[0])] = v[q[0]] if q[2] == table.L else tuple(v[q[0]]) if q[2] == table.C else float(v[q[0]])
    fx.rebuild(o)
    C.view_layer.update()


def grains(o, f):
    """Le centre de chaque grain dans la compo, en pixels : (n, 2), y vers le bas"""
    sc.frame_set(f)
    e = o.evaluated_get(C.evaluated_depsgraph_get())
    g = e.evaluated_geometry()
    m = g.mesh
    if m is None or not len(m.polygons):
        return np.zeros((0, 2))
    p = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", p)
    p = p.reshape(-1, 4, 3).mean(1)
    M = np.array(e.matrix_world)
    p = p @ M[:3, :3].T + M[:3, 3]
    h = sc.render.resolution_y / PX
    return np.stack([p[:, 0], -p[:, 1]], 1) * PX


@essai("naissances")
def _():
    o, i = pose(emission=0, debit=50, vie=1, elan=100)
    n = [len(grains(o, f)) for f in (1, 14, 26, 60, 100)]
    ok("naissances : 50 par seconde, une seconde de vie", n[0] <= 2 and abs(n[1] - 26) <= 2 and all(abs(q - 50) <= 2 for q in n[2:]), n)
    regle(o, i, emission=1, nombre=120, vie=2)
    n = [len(grains(o, f)) for f in (1, 30, 49, 53)]
    ok("naissances : une salve naît et meurt d'un coup", n[:3] == [120] * 3 and n[3] == 0, n)
    regle(o, i, periode=1)
    ok("naissances : la salve se répète", [len(grains(o, f)) for f in (10, 30, 60)] == [120, 240, 240], [len(grains(o, f)) for f in (10, 30, 60)])
    regle(o, i, emission=2, debit=50, vie=1)
    ok("naissances : toujours là dès la première image", abs(len(grains(o, 1)) - 50) <= 2, len(grains(o, 1)))
    regle(o, i, emission=0, depart=1, duree=1)
    n = [len(grains(o, f)) for f in (20, 40, 90)]
    ok("naissances : départ et durée", n[0] == 0 and n[1] > 10 and n[2] == 0, n)


@essai("trajectoire")
def _():
    o, i = pose(emission=1, nombre=1, cone=0, elan=600, gravite=500, vie=3)
    a, b = grains(o, 1)[0], grains(o, 26)[0]            # de 0,04 à 1,04 seconde : 600 vers le haut, 270 de chute
    ok("trajectoire : la gravité de l'école", abs((b - a)[0]) < 1 and abs((b - a)[1] - (-600 + 270)) < 2, (b - a).round(1))
    regle(o, i, gravite=0, frein=60)
    c = [abs((grains(o, f)[0] - grains(o, 1)[0])[1]) for f in (26, 51)]
    ok("trajectoire : l'air freine", c[0] < 500 and c[1] - c[0] < c[0] * .6, np.round(c, 1))
    regle(o, i, frein=0, ventx=100, elan=0)
    b = grains(o, 26)[0] - grains(o, 1)[0]
    ok("trajectoire : le vent emporte", abs(b[0] - 100) < 2 and abs(b[1]) < 1, b.round(1))
    regle(o, i, ventx=0, elan=300, nombre=60, cone=120, turb=80)
    a = grains(o, 50)
    for f in range(1, 50, 7): grains(o, f)
    b = grains(o, 50)
    ok("trajectoire : la même image, qu'on y saute ou qu'on y arrive", a.shape == b.shape and np.abs(a - b).max() < .05, np.abs(a - b).max())
    regle(o, i, graine=9)
    ok("trajectoire : un autre hasard, d'autres places", np.abs(grains(o, 50) - b).max() > 20)


@essai("clés")
def _():
    o, i = pose(emission=1, nombre=1, cone=0, elan=0, vie=4)
    p = fx.path(i, "gravite")
    for f, v in ((1, 0), (25, 0), (26, 800)):
        o[fx.prop(i, "gravite")] = float(v); o.keyframe_insert(p, frame=f)
    C.view_layer.update()
    y = [grains(o, f)[0][1] for f in (1, 24, 51)]
    ok("clés : la gravité animée prend un grain déjà en l'air", abs(y[1] - y[0]) < 2 and y[2] - y[0] > 300, np.round(y, 1))
    o, i = pose(emission=0, debit=100, cone=0, elan=0, vie=4, source=0)
    o.location.x = 0; o.keyframe_insert("location", frame=1); x0 = o.location.x
    o.location.x = 8; o.keyframe_insert("location", frame=51)
    C.view_layer.update()
    X = grains(o, 40)[:, 0]
    ok("clés : le calque avance, ses grains restent derrière lui", X.max() - X.min() > 350, (X.min().round(), X.max().round()))


@essai("chocs")
def _():
    o, i = pose(emission=1, nombre=80, cone=60, elan=300, gravite=1200, vie=4, choc=1, sol=0, taille=6)
    y = [grains(o, f)[:, 1].max() for f in (20, 40, 70, 95)]
    bas = max(y)
    ok("chocs : rien ne passe sous le bas de la compo", bas < 545 and bas > 500, np.round(y, 1))
    ok("chocs : on rebondit", grains(o, 45)[:, 1].min() < bas - 40, grains(o, 45)[:, 1].min().round())
    regle(o, i, choc=4)
    ok("chocs : disparaître au contact", len(grains(o, 99)) == 0 and len(grains(o, 5)) == 80, len(grains(o, 99)))
    regle(o, i, choc=4, enfants=2, enb=3, evie=1)
    n = max(len(grains(o, f)) for f in range(25, 60, 3))
    ok("chocs : des enfants au contact", n > 80, n)


@essai("enfants")
def _():
    o, i = pose(emission=1, nombre=20, cone=60, elan=400, vie=1, enfants=1, enb=20, evie=.5)
    n = len(grains(o, 20))
    ok("enfants : une traînée derrière chaque grain", 160 <= n <= 240, n)
    regle(o, i, enfants=3, enb=5)
    n = [len(grains(o, f)) for f in (20, 30, 45)]
    ok("enfants : un éclat à la fin de la vie", n[0] == 20 and 80 <= n[1] <= 100 and n[2] == 0, n)


@essai("sources")
def _():
    for s, (w, h) in ((1, (400, 200)), (2, (400, 400)), (3, (400, 400))):
        o, i = pose(emission=1, nombre=400, source=s, large=w, haut=h, elan=0, vie=4)
        p = grains(o, 10); d = p.max(0) - p.min(0)
        ok(f"sources : {table.LISTS['source'][s]}", abs(d[0] - w) < 40 and abs(d[1] - h) < 40, d.round())
    for s in (4, 5):
        o, i = pose(emission=1, nombre=400, source=s, elan=0, vie=4)
        p = grains(o, 10); d = p.max(0) - p.min(0); w = np.array(o.dimensions[:2]) * PX
        ok(f"sources : {table.LISTS['source'][s]}", np.abs(d - w).max() < 40, (d.round(), w.round()))


@essai("dessins")
def _():
    for d in range(len(table.LISTS["dessin"])):
        o, i = pose((960, 540), emission=1, nombre=1, dessin=d, taille=300, elan=0, vie=4)
        if d == 6:
            A.add_layer(kind="ELLIPSE", color=(1, 0, 0)); x = C.object; x.location.x += 50; regle(o, i, carte=x, taille=40)
        p = rendu(f"dessin_{d}", 40 if d != 2 else 50)
        lit = sum(max(p(x, y)[:3]) > 40 for x in range(280, 680, 10) for y in range(100, 440, 10))
        ok(f"dessins : {table.LISTS['dessin'][d]}", lit >= (3 if d in (3, 5, 6) else 30), lit)


@essai("modèles")
def _():
    for n in table.MODELS:
        compo(960, 540, (.05, .05, .08)); sc.frame_end = 100; sc.frame_set(1)      # une salve part de l'image où l'on est
        A.add_layer(kind="RECT", color=(1, 1, 1)); o = C.object; i = fx.add(C, o, "grains")
        ok(f"modèles : {n}, posé", bpy.ops.nemo_kit.grains_model(i=i, name=n) == {"FINISHED"} and len(grains(o, 30)) > 5, len(grains(o, 30)))


@essai("pile")
def _():
    o, i = pose(emission=2)
    ui.model(o, i, "Feu", sc)
    st = fx_pile.stack(o)
    ok("pile : une trace, des courbes", o.get(trace.key(i)) is not None and o.get(vie.key(i)) is not None)
    feu = vie.read(o, i)
    fx_clip.pick_fx(o, i); d = fx_clip.read_fx(o, i, 1, 25)
    A.add_layer(kind="ELLIPSE", color=(1, 0, 0)); x = C.object
    fx_clip.held["link"] = False; k = fx_clip.paste_fx(C, x, d, 1, 25)[0]
    ok("pile : copié avec ses courbes", np.allclose([q[1] for q in vie.read(x, k)["taille"]], [q[1] for q in feu["taille"]], atol=.02) and x[vie.key(k)] != o[vie.key(i)])
    h = o[trace.key(i)].name
    A.fx_edit(do="REMOVE", i=k)
    ok("pile : supprimé, rien ne reste", trace.key(k) not in x and vie.key(k) not in x)
    ok("pile : l'autre garde sa trace", h in bpy.data.objects and len(grains(o, 30)) > 20)


@essai("plis")
def _():
    o, i = pose(emission=2)
    L = fx_pile.paths(o)
    ok("plis : ce qui ne sert pas se cache", fx.path(i, "rebond") not in L and fx.path(i, "gravite") in L)
    fold = lambda g: fx_groupes.folded(tl_data.plis(o), i, g)
    ok("plis : au départ, Physique est fermé et Émetteur ouvert", fold("phys") and not fold("emet"))
    fx_groupes_ui.fold(o, i, "phys"); fx_groupes_ui.fold(o, i, "emet")
    ok("plis : un clic change chacun", not fold("phys") and fold("emet"))
    fx_groupes_ui.fold(o, i, "phys")
    tl_data.show(o, [fx.path(i, "gravite")])
    ok("plis : un réglage demandé ouvre son groupe", not fold("phys"))
    o[fx.prop(i, "rebond")] = 50.0; o.keyframe_insert(fx.path(i, "rebond"), frame=1)
    ok("plis : un réglage qui a des clés reste visible", fx.path(i, "rebond") in fx_pile.paths(o))


@essai("vitesse")
def _():
    o, i = pose(emission=2, debit=10000, vie=2, elan=300, turb=60, source=1, large=1500, haut=800)
    grains(o, 1); L = []
    for f in range(2, 14):
        t = time.time(); sc.frame_set(f); L.append((time.time() - t) * 1000)
    n = len(grains(o, 14))
    vite("vitesse : 20 000 grains par image", np.median(L) < 60, f"{n} grains, {np.median(L):.0f} ms")
    regle(o, i, debit=1000, choc=1, gravite=600, vie=3); L = []
    for f in range(2, 14):
        t = time.time(); sc.frame_set(f); L.append((time.time() - t) * 1000)
    vite("vitesse : 3 000 grains qui rebondissent", np.median(L) < 120, f"{len(grains(o, 14))} grains, {np.median(L):.0f} ms")
    t = time.time(); fx.rebuild(o); C.view_layer.update()
    vite("vitesse : changer une liste", time.time() - t < 1.5, f"{(time.time() - t) * 1000:.0f} ms")
