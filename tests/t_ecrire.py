"""L'effet Écriture : l'ordre des traits, la découpe des lettres, l'encre qui avance sans jamais sortir du texte, les réglages, et le texte qu'on retape ou qu'on agrandit"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import ecrire, ecrire_glyphe as glyphe, ecrire_pose as pose, fx, fx_pile, text_noeuds
from bl_ext.user_default.nemo_kit.reperes import T
C, A = bpy.context, bpy.ops.nemo_kit
W, H = 480, 200


def essai(f):
    try:
        f()
    except Exception:
        traceback.print_exc(); ok(f.__name__, False, "exception")


def texte(body="Hello", taille=1.0, **v):
    compo(W, H, (0, 0, 0)); sc.frame_end = 60; sc.frame_set(1); sc.eevee.taa_render_samples = 4
    A.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object
    o.data.body, o.data.size, o.data.align_x, o.data.align_y = body, taille, "LEFT", "TOP_BASELINE"
    o.location.x, o.location.y = -2.2, .1
    i = fx.add(C, o, "ecrire"); regle(o, i, **v)
    return o, i


def regle(o, i, **v):
    for k, z in v.items(): o[fx.prop(i, k)] = float(z)
    o.update_tag(); C.view_layer.update()


def image(f=1):
    rendu("ecrire", f)
    i = bpy.data.images.load(os.path.join(OUT, "ecrire.png"), check_existing=False); i.colorspace_settings.name = "Non-Color"
    a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i)
    return a.reshape(H, W, 4)[::-1, :, :3]


def table(o, nom):
    q = o[pose.KEY].data.attributes[nom].data; a = np.empty(len(q), np.int32 if nom == ecrire.GLYPH else np.float32); q.foreach_get("value", a)
    return a[:len(o.data.body)]


@essai
def ordre():
    L = glyphe.cut(None, "H")["lines"]
    ok("H : trois traits", len(L) == 3, len(L))
    (a, b), (c, d), (e, f) = ((P[0], P[-1]) for P in L)
    ok("H : les deux montants de haut en bas, puis la barre", a[1] > b[1] and c[1] > d[1] and a[0] < c[0] and f[0] > e[0] and abs(e[1] - f[1]) < .1, L)
    P = glyphe.cut(None, "o")["lines"]
    ok("o : un seul trait, qui part du haut vers la gauche", len(P) == 1 and P[0][0][1] > P[0][:, 1].mean() and P[0][len(P[0]) // 4][0] < P[0][0][0], len(P))
    P = glyphe.cut(None, "i")["lines"]
    ok("i : le trait, puis le point", len(P) == 2 and P[1][:, 1].mean() > P[0][:, 1].max(), len(P))
    P = glyphe.cut(None, "é")["lines"]
    ok("é : l'accent vient en dernier", P[-1][:, 1].min() > P[0][:, 1].max() - .05, len(P))


@essai
def decoupe():
    aire = lambda P: ((P[:, 0] * np.roll(P[:, 1], -1) - P[:, 1] * np.roll(P[:, 0], -1)).sum()) / 2
    for c in "Rg8é&":
        q = glyphe.cut(None, c)
        plein, somme = abs(sum(aire(L) for L in q["loops"])), sum(abs(aire(q["V"][f])) for f in q["F"])
        ok(f"« {c} » : la découpe couvre toute la lettre, sans se chevaucher", abs(plein - somme) < plein * 2e-3, (plein, somme))
        ok(f"« {c} » : l'encre va toujours de l'avant", (q["TA"] <= q["T"] + 1e-6).all() and all(q["T"][f].max() >= t - 1e-6 for f, t in zip(q["F"], q["T0"])))
    ok("une espace ne s'écrit pas", glyphe.cut(None, " ") is None)


@essai
def avance():
    o, i = texte(doux=0)
    plein = image()
    fx.save(o, []); nu = image()
    ok("le texte fini est le texte d'origine", np.abs(plein - nu).max() < .02, float(np.abs(plein - nu).max()))
    o, i = texte(doux=0, fin=0)
    ok("rien n'est écrit au départ", image().max() < .02)
    vu = []
    for p in (15, 40, 70, 95):
        regle(o, i, fin=p); a = image(); vu.append((a[..., 0] > .5).sum())
        ok(f"à {p} %, rien ne sort du texte", ((a[..., 0] > .5) & (nu[..., 0] < .1)).sum() <= 3, int(((a[..., 0] > .5) & (nu[..., 0] < .1)).sum()))
    ok("l'encre ne fait qu'avancer", vu[0] > 0 and all(x < y for x, y in zip(vu, vu[1:])) and vu[-1] < (nu[..., 0] > .5).sum(), vu)
    regle(o, i, fin=40); a = image(); x = np.flatnonzero((nu[..., 0] > .5).any(0))
    ok("la première lettre est finie, la dernière n'a pas commencé", (np.abs(a - nu)[:, :x[0] + 50] < .1).all() and a[:, x[-1] - 30:].max() < .02)
    regle(o, i, doux=30); b = image()
    ok("l'encre douce : un dégradé au bout du trait", ((b[..., 0] > .1) & (b[..., 0] < .8)).sum() > ((a[..., 0] > .1) & (a[..., 0] < .8)).sum())
    ok("aucun avertissement", not [w.message for m in o.modifiers for w in m.node_warnings], [w.message for m in o.modifiers for w in m.node_warnings])


@essai
def reglages():
    o, i = texte("ab cd\nef")
    a, d = table(o, ecrire.START), table(o, ecrire.LAST)
    ok("une lettre après l'autre", a[0] == 0 and all(a[y] >= a[x] + d[x] - 1e-5 for x, y in ((0, 1), (1, 3), (3, 4), (4, 6), (6, 7))) and abs((a + d).max() - 1) < 1e-5, a)
    regle(o, i, suite=50); q = table(o, ecrire.START)
    ok("en se chevauchant", q[1] < q[0] + table(o, ecrire.LAST)[0], q)
    regle(o, i, suite=0, ordre=1); q = table(o, ecrire.START); ok("tous les mots ensemble", q[0] == q[3] == q[6] == 0 < q[1], q)
    regle(o, i, ordre=2); q = table(o, ecrire.START); ok("toutes les lignes ensemble", q[0] == q[6] == 0 < q[3], q)
    regle(o, i, ordre=3); q = table(o, ecrire.START); ok("toutes les lettres ensemble", q.max() == 0, q)


@essai
def suit():
    o, i = texte("ab")
    o.data.body = "abba é"; o.update_tag(); C.view_layer.update(); g = table(o, ecrire.GLYPH)
    ok("le texte retapé a sa partition", g[0] == g[3] and g[1] == g[2] and g[4] == -1 and g[5] >= 0 and len({g[0], g[1], g[5]}) == 3, g)
    o.data.size = 1.5; o.update_tag(); C.view_layer.update()
    ok("le texte agrandi aussi", abs(text_noeuds.inputs(o.modifiers[ecrire.NAME])[ecrire.SIZE].value - 1.5) < 1e-6)
    regle(o, i, fin=99.9, doux=0); a = image(); regle(o, i, fin=100); b = image()
    ok("à la même taille et à la même place que les lettres", (np.abs(a - b) > .3).sum() < 60, int((np.abs(a - b) > .3).sum()))
    n = o.copy(); n.data = o.data.copy(); sc.collection.objects.link(n); n.data.body = "z"; C.view_layer.update()
    ok("un calque dupliqué a sa propre partition", n[pose.KEY] != o[pose.KEY] and len(table(n, ecrire.START)) == 1 and len(o[pose.KEY].data.vertices) != len(n[pose.KEY].data.vertices))


@essai
def reperes():
    o, i = texte("H", fin=0, reperes=1)
    ok("les numéros de la vue ne sortent pas au rendu", image().max() < .02)
    regle(o, i, reperes=2); a = image()
    ok("au rendu aussi, si on le demande : rouge, bleu, vert", all(((a[..., c] > .4) & (a[..., d] < .35) & (a[..., e] < .5)).sum() > 20 for c, d, e in ((0, 1, 2), (2, 0, 1), (1, 0, 2))))


@essai
def bouton():
    compo(W, H, (0, 0, 0)); sc.frame_end = 200; sc.frame_set(10)
    A.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object; o.data.body = "Hello"
    ok("le bouton écrit le texte", A.write_text() == {"FINISHED"} and pose.mine(o) is not None)
    i = pose.mine(o); k = [p.co[:] for c in T().curves_for(o, fx_pile.path(i, "fin")) for p in c.keyframe_points]
    ok("deux clés, de la tête de lecture à la fin du texte", len(k) == 2 and k[0] == (10, 0) and k[1][1] == 100 and 30 < k[1][0] - 10 < 120, k)
    A.write_text(i=i); ok("une seconde fois : les clés se remplacent", sum(len(c.keyframe_points) for c in T().curves_for(o, fx_pile.path(i, "fin"))) == 2 and len(fx_pile.stack(o)) == 1)


@essai
def polices_et_styles():
    from bl_ext.user_default.nemo_kit import lettres
    o, i = texte("abab", doux=0)
    lettres.dress(o, [1], size=60.0, color=(1, 0, 0)); fx.rebuild(o); C.view_layer.update()
    regle(o, i, fin=100); b = image(); regle(o, i, fin=99.99); a = image()
    ok("une lettre d'un autre style garde sa taille et sa couleur en s'écrivant", (np.abs(a - b) > .3).sum() < 60 and (a[..., 0] - a[..., 1] > .5).sum() > 20, int((np.abs(a - b) > .3).sum()))
