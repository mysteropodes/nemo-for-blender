"""Effets arrivés avec la 0.8 (fx_plus.py) : chaque formule mesurée au pixel, et le même résultat sur un calque et sur un calque d'effets"""
GARDE = "Œil de poisson|Gonflé|Pressé|Torsion"          # les formules gardent leur nom français, la liste affichée est traduite
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_bend, fx_plus, fx_points, langue
C, A = bpy.context, bpy.ops.nemo_kit
W_, H_ = 480, 270
def png(nom, a):
    h, w = a.shape[:2]; i = bpy.data.images.new(nom, w, h); i.pixels.foreach_set(a.astype(np.float32).ravel()); i.filepath_raw = OUT + f"/{nom}.png"; i.file_format = "PNG"; i.save()
a = np.zeros((270, 480, 4)); a[..., 3] = 1; a[:135, :240] = (1, 0, 0, 1); a[135:, :240] = (0, 1, 0, 1); a[:135, 240:] = (0, 0, 1, 1); a[135:, 240:] = (1, 1, 0, 1); png("quatre", a); png("petit", a[::2, ::2])
yy, xx = np.mgrid[0:270, 0:480]; b = np.zeros((270, 480, 4)); b[..., 3] = 1; b[..., 0] = .2 + .6 * xx / 480; b[..., 1] = .3 + .4 * yy / 270; b[..., 2] = .6 - .4 * xx / 480; b[(xx - 330) ** 2 + (yy - 170) ** 2 < 50 ** 2] = (.95, .8, .3, 1); png("photo", b); png("photo2", b[::2, ::2])
g = np.ones((270, 480, 4)); g[..., :3] = (xx / 479)[..., None]; png("rampe", g)
def image(n):
    from bl_ext.user_default.nemo_kit.footage import add_image
    add_image(C, f"{OUT}/{n}.png"); return C.object
def pose(o, kind, **v):
    i = fx.add(C, o, kind)
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    C.view_layer.update(); return i
def tout(nom, f=1):
    rendu(nom, f); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"; p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); return p.reshape(H_, W_, 4) * 255
def reglage(): bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind="ADJUST"); return C.object
ecart = lambda p, q: float(np.abs(p[..., :3] - q[..., :3]).mean())
part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part not in nom: return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
NUL = {"transfo": {}, "warp": {"force": 0}, "bend": {"force": 0}, "polar": {"part": 0}, "gwipe": {"fin": 0}, "iris": {"rayon": 0}, "blocks": {"fin": 0}, "cards": {"fin": 0}, "vib": {"vib": 0}, "luma": {"noir": 0, "blanc": 255}, "sansnoir": {"total": 0}, "sweep": {"force": 0}, "flare": {"force": 0}, "bolt": {"force": 0}, "rramp": {"melange": 100}, "edges": {"melange": 100}, "rays": {"force": 0}, "croise": {"melange": 100}, "craie": {"melange": 100}, "pluie": {"quantite": 0, "coulures": 0, "nappe": 0, "buee": 0, "flou": 0}}
@essai("neutres")
def _():
    for sorte in ("photo", "TEXT", "ADJ"):
        compo(W_, H_, (.1, .1, .1)); o = image("photo") if sorte != "TEXT" else (A.add_layer(kind="TEXT", color=(.1, .5, .9)), C.object)[1]
        if sorte == "TEXT": o.data.body = "Nemo"; C.view_layer.update()
        ref = tout("ref"); o = reglage() if sorte == "ADJ" else o; w = {"photo": "I", "TEXT": "F", "ADJ": "A"}[sorte]
        for k, v in NUL.items():
            if w not in fx.FX[k][2]: continue
            i = pose(o, k, **v); p = tout("nul"); d = ecart(p, ref); ok(f"{fx.FX[k][0]} à zéro sur {sorte} : image d'origine", d < .6, round(d, 3)); fx.save(o, [])
        p = tout("nul"); ok(f"tout retiré sur {sorte} : image d'origine", ecart(p, ref) < .05, ecart(p, ref))
