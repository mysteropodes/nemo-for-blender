"""Shapper : influences qui suivent la forme, pinceau, volume, cas difficiles, fichier"""
GARDE = "Perso"
import sys, os, traceback, time, subprocess; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from mathutils import Vector
from bl_ext.user_default.nemo_kit import rig, rig_shape as rs, rig_paint as rp, pen, paint, trace
C = bpy.context
part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part != nom: return
        compo(640, 640)
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
def forme(paths, closed=True, nom="Perso"):
    o = pen.new_layer(C); o.name = nom
    pen.write(o.data, [{"closed": closed, "pts": [[Vector((x / 100, y / 100, 0))] * 3 + [False] for x, y in P]} for P in paths]); C.view_layer.update(); return o
def pins(o, *chains):
    n = max(rig.chains(rig.pins(o)), default=0)
    for i, P in enumerate(chains):
        for x, y in P: rig.add_pin(C, o, x / 100, y / 100, n + i + 1, key=False)
    return rig.pins(o)
def ev(o): C.view_layer.update(); return o.evaluated_get(C.evaluated_depsgraph_get())
def points(o):
    e = ev(o); me = e.to_mesh(); v = np.array([q.co[:2] for q in me.vertices]) * 100; e.to_mesh_clear(); return v
def loin(P, Q): return max(np.min(np.linalg.norm(Q - p, axis=1)) for p in P)
def sommets(o): return np.array([p[0][:2] for q in pen.read(o.data) for p in q["pts"]]) * 100
def pareil(o): return loin(rig.bent(o, sommets(o))[0], points(o))
def fuite(o, Z, own):
    """Part la plus forte d'une autre chaîne sur les points Z"""
    L = rig.pins(o); W = rig.matrix(o, np.array(Z, float), L); return float(1 - W[:, [k for k, c in enumerate(rig.chains(L)) if c == own]].sum(1).min())
J = [(-100, -300), (-10, -300), (-5, 100), (5, 100), (10, -300), (100, -300), (100, 300), (-100, 300)]
JG, JD = [(-50, 180), (-52, -60), (-55, -285)], [(50, 180), (52, -60), (55, -285)]
BC = [(-110, -240), (50, -240), (50, 140), (60, 140), (60, -180), (110, -180), (110, 240), (-110, 240)]
CORPS, BRAS = [(-30, -220), (-30, 0), (-30, 200)], [(85, 200), (85, 10), (85, -165)]

@essai("forme")
def _():
    o = forme([J]); t = time.time(); L = pins(o, JG, JD); t = time.time() - t
    ok("un nouveau rig suit la forme", o.ak_rig.zone == "FORM" and rs.cage(o) is not None and o.ak_rig.vol == 1, t)
    gauche, pli = ([(x, y) for y in range(a, b, 10) for x in (-95, -50, -12)] for a, b in ((-290, 10), (10, 60))); f, h = fuite(o, gauche, 1), fuite(o, pli, 1); o.ak_rig.zone = "LINE"; g = fuite(o, gauche, 1)
    ok("jambes serrées : plus de fuite, un passage doux à l'entrejambe seulement", f < .01 and h < .05 and g > .05, (round(f, 4), round(h, 4), round(g, 4))); ok("Distance : plus de découpe dans le projet", rs.cage(o) is None and not [x for x in bpy.data.objects if x.name.startswith("Forme –")])
    d = [(c.location.x, c.location.y) for c in L]; L[5].location.x += 1.2; L[4].location.x += .6; e = pareil(o); ok("Distance : nœuds = formules", e < .3, e)
    o.ak_rig.zone = "FORM"; e = pareil(o); ok("Suivre la forme : nœuds = formules", e < .3, e)
    v = points(o); r = [min(np.linalg.norm(v - p, axis=1)) for p in ((-100, -300), (-10, -300))]; ok("l'autre jambe ne bouge pas", max(r) < 3, np.round(r, 2).tolist())
    for s in (.5, 4): o.ak_rig.stiff = s; e = pareil(o); ok(f"raideur {s} : nœuds = formules", e < .3, e)
    for s in (0, .5): o.ak_rig.vol = s; e = pareil(o); ok(f"volume {s} : nœuds = formules", e < .3, e)
    o.ak_rig.stiff = 1; o.ak_rig.vol = 1; rendu("inf_jambes")
    o = forme([BC], nom="Corps"); pins(o, CORPS, BRAS); f, h = (fuite(o, [(x, y) for y in range(a, b, 10) for x in (-100, -30, 48)], 1) for a, b in ((-230, 50), (50, 90))); ok("bras le long du corps : le corps reste au corps, un passage doux sous l'aisselle", f < .01 and h < .05, (f, h))

