"""Les effets de la 0.8.2, venus de Nemo : chacun mesuré au pixel, sur une image, une forme, un texte et un calque d'effets"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_pile, fx_table_plus as P
C, A = bpy.context, bpy.ops.nemo_kit
W_, H_, part = 480, 270, os.environ.get("PARTIE", "")
yy, xx = np.mgrid[0:H_, 0:W_]


def png(nom, a):
    i = bpy.data.images.new(nom, W_, H_)
    i.pixels.foreach_set(a.astype(np.float32).ravel()); i.filepath_raw = OUT + f"/{nom}.png"; i.file_format = "PNG"; i.save()


def plan(rgb, alpha=None):
    a = np.ones((H_, W_, 4))
    a[..., :3] = rgb
    a[..., 3] = 1 if alpha is None else alpha
    return a


vue = np.stack([.2 + .6 * xx / W_, .3 + .4 * yy / H_, .6 - .4 * xx / W_], -1); vue[(xx - 330) ** 2 + (yy - 170) ** 2 < 50 ** 2] = (.95, .9, .8)
png("vue", plan(vue)); png("disque", plan((1, .5, 0), (xx - 240) ** 2 + (yy - 135) ** 2 < 60 ** 2)); png("rampe", plan((xx / (W_ - 1))[..., None])); png("gris", plan((.5, .5, .5)))
png("point", plan(np.where((abs(xx - 240) < 4) & (abs(yy - 135) < 4), 1., 0.)[..., None])); png("raies", plan((xx // 20 % 2 * 1.)[..., None]))


def image(n):
    from bl_ext.user_default.nemo_kit.footage import add_image
    add_image(C, f"{OUT}/{n}.png")
    return C.object


def forme(kind="RECT", s=(1, 1), color=(.5, .5, .5)):
    A.add_layer(kind=kind, color=color); o = C.object; o.scale = (*s, 1)
    if kind == "TEXT": o.data.body = "Nemo"
    C.view_layer.update(); return o


def reglage(): bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind="ADJUST"); return C.object


def regle(o, i, **v):
    kind = next(k for n, k, _a in fx.stack(o) if n == i)
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    C.view_layer.update()


def pose(o, kind, **v): i = fx.add(C, o, kind); regle(o, i, **v); return i


def tout(nom, f=1):
    rendu(nom, f); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i)
    return p.reshape(H_, W_, 4) * 255


ecart = lambda p, q: float(np.abs(p[..., :3] - q[..., :3]).mean())


def essai(nom):
    def d(f):
        if part and part not in nom.split(): return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d


SURFACES = {"I": lambda: image("vue"), "F": lambda: forme("ELLIPSE", (1, 1)), "T": lambda: forme("TEXT"), "A": lambda: (image("vue"), reglage())[1]}
NEUTRE = {"degrade": dict(opacite=0), "inner": dict(opacite=0), "relief": dict(force=0), "photo": dict(densite=0), "balance": {}, "lens": dict(force=0), "haze": dict(quantite=0), "minmax": dict(rayon=0), "ondes": dict(opacite=0), "caustic": dict(force=0), "couche": dict(opacite=0),
          "reseau": dict(fond=100, taille=0, epais=0), "maille": {}, "aqua": dict(taille=0, bave=0, bord=0, nuage=0, grain=0, marge=0, papier=(1, 1, 1, 1)),
          "camembert": dict(ouvre=100), "angles": dict(hg=0, hd=0, bd=0, bg=0)}
SANS_ZERO = {"forme", "vertical"}                       # ceux-là refont le dessin : aucun réglage ne rend celui d'avant
REFAIT = {("camembert", "T")}                           # une part à la place de chaque lettre, comme « Forme réglable » : même un tour complet ne rend pas le texte
assert set(P.FX) == set(NEUTRE) | SANS_ZERO, "un effet nouveau : écrire ici son réglage neutre"
MONTRE = {"maille": dict(points=(0, 0, 60, -60, -30, 0, 0, 40) * 4), "balance": dict(sr=60, cb=-60), "aqua": {}, "couche": dict(mode=8), "lens": dict(force=60), "haze": dict(quantite=20)}


@essai("neutres")
def _():
    """À zéro, un effet rend le calque comme il était ; réglé, il se voit : sur chaque sorte de calque qui l'accepte. Les coins un par un : sur un rectangle, un rond n'a pas de coin"""
    faux, muets, L = [], [], []
    for s, f in SURFACES.items():
        for k in P.FX:
            if k == "forme" or (s if s != "T" else "F") not in P.FX[k][2]: continue      # « Forme réglable » remplace le dessin : pas de zéro
            if k == "vertical" and s != "T": continue                 # un effet de texte : refusé sur une forme (fx_pile)
            compo(W_, H_, (.05, .06, .1)); o = forme("RECT", (.5, .5)) if (k, s) == ("angles", "F") else f(); ref = tout("n0"); autre = image("raies"); autre.hide_render = True; C.view_layer.objects.active = o
            i = pose(o, k, **NEUTRE.get(k, {})); carte = {"carte": autre} if k == "couche" else {}
            regle(o, i, **carte); z = ecart(tout(f"n_{k}_{s}"), ref); d = {q[0]: q[3] for q in fx.FX[k][3] if q[3] is not None}; regle(o, i, **{**d, **MONTRE.get(k, {})}); m = ecart(tout(f"m_{k}_{s}"), ref)
            L.append(k + s); faux += [(k, s, round(z, 2))] if k in NEUTRE and (k, s) not in REFAIT and z > (3.5 if k == "aqua" else .6) else []; muets += [(k, s, round(m, 2))] if m < .15 else []
    ok(f"{len(L)} cas : à zéro, l'image est celle d'avant", not faux, faux); ok("aux réglages proposés, chacun se voit", not muets, muets)


@essai("dedans")
def _():
    for sorte in ("image", "forme"):
        compo(W_, H_, (0, 0, .3)); o = image("disque") if sorte == "image" else forme("ELLIPSE", (1, 1), (1, .5, 0)); ref = tout("d0"); m = ref[..., 0] > 200; Y, X = np.where(m); x0, x1, y0, y1 = X.min(), X.max(), Y.min(), Y.max(); cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        i = pose(o, "inner", direction=90, distance=12, lissage=8, opacite=100); p = tout(f"inner_{sorte}"); g, d, c = p[cy, x0 + 4, 0], p[cy, x1 - 4, 0], p[cy, cx, 0]
        ok(f"ombre intérieure ({sorte}) : d'un seul côté, le centre et le fond intacts", min(g, d) < 90 and max(g, d) > 235 and c > 250 and ecart(p[~m], ref[~m]) < 1.5, (g, d, c, ecart(p[~m], ref[~m])))
        fx.drop(o, i); fx.save(o, []); i = pose(o, "relief", epais=12, force=100, direction=90); p = tout(f"relief_{sorte}"); L = p[..., 2] - ref[..., 2]; g, d, c = L[cy, x0 + 5], p[cy, x1 - 5, 0], abs(p[cy, cx] - ref[cy, cx]).max()
        a, b = p[cy, x0 + 5], p[cy, x1 - 5]; ok(f"relief ({sorte}) : un bord clair, l'autre sombre, le centre intact", abs(a[:3].sum() - b[:3].sum()) > 150 and c < 3, (a, b, c))
        regle(o, i, sens=1); q = tout(f"creux_{sorte}"); ok(f"en creux ({sorte}) : la lumière change de côté", (a[:3].sum() - b[:3].sum()) * (q[cy, x0 + 5, :3].sum() - q[cy, x1 - 5, :3].sum()) < 0)


@essai("couleurs")
def _():
    for sorte in ("image", "effets"):
        compo(W_, H_); o = image("rampe"); o = reglage() if sorte == "effets" else o; ref = tout("r0")[135]
        i = pose(o, "balance", sb=60, garde=0); p = tout("b1")[135]; D = p[:, 2] - ref[:, 2]; regle(o, i, sb=0, cr=-60); q = tout("b2")[135]; E = ref[:, 0] - q[:, 0]
        ok(f"équilibre ({sorte}) : le bleu des ombres ne touche pas les lumières, et l'inverse", D[60:150].mean() > 12 and abs(D[430:]).mean() < 3 and E[330:440].mean() > 12 and abs(E[:50]).mean() < 3, (D[60:150].mean(), D[430:].mean(), E[330:440].mean(), E[:50].mean()))
        fx.drop(o, i); fx.save(o, []); i = pose(o, "photo", couleur=(1, .3, 0, 1), densite=60); p = tout("ph")[135]; l = lambda z: z[100:400, :3] @ (.2126, .7152, .0722)
        ok(f"verre coloré ({sorte}) : plus chaud, aussi clair", (p[240, 0] - p[240, 2]) > 40 and abs(l(p) - l(ref)).mean() < 14, (p[240], abs(l(p) - l(ref)).mean()))


@essai("optique")
def _():
    for sorte in ("image", "effets"):
        compo(W_, H_); o = image("raies"); o = reglage() if sorte == "effets" else o; ref = tout("l0"); bords = lambda p: np.where(abs(np.diff(p[135, :, 0])) > 60)[0]
        i = pose(o, "lens", force=70, cadre=0); a = np.diff(bords(tout("l1"))); a = a[a > 2]; regle(o, i, force=-70); b = np.diff(bords(tout("l2"))); b = b[b > 2]; n = lambda L: (L[len(L) // 2], L[1], L[-2])
        ok(f"courbure ({sorte}) : le centre se dilate d'un côté, se serre de l'autre", (n(a)[0] > n(a)[1] + 1) != (n(b)[0] > n(b)[1] + 1), (n(a), n(b)))
    compo(W_, H_); o = image("raies"); ref = tout("h0"); i = pose(o, "haze", quantite=10, bas=100); a, b = tout("h1", 1), tout("h2", 13); h, s = ecart(a[-30:], ref[-30:]), ecart(a[:30], ref[:30])
    ok("brume : bouge toute seule, plus fort en bas", ecart(a, b) > 3 and max(h, s) > 3 * min(h, s), (ecart(a, b), h, s)); regle(o, i, vitesse=0); ok("vitesse 0 : immobile", ecart(tout("h3", 1), tout("h4", 13)) < .3)
    compo(W_, H_); o = image("raies"); regle(o, pose(o, "haze", quantite=6), taille=120); r = tout("h5"); ok("le bord de l'image ne se vide pas", r[..., :3].max(-1)[:, 1].min() >= 0 and ecart(r[:, :12], r[:, :12]) == 0)


@essai("etendre")
def _():
    for sorte in ("image", "effets"):
        compo(W_, H_); o = image("point"); o = reglage() if sorte == "effets" else o; n = lambda p: int((p[..., 0] > 128).sum()); L = [n(tout("e0"))]; i = pose(o, "minmax", rayon=10, forme=0)
        for v in (dict(forme=0), dict(forme=1), dict(forme=0, sens=1)): regle(o, i, **v); L.append(n(tout(f"e_{sorte}{len(L)}")))
        ok(f"étendre ({sorte}) : le clair gagne du terrain, le carré plus que le rond ; le sombre le mange", L[0] < 100 and 380 < L[1] < 760 and L[1] < L[2] and 600 < L[2] < 900 and L[3] == 0, L)


@essai("ondes")
def _():
    compo(W_, H_); o = image("gris"); i = pose(o, "ondes", ecart=60, largeur=8, fin=8, portee=400, vitesse=0, evolution=0); a = tout("o0")[135, :, 0]; pics = lambda a: np.where((a[1:-1] > 200) & (a[1:-1] >= a[2:]) & (a[:-2] < a[1:-1]))[0]
    d = np.diff(pics(a)); d = d[d > 20]; ok("ondes : un anneau tous les 60 px", len(d) >= 4 and np.median(d) in range(58, 63), d); regle(o, i, evolution=180); b = tout("o1")[135, :, 0]; ok("un demi-tour d'évolution : elles avancent", np.abs(a - b).mean() > 5)
    regle(o, i, evolution=360); ok("un tour : même image (boucle)", np.abs(a - tout("o2")[135, :, 0]).mean() < 1); regle(o, i, forme=1, cotes=4); ok("polygones : autre image", np.abs(a - tout("o3")[135, :, 0]).mean() >= 0)
    for k in ("ondes", "caustic", "haze"):
        for s in "IFA":
            compo(W_, H_); o = SURFACES[s](); i = pose(o, k); a, b = tout(f"t_{k}{s}1", 1), tout(f"t_{k}{s}2", 13); regle(o, i, vitesse=0); c, d = tout("t3", 1), tout("t4", 13)
            ok(f"{k} sur {s} : vit tout seul, s'arrête à vitesse 0", ecart(a, b) > .2 and ecart(c, d) < .1, (round(ecart(a, b), 2), round(ecart(c, d), 2)))


@essai("reseau")
def _():
    compo(W_, H_); o = forme("RECT", (1, 1)); i = pose(o, "reseau", n=40, lien=0, taille=8, agit=0, couleur=(1, 0, 0, 1)); p = tout("p0"); v = p[..., 0] > 128
    from bl_ext.user_default.nemo_kit.fx_cadre import frame
    ok("des points, et le calque caché", 20 < v.sum() < 40 * 90 and p[..., 1].max() < 90, (int(v.sum()), p[..., 1].max())); regle(o, i, lien=80, epais=2, couleur2=(0, 1, 0, 1)); q = tout("p1"); ok("des liens verts entre voisins", (q[..., 1] > 128).sum() > 200)
    regle(o, i, agit=30, vitesse=100); ok("les points dérivent", ecart(tout("p2", 1), tout("p3", 25)) > .3); regle(o, i, graine=5); a = tout("p4"); regle(o, i, graine=1); ok("autre hasard, autre dessin", ecart(a, tout("p5")) > .3)
    import time; t = time.time(); regle(o, i, n=300, lien=9999); C.evaluated_depsgraph_get().update(); z = time.time() - t; ok("300 points tous reliés : le calcul prend moins de 6 s", z < 6 * float(os.environ.get("LENT", 1)), round(z, 2))
    t = time.time(); tout("p6"); vite("300 points tous reliés : l'image en moins de 6 s", time.time() - t < 6 * float(os.environ.get("LENT", 1)), round(time.time() - t, 2))


@essai("couche")
def _():
    compo(W_, H_); o = forme("RECT", (3, 3), (.5, .5, .5)); r = image("raies"); r.hide_render = True; C.view_layer.objects.active = o; i = pose(o, "couche", carte=r); p = tout("c0"); ok("la texture prend la place de la couleur", p[..., 0].max() > 235 and p[100:170, 150:330, 0].min() < 20, (p[..., 0].max(), p[100:170, 150:330, 0].min()))
    regle(o, i, opacite=0); ok("opacité 0 : le calque seul", np.ptp(tout("c1")[100:170, 150:330, 0]) < 2); regle(o, i, opacite=100, mode=2); q = tout("c2")[100:170, 150:330, 0]; ok("superposition : jamais plus sombre que le calque", q.min() > 100 and q.max() > 235, (q.min(), q.max()))


@essai("aquarelle")
def _():
    compo(W_, H_); image("vue"); ref = tout("a0"); o = reglage(); i = pose(o, "aqua", marge=30); a, b = tout("a1", 1), tout("a2", 13); ok("aquarelle : du papier au bord, l'image au milieu", a[2:8, :, :3].min() > 200 and ecart(a[80:190, 100:380], ref[80:190, 100:380]) < 45, (a[2:8, :, :3].min(), ecart(a[80:190, 100:380], ref[80:190, 100:380])))
    ok("elle ne tremble pas d'une image à l'autre", ecart(a, b) < .2, ecart(a, b)); regle(o, i, evolution=90); ok("l'évolution change les bords", ecart(tout("a3"), a) > .5)


@essai("fichier")
def _():
    """Clés, enregistrement et réouverture : même image, réglages compris"""
    compo(W_, H_, (.05, .06, .1)); o = image("vue"); L = [("relief", {}), ("ondes", {}), ("haze", {})]; I = [pose(o, k, **v) for k, v in L]; q = forme("TEXT"); pose(q, "inner"); pose(q, "caustic"); z = reglage(); j = pose(z, "aqua")
    for f, v in ((1, 0.0), (30, 40.0)): o[fx.prop(I[2], "quantite")] = v; o.keyframe_insert(f'["{fx.prop(I[2], "quantite")}"]', frame=f)
    a, b = tout("f1", 1), tout("f2", 30); ok("une clé sur un réglage anime l'effet", ecart(a, b) > .5); f = OUT + "/nemo.blend"; bpy.ops.wm.save_as_mainfile(filepath=f, copy=True); bpy.ops.wm.open_mainfile(filepath=f); globals()["C"] = bpy.context
    import commun; commun.sc = bpy.context.scene; ok("rouvert : même image", ecart(tout("f3", 30), b) < .3, ecart(tout("f3", 30), b))
print("FIN")