@essai("pareil")
def _():      # la même image plein cadre : posé sur elle ou sur un calque d'effets au-dessus, on doit voir la même chose
    V = {"transfo": {"px": 40, "py": 20, "rot": 15, "sx": 60, "sy": 80, "skew": 20, "saxe": 30, "opacite": 100}, "mirror": {"x": 20, "angle": 30}, "kaleido": {"rot": 20}, "polar": {}, "bw": {}, "vib": {"vib": 80}, "swap": {"c1": (.9, .6, .1, 1)}, "rramp": {"rayon": 150, "x": 0, "y": 0},
         "sweep": {"x": 0, "y": 0}, "flare": {"x": -100, "y": -60, "taille": 150}, "bolt": {"dx": -150, "fx": 150, "dy": 0, "fy": 20}}
    for k, v in V.items():
        compo(W_, H_); o = image("photo"); pose(o, k, **v); p = tout(f"{k}_calque"); compo(W_, H_); image("photo"); o = reglage(); pose(o, k, **v); q = tout(f"{k}_effets")
        m = np.zeros((H_, W_), bool); m[3:-3, 3:-3] = True; d = np.abs(p - q)[..., :3].max(-1)[m]; ok(f"{fx.FX[k][0]} : pareil sur un calque et sur un calque d'effets", (d > 12).mean() < (.03 if k in {"transfo", "mirror", "kaleido", "polar"} else .008), (round(float(d.mean()), 2), round(float((d > 12).mean()), 4)))
@essai("place")
def _():
    compo(W_, H_); o = image("petit"); pose(o, "transfo", px=60, py=-30); p = rendu("transfo")      # petit : 240 × 135 au milieu
    ok("Transformer : déplacé de 60 à droite et 30 vers le haut", proche(p(182, 100), (255, 0, 0, 255), 6) and p(176, 100)[0] < 40 and proche(p(416, 200), (255, 255, 0, 255), 6) and p(424, 200)[0] < 40, [p(182, 100), p(176, 100), p(416, 200), p(424, 200)])
    compo(W_, H_); o = image("petit"); pose(o, "transfo", rot=90); p = rendu("transfo90"); ok("Transformer : un quart de tour dans le sens des aiguilles", proche(p(220, 200), (255, 0, 0, 255), 6) and proche(p(260, 200), (0, 255, 0, 255), 6), (p(220, 200), p(260, 200)))
    compo(W_, H_); o = image("petit"); pose(o, "transfo", opacite=50); p = rendu("transfo50")(180, 100); ok("Transformer : opacité", 100 < p[0] < 215 and p[1] < 5, p)
    compo(W_, H_); o = image("quatre"); pose(o, "mirror"); p = rendu("miroir"); ok("Miroir : la droite reflète la gauche", all(p(x, y) == p(479 - x, y) for x, y in ((40, 40), (200, 220), (100, 60))) and proche(p(400, 40), (255, 0, 0, 255)), (p(400, 40), p(400, 230)))
    for k in ("IMG", "FORME"):
        compo(W_, H_)
        if k == "IMG": o = image("petit")
        else: A.add_layer(kind="RECT", color=(1, 1, 1)); o = C.object
        C.view_layer.update(); w = fx_points.frame(o); L = (w[2] - w[0]) * 100; pose(o, "mirror", x=-L / 4, y=0); p = tout("miroir_" + k)[..., :3].max(-1) > 128; X = np.where(p.any(0))[0]; ok(f"Miroir ({k}) : ce qui passe derrière l'axe disparaît", abs(len(X) - L / 2) < 4 and abs(X.mean() - (240 - L / 4)) < 3, (len(X), L, round(float(X.mean()), 1)))
    compo(W_, H_); A.add_layer(kind="RECT", color=(1, 1, 1)); o = C.object; C.view_layer.update(); n0 = (tout("k0")[..., 0] > 128).sum(); pose(o, "kaleido"); p = tout("kaleido")[..., 0] > 128; ok("Kaléidoscope d'une forme : symétrique, plein au milieu", (p != p[:, ::-1]).mean() < .004 and (p != p[::-1]).mean() < .004 and p[135, 240] and p[135, 200], ((p != p[:, ::-1]).mean(), (p != p[::-1]).mean()))
    compo(W_, H_); A.add_layer(kind="RECT", color=(1, 1, 1)); o = C.object; o.scale = (.6, .3, 1); C.view_layer.update(); pose(o, "polar"); C.view_layer.update(); p = tout("anneau")[..., 0] > 128; Y, X = np.where(p); ok("Enrouler une bande : un anneau fermé et rond", abs((X.max() - X.min()) / 2 - (Y.max() - Y.min())) < 3, (X.max() - X.min(), Y.max() - Y.min()))