@essai("volume")
def _():
    X = np.linspace(-150, 150, 31); o = forme([[*[(x, -20) for x in X], *[(x, 20) for x in X[::-1]]]]); L = pins(o, [(-130, 0), (0, 0), (130, 0)])
    for a in (90, 140):
        t = np.radians(a); L[2].location = (1.3 * np.cos(t), 1.3 * np.sin(t), 0); R = {}
        for v in (0, 1):
            o.ak_rig.vol = v; C.view_layer.update(); P = rig.bent(o, sommets(o))[0]; n = len(X); w = np.linalg.norm(P[:n] - P[n:][::-1], axis=1); R[v] = w.min() / 40; rendu(f"inf_volume_{a}_{v}")
        ok(f"pli à {a}° : largeur gardée", R[1] > .95 > R[0], {k: round(float(q), 3) for k, q in R.items()})

@essai("cas")
def _():
    def monte(nom, o, *ch, i=-1, d=.8):
        L = pins(o, *ch); L[i].location.y += d; e = pareil(o) if o.type == "CURVE" else 0; v = points(o) if o.type != "GREASEPENCIL" else np.zeros((9, 2)); ok(nom, e < .5 and len(v) > 3 and np.isfinite(v).all(), (e, len(v), rs.cage(o) and len(rs.cage(o).data.vertices))); rendu("inf_" + nom.replace(" ", "_")); return o, L
    o, _L = monte("trou", forme([[(-150, -150), (150, -150), (150, 150), (-150, 150)], [(-30, -90), (110, -90), (110, 90), (-30, 90)]]), [(-90, -130), (-90, 130)], [(130, -90), (130, 90)])
    f = fuite(o, [(-35, y) for y in range(-60, 60, 10)], 1); ok("trou : l'anse ne tire pas le corps", f < .05, f)
    o, _L = monte("morceaux", forme([[(-150, -100), (-10, -100), (-10, 100), (-150, 100)], [(0, -100), (60, -100), (60, 100), (0, 100)], [(100, 0), (140, 0), (140, 40), (100, 40)]]), [(-80, -80), (-80, 80)], [(30, -80), (30, 80)])
    ok("chaque morceau n'écoute que sa chaîne", fuite(o, [(-10, 0), (-20, 50)], 1) < 1e-4 and fuite(o, [(0, 0), (20, 50)], 2) < 1e-4, rig.matrix(o, np.array([(-10, 0.), (0, 0), (120, 20)])).round(3).tolist())
    monte("tracé ouvert", forme([[(-200, 0), (-60, 120), (60, -120), (200, 0)]], False), [(-200, 0), (0, 0), (200, 0)])
    monte("un seul trait droit", forme([[(-200, 0), (200, 0)]], False), [(-200, 0), (0, 0), (200, 0)])
    monte("pins dehors", forme([J]), [(-300, 200), (-300, -200)], [(300, 200), (300, -400)])
    monte("contour croisé", forme([[(-100, -100), (100, 100), (100, -100), (-100, 100)]]), [(-80, 0), (0, 0), (80, 0)])
    monte("pins au même endroit", forme([J]), [(0, 200), (0, 200)], [(0, 200)])
    monte("un pin", forme([J]), [(0, 200)])
    monte("points confondus", forme([[(0, 0), (0, 0), (100, 0), (100, 100), (100, 100), (0, 100)]]), [(20, 20), (80, 80)])
    monte("forme sans surface", forme([[(0, 0), (50, 0), (100, 0)]]), [(0, 0), (100, 0)])
    bpy.ops.nemo_kit.add_layer(kind="TEXT"); o = C.object; o.data.body = "Éàé 8B"; a = points(o); monte("texte", o, [(a[:, 0].min(), 0), (a[:, 0].mean(), 0), (a[:, 0].max(), 0)])
    bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); monte("ellipse", C.object, [(-80, 0), (0, 0), (80, 0)])
    bpy.ops.nemo_kit.add_layer(kind="SOLID"); monte("aplat", C.object, [(-80, 0), (0, 0), (80, 0)])
    n = 300; a = np.zeros((n, n, 4), np.float32); a[..., :3] = (.9, .5, .2)
    for (x0, x1, y0, y1) in ((60, 140, 0, 200), (160, 240, 0, 200), (60, 240, 200, 300)): a[y0:y1, x0:x1, 3] = 1
    im = bpy.data.images.new("Jambes", n, n, alpha=True); im.pixels.foreach_set(a.ravel()); p = OUT + "/Jambes.png"; im.filepath_raw = p; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    bpy.ops.nemo_kit.import_footage(filepath=p)
    o = C.object; w = max(o.dimensions[:2]) * 100 / o.scale.x; k = w / 300; q = lambda x, y: ((x - 150) * k, (y - 150) * k)
    o, L = monte("image détourée", o, [q(100, 230), q(100, 110), q(100, 10)], [q(200, 230), q(200, 110), q(200, 10)], d=1.0)
    f = fuite(o, [q(135, y) for y in range(10, 150, 10)], 1); ok("image : le vide sépare les jambes", f < .02 and len(rs.known(rs.cage(o))["F"]) < 9000, f)
    o = paint.new_layer(C, "Dessin"); dr = o.data.layers[0].frames[0].drawing; dr.add_strokes([len(J)]); s = dr.strokes[0]; s.cyclic = True
    for u, (x, y) in zip(s.points, J): u.position = (x / 100, y / 100, 0); u.radius = .02; u.opacity = 1
    o, L = monte("dessin", o, JG, JD); f = fuite(o, [(-10, y) for y in range(-280, 0, 20)], 1); ok("dessin au trait : l'intérieur compte, le vide sépare", f < .02, f)
    vide = pen.new_layer(C); L = pins(vide, [(0, 0), (50, 0)]); ok("calque vide : distance, sans erreur", rs.cage(vide) is None and vide.modifiers.get(rig.MOD) is not None)

