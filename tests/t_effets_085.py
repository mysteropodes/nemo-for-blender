"""Les effets de la 0.8.5 : chacun mesuré sur une image, une forme, un texte et un calque d'effets"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_pile, fx_table_085 as P
C, A = bpy.context, bpy.ops.nemo_kit
W_, H_, part = 480, 270, os.environ.get("PARTIE", "")
yy, xx = np.mgrid[0:H_, 0:W_]


def png(nom, rgb):
    a = np.ones((H_, W_, 4), np.float32); a[..., :3] = rgb
    i = bpy.data.images.new(nom, W_, H_); i.pixels.foreach_set(a.ravel()); i.filepath_raw = OUT + f"/{nom}.png"; i.file_format = "PNG"; i.save()


vue = np.stack([.2 + .6 * xx / W_, .3 + .4 * yy / H_, .6 - .4 * xx / W_], -1); vue[(xx - 330) ** 2 + (yy - 170) ** 2 < 50 ** 2] = (.95, .9, .8)
png("vue", vue); png("rampe", (xx / (W_ - 1))[..., None]); png("gris", (.5, .5, .5)); png("orange", (.9, .5, .1)); png("raies", (xx // 20 % 2 * 1.)[..., None]); png("moitie", (xx > 240)[..., None] * 1.)


def image(n):
    from bl_ext.user_default.nemo_kit.footage import add_image
    add_image(C, f"{OUT}/{n}.png"); return C.object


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


def scene(sorte, n):
    """L'image n seule, ou sous un calque d'effets"""
    compo(W_, H_); o = image(n); return reglage() if sorte == "effets" else o


SURFACES = {"I": lambda: image("vue"), "F": lambda: forme("ELLIPSE", (1, 1), (.8, .4, .2)), "T": lambda: forme("TEXT", (1, 1), (.8, .4, .2)), "A": lambda: (image("vue"), reglage())[1]}
NEUTRE = {"mixer": {}, "palette": dict(melange=100), "trame": dict(melange=100), "tramage": dict(melange=100, taille=1), "ascii": dict(melange=100), "crt": dict(force=0, masque=0, bande=0, scintille=0, gain=100), "vhs": dict(bave=0, ondule=0, bandes=0, bas=0, neige=0, delave=0), "glitch": dict(quantite=0),
          "rvb": dict(quantite=0), "ripple": dict(hauteur=0), "boil": dict(quantite=0), "etire": dict(longueur=0), "cannele": dict(force=0, relief=0), "cells": dict(opacite=0), "speed": dict(opacite=0), "stars": dict(force=0), "fluide": dict(opacite=0), "brule": dict(fin=0)}
BLOCS = {"ascii"}                                       # l'image est lue case par case : même mélangée à fond, elle garde ses cases
MONTRE = {"mixer": dict(rr=0, rb=100), "brule": dict(fin=50), "rvb": dict(quantite=30), "glitch": dict(chance=100), "speed": dict(dedans=60), "stars": dict(ecart=30), "boil": dict(quantite=10)}
assert set(P.FX) == set(NEUTRE), "un effet nouveau : écrire ici son réglage neutre"


def neutres(s, tour):
    """À zéro, un effet rend le calque comme il était ; réglé, il se voit"""
    faux, muets, K = [], [], [k for k in P.FX if (s if s != "T" else "F") in P.FX[k][2]][tour::2]
    for n, k in enumerate(K):
        compo(W_, H_, (.05, .06, .1)); o = SURFACES[s](); ref = ref if n else tout("n0"); i = pose(o, k, **NEUTRE[k]); z = ecart(tout(f"n_{k}_{s}"), ref)
        regle(o, i, **{**{q[0]: q[3] for q in fx.FX[k][3] if q[0] not in "xy"}, **MONTRE.get(k, {})}); m = ecart(tout(f"m_{k}_{s}"), ref)
        faux += [(k, round(z, 2))] if z > .6 and k not in BLOCS else []; muets += [(k, round(m, 2))] if m < .15 else []
    ok(f"{s} : {len(K)} effets, à zéro l'image est celle d'avant", len(K) > 5 and not faux, faux); ok(f"{s} : réglé, chacun se voit", not muets, muets)


for s_ in "IFTA":
    for t_ in (0, 1): essai(f"neutres_{s_}{t_}")(lambda s_=s_, t_=t_: neutres(s_, t_))


@essai("couleurs")
def _():
    for sorte in ("image", "effets"):
        o = scene(sorte, "orange"); a = tout("c0")[135, 240]; i = pose(o, "mixer", rr=0, rb=100, bb=0, br=100); b = tout("c1")[135, 240]; ok(f"mélangeur ({sorte}) : le rouge et le bleu échangés, au pixel près", abs(b[:3] - a[[2, 1, 0]]).max() < 3, (a, b))
        o = scene(sorte, "rampe"); K = [(1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1), (1, 1, 0, 1), (0, 1, 1, 1)]; i = pose(o, "palette", **{f"c{n + 1}": c for n, c in enumerate(K)}); p = tout("p0")[135]; at = [6, 120, 240, 360, 473]
        place = lambda x: ((x / 479 + .055) / 1.055) ** (2.4 / 2.2) * 4 if x > 20 else (x / 479 / 12.92) ** (1 / 2.2) * 4      # du sRVB à la clarté : quatre pas d'une couleur à l'autre
        dit = lambda x, d: [255 * sum(max(0, 1 - abs((place(x) + d - n + 2.5) % 5 - 2.5)) * c[j] for n, c in enumerate(K)) for j in range(3)]
        ok(f"couleurs en cycle ({sorte}) : la première dans le noir, la dernière dans le blanc", all(abs(p[x, :3] - dit(x, 0)).max() < 14 for x in at) and p[6, 0] > 200 and p[473, 1] > 240, [(p[x, :3].round(), dit(x, 0)) for x in at])
        regle(o, i, phase=72); q = tout("p1")[135]; ok(f"un cinquième de tour ({sorte}) : chacune prend la place de la suivante", all(abs(q[x, :3] - dit(x, 1)).max() < 14 for x in at), [(q[x, :3].round(), dit(x, 1)) for x in at])
        regle(o, i, phase=360); ok(f"un tour ({sorte}) : la même image", ecart(tout("p2")[None, 135], p[None]) < .5)


@essai("trames")
def _():
    for sorte in ("image", "effets"):
        o = scene(sorte, "rampe"); i = pose(o, "trame", encre=(0, 0, 0, 1), papier=(1, 1, 1, 1), taille=20); part_ = lambda p, a, b: float((p[:, a:b, 0] > 188).mean())
        for n, f in enumerate(("ronds", "lignes", "carrés")):
            regle(o, i, forme=n); p = tout(f"tr_{sorte}{n}"); L = [part_(p, a, a + 60) for a in (0, 120, 210, 300, 420)]; ok(f"trame, {f} ({sorte}) : plus de papier là où c'est clair, la moitié au milieu", all(x <= y + .01 for x, y in zip(L, L[1:])) and L[0] < .15 and L[-1] > .85 and .38 < L[2] < .62, [round(x, 2) for x in L])
        o = scene(sorte, "orange"); i = pose(o, "trame", encres=2, taille=8, papier=(1, 1, 1, 1)); m = tout("tr_q")[60:200, 100:380, :3].mean((0, 1)); ok(f"quatre encres ({sorte}) : de loin, la même teinte", m[0] > m[1] + 20 > m[2] + 40, m)
        o = scene(sorte, "rampe"); i = pose(o, "tramage", taille=6, niveaux=2, sombre=(0, 0, 0, 1), clair=(1, 1, 1, 1)); p = tout(f"di_{sorte}")[..., 0]; L = [float((p[:, a:a + 48] > 128).mean()) for a in range(0, 480, 48)]
        ok(f"pixels tramés ({sorte}) : deux couleurs, et la clarté gardée", ((p > 20) & (p < 235)).mean() < (.02 if sorte == "effets" else .25) and all(abs(x - (n + .5) / 10) < .08 for n, x in enumerate(L)), ([round(x, 2) for x in L], float(((p > 20) & (p < 235)).mean())))
        g = np.where(abs(np.diff(p, axis=1)).max(0) > 128)[0] + 1; ok(f"ses pixels ont tous la même taille ({sorte})", len(g) > 40 and len(set(g % 6)) == 1, sorted(set(g % 6)))
        o = scene(sorte, "moitie"); i = pose(o, "ascii", taille=24, encres=1, couleur=(1, 1, 1, 1)); p = tout(f"as_{sorte}")[..., 0] > 128; ok(f"caractères ({sorte}) : rien dans le noir, des signes pleins dans le blanc", p[:, :222].mean() < .001 and .25 < p[:, 258:].mean() < .6, (p[:, :222].mean(), p[:, 258:].mean()))
        regle(o, i, jeu=1, inverse=1); q = tout(f"ac_{sorte}")[..., 0] > 128; ok(f"chiffres, dans le sombre ({sorte})", q[:, 258:].mean() < .001 and q[:, :222].mean() > .2, (q[:, 258:].mean(), q[:, :222].mean()))


@essai("glyphes")
def _():
    """Chaque caractère sort des nœuds comme il est dessiné, point par point"""
    from bl_ext.user_default.nemo_kit import fx_trames as T
    for nom, jeu in (("signes", T.SIGNS), ("chiffres", T.DIGITS)):
        for sorte in ("image", "effets"):
            faux = []
            for n, g in enumerate(jeu):
                y = (n + .5) / 10; png(f"ton{n}", (y, y, y)); o = scene(sorte, f"ton{n}"); pose(o, "ascii", taille=80, jeu=int(nom == "chiffres"), encres=1, couleur=(1, 1, 1, 1)); p = tout("gl")[..., 0]
                vu = "|".join("".join("#" if p[H_ - 1 - (135 + r * 10 + 5), 240 + c * 10 + 5] > 128 else "." for c in range(5)) for r in range(7)); faux += [(n, vu)] if vu != g else []
            ok(f"{nom} ({sorte}) : les dix sont justes", not faux, faux)


@essai("bouge")
def _():
    for sorte in ("image", "effets"):
        o = scene(sorte, "moitie"); i = pose(o, "etire", x=-100, angle=90, longueur=80); bord = lambda p: int(np.argmax(p[135, :, 0] > 128)); L = [bord(tout("et"))]; regle(o, i, longueur=0); L.append(bord(tout("et"))); ok(f"pixels étirés ({sorte}) : la suite avance de la longueur", abs(L[0] - L[1] - 80) < 2, L)
        o = scene(sorte, "moitie"); i = pose(o, "rvb", quantite=20, angle=90); p = tout("rv")[135]; a = [int(np.argmax(p[:, c] > 128)) for c in range(3)]; ok(f"couleurs décalées ({sorte}) : rouge d'un côté, bleu de l'autre, vert en place", [a[0] - a[1], a[2] - a[1]] == [20, -20] or max(abs(a[0] - a[1] - 20), abs(a[2] - a[1] + 20)) < 2, a)
        o = scene(sorte, "moitie"); i = pose(o, "glitch", quantite=80, taille=30, chance=60, cadence=10); a, b, c = tout("gc1", 1), tout("gc2", 2), tout("gc3", 6); L = [bord(np.roll(a, 135 - y, 0)) for y in range(5, 265, 10)]
        ok(f"image brouillée ({sorte}) : les bandes sautent chacune à leur place, dix fois par seconde", len(set(L)) > 4 and ecart(a, c) > 1 and ecart(a, b) < .1, (L, ecart(a, b), ecart(a, c))); regle(o, i, cadence=0); ok(f"cadence 0 ({sorte}) : immobile", ecart(tout("gc4", 1), tout("gc5", 20)) < .1)
        o = scene(sorte, "raies"); i = pose(o, "boil", quantite=6, cadence=12.5, n=3); L = [tout(f"bo{f}", f) for f in (1, 2, 3, 7)]; ok(f"dessin qui tremble ({sorte}) : tenu deux images, trois dessins en boucle", ecart(L[0], L[3]) < .1 < 1 < max(ecart(L[0], L[1]), ecart(L[0], L[2])), [round(ecart(L[0], q), 2) for q in L[1:]])


@essai("vit0 vit1")
def _():
    for k in ("crt", "ripple", "cells") if part == "vit0" else ("stars", "fluide", "vhs") if part else ("crt", "ripple", "cells", "stars", "fluide", "vhs"):
        for s in "IFA":
            if s not in P.FX[k][2]: continue
            compo(W_, H_); o = SURFACES[s](); i = pose(o, k); a, b = tout(f"t_{k}{s}1", 1), tout(f"t_{k}{s}2", 13); regle(o, i, vitesse=0); c, d = tout("t3", 1), tout("t4", 13); regle(o, i, evolution=360); e = tout("t5")
            ok(f"{k} sur {s} : vit tout seul, s'arrête à vitesse 0" + ("" if k in {"crt", "vhs"} else ", boucle en un tour"), ecart(a, b) > .1 and ecart(c, d) < .1 and (k in {"crt", "vhs"} or ecart(c, e) < .4), (round(ecart(a, b), 2), round(ecart(c, d), 2), round(ecart(c, e), 2)))


@essai("motifs")
def _():
    for sorte in ("image", "effets"):
        o = scene(sorte, "gris"); i = pose(o, "speed", dedans=80, n=60, couleur=(1, 0, 0, 1), hasard=0, largeur=60); p = tout(f"sp_{sorte}"); d = np.hypot(xx - 239.5, yy - 134.5); m = p[..., 1] < 60; ok(f"lignes de vitesse ({sorte}) : le centre reste libre", m[d < 78].sum() == 0 and m[d > 200].mean() > .35, (int(m[d < 78].sum()), m[d > 200].mean()))
        t = np.linspace(-np.pi, np.pi, 7200, endpoint=False); L = m[(134.5 - 125 * np.sin(t)).round().astype(int), (239.5 + 125 * np.cos(t)).round().astype(int)]; n = int((L & ~np.roll(L, 1)).sum()); ok(f"il y en a autant que demandé ({sorte})", abs(n - 60) <= 3, n)
        o = scene(sorte, "gris"); i = pose(o, "cells", look=2, taille=60, bord=4, hasard=0, b=(1, 0, 0, 1), vitesse=0); p = tout(f"ce_{sorte}")[..., 1] < 60; g = np.where(p.mean(0) > .9)[0]; g = g[(g > 5) & (g < 475)]; ok(f"cellules sans désordre ({sorte}) : une grille au pas demandé", len({x // 30 for x in g + 15}) == 7 and all(min(x % 60, -x % 60) <= 2 for x in g), g)
        o = scene(sorte, "gris"); i = pose(o, "brule", fin=0) if sorte == "image" else None
        if i:
            V = []
            for f in (0, 25, 50, 75, 100): regle(o, i, fin=f); V.append(float((tout(f"br{f}")[..., 3] > 128).mean()) if sc.render.film_transparent else float((tout(f"br{f}")[..., :3].max(-1) > 12).mean()))
            ok("papier brûlé : intact à 0, parti à 100, de moins en moins entre les deux", V[0] > .99 and V[-1] < .01 and all(a >= b for a, b in zip(V, V[1:])) and .2 < V[2] < .9, [round(v, 2) for v in V])


@essai("trous")
def _():
    """Sous un calque d'effets, ce qui est transparent le reste ; un effet qui déplace emporte la transparence"""
    for k in P.FX:
        if "A" not in P.FX[k][2]: continue
        compo(W_, H_); sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"; forme("ELLIPSE", (.4, .4), (1, .5, .1)); f = [o for o in sc.objects if o.get("ak_fond") or o.name.startswith("Fond")]; [setattr(o, "hide_render", True) for o in f]
        a = tout("al0")[..., 3]; q = reglage(); pose(q, k, **{**NEUTRE[k], **({"melange": 0} if "melange" in NEUTRE[k] else {})}); b = tout(f"al_{k}")[..., 3]
        ok(f"{k} : le vide reste vide, le plein reste plein", a[:20].max() == 0 and b[:20].max() < 3 and b[125:145, 230:250].min() > 250 and (k in {"tramage", "ascii"} or abs(a - b).mean() < 1.5), (a.min(), b[:20].max(), abs(a - b).mean()))


@essai("fichier")
def _():
    """Clés, enregistrement et réouverture : même image, réglages compris"""
    compo(W_, H_, (.05, .06, .1)); o = image("vue"); i = pose(o, "cannele"); pose(o, "trame", taille=20); q = forme("TEXT"); pose(q, "boil"); pose(q, "fluide"); z = reglage(); pose(z, "crt"); pose(z, "vhs")
    for f, v in ((1, 0.0), (30, 160.0)): o[fx.prop(i, "force")] = v; o.keyframe_insert(f'["{fx.prop(i, "force")}"]', frame=f)
    a, b = tout("f1", 1), tout("f2", 30); ok("une clé sur un réglage anime l'effet", ecart(a, b) > .5); f = OUT + "/e085.blend"; bpy.ops.wm.save_as_mainfile(filepath=f, copy=True); bpy.ops.wm.open_mainfile(filepath=f); globals()["C"] = bpy.context
    import commun; commun.sc = bpy.context.scene; ok("rouvert : même image", ecart(tout("f3", 30), b) < .3, ecart(tout("f3", 30), b))
print("FIN")
