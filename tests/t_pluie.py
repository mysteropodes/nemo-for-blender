"""Pluie sur la vitre : mesurée sur une image et sur un calque d'effets. L'eau, la buée, l'angle de la vitre, le vent, l'essuie-glace"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx
C, A = bpy.context, bpy.ops.nemo_kit
W_, H_, part = 480, 270, os.environ.get("PARTIE", "")
yy, xx = np.mgrid[0:H_, 0:W_]
SEC = dict(quantite=0, coulures=0, nappe=0, buee=0, flou=0)
ENTIER = (slice(0, H_), slice(0, W_))


def png(nom, rgb, alpha=1.0):
    a = np.ones((H_, W_, 4), np.float32); a[..., :3] = rgb; a[..., 3] = alpha
    i = bpy.data.images.new(nom, W_, H_, alpha=True); i.pixels.foreach_set(a.ravel()); i.filepath_raw = OUT + f"/{nom}.png"; i.file_format = "PNG"; i.save()


fond = np.dstack([xx / W_, yy / H_, xx * 0 + .5])
png("pl_fond", fond); png("pl_carreaux", (((xx // 30 + yy // 30) % 2) * .6 + .2)[..., None]); png("pl_rond", (.8, .5, .2), ((xx - 240) ** 2 + (yy - 135) ** 2 < 90 ** 2) * 1.)


def image(n):
    from bl_ext.user_default.nemo_kit.footage import add_image
    add_image(C, f"{OUT}/{n}.png"); return C.object


def pose(surface, n="pl_fond", **v):
    """→ (calque, numéro de l'effet)"""
    compo(W_, H_, (0, 0, 0)); o = image(n)
    if surface == "effets": bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind="ADJUST"); o = C.object
    i = fx.add(C, o, "pluie"); regle(o, i, **v); return o, i


def regle(o, i, kind="pluie", **v):
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    C.view_layer.update()


def tout(nom, f=10):
    rendu(nom, f); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i)
    return p.reshape(H_, W_, 4)[..., :3] * 255


ecart = lambda p, q: float(np.abs(p - q).mean())
pentes = lambda p: (float(np.abs(np.diff(p, axis=1)).mean()), float(np.abs(np.diff(p, axis=0)).mean()))      # ce qui change en largeur, en hauteur


def essai(nom):
    def d(f):
        if part and nom not in part.split(","): return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d


@essai("sec")
def _():
    vu = {}
    for s in ("image", "effets"):
        o, i = pose(s, **SEC); p = tout(f"pl1_{s}"); compo(W_, H_, (0, 0, 0)); image("pl_fond"); ref = tout(f"pl0_{s}")
        ok(f"{s} : sans eau ni buée, l'image de départ", ecart(p, ref) < 1, ecart(p, ref))
        pose(s); vu[s] = tout(f"pl2_{s}"); ok(f"{s} : la pluie se voit", ecart(vu[s], ref) > 2, ecart(vu[s], ref))
    ok("la même pluie sur une image et sur un calque d'effets", ecart(*vu.values()) < 4, ecart(*vu.values()))


@essai("buee")
def _():
    for s in ("image", "effets"):
        o, i = pose(s, "pl_carreaux", **SEC); L = []
        for b in (0, 45, 100): regle(o, i, buee=b, traces=0); L.append(float(tout(f"pl3_{s}_{b}").std()))
        ok(f"{s} : plus de buée, moins de détails", L[0] > L[1] + 5 > L[2] + 5, L)
        regle(o, i, traces=100); a = float(tout(f"pl4_{s}").std()); ok(f"{s} : un revers de main rouvre la buée", a > L[2] + 1, (a, L[2]))
        regle(o, i, buee=0, flou=20); a = float(tout(f"pl5_{s}").std()); ok(f"{s} : le fond se floute sans buée", a < L[0] * .5, (a, L[0]))


@essai("angle")
def _():
    for s in ("image", "effets"):
        o, i = pose(s, **{**SEC, "coulures": 100, "taille": 12, "refraction": 200}); ref = tout("pl6"); a = pentes(ref - fond * 255); ok(f"{s} : sur une vitre droite, l'eau descend", a[0] > a[1] * 1.1, a)
        regle(o, i, incline=0); p = tout("pl7"); ok(f"{s} : à plat et sans vent, rien ne coule", ecart(p, fond * 255) < 1.5, ecart(p, fond * 255))
        regle(o, i, vent=100); a = pentes(tout("pl8") - fond * 255); ok(f"{s} : à plat, le vent de côté pousse l'eau de côté", a[1] > a[0] * 1.3, a)
        regle(o, i, incline=90, vent=0, biais=50); ok(f"{s} : de biais, la vitre change", ecart(tout("pl9"), ref) > .5)


@essai("temps")
def _():
    for s in ("image", "effets"):
        o, i = pose(s); a, b = tout("pl10", 5), tout("pl11", 25); ok(f"{s} : l'eau bouge", ecart(a, b) > 1, ecart(a, b))
        regle(o, i, vitesse=0); a, b = tout("pl12", 5), tout("pl13", 25); ok(f"{s} : vitesse à zéro, rien ne bouge", ecart(a, b) < .3, ecart(a, b))
        regle(o, i, graine=8); ok(f"{s} : un autre hasard", ecart(tout("pl14", 5), a) > 1)