@essai("styles")
def _():
    compo(W_, H_); o = image("photo2"); C.view_layer.update(); ref = tout("w0"); i = pose(o, "warp"); q = {s[0]: s for s in fx.FX["warp"][3]}; vus = {}
    for axe in (0, 1):
        for n, (nom, _f) in enumerate(fx_bend.STYLES):
            fx.set_param(o, i, q["axe"], axe); fx.set_param(o, i, q["style"], n); p = tout(f"warp_{axe}_{n:02d}"); d = ecart(p, ref); proches = [k for k, v in vus.items() if ecart(v, p) < 1.0]; vus[nom, axe] = p
            permis = {(nom, 0)} if nom in ("Torsion",) else {("Gonflé", 0), ("Pressé", 0), (nom, 0)} if nom in ("Œil de poisson", "Gonflé", "Pressé") else set()
            ok(f"Déformer : {nom}, axe {axe}, a son propre dessin", d > 1 and not set(proches) - permis, (round(d, 1), proches))
    ok("les noms de la liste suivent les formules", tuple(langue.dico()["py"].get(s[0], s[0]) if langue.EN else s[0] for s in fx_bend.STYLES) == fx.CHOICE["warp", "style"])
    from bl_ext.user_default.nemo_kit import precomp
    compo(W_, H_); x = image("petit"); A.add_layer(kind="TEXT", color=(1, 1, 1)); y = C.object; x.select_set(True); A.folder(do="NEW"); k = precomp.ctl(C.scene.collection.children[0]); C.view_layer.update(); r0 = tout("dossier0"); pose(k, "warp", force=80); p = tout("dossier"); ok("Déformer un dossier entier", ecart(p, r0) > 3, ecart(p, r0))
@essai("transitions")
def _():
    for k, v in (("gwipe", {}), ("blocks", {}), ("cards", {}), ("iris", {"rayon": 900})):
        compo(W_, H_); o = image("quatre"); pose(o, k, **{"fin": 100, **v}); p = tout(k + "_fin"); ok(f"{fx.FX[k][0]} : plus rien à la fin", p[..., :3].max() < 6, p[..., :3].max())
    for inv, juste in ((0, lambda x: x > 260), (1, lambda x: x < 220)):
        compo(W_, H_); m = image("rampe"); m.hide_render = True; o = image("quatre"); pose(o, "gwipe", fin=50, doux=0, carte=m, inverse=inv); p = tout(f"gwipe{inv}")[..., :3].max(-1).mean(0) > 100; ok(f"Volet selon un dégradé ({'clairs' if inv else 'sombres'} d'abord) : moitié cachée du bon côté", all(p[x] == juste(x) for x in (10, 100, 215, 265, 400, 470)), [bool(p[x]) for x in (10, 100, 215, 265, 400, 470)])
    compo(W_, H_); o = image("quatre"); pose(o, "iris", rayon=80); p = tout("iris")[..., :3].max(-1) > 128; n = (~p).sum(); ok("Volet en iris : un disque du bon rayon", abs(n / (np.pi * 6400) - 1) < .03, n / (np.pi * 6400))
    compo(W_, H_); o = image("quatre"); pose(o, "iris", rayon=80, points=4, sens=1); p = tout("iris4")[..., :3].max(-1) > 128; ok("quatre pointes, extérieur caché : un losange", abs(p.sum() / (2 * 6400) - 1) < .04 and p[135 + 70, 240] and not p[135 + 50, 290], p.sum() / 12800)
    compo(W_, H_); o = image("quatre"); pose(o, "blocks", fin=50); p = tout("paves")[..., :3].max(-1) > 128; ok("Fondu en pavés : la moitié des cases", .35 < p.mean() < .65, p.mean())
