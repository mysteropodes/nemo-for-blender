"""Contours bruts : quatre types de bord, sur le fond, le contour ou les deux ; formes, textes, images, dessins, dossiers"""
import bpy, os, sys, time, traceback
import numpy as np
OUT = os.environ["AK_OUT"]; os.makedirs(OUT + "/bruts", exist_ok=True)
Q = os.environ.get("AK_Q", "types,cibles,reglages,autres,dessin,cout").split(",")
def ok(n, c, d=""): print("RESULTAT", "ok   " if c else "ECHEC", n, d if not c else "")
from bl_ext.user_default.nemo_kit import fx, folders, precomp, footage
C = bpy.context
def neuf(genre="ELLIPSE", couleur=(0, 0, 1), pct=50):
    bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=2, comp_name="E", color=(1, 1, 1)); sc = C.scene
    sc.render.resolution_percentage = pct; sc.eevee.taa_render_samples = 8
    if genre: bpy.ops.nemo_kit.add_layer(kind=genre, color=couleur)
    return sc, C.object
def regle(o, i, kind, **v):
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
def pose(o, kind, **v): i = fx.add(C, o, kind); regle(o, i, kind, **v); return i
def ote(o, i): fx.drop(o, i); fx.save(o, [q for q in fx.stack(o) if q[0] != i])
def vise(o, i, a): o[f"fx{i}_vise"] = a; fx.rebuild(o)
def vue(sc, nom="ce"):
    precomp.settle(sc); C.view_layer.update(); sc.render.filepath = f"{OUT}/bruts/{nom}.png"; bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(sc.render.filepath); p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); w, h = i.size; bpy.data.images.remove(i); return p.reshape(h, w, 4)[..., :3]
def part(p, c): return int((np.abs(p - np.array(c)).max(-1) < .25).sum())
def ecart(a, b): return float(np.abs(a - b).max())
R, V, B, W = (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 1)
def types():
    for g, n in enumerate(fx.CHOICE[("rough", "genre")]):
        sc, o = neuf(); a = part(vue(sc, "net"), B); i = pose(o, "rough", genre=g, bord=30, taille=100); b = part(vue(sc, f"type{g}"), B); ok(f"{n} : le bord recule, le cœur reste", .5 * a < b < .985 * a, (a, b))
        pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=50); vise(o, i, 2); regle(o, i, "rough", bord=16); p = vue(sc, f"trait{g}"); ok(f"{n} sur le contour", part(p, R) > 1000, part(p, R))
