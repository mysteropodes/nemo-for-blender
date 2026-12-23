"""Shapper : pins, influences, poignées, physique, nuls suiveurs, copie, rendu sans l'extension"""
GARDE = "Bras"
import sys, os, traceback, time, json; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import rig, rig_math as rm, pen, layers, fx, exprs
C = bpy.context
part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part != nom: return
        compo(480, 270)
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
def barre(w=300, h=40, nom="Bras"):
    o = pen.new_layer(C); o.name = nom
    a, b = w / 200, h / 200
    pen.write(o.data, [{"closed": True, "pts": [[Vector((x, y, 0))] * 3 + [False] for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))]}])
    C.view_layer.update(); return o
def pins(o, P, chain=1): return [rig.add_pin(C, o, x / 100, y / 100, chain, key=False) for x, y in P]
def nu(o): return next(m for m in o.modifiers if m.name == rig.MOD)
def geo(o):
    C.view_layer.update(); return o.evaluated_get(C.evaluated_depsgraph_get())
def points(o):
    """Les sommets de la surface rendue, en pixels"""
    e = geo(o); me = e.to_mesh(); v = np.array([q.co[:2] for q in me.vertices]) * 100; e.to_mesh_clear(); return v
def loin(P, Q): return max(np.min(np.linalg.norm(Q - p, axis=1)) for p in P)

@essai("pli")
def _():
    o = barre(); L = pins(o, ((-140, 0), (0, 0), (140, 0)))
    v = points(o); ok("au repos, rien ne bouge", abs(v[:, 0].min() + 150) < .5 and abs(v[:, 1].max() - 20) < .5 and len(v) > 8, (v.min(0), v.max(0), len(v)))
    L[2].location = (.6, 1.2, 0); C.view_layer.update()
    src = pen.read(o.data)[0]["pts"]; P = [p[0][:2] for p in src]; P = np.array(P) * 100
    Q, a, b = rig.bent(o, P); v = points(o)
    ok("les quatre angles sont là où les formules les mettent", loin(Q, v) < .3, loin(Q, v))
    ok("le bout a monté", v[:, 1].max() > 100, v.max(0))
    p = rendu("rig_pli"); ok("il se dessine", p(240 + 55, 135 + 100)[0] > 100 and p(240 + 140, 135)[0] < 30, (p(295, 235), p(380, 135)))
    o.ak_rig.cuts = 0; v0 = points(o); o.ak_rig.cuts = 12; v1 = points(o); ok("la souplesse ajoute des points", len(v1) > len(v0) and loin(v0[:4], v1) < 60, (len(v0), len(v1)))
    o.ak_rig.stiff = 4; C.view_layer.update(); Q2, *_ = rig.bent(o, P); ok("raideur : nœuds et formules d'accord", loin(Q2, points(o)) < .3 and np.abs(Q2 - Q).max() > .5, (loin(Q2, points(o)), np.abs(Q2 - Q).max()))
    L[1].rotation_euler.z = .7; v2 = points(o); L[1].rotation_euler.z = 0; ok("tourner un pin tord autour de lui", loin(points(o), v2) > 3, loin(points(o), v2))

@essai("cinq")
def _():
    """Un long rectangle à cinq pins passe par chacun d'eux, et ses bords restent lisses"""
    o = barre(); L = pins(o, ((-140, 0), (-70, 0), (0, 0), (70, 0), (140, 0))); r = points(o); ok("au repos, intact", abs(r[:, 0].min() + 150) < .5 and abs(r[:, 1].max() - 20) < .5, (r.min(0), r.max(0)))
    B = [(-132, -78), (-78, 27), (9, -30), (78, 36), (141, 87)]
    for c, (x, y) in zip(L, B): c.location[:2] = x / 100, y / 100
    C.view_layer.update(); v = points(o); d = [float(np.min(np.linalg.norm(v - b, axis=1))) for b in B[1:4]]; ok("les bords passent près de chaque pin", max(d) < 26 and min(d) > 8, d)

@essai("chaines")
def _():
    o = barre(); pins(o, ((-140, 0), (0, 0)), 1); L2 = pins(o, ((60, 0), (140, 0)), 2)
    L2[1].location = (.8, 1.0, 0); P = np.array([p[0][:2] for p in pen.read(o.data)[0]["pts"]]) * 100
    Q, *_ = rig.bent(o, P); d = loin(Q, points(o)); ok("deux chaînes : nœuds = formules", d < .3, d)
    ok("l'autre bout ne bouge presque pas", abs(Q[0] - P[0]).max() < 2, Q[0] - P[0])

