"""Doser un effet, ou le limiter à une zone : pour chaque effet, à 0 % on revoit le calque nu, à 100 % l'effet entier, à 40 % le mélange des deux, et une ellipse coupe net entre l'un et l'autre.
Les nœuds sont calculés par Cycles, bien plus vite sans carte graphique ; EEVEE=1 : par EEVEE, comme au rendu.
PARTIE=image, forme ou effets, suivi d'un chiffre de 1 à 3 pour un tiers des effets ; SORTES=blur,mosaic pour n'essayer que ceux-là"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_dosage_lu as lu, fx_dosage_pose as pose, fx_pile, fx_table
C, A = bpy.context, bpy.ops.nemo_kit
W, H = 240, 136
EEVEE = sc.render.engine
PARTIE, SORTES = os.environ.get("PARTIE", ""), [s for s in os.environ.get("SORTES", "").split(",") if s]
yy, xx = np.mgrid[0:H, 0:W]


def png(nom, a):
    i = bpy.data.images.new(nom, a.shape[1], a.shape[0], alpha=True); i.pixels.foreach_set(a.astype(np.float32).ravel()); i.filepath_raw = f"{OUT}/{nom}.png"; i.file_format = "PNG"; i.save(); return i.filepath_raw


photo = np.ones((H, W, 4)); photo[..., 0] = .15 + .7 * xx / W; photo[..., 1] = .3 + .5 * yy / H; photo[..., 2] = .7 - .5 * xx / W
photo[((xx // 20 + yy // 20) % 2) == 0, :3] *= .55; photo[(xx - 150) ** 2 + (yy - 80) ** 2 < 26 ** 2, :3] = (.95, .9, .2)
PHOTO = png("photo", photo)


def vu(nom, f=1):
    """L'image rendue, en lumière linéaire et couleurs déjà multipliées par leur transparence"""
    rendu(nom, f); i = bpy.data.images.load(f"{OUT}/{nom}.png", check_existing=False); i.colorspace_settings.name = "Non-Color"
    p = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(p); bpy.data.images.remove(i); p = p.reshape(H, W, 4)
    c, a = p[..., :3], p[..., 3:]
    return np.concatenate([np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * a, a], -1)


def visible(p): return np.clip(p, 0, 1) ** (1 / 2.2)
def ecart(p, q): return float(np.abs(visible(p) - visible(q)).mean() * 255)


def calque(quoi, eevee=False):
    compo(W, H, (.05, .05, .08)); sc.eevee.taa_render_samples = 32; sc.render.engine = EEVEE      # l'effet d'avant a pu laisser Cycles
    if not (eevee or os.environ.get("EEVEE")): sc.render.engine, sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.transparent_max_bounces, sc.cycles.use_adaptive_sampling, sc.cycles.pixel_filter_type = "CYCLES", 16, False, 32, False, "BOX"
    sc.render.compositor_device = "CPU"
    from bl_ext.user_default.nemo_kit.footage import add_image
    if quoi in ("image", "effets"): add_image(C, PHOTO)
    if quoi == "effets": bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind="ADJUST")
    if quoi == "forme": A.add_layer(kind="RECT", color=(.9, .3, .1))
    if quoi != "effets": C.object.scale = (.65, .65, 1)
    C.view_layer.update(); return C.object


def regle(o, i, k, v): fx.set_param(o, i, lu.SPEC[k], v); C.view_layer.update()


# de quoi bien voir ces effets, réglés trop doux ou sans effet au départ
FORTS = {"hue": dict(teinte=120), "bright": dict(lum=30), "expo": dict(expo=1), "vib": dict(vib=-80, sat=-60), "levels": dict(gamma=2.2), "wipe": dict(fin=50), "radial": dict(fin=50), "stores": dict(fin=50), "gwipe": dict(fin=50), "iris": dict(fin=50), "blocks": dict(fin=50), "cards": dict(fin=50), "brule": dict(fin=50),
         "transfo": dict(px=20, rot=20), "bend": dict(force=60), "polar": dict(force=60), "choke": dict(quantite=8), "mixer": dict(rr=0, rv=100), "key": dict(couleur=(.8, .75, .05, 1)), "blur": dict(rayon=20), "dblur": dict(rayon=20), "rblur": dict(rot=20, zoom=20), "sharp": dict(total=200)}