def cibles():
    sc, o = neuf(); s = pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=40); n = vue(sc, "c_net"); i = pose(o, "rough", bord=14)
    ok("trait fin : la bordure de départ est à sa mesure", fx.FX["rough"][3][1][3] == 8 and pose(neuf()[1], "rough") is not None); C.window.scene = sc
    p = [None] * 3
    for a in (0, 1, 2): vise(o, i, a); p[a] = vue(sc, f"cible{a}")
    r = [part(x, R) for x in (n, *p)]; b = [part(x, B) for x in (n, *p)]
    ok("fond et contour : le contour est rongé", r[1] < .95 * r[0], r); ok("fond seul : le contour ne bouge pas", abs(r[2] - r[0]) < 4, r); ok("contour seul : rongé", r[3] < .95 * r[0], r); ok("aucun trou entre le fond et le contour", b[1] >= b[0], b)
    for q in (1, 2):
        regle(o, s, "stroke", place=q); vise(o, i, 0); x = vue(sc, f"place{q}"); ok(f"placement {q} : le contour est rongé dehors, sans jour contre le fond", part(x, R) > 1000 and abs(part(x, W) - part(x[:, :1], W) * 0 - (x.shape[0] * x.shape[1] - part(x, R) - part(x, B))) < .012 * x.size / 3 and part(x[x.shape[0] // 2 - 60:x.shape[0] // 2 + 60, x.shape[1] // 2 - 60:x.shape[1] // 2 + 60], W) == 0)
    regle(o, s, "stroke", place=0, fond=0); vise(o, i, 2); x = vue(sc, "sans_fond"); ok("contour sans fond", part(x, B) == 0 and .5 * r[0] < part(x, R) < .97 * r[0], (part(x, R), r[0]))
    regle(o, s, "stroke", tiret=60, vide=60); x = vue(sc, "tirets"); ok("tirets", 1000 < part(x, R) < .6 * r[0], part(x, R)); regle(o, s, "stroke", tiret=0, trem=12); x = vue(sc, "tremble"); ok("trait tremblé", part(x, R) > 1000, part(x, R))
    ote(o, i); regle(o, s, "stroke", trem=0, fond=100); x = ecart(vue(sc, "apres"), n); ok("effet retiré : l'image d'avant revient au pixel", x < .004, x)
def reglages():
    sc, o = neuf(); i = pose(o, "rough", bord=0); a = vue(sc); ote(o, i); n = vue(sc); ok("bordure 0 : rien ne change", ecart(a, n) < .02, ecart(a, n)); i = pose(o, "rough", bord=24); a = vue(sc); sc.frame_set(20); ok("rien ne bouge tout seul", ecart(vue(sc), a) == 0); sc.frame_set(1)
    for k, v in (("evolution", 90), ("graine", 3), ("taille", 250), ("detail", 6), ("net", .1), ("bord", 60)):
        was = o[fx.prop(i, k)]; regle(o, i, "rough", **{k: v}); b = vue(sc, "r_" + k); ok(f"{k} change le bord", ecart(a, b) > .3, ecart(a, b)); regle(o, i, "rough", **{k: was})
    ok("retour aux réglages : même image", ecart(vue(sc), a) == 0)
    p = fx.path(i, "evolution"); o.keyframe_insert(p, frame=1); regle(o, i, "rough", evolution=180); o.keyframe_insert(p, frame=20); sc.frame_set(1); x = vue(sc); sc.frame_set(20); ok("Évolution s'anime par des clés", ecart(x, vue(sc)) > .3); ok("tous ses réglages ont un chrono, sauf le type", len([q for q in fx.paths(o) if q.startswith(f'["fx{i}_')]) == 6, fx.paths(o))
def autres():
    sc, o = neuf("TEXT", (0, 0, 0)); a = part(vue(sc), (0, 0, 0)); i = pose(o, "rough", bord=6, taille=60); b = part(vue(sc, "texte"), (0, 0, 0)); ok("texte", .3 * a < b < .97 * a, (a, b)); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=14); vise(o, i, 2); vue(sc, "texte_contour")
    sc, _o = neuf(None); o = footage.add_image(C, os.environ["S"] + "/out/lots/src/mire.png"); n = vue(sc, "image_net"); i = pose(o, "rough", bord=40); p = vue(sc, "image"); ok("image : son cadre est rongé", part(p, W) > part(n, W) + 200, (part(n, W), part(p, W)))
    im = bpy.data.images.new("rond", 400, 400, alpha=True); y, x = np.mgrid[0:400, 0:400]; q = np.zeros((400, 400, 4), np.float32); q[..., 0] = 1; q[..., 3] = np.clip(150 - np.hypot(x - 200, y - 200) + .5, 0, 1); im.pixels.foreach_set(q.ravel()); im.filepath_raw = OUT + "/bruts/rond_src.png"; im.file_format = "PNG"; im.save()
    sc, _o = neuf(None); o = footage.add_image(C, OUT + "/bruts/rond_src.png"); a = part(vue(sc, "alpha_net"), R); pose(o, "rough", bord=30); b = part(vue(sc, "alpha"), R); ok("image détourée : c'est la découpe qui est rongée", .5 * a < b < .96 * a, (a, b))
    sc, o = neuf(); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=40); n = part(vue(sc), R); k = precomp.make(sc, folders.new(C, [o], "D")); precomp.settle(sc); i = pose(k, "rough", bord=14); p = vue(sc, "dossier"); ok("posé sur un dossier", part(p, R) < .95 * n, (n, part(p, R)))
    regle(k, i, "rough", genre=3); ok("changer le type sur le dossier", ecart(p, vue(sc, "dossier3")) > .3)
    sc, o = neuf(); pose(o, "shadow", distance=40, lissage=20, opacite=80); pose(o, "rough", bord=24); p = vue(sc, "ombre"); ok("avec une ombre", part(p, B) > 1000)
    sc, o = neuf(); pose(o, "blur", rayon=20); n = part(vue(sc), B); pose(o, "rough", bord=24); b = part(vue(sc, "flou"), B); ok("sur un calque flou", .4 * n < b, (n, b))
    sc, o = neuf(); o.scale = (.4,) * 3; pose(o, "rough", bord=24); pose(o, "repeat", copies=3, x=300); ok("avec un répétiteur", part(vue(sc, "copies"), B) > 1000)
    sc, o = neuf(); pose(o, "rough", bord=24); pose(o, "rough", bord=60, taille=400); ok("deux fois sur le même calque", part(vue(sc, "double"), B) > 1000)
def dessin():
    """Calque de peinture : un trait et une tache, remplie"""
    from bl_ext.user_default.nemo_kit import paint
    sc, _o = neuf(None); o = paint.new_layer(C, "D"); d = o.data.layers[0].frames[0].drawing; d.add_strokes([40, 40]); a = np.linspace(0, 6.2831, 40)
    for s, (x, m) in zip(d.strokes, ((-2.4, 0), (2.4, 1))):
        s.material_index = m; s.cyclic = bool(m)
        if m: s.fill_id, s.fill_opacity, s.fill_color = 1, 1, (0, 0, 1, 1)
        for p, t in zip(s.points, a): p.position = (x + 1.6 * np.cos(t), 1.6 * np.sin(t), 0) if m else (x + 3 * (t / 6.28 - .5), np.sin(t), 0); p.radius = .14; p.opacity = 1; p.vertex_color = (.1, .1, .1, 1)
    d.tag_positions_changed(); C.mode != "OBJECT" and bpy.ops.object.mode_set(mode="OBJECT"); o.data.update_tag()
    n = vue(sc, "dessin_net"); i = pose(o, "rough", bord=16); p = vue(sc, "dessin"); ok("dessin 2D : le trait et la tache sont rongés", ecart(n, p) > .3 and .6 * part(n, B) < part(p, B) < 1.05 * part(n, B), (part(n, B), part(p, B)))
    ote(o, i); ok("dessin 2D : retiré, il revient", ecart(n, vue(sc)) < .004)
def cout():
    for n, (g, s, a) in {"forme": ("ELLIPSE", 0, 0), "forme et contour": ("ELLIPSE", 1, 0), "contour seul": ("ELLIPSE", 1, 2), "texte et contour": ("TEXT", 1, 0)}.items():
        sc, o = neuf(g); s and pose(o, "stroke", largeur=20); mes = []
        for r in (0, 1):
            if r: i = pose(o, "rough"); vise(o, i, a)
            t = time.perf_counter()
            for f in range(10): o.location.x += .01; o.data.update_tag(); C.view_layer.update()
            mes.append((time.perf_counter() - t) * 100)
        print(f"MESURE {n} : {mes[0]:.1f} → {mes[1]:.1f} ms quand la forme change")
def galerie():
    for t in ("fond", "contour", "texte"):
        for g in range(4):
            sc, o = neuf("TEXT" if t == "texte" else "RECT" if t == "contour" else "ELLIPSE", (.1, .1, .12), 200)
            if t == "contour": pose(o, "stroke", couleur=(.9, .15, .1, 1), largeur=24, fond=0)
            i = pose(o, "rough", genre=g); t == "fond" and regle(o, i, "rough", bord=24)
            if t == "texte": regle(o, i, "rough", bord=8, taille=60)
            vue(sc, f"g_{t}{g}")
for q in Q:
    try: globals()[q]()
    except Exception: traceback.print_exc(); ok(q + " sans erreur", False)