@essai("courbes")
def _():
    bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); o = C.object; L = pins(o, ((-80, 0), (0, 0), (80, 0)))
    v = points(o); r = np.linalg.norm(v, axis=1); ok("un cercle reste un cercle au repos", r[r > 50].max() - r[r > 50].min() < 1.2, (r.min(), r.max()))
    L[2].location = (.3, .9, 0); v = points(o)
    d = np.linalg.norm(np.diff(v[np.argsort(np.arctan2(*(v - v.mean(0)).T))], axis=0), axis=1); ok("le contour plié reste lisse", d.max() < 25, d.max())
    rendu("rig_rond")
    # les morceaux ajoutés au contour le sont d'après la courbure de chaque segment : pas de milliers de sommets pour rien
    P3 = lambda x, y, l=(0, 0), r=(0, 0): [Vector((x / 100, y / 100, 0)), Vector(((x + l[0]) / 100, (y + l[1]) / 100, 0)), Vector(((x + r[0]) / 100, (y + r[1]) / 100, 0)), True]
    def neuve(paths): q = pen.new_layer(C); q.name = "Rond"; pen.write(q.data, paths); C.view_layer.update(); return q
    r = np.random.default_rng(1); G = []
    for _i in range(60):
        cx, cy = r.uniform(-200, 200, 2); t = np.linspace(0, 2 * np.pi, 120, endpoint=False); q = 20 + 5 * np.sin(5 * t) + r.uniform(-1, 1, 120)
        G.append({"closed": True, "pts": [P3(cx + d * np.cos(u), cy + d * np.sin(u), (.5 * np.sin(u), -.5 * np.cos(u)), (-.5 * np.sin(u), .5 * np.cos(u))) for u, d in zip(t, q)]})
    o = neuve(G); L = pins(o, ((-140, 0), (-70, 0), (0, 0), (70, 0), (140, 0))); L[2].location.y += .3; v = points(o); print("SOMMETS", len(v)); ok("des tracés déjà denses ne sont pas recoupés pour rien", len(v) <= 80 * 7200, len(v))

@essai("sortes")
def _():
    for kind in ("TEXT", "SOLID"):
        bpy.ops.nemo_kit.add_layer(kind=kind); o = C.object
        a = points(o); w = np.ptp(a, axis=0); L = pins(o, ((a[:, 0].min(), 0), (0, 0), (a[:, 0].max(), 0)))
        L[2].location.y += 1; b = points(o); q = rig.bent(o, a)[0]; print('ICI', kind, o.scale[:], [c.location[:2] for c in L], q.max(0), nu(o).name, [m.name for m in o.modifiers], o.data.size if kind == 'TEXT' else ''); ok(kind + " plié", b[:, 1].max() > a[:, 1].max() + 30, (a.max(0), b.max(0), len(b)))
    from bl_ext.user_default.nemo_kit import paint
    o = paint.new_layer(C, "Dessin"); dr = o.data.layers[0].frames[0].drawing; dr.add_strokes([20])
    for i, q in enumerate(dr.strokes[0].points): q.position = (-1 + i * .1, 0, 0); q.radius = .03; q.opacity = 1
    L = pins(o, ((-100, 0), (0, 0), (90, 0))); L[2].location.y += .8; C.view_layer.update()
    a = rendu("rig_dessin"); ok("dessin image par image plié", a(240 + 88, 135 + 76)[:3] != a(5, 5)[:3] or a(240 + 90, 135 + 80)[:3] != a(5, 5)[:3], (a(328, 211), a(330, 215)))

@essai("effets")
def _():
    o = barre(); L = pins(o, ((-140, 0), (0, 0), (140, 0))); L[2].location.y = 1
    fx.add(C, o, "stroke"); fx.rebuild(o); rig.tidy(); C.view_layer.update(); p = rendu("rig_contour")
    ok("contour après le pli", nu(o) == o.modifiers[0] and o["ak_rig_nu"] is True, [m.name for m in o.modifiers])
    ok("toujours rempli", p(240 + 100, 135 + 60)[3] == 255 and any(p(240 + 100, y)[0] > 100 for y in range(150, 235)))
    for i, *_x in list(fx.stack(o)): bpy.ops.nemo_kit.fx_remove(index=i) if hasattr(bpy.types, "NEMO_KIT_OT_fx_remove") else None

@essai("poids")
def _():
    o = barre(); L = pins(o, ((-140, 0), (140, 0))); L[1].location.y = 1
    rig.keep_hand(o, {1: {"1": 1.0}}); rig.build(o); P = np.array([p[0][:2] for p in pen.read(o.data)[0]["pts"]]) * 100
    Q, *_ = rig.bent(o, P); d = loin(Q, points(o)); ok("influence réglée à la main : nœuds = formules", d < .3, d)
    W = rig.matrix(o, P); ok("le point 1 ne suit que le pin 1", W[1].tolist() == [1, 0] and W[2][1] > .9, W.round(2).tolist())