@essai("pinceau")
def _():
    for zone in ("FORM", "LINE"):
        o = forme([J], nom="P" + zone); L = pins(o, JG, JD); o.ak_rig.zone = zone; bpy.context.window_manager.ak_line_radius = 60; bpy.context.window_manager.ak_rig_force = 1; Z = np.array([(-60., -200.)]); avant = rig.matrix(o, Z, L)[0]
        def coup(c, p, how, d=(0, 0)):
            b = rp.Brush(C, o, c, np.array(p, float), how); t = time.time(); b.dab(b.p); b.move(np.array(d, float)); t = (time.time() - t) / 2; b.done(C); return t
        t = coup(L[4], (-60, -200), "MORE", (0, 5)); w = rig.matrix(o, Z, L)[0]; ok(zone + " : peindre ajoute", w[4] > .85 > .2 > avant[4] and abs(w.sum() - 1) < 1e-4, (avant.round(3).tolist(), w.round(3).tolist(), f"{t * 1000:.1f} ms"))
        ok(zone + " : loin du pinceau rien ne change", np.abs(rig.matrix(o, np.array([(-60., 100.)]), L)[0] - w).max() > .1 and pareil(o) < .3); L[4].location.x += 1; e = pareil(o); ok(zone + " : nœuds = formules une fois peint", e < .3, e)
        L[4].location.x -= 1; coup(L[4], (-60, -200), "LESS", (0, 5)); w2 = rig.matrix(o, Z, L)[0]; ok(zone + " : Alt retire", w2[4] < .1 and abs(w2.sum() - 1) < 1e-4, w2.round(3).tolist())
        coup(L[4], (-60, -200), "MORE"); a = rs.fetch(rs.cage(o).data, "ak_w4", 3); coup(L[4], (-60, -140), "SMOOTH"); b = rs.fetch(rs.cage(o).data, "ak_w4", 3); ok(zone + " : Maj adoucit", np.abs(b[:, 1:]).max() <= np.abs(a[:, 1:]).max() + 1e-6 and np.abs(a - b).max() > .01)
        w = rig.matrix(o, Z, L)[0]; o.data.splines[0].bezier_points[6].co.x += .2; o.data.update_tag(); C.view_layer.update(); rs._touched.add(o.name); rig.tidy(); w3 = rig.matrix(o, Z, L)[0]; ok(zone + " : la peinture survit à une forme retouchée", np.abs(w - w3).max() < .12, (w.round(2).tolist(), w3.round(2).tolist()))
        rig.add_pin(C, o, 0, 2.5, 3, key=False); w4 = rig.matrix(o, Z)[0]; ok(zone + " : et à un pin de plus", abs(w4[4] - w3[4]) < .1 and len(w4) == 7, w4.round(2).tolist())
        rs.plain(o); rig.build(o); w5 = rig.matrix(o, Z)[0]; ok(zone + " : retour à l'automatique", w5[4] < .2 and not rs.painted(o), w5.round(3).tolist())
        b = rp.Brush(C, o, L[4], np.array((-60., -200.)), "MORE"); b.dab(b.p); b.restore(); ok(zone + " : Échap rend tout", np.abs(rig.matrix(o, Z)[0] - w5).max() < .02)

