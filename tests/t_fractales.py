"""Les sept effets « Fractales » : chacun se voit sur une image, une forme et un texte, s'efface à opacité nulle, et chaque choix de ses listes fait son propre dessin"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fract_noeuds, fract_table as T
C, A = bpy.context, bpy.ops.nemo_kit
W_, H_, part = 240, 136, os.environ.get("PARTIE", "")


def image():
    from bl_ext.user_default.nemo_kit.footage import add_image
    yy, xx = np.mgrid[0:H_, 0:W_]; a = np.ones((H_, W_, 4), np.float32); a[..., 0] = xx / W_ * .8 + .1; a[..., 1] = yy / H_ * .6 + .2; a[..., 2] = ((xx // 20 + yy // 20) % 2) * .7
    i = bpy.data.images.new("fract_tons", W_, H_); i.pixels.foreach_set(a.ravel()); i.filepath_raw = OUT + "/fract_tons.png"; i.file_format = "PNG"; i.save()
    bpy.ops.object.select_all(action="DESELECT"); add_image(C, OUT + "/fract_tons.png"); return C.object


def forme(kind="SOLID"):
    bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind=kind, color=(.7, .4, .1)); o = C.object
    if kind == "TEXT": o.data.body = "Nemo"; o.scale = (.5,) * 3
    if kind == "ELLIPSE": o.scale = (.35,) * 3
    C.view_layer.update(); return o


def regle(o, i, kind, **v):
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    C.view_layer.update()


def pose(o, kind, **v):
    i = fx.add(C, o, kind); regle(o, i, kind, **v); return i


def neuf(kind, sorte="SOLID", **v):
    compo(W_, H_, (.05, .06, .1)); o = forme(sorte) if sorte != "IMAGE" else image(); return o, pose(o, kind, **v)


def tout(nom, f=1):
    rendu("fract_" + nom, f); i = bpy.data.images.load(f"{OUT}/fract_{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i)
    return p.reshape(H_, W_, 4)[..., :3] * 255


ecart = lambda p, q: float(np.abs(p - q).mean())
panne = lambda p: bool(((p[..., 0] > 250) & (p[..., 1] < 4) & (p[..., 2] > 250)).mean() > .02)


def essai(nom):
    def d(f):
        if part and nom not in part.split(","): return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d


def surface(sorte):
    for kind in T.KINDS:
        compo(W_, H_, (.05, .06, .1)); o = image() if sorte == "IMAGE" else forme(sorte); ref = tout(f"{sorte}0"); i = pose(o, kind); p = tout(f"{sorte}_{kind}")
        dehors = ecart(p[:6, :6], ref[:6, :6])
        ok(f"{kind} sur {sorte} : il se voit", ecart(p, ref) > 1 and not panne(p), ecart(p, ref))
        if sorte != "IMAGE": ok(f"{kind} sur {sorte} : rien ne déborde du calque", dehors < .5, dehors)
        regle(o, i, kind, opacite=0); z = ecart(tout(f"{sorte}n_{kind}"), ref); ok(f"{kind} sur {sorte} : opacité nulle, le calque d'origine", z < .6, z)


for s_ in ("IMAGE", "ELLIPSE", "TEXT"):
    essai(s_.lower())(lambda s=s_: surface(s))


def choix(kind, key, **v):
    """Chaque choix de la liste donne une image à lui, avec du détail"""
    vus = {}
    o, i = neuf(kind, **v)
    for n, nom in enumerate(T.CHOICE[kind, key]):
        regle(o, i, kind, **{key: n}); p = tout(f"{kind}_{key}{n}"); ok(f"{kind}, {key} « {nom} » : un vrai dessin", p.std() > 6 and not panne(p), p.std())
        for m, q in vus.items(): ok(f"{kind}, {key} : « {nom} » n'est pas « {m} »", ecart(p, q) > .4, ecart(p, q)) if ecart(p, q) <= .4 else None
        vus[nom] = p
    ok(f"{kind}, {key} : {len(vus)} dessins différents", all(ecart(a, b) > .4 for x, a in vus.items() for y, b in vus.items() if x < y))


essai("formules1")(lambda: choix("fractale", "formule", finesse=0))
essai("formules2")(lambda: (choix("fractale", "graines", julia=1, finesse=0, cr=.3, ci=-.5), choix("fractale", "lieu", finesse=0, zoom=0, re=.3, im=.5)))
essai("couleurs")(lambda: (choix("fractale", "couleurs", julia=1, finesse=0), choix("fractale", "palette", finesse=0)))
essai("puissances")(lambda: (choix("fractale", "degre", finesse=0), choix("fractale", "relief", finesse=0), choix("lyapunov", "suite", finesse=0), choix("lyapunov", "relief"), choix("newton", "relief")))
essai("figures")(lambda: (choix("fracgeo", "figure", coeur=1, echelle=2.3, branches=7), choix("fracgeo", "trait", figure=6), choix("apollon", "figure")))
essai("volumes")(lambda: choix("frac3d", "figure", finesse=0))
essai("bruits")(lambda: (choix("bruit", "genre"), choix("bruit", "melange", opacite=80), choix("bruit", "sortie", con=300)))


@essai("vie")
def _():
    o, i = neuf("bruit", vitesse=100, boucle=1); a, b, c = tout("b1", 1), tout("b13", 13), tout("b26", 26)
    ok("bruit : il évolue", ecart(a, b) > 2, ecart(a, b)); ok("bruit : la boucle se referme au pixel près", ecart(a, c) < .4, ecart(a, c))
    for kind, v in (("fractale", dict(vitesse=100)), ("fractale", dict(julia=1, danse=100)), ("newton", dict(vitesse=100)), ("lyapunov", dict(vitesse=100)), ("fracgeo", dict(figure=7, balance=100)), ("apollon", dict(cvite=300)), ("frac3d", dict(tvite=10, finesse=0))):
        o, i = neuf(kind, **v); a, b = tout("v1", 1), tout("v2", 20); ok(f"{kind} : {next(iter(v if len(v) < 2 else list(v)[-1:]))} le fait vivre", ecart(a, b) > .5, ecart(a, b))


@essai("zoom")
def _():
    o, i = neuf("fractale", lieu=2, zoom=17, finesse=3); p = tout("z17"); fin = float(np.abs(np.diff(p, axis=1)).mean()); plat = float((np.abs(np.diff(p, axis=1)).sum(-1) == 0).mean())
    ok("zoom 17 : encore du détail, sans gros carrés", fin > 2 and plat < .4, (fin, plat))
    regle(o, i, "fractale", zoom=17.5); ok("le zoom avance entre deux crans", ecart(tout("z175"), p) > 1)
    o, i = neuf("fracgeo", etapes=3); a = tout("e3"); regle(o, i, "fracgeo", etapes=3.5); b = tout("e35"); regle(o, i, "fracgeo", etapes=4); c = tout("e4")
    ok("une étape entamée est entre les deux", 0 < ecart(a, b) and 0 < ecart(b, c) and ecart(a, c) > .2, (ecart(a, b), ecart(b, c), ecart(a, c)))


@essai("vide")
def _():
    compo(W_, H_, (.05, .06, .1)); rien = tout("rien")
    for kind, v in (("fractale", dict(trou=100)), ("lyapunov", dict(trou=100)), ("fracgeo", dict(fond=0)), ("apollon", dict(fond=0, figure=1)), ("frac3d", dict(fond=0, halo=0, finesse=0))):
        compo(W_, H_, (.05, .06, .1)); o = forme(); i = pose(o, kind, **v); p = tout(f"vide_{kind}"); vu = (np.abs(p - rien).sum(-1) < 6).mean()
        ok(f"{kind} : on voit derrière par endroits, pas partout", .02 < vu < .98, vu)


@essai("reglages")
def _():
    for kind in sorted(T.KINDS):
        t, L = {t.KIND: t for t in T.TABLES}[kind], [q[0] for q in fx.FX[kind][3]]
        ok(f"{kind} : aucun réglage en double", len(L) == len(set(L))); ok(f"{kind} : tous ses réglages sont dans un groupe", sum(len(g[3]) for g in t.GROUPS) == len(L))
        for key in [q for k, q in T.CHOICE if k == kind]:
            ok(f"{kind}.{key} : autant de choix que de valeurs", next(q[5] for q in fx.FX[kind][3] if q[0] == key) == len(T.CHOICE[kind, key]) - 1)
        cache = {q for q in L if t.idle(q, lambda k: next(q[3] for q in fx.FX[kind][3] if q[0] == k))}; ok(f"{kind} : des réglages restent toujours à l'écran", len(L) - len(cache) > 8, cache)
    ok("une suite de couleurs par palette", len(fract_noeuds.ARRETS) == len(T.PALETTES)); o, i = neuf("fractale"); o2 = forme("TEXT"); o2.data.align_x = "LEFT"; C.view_layer.update(); j = pose(o2, "fractale"); ok("la fractale se place au milieu de son calque", abs(o2[fx.prop(j, "x")]) > 10, o2[fx.prop(j, "x")])


print("FINI", flush=True)