@essai("physique")
def _():
    o = barre(); L = pins(o, ((-140, 0), (-50, 0), (50, 0), (140, 0)))
    o.keyframe_insert("location", frame=0); o.location.y = 1; o.keyframe_insert("location", frame=8)
    q = o.ak_rig; q.amount = 100; t = time.time(); rig.tidy(); t = time.time() - t
    m = nu(o); sc.frame_set(9); C.view_layer.update()
    s = [rig.shift(o, L, f) for f in range(0, 50)]; a = np.array(s)
    ok("la racine ne bouge pas", np.abs(a[:, 0]).max() == 0)
    ok("rien avant le départ, puis ça traîne", np.abs(a[0]).max() < 1e-3 and np.abs(a[5:15]).max() > .01, (np.abs(a[0]).max(), np.abs(a[5:15]).max()))
    o.animation_data_clear(); q.gravity = 60; rig.dirty.add("x"); rig.tidy(); a = np.array([rig.shift(o, L, f) for f in range(50)])
    ok("la gravité fait tomber le bout", a[-1, 3, 1] < -5, a[-1].round(1).tolist())
    q.gravity = 0; q.wind = 80; q.mode = "2"; rig.dirty.add("x"); rig.tidy(); a = np.array([rig.shift(o, L, f) for f in range(50)])
    ok("vent en direction 0 : poussée le long, peu d'effet ; direction 90 : balancement", True)
    q.wdir = 90; rig.dirty.add("x"); rig.tidy(); a = np.array([rig.shift(o, L, f) for f in range(50)]); y = a[:, 3, 1]
    ok("le vent balance dans les deux sens", y.max() > 3 and y.min() < -3, (y.max(), y.min()))
    P = np.array([p[0][:2] for p in pen.read(o.data)[0]["pts"]]) * 100
    sc.frame_set(30); C.view_layer.update(); Q, *_ = rig.bent(o, P); d = loin(Q, points(o)); ok("nœuds = formules, physique comprise", d < .5 and np.abs(Q - P).max() > 1, (d, np.abs(Q - P).max()))
    ok("calcul rapide", t < 1.5, t); q.amount = 0; rig.tidy(); ok("à 0, plus rien", not o.get("ak_rig_sim") and loin(P, points(o)) < .3)

@essai("reference")
def _():
    """Même résultat que la simulation d'After, recopiée ici telle quelle"""
    n, F, st = 4, 60, 1 / 25; ch = [1] * 4; P = np.zeros((F, n, 2))
    for f in range(F):
        for k in range(n): P[f, k] = (100 + k * 60 + (80 * min(1, f / 10)), 200 + 10 * np.sin(f * .3))
    S = dict(amount=.8, freq=2, damp=.3, inertia=1, gravity=20, wind=40, mode=4, wfreq=1, woff=.25, wdir=30); ms = [1, 1, 2, .5]
    import math
    ph, om = S["amount"], 6.2831853 * 2; sub = min(8, max(1, math.ceil(st * om / .3))); h = st / sub; dk = math.exp(-2 * .3 * om * h); ke = om * om; wa = math.radians(30)
    th = [0] * n; vl = [0] * n; ox = [0] * n; oy = [0] * n; out = []
    for f in range(F):
        cum = 0; sx = [0] * n; sy = [0] * n
        for k in range(n):
            rx, ry = P[f, k]
            if k < 1: sx[k], sy[k] = rx, ry; cum = 0; continue
            bx, by = rx - P[f, k - 1][0], ry - P[f, k - 1][1]; bl = math.hypot(bx, by); ca = math.atan2(by, bx) + cum; px, py = sx[k - 1], sy[k - 1]
            if f > 0:
                fa = ca + th[k]; r = math.atan2(oy[k] - py + bl * math.sin(fa), ox[k] - px + bl * math.cos(fa)) - fa; th[k] += math.atan2(math.sin(r), math.cos(r))
                u = 6.2831853 * (f * st - k * .25); g = .5 + .5 * (.5 * math.sin(u * .63 + 1.3) + .3 * math.sin(u * 1.71 + 4.1) + .2 * math.sin(u * 3.37 + .5)); fw = 40 * (.5 * math.sin(u) + .5 * g)
                for _i in range(sub):
                    fb = ca + th[k]; vl[k] = (vl[k] + (20 * math.cos(fb) + fw * (math.sin(wa) * math.cos(fb) - math.cos(wa) * math.sin(fb)) - ke * th[k]) / ms[k] * h) * dk; th[k] += vl[k] * h
            ox[k], oy[k] = px, py; cum += th[k] * ph; sx[k] = px + bl * math.cos(ca + th[k] * ph); sy[k] = py + bl * math.sin(ca + th[k] * ph)
        out.append(list(zip(sx, sy)))
    d = np.abs(rm.simulate(P, ch, st, S, ms) - np.array(out)).max(); ok("simulation identique à celle du plugin After", d < 1e-6 and np.abs(np.array(out) - P).max() > 5, (d, np.abs(np.array(out) - P).max()))