@essai("essuie")
def _():
    for s in ("image", "effets"):      # un aller-retour dure 1,5 s : à 0,5 s, la lame a passé le tiers gauche
        o, i = pose(s, **{**SEC, "quantite": 100, "taille": 14}); zone = (slice(100, 200), slice(130, 200)); a = tout("pl15", 13); regle(o, i, essuie=40); b = tout("pl16", 13); sec = fond * 255
        ok(f"{s} : derrière la lame, plus de gouttes", ecart(b[zone], sec[zone]) < ecart(a[zone], sec[zone]) * .35, (ecart(b[zone], sec[zone]), ecart(a[zone], sec[zone])))
        ok(f"{s} : la lame est sombre", b.sum(2).min() < 90 < a.sum(2).min() + 60, (b.sum(2).min(), a.sum(2).min()))


@essai("decoupe")
def _():
    compo(W_, H_, (0, 0, 1)); o = image("pl_rond"); i = fx.add(C, o, "pluie"); C.view_layer.update(); p = tout("pl17"); d = np.hypot(xx - 240, yy - 135); loin = lambda p: np.abs(p[d > 200] - (0, 0, 255)).max(1)
    ok("une découpe garde son vide autour d'elle, sauf dans les gouttes qui la montrent", (loin(p) < 4).mean() > .97 and ecart(p[d < 60], np.array((0, 0, 255))) > 40, (loin(p) < 4).mean())
    regle(o, i, refraction=0); p = tout("pl17b"); ok("sans réfraction, le vide reste vide partout", loin(p).max() < 4, loin(p).max())


def noeuds(o): return o.material_slots[0].material.node_tree.nodes if o.material_slots and o.material_slots[0].material else C.scene.compositing_node_group.nodes


@essai("refait")
def _():      # chaque effet ajouté ou retiré refait toute la chaîne : elle doit repartir de l'image d'origine
    from bl_ext.user_default.nemo_kit import fx_color, fx_comp
    for surface in ("image", "effets"):
        o, _i = pose(surface); a = tout(f"pl23_{surface}"); n = len(noeuds(o))
        [(fx_color.build(o) if surface == "image" else fx_comp.build(C.scene)) for _k in range(2)]; C.view_layer.update(); p = tout(f"pl24_{surface}"); ok(f"{surface} : refaire les effets ne change rien", ecart(p, a) < .05 and len(noeuds(o)) == n, (ecart(p, a), n, len(noeuds(o))))


def suivie(kind):
    """La pluie, puis un autre effet : les couleurs de l'image restent, rien ne blanchit"""
    o, _i = pose("image"); a = tout(f"pl18_{kind}"); fx.add(C, o, kind); C.view_layer.update(); p = tout(f"pl19_{kind}")
    ok(f"image : suivie de {kind}, les deux se voient", ecart(p, a) > .5 and p.std() > 10, (ecart(p, a), p.std())); return a, p


gris = lambda p: float((p.max(2) - p.min(2)).mean())
moyennes = lambda p: p.reshape(2, H_ // 2, 2, W_ // 2, 3).mean((1, 3))      # la couleur de chaque quart de l'image


@essai("pile")
def _():
    for kind in ("blur", "mosaic"):
        a, p = suivie(kind); e = float(np.abs(moyennes(p) - moyennes(a)).max()); ok(f"image : suivie de {kind}, chaque quart garde sa couleur", e < 12, e)
        if kind == "blur": ok("le flou passe aussi sur l'eau : plus un bord de goutte", np.abs(np.diff(p, axis=1)).max() < np.abs(np.diff(a, axis=1)).max() * .7, (float(np.abs(np.diff(p, axis=1)).max()), float(np.abs(np.diff(a, axis=1)).max())))


@essai("pile_encre")
def _():
    a, p = suivie("bw"); ok("image : noir et blanc après la pluie, plus de couleur, buée comprise", gris(p) < 2 and abs(p.mean() - a.mean()) < 25, (gris(p), p.mean(), a.mean()))
    o = pose("effets")[0]; fx.add(C, o, "bw"); C.view_layer.update(); p = tout("pl20"); ok("effets : noir et blanc après la pluie", gris(p) < 2 and p.std() > 20, (gris(p), p.std()))
    suivie("croise")


@essai("taille")
def _():
    compo(W_, H_); o = image("pl_fond"); o.scale = (.5, .5, 1); C.view_layer.update(); i = fx.add(C, o, "pluie"); ok("une grande photo réduite de moitié reçoit des gouttes deux fois plus grosses", abs(o[f"fx{i}_taille"] - 52) < .2, o[f"fx{i}_taille"])


@essai("filmee")
def _():      # une compo posée, filmée par sa caméra : l'effet passe sur son image entière
    from bl_ext.user_default.nemo_kit import comp_layer, folders, layers
    from bl_ext.user_default.nemo_kit.comp import setup
    compo(W_, H_, (.6, .1, .1)); fille = commun.sc; fille.name = "Fille"; image("pl_carreaux")
    mere = bpy.data.scenes.new("Mere"); setup(mere, W_, H_, 25, 2, (.9, .9, .9), "2D", 1); mere.eevee.taa_render_samples = 8; C.window.scene = commun.sc = mere; k = comp_layer.place(C, fille)
    k.ak_par_camera = True

    def vue(nom): folders.settle(mere); layers.sync_stack(mere); comp_layer.settle(mere); C.view_layer.update(); return tout(nom)
    ref = vue("pl21"); fx.add(C, k, "pluie"); C.view_layer.update(); p = vue("pl22"); ok("sur une compo filmée : la pluie passe devant", ecart(p, ref) > 5, ecart(p, ref))


print("FIN DU SCRIPT", flush=True)
