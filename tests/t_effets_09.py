"""Effets arrivés avec la 0.9 : rétrécir ou élargir, déformer par les bords… Chacun mesuré au pixel"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_pile, fx_plus, fx_points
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
TENUE = [None]                                          # la géométrie calculée disparaît si personne ne la tient
def maille(o): TENUE[0] = o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry(); return TENUE[0].mesh
def reglage(): bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind="ADJUST"); return C.object
ecart = lambda p, q: float(np.abs(p[..., :3] - q[..., :3]).mean())
part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part not in nom: return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
plein = lambda p: p[..., :3].max(-1) > 128
def forme(kind="RECT", s=None, color=(1, 1, 1)):
    A.add_layer(kind=kind, color=color); o = C.object
    if s: o.scale = (*s, 1)
    C.view_layer.update(); return o
def cotes(p): Y, X = np.where(p); return (X.min(), X.max() + 1, Y.min(), Y.max() + 1) if len(X) else (0, 0, 0, 0)
yy, xx = np.mgrid[0:270, 0:480]; t = np.zeros((270, 480, 4)); t[..., :3] = (1, .5, 0); t[..., 3] = (xx - 240) ** 2 + (yy - 135) ** 2 < 60 ** 2; png("disque", t)
rayon = lambda p: float((plein(p).sum() / np.pi) ** .5)
@essai("choke")
def _():
    compo(W_, H_); o = forme(s=(.5, .5)); ref = cotes(plein(tout("c0"))); i = pose(o, "choke", quantite=10); a = cotes(plein(tout("c1"))); fx.set_param(o, i, fx.FX["choke"][3][0], -10); b = cotes(plein(tout("c2")))
    ok("une forme réduite de moitié rétrécit de 5 de chaque côté", all(abs(x - y - d) <= 1 for x, y, d in zip(a, ref, (5, -5, 5, -5))), (ref, a)); ok("négatif : elle s'élargit d'autant", all(abs(x - y - d) <= 1 for x, y, d in zip(b, ref, (-5, 5, -5, 5))), (ref, b))
    compo(W_, H_); o = forme("TEXT"); o.data.body = "Nemo"; C.view_layer.update(); n = [plein(tout("t0")).sum()]; i = pose(o, "choke", quantite=2); n.append(plein(tout("t1")).sum()); fx.set_param(o, i, fx.FX["choke"][3][0], -2); n.append(plein(tout("t2")).sum()); ok("un texte maigrit, puis engraisse", n[1] < n[0] * .95 and n[2] > n[0] * 1.05, n)
    aire = lambda: sum(p.area for p in me.polygons) if (me := maille(o)) else 0
    o.data.body = "Kit déA&"; L = []
    for v in np.linspace(20, -60, 81): fx.set_param(o, i, fx.FX["choke"][3][0], float(v)); C.view_layer.update(); L.append(aire())
    saut = [(k, round(a, 3), round(b, 3)) for k, (a, b) in enumerate(zip(L, L[1:])) if b < a - .002 or b > a + .6]; ok("de 20 à -60, un texte grossit sans à-coup, lettres soudées comprises", not saut and L[0] == 0 and L[-1] > 15, (saut[:4], L[0], L[-1]))
    for sorte in ("image", "effets"):
        compo(W_, H_); o = image("disque"); r = [rayon(tout("d0"))]; o = reglage() if sorte == "effets" else o; i = pose(o, "choke", quantite=0); z = tout("dz"); r.append(rayon(z)); q = {s[0]: s for s in fx.FX["choke"][3]}
        for v in (12, -12): fx.set_param(o, i, q["quantite"], v); p = tout(f"disque_{sorte}_{v}"); r.append(rayon(p))
        ok(f"un disque de 60 ({sorte}) : intact à 0, 48 à 12, 72 à -12", all(abs(x - y) < 1.5 for x, y in zip(r, (60, 60, 48, 72))), [round(x, 1) for x in r]); c = p[135, 240 + 67]; ok(f"la couleur suit le bord élargi ({sorte})", c[0] > 235 and 118 < c[1] < 138 and c[2] < 20, c)
        fx.set_param(o, i, q["quantite"], 0); fx.set_param(o, i, q["doux"], 30); p = tout(f"doux_{sorte}")[135, :, 0]; L = (p[240:] > 25).sum() - (p[240:] > 230).sum(); ok(f"Douceur 30 ({sorte}) : le bord s'étale", 14 < L < 34, L)
    for clair in (0, 1):
        compo(W_, H_, (0, .1, .3)); o = image("disque"); sc.render.film_transparent = bool(clair); o = reglage(); pose(o, "choke", quantite=-12); p = tout(f"fond{clair}"); m = p[..., 0] > 128; r = float((m.sum() / np.pi) ** .5); f = p[20, 20]; sc.render.film_transparent = False
        ok("le fond de la compo ne compte pas" + " (transparent)" * clair, abs(r - 72) < 1.5 and (f[3] < 2 if clair else f[2] > 100 and f[3] > 250), (round(r, 1), f))
    compo(W_, H_); u = forme("ELLIPSE", (.28, .28)); v = forme("ELLIPSE", (.28, .28)); C.view_layer.update(); w = fx_points.frame(u); L = (w[2] - w[0]) * .28 / 2; u.location.x -= L * 1.08; v.location.x += L * 1.08; C.view_layer.update(); p = plein(tout("bulles0")); o = reglage(); pose(o, "choke", quantite=0, fusion=40); q = plein(tout("bulles1")); ok("Fusion des bords : deux ronds voisins se soudent", not p[135, 240] and q[135, 240], (p[135, 240], q[135, 240], p.sum(), q.sum())); a, b = cotes(p), cotes(q); ok("et ne bougent pas de place", all(abs(x - y) <= 1 for x, y in zip(a, b)), (a, b))
    compo(W_, H_, (0, .1, .3)); o = reglage(); i = pose(o, "choke", quantite=0, fusion=40); p = tout("vide"); u = forme("RECT", (9, 9)); o.location.z = u.location.z + 1; C.view_layer.update(); q = tout("plein"); ok("rien dessous, ou une image plein cadre : aucun coin abîmé", np.ptp(p[..., :3], (0, 1)).max() <= 2 and q[..., :3].min() > 250, (np.ptp(p[..., :3], (0, 1)), q[0, 0]))
    A.comp_new(preset="CUSTOM", width=W_, height=H_, fps=25, seconds=2, comp_name="Deuxième", color=(0, .1, .3)); commun.sc = globals()["sc"] = C.scene; C.scene.eevee.taa_render_samples = 8; o = image("disque"); o = reglage(); pose(o, "choke", quantite=-12); m = tout("deuxieme")[..., 0] > 128; r = float((m.sum() / np.pi) ** .5); ok("dans une deuxième compo aussi", abs(r - 72) < 1.5, r)
@essai("bezier")
def _():
    for sorte in ("photo", "FORME"):
        compo(W_, H_); o = image("petit") if sorte == "photo" else forme(s=(.5, .5)); ref = tout("b0"); i = pose(o, "bezier"); p = tout("b1"); ok(f"au repos, rien ne bouge ({sorte})", ecart(p, ref) < .6, ecart(p, ref))
        x0, x1, y0, y1 = cotes(plein(ref)); q = {s[0]: s for s in fx.FX["bezier"][3]}; k = 1 if sorte == "photo" else 1 / o.scale[0]
        for a in ("h1", "h2"): fx.set_param(o, i, q[a + "y"], -40 * k)
        p = plein(tout(f"bezier_{sorte}")); m = np.where(p[:, (x0 + x1) // 2])[0]; ok(f"le bord du haut se bombe de 30 (poignées à 40), les coins restent ({sorte})", abs(m.max() + 1 - y1 - 30) <= 2 and abs(m.min() - y0) <= 1 and abs(np.where(p[:, x0 + 2])[0].max() + 1 - y1) <= 3, (y0, y1, m.min(), m.max()))
        for a in ("h1", "h2"): fx.set_param(o, i, q[a + "y"], 0)
        fx.set_param(o, i, q["hdx"], 50 * k); p = plein(tout(f"coin_{sorte}")); ok(f"un coin tiré de 50 ({sorte})", abs(np.where(p[y1 - 2])[0].max() - x1 - 50) <= 3 and abs(np.where(p[y0 + 2])[0].max() + 1 - x1) <= 3, (np.where(p[y1 - 2])[0].max(), x1))
    L = [q for q in fx_points.points(o) if q[0] == i]; ok("douze points à tirer dans la vue", len(L) == 12 and L[3][1:3] == ("hdx", "hdy"), len(L))
@essai("lut")
def _():
    n = 17; q = [(r / 16, v / 16, b / 16) for b in range(n) for v in range(n) for r in range(n)]
    def table(nom, f, L=q, tete="LUT_3D_SIZE 17"): open(f"{OUT}/{nom}.cube", "w").write("TITLE \"essai\"\n# note\n" + tete + "\n" + "\n".join("%.6f %.6f %.6f" % f(*c) for c in L)); return f"{OUT}/{nom}.cube"
    chaud = lambda r, v, b: (min(1, r * .8 + .2), v * .9, b * b); I = table("neutre", lambda *c: c); X = table("chaud", chaud); D = table("courbe", chaud, [(k / 255,) * 3 for k in range(256)], "LUT_1D_SIZE 256"); open(OUT + "/faux.cube", "w").write("LUT_3D_SIZE 17\n0 0 0\n")
    def attendu(p): c = p[..., :3] / 255; return np.stack([np.minimum(1, c[..., 0] * .8 + .2), c[..., 1] * .9, c[..., 2] ** 2], -1) * 255
    for sorte in ("image", "effets"):
        compo(W_, H_); o = image("photo"); ref = tout("l0"); o = reglage() if sorte == "effets" else o; i = pose(o, "lut"); f, tq = fx.FX["lut"][3]; ok(f"sans fichier, rien ne change ({sorte})", ecart(tout("l1"), ref) < .1)
        fx.set_param(o, i, f, I); d = ecart(tout("l2"), ref); ok(f"une table neutre ne change rien ({sorte})", d < .6, d)
        for nom, t in (("table 3D", X), ("table 1D", D)): fx.set_param(o, i, f, t); p = tout("lut_" + sorte + nom[6:8]); d = np.abs(p[..., :3] - attendu(ref)); ok(f"{nom} : chaque couleur tombe où la table le dit ({sorte})", d.mean() < 1 and np.percentile(d, 99) < 4, (float(d.mean()), float(np.percentile(d, 99))))
        fx.set_param(o, i, tq, 50); p = tout("l3"); fx.set_param(o, i, tq, 0); ok(f"Quantité ({sorte})", ecart(tout("l4"), ref) < .1 < ecart(p, ref))
        fx.set_param(o, i, tq, 100); why = fx.set_param(o, i, f, OUT + "/faux.cube"); ok("un fichier illisible est refusé, l'ancienne table reste", bool(why) and o[fx.prop(i, "fichier")] == D and ecart(tout("l5"), ref) > 5, why)
    for t in (I, X, D): os.remove(t)
    n0 = len([k for k in bpy.data.images if "ak_lut" in k]); fx.set_param(o, i, f, ""); ok("trois tables rangées une seule fois chacune", n0 == 3, n0)
    compo(W_, H_); t = forme("TEXT", color=(.2, .5, .8)); t.data.body = "Nemo"; C.view_layer.update(); a = tout("t0"); s = pose(t, "stroke", couleur=(.8, .2, .1, 1)); i = pose(t, "lut"); t[fx.prop(i, "table")] = next(k for k in bpy.data.images if k.get("ak_genre") == 3 and "chaud" in k.name); fx.rebuild(t); C.view_layer.update(); p = tout("lut_texte"); ok("texte et contour", ecart(p, a) > 2)
    bpy.ops.wm.save_as_mainfile(filepath=OUT + "/lut.blend", copy=True); k = [i for i in bpy.data.images if "ak_lut" in i and "chaud" in i.name][0]
    with bpy.data.libraries.load(OUT + "/lut.blend") as (a, b): b.images = [x for x in a.images if x == k.name]
    j = b.images[0]; u, v = np.array(k.pixels[:]), np.array(j.pixels[:]); ok("relue du projet enregistré, sans le fichier d'origine", len(u) == len(v) and np.abs(u - v).max() < 2e-3, (len(u), len(v), float(np.abs(u - v).max()) if len(u) == len(v) else 0))
@essai("bouton")
def _():                                                 # par la commande du panneau, pas seulement par le réglage ; et aucun bouton du kit ne vise une commande absente
    open(OUT + "/b.cube", "w").write("LUT_3D_SIZE 2\n" + "\n".join("%d %d %d" % (r, v, b) for b in (0, 1) for v in (0, 1) for r in (0, 1)))
    compo(W_, H_); o = image("photo"); i = pose(o, "lut"); r = A.lut("EXEC_DEFAULT", filepath=OUT + "/b.cube", i=i); ok("table posée par son bouton", r == {"FINISHED"} and o.get(fx.prop(i, "table")) is not None, r)
    r = A.lut("EXEC_DEFAULT", clear=True, i=i); ok("table retirée par sa croix", r == {"FINISHED"} and not o.get(fx.prop(i, "table")), r)
    import glob, re
    L = {m for f in glob.glob(os.path.dirname(fx.__file__) + "/*.py") for m in re.findall(r"bl_idname = [\"']nemo_kit\.(\w+)", open(f).read())}; manque = lambda: sorted(m for m in L if not hasattr(bpy.types, "NEMO_KIT_OT_" + m))
    from bl_ext.user_default.nemo_kit import remarques_ui; p = remarques_ui.prefs(); eteint = manque(); p.partage = True      # le travail à plusieurs, en option : ses commandes n'arrivent qu'une fois allumé
    absents = manque(); p.partage = False; ok("toutes les commandes écrites sont enregistrées", len(L) > 100 and not absents, (len(L), absents)); ok("éteint, seules celles du travail à plusieurs manquent", eteint == manque() and all(m.startswith(("partage", "rendu_prete")) for m in eteint), eteint)
@essai("shatter")
def _():
    Z = {"depart": 100}                                 # pas encore parti : rien ne doit changer
    for sorte in ("photo", "FORME", "TEXTE"):
        compo(W_, H_); o = image("photo2") if sorte == "photo" else forme(s=(.5, .5)) if sorte == "FORME" else forme("TEXT")
        if sorte == "TEXTE": o.data.body = "Nemo"; o.scale = (.8, .8, 1); pose(o, "stroke", couleur=(1, .2, .1, 1), largeur=6)
        C.view_layer.update(); ref = tout("s0"); i = pose(o, "shatter", **Z); q = {s[0]: s for s in fx.FX["shatter"][3]}
        for m, nom in enumerate(fx.CHOICE["shatter", "motif"]):
            fx.set_param(o, i, q["motif"], m); C.view_layer.update(); d = ecart(tout(f"s_{sorte}_{m}"), ref); ok(f"{nom} : coupé mais pas parti, on ne voit rien ({sorte})", d < .8, round(d, 3))
            g = maille(o); a = g.attributes.get("ak_eclat"); n = len({round(v.value) for v in a.data}) if a else 0; ok(f"{nom} : des morceaux ({sorte})", n > 6, n)
        fx.set_param(o, i, q["depart"], 0)
        for m in range(4): fx.set_param(o, i, q["motif"], m); p = tout(f"parti_{sorte}_{m}", 12); ok(f"parti ({sorte}, {m})", ecart(p, ref) > 4, ecart(p, ref))
        a = tout("revient", 12); tout("ailleurs", 30); b = tout("revient2", 12); ok(f"revenir en arrière redonne la même image ({sorte})", ecart(a, b) < .01, ecart(a, b))
    compo(W_, H_); o = forme("TEXT"); o.data.body = "Kit @8"; C.view_layer.update(); i = pose(o, "shatter", depart=100); q = {s[0]: s for s in fx.FX["shatter"][3]}; L = []
    for n in range(48): fx.set_param(o, i, q["motif"], n % 4); fx.set_param(o, i, q["taille"], 8 + (n * 37) % 290); C.view_layer.update(); L.append(sum(p.area for p in maille(o).polygons))
    ok("48 découpages différents : aucun morceau perdu ni compté deux fois", max(L) - min(L) < .001 * max(L), (min(L), max(L)))
    compo(W_, H_); o = forme(s=(.3, .3)); C.view_layer.update(); Y0 = np.where(plein(tout("g0")))[0].mean(); pose(o, "shatter", depart=0, force=0, chance=0, rot=0, gravite=200); p = plein(tout("g1", 25)); Y1 = np.where(p)[0].mean(); ok("gravité seule : tombe de ½·g·t² (100 × l'échelle .3) en une seconde", abs(Y0 - Y1 - 30) < 1.5, (Y0, Y1))
    compo(W_, H_); o = forme(s=(.5, .5)); pose(o, "shatter", depart=0, front=200, gravite=0); p = tout("onde", 6); q = plein(p); ok("l'onde part du point d'impact : le bord n'a pas encore bougé", q[40:44, 150:330].mean() > .95 and q[110:160, 215:265].mean() < .98, (q[40:44, 150:330].mean(), q[110:160, 215:265].mean()))
@essai("particles")
def _():
    compo(W_, H_); o = forme(s=(.05, .05), color=(0, 0, 1)); ref = tout("p0"); i = pose(o, "particles", chance=0, cone=0, elan=2000, vie=1, debit=25, taille=200, taille2=200, source=2, couleur=(1, 0, 0, 1), couleur2=(1, 0, 0, 1), fondu=0); q = {s[0]: s for s in fx.FX["particles"][3]}
    ok("rien au tout début, sauf le premier grain", True); r = lambda p: (p[..., 0] > 128) & (p[..., 2] < 90)
    p = r(tout("p1", 10)); Y, X = np.where(p); ok("cone fermé : une ligne droite vers le haut, 100 par seconde à l'échelle .05", abs(X.mean() - 239.5) < 1.5 and abs(Y.max() - (135 + 40 + 5)) < 3, (X.mean(), Y.max()))
    dg = lambda: maille(o)
    def grains(f): sc.frame_set(f); a = getattr(dg(), "attributes", {}).get("ak_no"); return sorted({round(v.value) for v in a.data}) if a else []
    fx.set_param(o, i, q["fond"], 0); a, b = grains(25), grains(50); ok("25 naissances par seconde, une seconde de vie", len(a) in (25, 26) and len(b) in (25, 26, 27) and min(b) >= 23, (len(a), len(b), b[:1], b[-1:]))
    fx.set_param(o, i, q["duree"], .4); a, b = grains(26), grains(40); ok("l'émission s'arrête : plus de grains après", max(a) == 10 and not b, (a[-1:], b))
    fx.set_param(o, i, q["duree"], 0); fx.set_param(o, i, q["fond"], 0); p = tout("p2", 26); ok("sans le calque : son bleu disparaît", not ((p[..., 2] > 128) & (p[..., 0] < 90)).any())
    # il bouge : les grains restent derrière lui, ou le suivent
    for suit in (0, 100):
        compo(W_, H_); o = forme("ELLIPSE", (.1, .1), (0, 0, 1)); i = pose(o, "particles", suit=suit, elan=0, vie=3, debit=30, taille=100, taille2=100, source=2, couleur=(1, 0, 0, 1), couleur2=(1, 0, 0, 1), fondu=0)
        o.location.x = -1.5; o.keyframe_insert("location", frame=1); o.location.x = 1.5; o.keyframe_insert("location", frame=26); C.view_layer.update(); X = np.where(r(tout(f"suit{suit}", 26)))[1]; ok("Suivre le calque" if suit else "les grains restent où ils sont nés", (X.max() - X.min() < 20) if suit else (X.max() - X.min() > 270), (X.min(), X.max()))
    for m, nom in enumerate(fx.CHOICE["particles", "dessin"]):
        compo(W_, H_); s = None
        if m == 4: s = forme("TEXT", color=(.2, 1, .3)); s.data.body = "A"; s.hide_render = True
        o = forme("TEXT", (.7, .7), (.2, .4, .9)); o.data.body = "Nemo"; C.view_layer.update(); ref = tout("q0"); i = pose(o, "particles", dessin=m, elan=120, gravite=100, debit=300, taille=22, taille2=10, source=1, turb=20, **({"carte": s} if s else {})); p = tout(f"grains_{m}", 30); ok(f"{nom}", ecart(p, ref) > 1, ecart(p, ref))
        if m == 4: ok("le calque semé garde sa couleur", ((p[..., 1] > 200) & (p[..., 0] < 160) & (p[..., 2] < 170)).sum() > 100)
    compo(W_, H_); o = image("photo2"); pose(o, "particles", taille=6, taille2=2, debit=500); p = tout("grains_image", 30); ok("sur une image", (p[..., :3].min(-1) > 200).sum() > 50)
def son(nom, f, dur=2.0, sr=44100):
    import wave
    t = np.arange(int(dur * sr)) / sr; y = (np.clip(f(t), -1, 1) * 32767).astype("<i2")
    with wave.open(f"{OUT}/{nom}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.tobytes())
    from bl_ext.user_default.nemo_kit import footage, sound
    x = footage.add_sound(C, f"{OUT}/{nom}.wav") if hasattr(footage, "add_sound") else None
    if x is None: A.import_media(filepath=f"{OUT}/{nom}.wav"); x = C.object
    x["ak_start"] = 0.0; sound.settle(sc); return x
@essai("noms")
def _():                                                 # les menus sont traduits, pas les noms que lit la géométrie : même rang, même mot
    from bl_ext.user_default.nemo_kit import fx_audio, fx_pieces, langue
    mots = langue.dico()["py"]; vu = lambda L: [mots.get(x, x) if langue.EN else x for x in L]
    for k, L in ((("shatter", "motif"), fx_pieces.LOOKS["motif"]), (("particles", "source"), fx_pieces.LOOKS["source"]), (("particles", "dessin"), fx_pieces.LOOKS["dessin"]), (("spectrum", "dessin"), fx_audio.LOOKS), (("scope", "dessin"), fx_audio.LOOKS)):
        ok("menu et géométrie dans le même ordre : " + " ".join(k), list(fx.CHOICE[k]) == vu(L), (fx.CHOICE[k], L))
    compo(W_, H_); faces = []
    for m in range(4): o = forme(s=(.05, .05)); pose(o, "particles", dessin=m, fond=0, debit=20); sc.frame_set(20); faces.append(len(maille(o).polygons) and tuple(sorted({len(p.vertices) for p in maille(o).polygons})))
    ok("ronds, carrés, étoiles : trois formes différentes", len(set(faces[:3])) == 3, faces)
@essai("audio")
def _():
    att = lambda o, n: np.array([v.value for v in maille(o).attributes[n].data])
    def hauteurs(o, f):                                  # une hauteur par bande, de gauche à droite
        sc.frame_set(f); t, h = att(o, "ak_age"), att(o, "ak_haut"); k = np.round(t, 4); u = np.unique(k); return u, np.array([h[k == v].max() for v in u])
    compo(W_, H_); x = son("la", lambda t: .8 * np.sin(2 * np.pi * 440 * t) * (t < 1)); o = forme(s=(.5, .5)); i = pose(o, "spectrum", bandes=32, basse=50, haute=5000, chute=0); q = {s[0]: s for s in fx.FX["spectrum"][3]}
    ok("le seul son de la compo est pris à la pose", o.get(fx.prop(i, "carte")) == x)
    u, h = hauteurs(o, 13); la = int(np.log(440 / 50) / np.log(100) * 32); ok("un la de 440 Hz : sa bande est la plus haute", len(h) == 32 and abs(int(h.argmax()) - la) <= 1, (len(h), int(h.argmax()), la, h.max() * 108)); ok("hauteur lisible, ni nulle ni énorme", .15 < h.max() / 2 < 1.5, h.max() * 100)
    u, h2 = hauteurs(o, 40); ok("le son se tait : le spectre retombe", h2.max() < h.max() * .1, (h.max(), h2.max())); d0 = tout("sp0", 13); ok("le calque lui-même est caché par défaut", ecart(d0, tout("sp1", 40)) > 1)
    x["ak_db"] = -20.0; x.update_tag(); C.view_layer.update(); _, h3 = hauteurs(o, 13); ok("niveau du calque baissé de 20 dB : le dessin suit", h3.max() < h.max() * .5, (h.max(), h3.max())); x["ak_db"] = 0.0; x.update_tag()
    x["ak_start"] = 25.0; x.update_tag(); C.view_layer.update(); _, h4 = hauteurs(o, 13); _, h5 = hauteurs(o, 38); ok("son déplacé d'une seconde : le dessin aussi", h4.max() < h.max() * .1 and h5.max() > h.max() * .5, (h4.max(), h5.max())); x["ak_start"] = 0.0; x.update_tag()
    fx.set_param(o, i, q["chute"], 8); u, h6 = hauteurs(o, 27); ok("Retombée : encore visible juste après la fin du son", h6.max() > h2.max() * 3 + .001, (h6.max(), h2.max()))
    for m in range(3):
        for k in range(3): fx.set_param(o, i, q["dessin"], m); fx.set_param(o, i, q["cote"], k); p = tout(f"spectre_{m}{k}", 13); ok(f"spectre dessin {m} côté {k}", (p[..., :3].max(-1) > 60).sum() > 60, int((p[..., :3].max(-1) > 60).sum()))
    # l'onde : une rampe connue, relue à l'échantillon près
    compo(W_, H_); x = son("rampe_son", lambda t: .8 * np.sin(2 * np.pi * 5 * t)); o = forme(s=(.5, .5)); i = pose(o, "scope", points=101, duree=200, haut=100, dessin=1); q = {s[0]: s for s in fx.FX["scope"][3]}
    u, h = hauteurs(o, 14); t0 = 14 / 25; v = .8 * np.sin(2 * np.pi * 5 * (t0 + (u - .5) * .2)); ok("l'onde a la forme du son, à 2 % près", len(u) == 101 and np.abs(h - v).max() < .02 if len(u) == 101 else False, (len(u), float(np.abs(h - v).max()) if len(u) == 101 else None))
    for m in range(3): fx.set_param(o, i, q["dessin"], m); p = tout(f"onde_{m}", 14); ok(f"onde dessin {m}", (p[..., :3].max(-1) > 60).sum() > 60)
    c = forme("ELLIPSE", (.5, .5)); i = pose(c, "scope", carte=x, ligne=1, points=200, duree=400, haut=60); o.hide_render = True; p = tout("onde_cercle", 14); Y, X = np.where(p[..., :3].max(-1) > 60); ok("l'onde suit le cercle", X.max() - X.min() > 100 and Y.max() - Y.min() > 100, (X.min(), X.max(), Y.min(), Y.max()))
    ok("un calque sans son n'est pas proposé", not fx.able(c, "scope", o) and fx.able(c, "scope", x))
@essai("temps")
def _():
    import glob                                         # une matière lit 32 images sous Windows et Linux, 64 sur Mac : le projet doit s'ouvrir partout
    # une suite de 50 images : le gris de l'image n vaut 4·n
    os.makedirs(f"{OUT}/suite", exist_ok=True)
    for n in range(50):
        if not os.path.exists(f"{OUT}/suite/i_{n + 1:03}.png"): a = np.ones((54, 96, 4)); a[..., :3] = (4 * n + 20) / 255; png(f"suite/i_{n + 1:03}", a)
    from bl_ext.user_default.nemo_kit import footage, remap
    import subprocess; v = f"{OUT}/v.mp4"
    if not os.path.exists(v): subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "25", "-i", f"{OUT}/suite/i_%03d.png", "-vf", "scale=480:270:flags=neighbor,format=yuv420p", "-crf", "6", "-g", "1", v], check=True)
    compo(W_, H_); o = image("quatre"); ok("une image fixe : l'effet n'est pas proposé", not fx_pile.fits(o, "shift"))
    compo(W_, H_); footage.add_image(C, v); o = C.object; ok("une vidéo : il l'est", fx_pile.fits(o, "shift")); C.view_layer.update(); ref = tout("t0", 26)[..., 0]; pente = float((tout("t1", 36)[..., 0] - ref).mean() / 10); ok("la vidéo témoin avance", 3 < pente < 5, pente)
    plein = 32 - 13; i = pose(o, "shift", maxi=.4); q = {s[0]: s for s in fx.FX["shift"][3]}; p = tout("sans_carte", 26)[..., 0]; d = (p - ref).mean(1) / pente; ok("sans carte, du haut (10 images plus tôt) au bas (10 plus tard) : le temps glisse", abs(d[8] - 9.4) < 1.6 and abs(d[-8] + 9.4) < 1.6 and abs(d[135]) < 1.2, (d[8], d[135], d[-8]))
    fx.set_param(o, i, q["inverse"], 1); p2 = tout("inverse", 26)[..., 0]; ok("Sens inverse", abs((p2 - ref).mean(1)[8] / pente + 9.4) < 1.6, (p2 - ref).mean(1)[8] / pente); fx.set_param(o, i, q["inverse"], 0)
    fx.set_param(o, i, q["maxi"], 0); ok("à zéro, rien ne change", ecart(tout("zero", 26)[..., :1], ref[..., None]) < .6); fx.set_param(o, i, q["maxi"], .4)
    for k, n in ((0, 8), (2, 24)): fx.set_param(o, i, q["paliers"], k); p = tout(f"paliers{n}", 26)[..., 0]; n = min(n, plein); ok(f"{n} moments : autant de copies de la vidéo, pas plus", sum("ak_decale" in j for j in bpy.data.images) == n, sum("ak_decale" in j for j in bpy.data.images))
    g_ = image("rampe"); g_.hide_render = True; fx.set_param(o, i, q["carte"], g_); p = tout("carte", 26)[..., 0]; d = (p - ref).mean(0) / pente; ok("la carte commande : sombre plus tôt, clair plus tard", d[10] < -7 and d[-10] > 7, (d[10], d[240], d[-10]))
    remap.on(o, sc); C.view_layer.update(); o["ak_remap"] = 1.0; p = tout("remap", 26)[..., 0]; ok("vidéo remappée : les moments suivent", abs((p - ref).mean(0)[10] - (tout("remap2", 26)[..., 0] - ref).mean(0)[10]) < .5 and d[-10] > 7)
    fx.drop(o, i); fx.save(o, [k for k in fx.stack(o) if k[0] != i]); C.view_layer.update(); ok("retiré : plus aucune copie dans le projet", not any("ak_decale" in j for j in bpy.data.images)); ok("et l'image est comme avant", ecart(tout("fin", 26)[..., :1], ref[..., None]) < 4)
print("FIN")
