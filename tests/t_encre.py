"""Hachures croisées et craie : mesurées sur une image, une découpe, une forme, un texte et un calque d'effets"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx
C, A = bpy.context, bpy.ops.nemo_kit
W_, H_, part = 480, 270, os.environ.get("PARTIE", "")
yy, xx = np.mgrid[0:H_, 0:W_]
NOIR, BLANC = (0, 0, 0, 1), (1, 1, 1, 1)


def png(nom, rgb, alpha=1.0):
    a = np.ones((H_, W_, 4), np.float32); a[..., :3] = rgb; a[..., 3] = alpha
    i = bpy.data.images.new(nom, W_, H_, alpha=True); i.pixels.foreach_set(a.ravel()); i.filepath_raw = OUT + f"/{nom}.png"; i.file_format = "PNG"; i.save()


rond = ((xx - 240) ** 2 + (yy - 135) ** 2 < 90 ** 2) * 1.
png("en_tons", (np.floor(xx / 96) * .2 + .1)[..., None]); png("en_rond", (1, 1, 1), rond); png("en_deux", (xx > 240)[..., None] * .4 + .3); png("en_grand", (.5, .5, .5))


def image(n):
    from bl_ext.user_default.nemo_kit.footage import add_image
    add_image(C, f"{OUT}/{n}.png"); return C.object


def forme(kind="ELLIPSE", color=(.5, .5, .5)):
    A.add_layer(kind=kind, color=color); o = C.object
    if kind == "TEXT": o.data.body = "Nemo"
    C.view_layer.update(); return o


def reglage(): bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind="ADJUST"); return C.object


def pose(o, kind, **v):
    i = fx.add(C, o, kind); regle(o, i, kind, **v); return i


def regle(o, i, kind, **v):
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    C.view_layer.update()


def tout(nom, f=1):
    rendu(nom, f); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i)
    return p.reshape(H_, W_, 4)[..., :3] * 255


ecart = lambda p, q: float(np.abs(p - q).mean())
encre = lambda p: float((p < 128).mean())


def essai(nom):
    def d(f):
        if part and not {nom, nom.split("_")[-1]} & set(part.split(",")): return      # en trois parts : d'un bloc, une demi-heure sous Windows sans carte graphique
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d


SURFACES = {"image": lambda: image("en_tons"), "forme": forme, "texte": lambda: forme("TEXT"), "effets": lambda: (image("en_tons"), reglage())[1]}


def surfaces(kind):
    for s, faire in SURFACES.items():
        compo(W_, H_, (.05, .06, .1)); o = faire(); ref = tout(f"en0_{s}"); i = pose(o, kind, melange=100); z = ecart(tout(f"en1_{s}"), ref)
        ok(f"{kind} sur {s} : mélangé à fond, l'image de départ", z < .6, z)
        regle(o, i, kind, melange=0); p = tout(f"en2_{s}"); ok(f"{kind} sur {s} : il se voit", ecart(p, ref) > .5, ecart(p, ref))


def tons(kind):
    for s in ("image", "effets"):
        compo(W_, H_, (1, 1, 1)); o = SURFACES[s](); i = pose(o, kind, encre=NOIR, papier=BLANC, contour=0); p = tout(f"en3_{s}")
        L = [encre(p[:, 96 * n + 6:96 * n + 90]) for n in range(5)]; ok(f"{kind} sur {s} : plus c'est sombre, plus il y a d'encre", all(a > b + .02 for a, b in zip(L, L[1:])) and L[0] > .5 and L[4] < .15, [round(v, 2) for v in L])


def bords(kind):
    compo(W_, H_, (1, 0, 0)); o = image("en_rond"); i = pose(o, kind, encre=NOIR, papier=BLANC, contour=8); p = tout("en4"); d = np.hypot(xx - 240, yy - 135)
    ok(f"{kind} : la silhouette d'une découpe est tracée, son dedans clair ne l'est pas", encre(p[(d > 84) & (d < 87)][:, 1:]) > .9 and encre(p[d < 70]) < .02, (encre(p[(d > 84) & (d < 87)][:, 1:]), encre(p[d < 70])))
    ok(f"{kind} : rien hors de la découpe", np.abs(p[d > 93] - (255, 0, 0)).max() < 4)
    regle(o, i, kind, contour=0); ok(f"{kind} : contour à zéro, plus de trait", encre(tout("en5")[(d > 80) & (d < 88)][:, 1:]) < .05)
    compo(W_, H_, (1, 1, 1)); o = forme("ELLIPSE", (1, 1, 1)); i = pose(o, kind, encre=NOIR, papier=BLANC, contour=8); a = encre(tout("en6")); regle(o, i, kind, contour=0); b = encre(tout("en7")); ok(f"{kind} : une forme blanche n'a que son contour", a > .005 and b < .002, (a, b))
    compo(W_, H_, (1, 1, 1)); o = image("en_deux"); i = pose(o, kind, encre=NOIR, papier=BLANC, contour=6, details=0, lum=100); a = encre(tout("en8")[20:250, 230:250]); regle(o, i, kind, details=80); b = encre(tout("en9")[20:250, 230:250]); ok(f"{kind} : les détails ajoutent les bords de l'intérieur", a < .02 and b > .2, (a, b))


def papier(kind):
    for s in ("image", "forme", "effets"):
        compo(W_, H_, (1, 0, 0)); o = {"image": lambda: image("en_grand"), "forme": lambda: forme("RECT"), "effets": lambda: (forme("RECT", (1, 0, 0)), reglage())[1]}[s](); i = pose(o, kind, encre=NOIR, papier=BLANC, fond=0); p = tout(f"en10_{s}")[100:170, 180:300]
        # la craie la plus épaisse laisse passer 3 % de ce qu'elle couvre : 48 sur 255 à l'écran
        ok(f"{kind} sur {s} : sans papier, l'encre seule, sur ce qui est dessous", p[..., 1].max() < 12 and p[..., 0].max() > 240 and p[..., 0].min() < (15 if kind == "croise" else 52), (p[..., 1].max(), p[..., 0].max(), p[..., 0].min()))


def vie(kind):
    compo(W_, H_, (1, 1, 1)); o = image("en_tons"); i = pose(o, kind); a, b = tout("en11", 1), tout("en12", 9); ok(f"{kind} : fixe au départ", ecart(a, b) < .1, ecart(a, b))
    regle(o, i, kind, tenue=3); L = [tout(f"en13_{f}", f) for f in (3, 5, 6)]; ok(f"{kind} : un dessin tenu trois images, puis un autre", ecart(L[0], L[1]) < .1 < 2 < ecart(L[1], L[2]), (ecart(L[0], L[1]), ecart(L[1], L[2])))
    a = tout("en14", 6); regle(o, i, kind, graine=4); ok(f"{kind} : un autre hasard", ecart(a, tout("en15", 6)) > 2)


for k_ in ("croise", "craie"):
    for f_ in (surfaces, tons, bords, papier, vie): essai(f"{f_.__name__}_{k_}")(lambda f_=f_, k_=k_: f_(k_))


@essai("taille")
def _():
    compo(W_, H_); o = image("en_grand"); o.scale = (.5, .5, 1); C.view_layer.update(); i = fx.add(C, o, "croise"); ok("un calque réduit de moitié reçoit des traits deux fois plus larges", abs(o[f"fx{i}_taille"] - 22) < .2, o[f"fx{i}_taille"])


@essai("filmee")
def _():      # une compo posée, filmée par sa caméra : l'effet passe sur son image entière
    from bl_ext.user_default.nemo_kit import comp_layer, folders, layers
    from bl_ext.user_default.nemo_kit.comp import setup
    compo(W_, H_, (.6, .1, .1)); fille = commun.sc; fille.name = "Fille"; forme("RECT", (.2, .2, .2))
    mere = bpy.data.scenes.new("Mere"); setup(mere, W_, H_, 25, 2, (.9, .9, .9), "2D", 1); mere.eevee.taa_render_samples = 8; C.window.scene = commun.sc = mere; k = comp_layer.place(C, fille)
    k.ak_par_camera = True

    def vue(nom): folders.settle(mere); layers.sync_stack(mere); comp_layer.settle(mere); C.view_layer.update(); return tout(nom)
    ref = vue("en16")
    for kind in ("croise", "craie"):
        i = fx.add(C, k, kind); C.view_layer.update(); p = vue(f"en17_{kind}"); ok(f"{kind} sur une compo filmée : elle est redessinée", ecart(p, ref) > 5, ecart(p, ref)); fx.drop(k, i); fx.save(k, [])


print("FIN DU SCRIPT", flush=True)