DEPLACE = pose.BORD_FAIT                                # sur une forme, un effet dosé ne fait qu'une partie du chemin : ce n'est pas un mélange d'images
SANS = {"lut", "couche", "disp", "curves", "minmax_"}   # rien à voir sans un fichier, un autre calque ou une courbe
REMPLACE = {"grains", "spectrum", "scope"}
LOURD = {"metal", "objectif", "liquide"}                                      # sa matière, une fois dosée, est trop longue pour Cycles : EEVEE, celui du kit
HASARD = {"grain", "blur", "dblur", "rblur", "inner", "relief", "rough"}


def essaie(quoi, sorte):
    o = calque(quoi, quoi == "image" and sorte in LOURD)
    if not fx_pile.fits(o, sorte) or not pose.peut(o, sorte): return
    if sorte in REMPLACE or (quoi, sorte) == ("forme", "reseau"): o.hide_render = True            # ils remplacent le calque par leur dessin : dosés, c'est ce dessin qui s'efface
    nu = vu("nu"); o.hide_render = False; i = fx.add(C, o, sorte); q = {s[0]: s for s in fx.FX[sorte][3]}
    for k, v in FORTS.get(sorte, {}).items():
        if k in q: fx.set_param(o, i, q[k], v)
    if (quoi, sorte) == ("forme", "seuil"): fx.set_param(o, i, q["niveau"], 235)      # la forme passe au noir : au blanc, une image enregistrée n'aurait plus rien à comparer
    plein = vu("plein"); fort = ecart(nu, plein); nom = f"{quoi} · {sorte}"
    pose.pose(o, i, sorte)
    z = dict(z_x=0, z_y=0, z_l=130, z_h=90, z_doux=1); m = {k: vu(f"f{k}") for k in (0, 40, 100) if regle(o, i, "effet", k) is None}
    pose.zone(o, i, lu.ELLIPSE); [regle(o, i, k, v) for k, v in z.items()]; coupe = vu("zone")
    s = 1 if quoi == "effets" else .65; x, y = (xx + .5 - W / 2) / 65 / s, (yy + .5 - H / 2) / 45 / s; r = (x * x + y * y) ** .5; dedans, dehors = r < .9, r > 1.1
    if os.environ.get("GARDE"):
        for n in ("nu", "plein", "f40", "zone"): os.replace(f"{OUT}/{n}.png", f"{OUT}/{quoi}_{sorte}_{n}.png")
    tol = 2.2 if sorte in HASARD else 1.2
    a, b = ecart(m[0], nu), ecart(m[100], plein); ok(f"{nom} : 0 % rend le calque nu, 100 % l'effet entier", a < tol and b < tol, (round(a, 2), round(b, 2), "effet", round(fort, 1)))
    if not (sorte in DEPLACE and not pose.image_seule(o, sorte) and quoi != "effets"):
        clair = np.maximum(plein, nu)[..., :3] < .98; e = ecart(m[40][..., :3][clair], (nu * .6 + plein * .4)[..., :3][clair]); ok(f"{nom} : 40 % mêle les deux", e < tol, round(e, 2))      # une image enregistrée ne va pas au-delà du plein de chaque couleur
        a, b = ecart(coupe[dedans], plein[dedans]), ecart(coupe[dehors], nu[dehors]); ok(f"{nom} : la zone s'arrête à l'ellipse", a < tol and b < tol, (round(a, 2), round(b, 2)))
    pose.retourne(o, i); regle(o, i, "effet", 100); e = vu("envers"); os.environ.get("GARDE") and os.replace(f"{OUT}/envers.png", f"{OUT}/{quoi}_{sorte}_envers.png"); pose.retire(o, i); f = vu("retire")
    ok(f"{nom} : dosage enlevé, l'effet est comme avant", ecart(f, plein) < tol and not [k for k in o.keys() if k.startswith(f"fx{i}_z_")], round(ecart(f, plein), 2))
    if quoi == "effets" or sorte not in DEPLACE: ok(f"{nom} : zone retournée", ecart(e + coupe, plein + nu) < tol * 2, round(ecart(e + coupe, plein + nu), 2))


for quoi in ("image", "forme", "effets"):
    if PARTIE and quoi != PARTIE.rstrip("123"): continue
    n = int(PARTIE[-1]) if PARTIE[-1:].isdigit() else 0
    for sorte in SORTES or list(fx.FX)[n - 1::3] if n else SORTES or fx.FX:
        if sorte in SANS: continue
        try: essaie(quoi, sorte)
        except Exception: traceback.print_exc(); ok(f"{quoi} · {sorte}", False, "exception")
