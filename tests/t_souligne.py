"""L'effet Soulignement : la marge autour des jambages, « jpg » souligné plus bas, les styles, les mots choisis, le tracé, et le texte qu'on retape ou qu'on agrandit"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_pile, souligne_anim, souligne_pose as pose, souligne_table as t, text_range
from bl_ext.user_default.nemo_kit.reperes import T
C, A = bpy.context, bpy.ops.nemo_kit
W, H, EM = 480, 200, 100                                # un texte de taille 1 : cent pixels


def essai(f):
    try:
        f()
    except Exception:
        traceback.print_exc(); ok(f.__name__, False, "exception")


def texte(body, taille=1.0, allure="simple", **v):
    compo(W, H, (0, 0, 0)); sc.frame_end = 60; sc.frame_set(1); sc.eevee.taa_render_samples = 4
    A.add_layer(kind="TEXT", color=(1, 1, 1)); o = C.object
    o.data.body, o.data.size, o.data.align_x, o.data.align_y = body, taille, "LEFT", "TOP_BASELINE"
    o.location.x, o.location.y = -2.2, .1
    i = fx.add(C, o, t.KIND); pose.dress(o, i, allure); regle(o, i, **v)
    return o, i


def regle(o, i, **v):
    for k, z in v.items(): o[fx.prop(i, k)] = z if isinstance(z, str) else float(z)
    fx.rebuild(o); C.view_layer.update()


def image(f=1):
    """→ (le trait, le texte), le haut en premier"""
    rendu("souligne", f)
    i = bpy.data.images.load(os.path.join(OUT, "souligne.png"), check_existing=False); i.colorspace_settings.name = "Non-Color"
    a = np.empty(W * H * 4, np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i)
    a = a.reshape(H, W, 4)[::-1, :, :3]
    return (a[..., 2] > .5) & (a[..., 0] < .4), a[..., 0] > .6


def suites(m):
    """[(début, fin)] des colonnes qui se suivent"""
    d = np.flatnonzero(np.diff(np.concatenate([[0], m.any(0).astype(int), [0]])))
    return list(zip(d[::2], d[1::2]))


def ecart(bleu, blanc):
    """La plus petite distance entre le trait et les jambages, en pixels"""
    haut = np.flatnonzero(bleu.any(1))[0]
    b, w = np.argwhere(bleu), np.argwhere(blanc); w = w[w[:, 0] >= haut - 2]
    return min(float(np.sqrt(((w - p) ** 2).sum(1).min())) for p in b[::3]) if len(w) else 99


@essai
def marge():
    texte("mupemgam"); bleu, blanc = image()
    S = suites(bleu); ok("le trait s'ouvre à chaque jambage", len(S) == 3, S)
    e = ecart(bleu, blanc); ok("la marge demandée reste libre", 8 <= e <= 13, round(e, 1))
    p = suites(blanc[int(np.flatnonzero(bleu.any(1))[0]):]); ok("pareille des deux côtés du p", abs((p[0][0] - S[0][1]) - (S[1][0] - p[0][1])) <= 2, (S, p[:1]))
    ok("aucun avertissement", not [w for o in bpy.data.objects for m in o.modifiers for w in getattr(m, "node_warnings", ())])


@essai
def marge_reglee():
    o, i = texte("mupemgam", marge=25); bleu, blanc = image(); a = ecart(bleu, blanc)
    regle(o, i, marge=5); bleu, blanc = image(); b = ecart(bleu, blanc)
    ok("la marge se règle", a > 21 and 3 <= b <= 8, (round(a, 1), round(b, 1)))


@essai
def sans_jambage():
    texte("maison"); bleu, blanc = image(); S, B = suites(bleu), suites(blanc)
    ok("sans jambage : un seul trait, au ras du mot", len(S) == 1 and abs(S[0][0] - B[0][0]) <= 2 and abs(S[0][1] - B[-1][1]) <= 2, (S, B[0], B[-1]))


@essai
def tout_en_jambages():
    texte("jpg"); bleu, blanc = image()
    ok("« jpg » : un trait entier, sous les jambages", len(suites(bleu)) == 1 and np.flatnonzero(bleu.any(1))[0] > np.flatnonzero(blanc.any(1))[-1], suites(bleu))


@essai
def passages():
    texte("mupem", jamb=1); bleu, blanc = image(); ok("passe dessous", len(suites(bleu)) == 1 and np.flatnonzero(bleu.any(1))[0] > np.flatnonzero(blanc.any(1))[-1])
    texte("mupem", jamb=2); bleu, blanc = image(); y = int(np.median(np.flatnonzero(bleu.any(1)))); ok("passe derrière : le jambage reste devant", len(suites(bleu[y:y + 1])) == 2 and suites(blanc[y:y + 1]) != [])


@essai
def styles():
    texte("mamanpama", allure="points"); S = suites(image()[0]); L = [b - a for a, b in S]
    ok("des points entiers, tous pareils", len(S) > 8 and max(L) - min(L) <= 2, L)
    texte("mamanpama", allure="tirets"); L = [b - a for a, b in suites(image()[0])]; ok("des tirets de même longueur", 4 < len(L) < 14 and max(L) - min(L) <= 9, L)
    texte("mamanpama", allure="vague"); bleu = image()[0]; h = np.flatnonzero(bleu.any(1)); ok("une vague de la bonne hauteur", 20 <= h[-1] - h[0] <= 30, h[-1] - h[0])
    texte("mamanpama", allure="surligne"); bleu, blanc = image(); h = np.flatnonzero(bleu.any(1)); ok("surligné : une bande derrière tout le texte", len(suites(bleu)) == 1 and h[-1] - h[0] > 85 and blanc.sum() > 2000, h[-1] - h[0])


@essai
def choix():
    o, i = texte("un deux trois", taille=.7, lesquels="2"); a = suites(image()[0]); B = suites(image()[1])
    ok("le deuxième mot seul", len(a) == 1 and a[0][0] > B[0][1], a)
    regle(o, i, lesquels="2-3"); b = suites(image()[0]); ok("deux mots voisins : un seul trait", len(b) == 1 and b[0][1] > a[0][1] + 40, b)
    regle(o, i, lesquels="", par=1); c = suites(image()[0]); ok("chaque mot à part", len(c) == 3, c)
    regle(o, i, lesquels="1", par=2); d = suites(image()[0]); ok("une lettre", len(d) == 1 and d[0][1] - d[0][0] < 45, d)


@essai
def suit():
    o, i = texte("ma"); a = suites(image()[0])
    o.data.body = "mamama"; text_range.follow(o); b = suites(image()[0]); ok("le texte retapé garde son trait", b[-1][1] - b[0][0] > 2.6 * (a[-1][1] - a[0][0]), (a, b))
    epais = lambda m: int(m[:, suites(m)[0][0] + 15].sum())
    x = epais(image()[0]); o.data.size = .5; text_range.follow(o); y = epais(image()[0]); ok("deux fois plus petit : un trait deux fois plus fin", 1.6 < x / y < 2.5, (x, y))
    texte("ma\nma", taille=.6); m = image()[0]; ok("une ligne de texte, un trait", len(suites(m.T)) == 2, suites(m.T))


@essai
def trace():
    o, i = texte("maman ma"); plein = image()[0].sum()
    sc.frame_set(5); souligne_anim.trace(C, o, i); K = [[k.co.x for k in c.keyframe_points] for c in T().curves_for(o, fx_pile.path(i, "fin"))]
    ok("deux clés à partir de la tête de lecture", len(K) == 1 and K[0][0] == 5, K)
    n = [int(image(f)[0].sum()) for f in (5, round((5 + K[0][-1]) / 2), int(K[0][-1]))]; ok("le trait se dessine", n[0] == 0 < n[1] < n[2] and abs(n[2] - plein) < 40, (n, int(plein)))
    sc.frame_set(40); souligne_anim.trace(C, o, i, True); a, b, z = (image(f)[0] for f in (39, 47, 55)); ok("puis s'efface dans le même sens", 0 < b.sum() < a.sum() and suites(b)[0][0] > suites(a)[0][0] and suites(b)[-1][1] == suites(a)[-1][1] and z.sum() == 0, (suites(a), suites(b)))


@essai
def boutons():
    o, i = texte("maman"); A.underline_look(i=i, look="epais"); ok("changer d'allure", o[fx.prop(i, "epais")] == t.LOOKS["epais"][1]["epais"])
    o[fx.prop(i, "couleur")] = (1, 0, 0, 1); A.underline_look(i=i, look="points"); ok("la couleur reste", tuple(o[fx.prop(i, "couleur")])[:3] == (1, 0, 0))
    A.underline(); ok("un deuxième soulignement", len(pose.lines(o)) == 2, fx_pile.stack(o))


@essai
def garde():
    """Enregistré puis relu : mêmes réglages, même image"""
    o, i = texte("page", allure="vague"); a = image()[0]; p = os.path.join(OUT, "souligne.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p)
    global sc
    import commun; sc = commun.sc = bpy.context.scene
    b = image()[0]; ok("relu : la même image", a.sum() > 100 and (a != b).sum() < 5, int((a != b).sum()))