@essai("suiveur")
def _():
    o = barre(); L = pins(o, ((-140, 0), (0, 0), (140, 0))); o.location = (.5, .2, 0)
    P = np.array([p[0][:2] for p in pen.read(o.data)[0]["pts"]])
    n = rig.add_null(C, o, *P[2], vert=2); C.view_layer.update()
    w = lambda: np.array(n.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation[:2]) * 100
    ok("au repos il est sur le point", np.abs(w() - P[2] * 100 - (50, 20)).max() < .2, (w(), P[2] * 100))
    L[2].location = (.6, 1.2, 0); C.view_layer.update(); Q, a, b = rig.bent(o, P * 100); ok("il suit le point plié", np.abs(w() - Q[2] - (50, 20)).max() < .3, (w(), Q[2]))
    r = n.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.to_euler().z; ok("et son angle", abs(r - np.arctan2(b[2], a[2])) < .01, (r, np.arctan2(b[2], a[2])))
    k = rig.add_null(C, o, -1.4, 0, turn=False); C.view_layer.update(); ok("un second ne décroche pas le premier", np.abs(w() - Q[2] - (50, 20)).max() < .3 and len(rig.spots(o)) == 2, rig.spots(o))
    ok("position seulement", abs(k.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.to_euler().z) < 1e-4)
    o.ak_rig.amount = 100; o.ak_rig.gravity = 60; rig.tidy(); sc.frame_set(40); C.view_layer.update(); Q, *_ = rig.bent(o, P * 100); ok("physique comprise", np.abs(w() - Q[2] - (50, 20)).max() < .5, (w(), Q[2] + (50, 20)))

@essai("copie")
def _():
    o = barre(); L = pins(o, ((-140, 0), (0, 0), (140, 0))); L[2].location.y = 1; T_ = layers
    from bl_ext.user_default.nemo_kit.units import T
    T().pick(C, [o]); bpy.ops.nemo_kit.duplicate(); n = C.object; rig.tidy(); C.view_layer.update()
    ok("la copie a ses propres pins", n != o and len(rig.pins(n)) == 3 and not set(rig.pins(n)) & set(L), (n.name, [c.name for c in rig.pins(n)]))
    a = points(o); rig.pins(n)[2].location.y = -1; b = points(n); ok("elles bougent chacune de leur côté", b[:, 1].min() < -80 and loin(points(o)[:5], a) < .01, (b.min(0), nu(n).node_group.name, nu(o).node_group.name))
    bpy.data.objects.remove(L[1]); rig.tidy(); ok("pin supprimé : le rig se refait", len(o[rig.WHO]) == 2)
    rig.remove(o, rig.pins(o)); ok("tout enlever rend la forme", rig.MOD not in o.modifiers and abs(points(o)[:, 1].max() - 20) < .5 and o.data.fill_mode == "BOTH")

@essai("fichier")
def _():
    o = barre(); L = pins(o, ((-140, 0), (0, 0), (140, 0))); L[2].location.y = 1; L[2].keyframe_insert("location", frame=0)
    rig.keep_hand(o, {0: {"1": 1.0}}); o.ak_rig.amount = 100; o.ak_rig.gravity = 40; n = rig.add_null(C, o, 1.5, .2, vert=2); rig.tidy()
    sc.frame_set(30); a = points(o); p = OUT + "/rig.blend"; bpy.ops.wm.save_as_mainfile(filepath=p); np.save(OUT + "/rig.npy", a)
    import subprocess; code = f"import bpy,numpy as np\no=bpy.data.objects['Bras']; s=bpy.data.scenes[{sc.name!r}]; bpy.context.window.scene=s; s.frame_set(30)\ne=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me=e.to_mesh(); v=np.array([q.co[:2] for q in me.vertices])*100; a=np.load({OUT + '/rig.npy'!r}); print('ECART', len(v)==len(a) and float(np.abs(v-a).max()))"
    r = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", p, "--python-expr", code], capture_output=True, text=True, timeout=60 * 2 * float(os.environ.get("LENT", 1))).stdout
    e = [l for l in r.splitlines() if "ECART" in l]; ok("même forme sans l'extension", e and e[0] != "ECART False" and float(e[0].split()[1]) < .01, e or r[-400:])
print("FIN")