@essai("anime")
def _():
    o = forme([J]); L = pins(o, JG, JD); o["ak_trace"] = 0.0; trace.key(o, 1); sc.frame_set(20)
    for p in o.data.splines[0].bezier_points[:2]: p.co.x -= .6
    trace.key(o, 20); s0 = rs.cage(o)["ak_sig"]; n0 = rs.cage(o).data.name
    for f in (1, 10, 20): sc.frame_set(f); C.view_layer.update(); rs._touched.add(o.name); rig.tidy(); e = pareil(o); ok(f"tracé animé, image {f} : nœuds = formules", e < .3, e)
    ok("tracé animé : la découpe est celle de la première clé, à toutes les images", rs.cage(o)["ak_sig"] == s0 and rs.cage(o).data.name == n0)

@essai("copie")
def _():
    from bl_ext.user_default.nemo_kit.units import T
    o = forme([J]); L = pins(o, JG, JD); bpy.context.window_manager.ak_line_radius = 60; b = rp.Brush(C, o, L[4], np.array((-60., -200.)), "MORE"); b.dab(b.p); b.done(C); w = rig.matrix(o, np.array([(-60., -200.)]))
    T().pick(C, [o]); bpy.ops.nemo_kit.duplicate(); n = C.object; rig.tidy(); ok("la copie garde sa peinture, dans sa propre découpe", n != o and rs.cage(n) != rs.cage(o) and np.abs(rig.matrix(n, np.array([(-60., -200.)])) - w).max() < 1e-3, (n.name, rs.cage(n), rs.cage(o)))
    o.name = "Autre nom"; rig.tidy(); ok("renommer garde tout", np.abs(rig.matrix(o, np.array([(-60., -200.)])) - w).max() < 1e-3 and rs.cage(o) != rs.cage(n))
    from bl_ext.user_default.nemo_kit import pivot
    q = rig.matrix(o, np.array([(-60., -200.)])); pivot.shift(o, Vector((.5, -.3, 0))); C.view_layer.update(); w2 = rig.matrix(o, np.array([(-110., -170.)])); ok("ancrage déplacé : la peinture suit", np.abs(q - w2).max() < .06, (q.round(2).tolist(), w2.round(2).tolist()))
    for x in (o, n): rig.remove(x, rig.pins(x))
    x = None
    ok("tout enlever ne laisse rien", not [x.name for x in bpy.data.objects if x.name.startswith("Forme –")] and not [m.name for m in bpy.data.meshes if m.name.startswith("Forme –") and m.users], [x.name for x in bpy.data.objects])

@essai("fichier")
def _():
    o = forme([J]); L = pins(o, JG, JD); L[5].location.x += 1; bpy.context.window_manager.ak_line_radius = 60; b = rp.Brush(C, o, L[1], np.array((60., -200.)), "MORE"); b.dab(b.p); b.done(C); n = rig.add_null(C, o, -.55, -2.8)
    a = points(o); p = OUT + "/influences.blend"; bpy.ops.wm.save_as_mainfile(filepath=p); np.save(OUT + "/influences.npy", a)
    code = f"import bpy,numpy as np\no=bpy.data.objects['Perso']; s=bpy.data.scenes[{sc.name!r}]; bpy.context.window.scene=s; s.frame_set(30)\ne=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me=e.to_mesh(); v=np.array([q.co[:2] for q in me.vertices])*100; a=np.load({OUT + '/influences.npy'!r}); print('ECART', len(v)==len(a) and float(np.abs(v-a).max()))"
    r = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", p, "--python-expr", code], capture_output=True, text=True, timeout=60 * 2 * float(os.environ.get("LENT", 1))).stdout
    e = [l for l in r.splitlines() if "ECART" in l]; ok("même forme sans l'extension", e and e[0] != "ECART False" and float(e[0].split()[1]) < .01, e or r[-400:])
print("FIN")