@essai("couleurs")
def _():
    compo(W_, H_); o = image("quatre"); i = pose(o, "bw"); p = rendu("nb"); v = [p(*q)[0] for q in ((50, 50), (50, 220), (400, 50), (400, 220))]; ok("Noir et blanc : rouge 40, vert 40, bleu 20, jaune 60 %", proche(v, (102, 102, 51, 153), 5) and len(set(p(50, 50)[:3])) == 1, v)
    q = {s[0]: s for s in fx.FX["bw"][3]}; fx.set_param(o, i, q["r"], 90); p = rendu("nb2"); ok("chaque curseur ne touche que sa couleur", proche([p(50, 50)[0], p(50, 220)[0]], (230, 102), 4), (p(50, 50), p(50, 220)))
    fx.set_param(o, i, q["teinter"], 100); p = rendu("nb3")(50, 50); ok("teinté : plus chaud que gris", p[0] > p[2] + 15, p)
    compo(W_, H_); o = image("photo"); ref = tout("vib0"); pose(o, "vib", vib=100); p = tout("vib1"); s = lambda a: (a[..., :3].max(-1) - a[..., :3].min(-1)) / np.maximum(a[..., :3].max(-1), 1); d = s(p) - s(ref); t = s(ref); ok("Vibrance : tout gagne en couleur, le terne davantage", d.mean() > .05 and (s(p) / np.maximum(t, .01))[t < .35].mean() > (s(p) / np.maximum(t, .01))[t > .6].mean(), (float(d.mean()),))
    compo(W_, H_); o = image("photo"); pose(o, "vib", vib=0, sat=-100); p = tout("vib2"); ok("Saturation à -100 : gris", s(p).max() < .03, s(p).max())
    compo(W_, H_); o = image("quatre"); pose(o, "swap", c1=(1, 0, 0, 1), c2=(0, 1, 1, 1)); p = rendu("swap"); ok("Remplacer une couleur : seul le rouge change", p(50, 50)[0] < 10 and p(50, 50)[2] > 100 and [p(50, 220), p(400, 50), p(400, 220)] == [(0, 255, 0, 255), (0, 0, 255, 255), (255, 255, 0, 255)], [p(50, 50), p(50, 220), p(400, 50), p(400, 220)])
    compo(W_, H_); o = image("quatre"); pose(o, "rramp", a=(1, 1, 1, 1), b=(0, 0, 0, 1), rayon=100); p = rendu("radial"); ok("Dégradé radial : clair au centre, noir au rayon", p(240, 135)[0] > 245 and p(345, 135)[0] < 6 and abs(p(290, 135)[0] - p(240, 85)[0]) < 5, (p(240, 135), p(290, 135), p(240, 85), p(345, 135)))
    compo(W_, H_); o = image("rampe"); pose(o, "luma", noir=128, dn=1); p = tout("luma")[..., 0]; ok("Transparence selon la lumière : les sombres partent", p[100, 100] < 5 and p[100, 300] > 140, (p[100, 100], p[100, 300]))
@essai("cles")
def _():      # clés, expression, centre posé au milieu, points à tirer, réglage relu d'une 0.7 anglaise
    compo(W_, H_); o = image("quatre"); i = pose(o, "iris"); o[fx.prop(i, "rayon")] = 0.0; o.keyframe_insert(fx.path(i, "rayon"), frame=1); o[fx.prop(i, "rayon")] = 200.0; o.keyframe_insert(fx.path(i, "rayon"), frame=21); n = [(tout("cles", f)[..., :3].max(-1) < 128).mean() for f in (1, 11, 21)]; ok("une clé anime l'effet", n[0] < .01 < n[1] < n[2], n)
    from bl_ext.user_default.nemo_kit import exprs, expr_commandes
    A.add_layer(kind="RECT", color=(1, 1, 1)); r = C.object; i = pose(r, "mirror"); nom = lambda k: fx.FX[k][0]; expr_commandes.put(r, fx.path(i, "angle"), f'thisComp.layer("{o.name}").effect("Iris Wipe")("Outer Radius") / 10'); sc.frame_set(21); C.view_layer.update(); v = r.evaluated_get(C.evaluated_depsgraph_get())[fx.prop(i, "angle")]; ok("une expression lit et pilote un nouvel effet, avec les noms anglais d'After", abs(v - 20) < .1, v)
    compo(W_, H_); A.add_layer(kind="TEXT", color=(1, 1, 1)); t = C.object; t.data.body = "Nemo"; t.data.align_x = "LEFT"; C.view_layer.update(); x0, y0, x1, y1 = fx_points.frame(t); i = pose(t, "rramp"); ok("le centre se pose au milieu du texte", abs(t[fx.prop(i, "x")] - (x0 + x1) * 50) < 1 and abs(t[fx.prop(i, "y")] + (y0 + y1) * 50) < 1, (t[fx.prop(i, "x")], (x0 + x1) * 50))
    i = pose(t, "bend"); ok("Courber et Éclair : deux points à tirer dans la vue", [q[1:3] for q in fx_points.points(t) if q[0] == i] == [("dx", "dy"), ("fx", "fy")], fx_points.points(t))
    compo(W_, H_); o = image("quatre"); i = pose(o, "glow"); o["fx%d_strength" % i] = 80.0; del o[fx.prop(i, "force")]; fx.rebuild(o); ok("Lueur posée dans une 0.7 en anglais : son intensité est retrouvée", abs(o.get(fx.prop(i, "force"), 0) - 80) < .01 and "fx%d_strength" % i not in o, dict(o.items()).keys())
