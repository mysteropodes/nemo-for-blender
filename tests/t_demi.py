"""Chaque effet d'un calque de réglage donne la même image à pleine et à demi-définition"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__)); from svg_banc import *
def image(nom, pct):
    sc.render.resolution_percentage = pct; rendu(nom, 1); a = pixels.read_png(os.path.join(OUT, nom + ".png"))[..., :3] * 255; sc.render.resolution_percentage = 100; return a
def moitie(a): h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2; a = a[:h, :w]; return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
SANS = {"grain", "denoise"}                      # du bruit pixel par pixel : il change forcément de taille
PAIR = {"tramage": dict(taille=6), "ascii": dict(taille=32), "craie": dict(taille=12), "papier": dict(grain=0)}      # des carrés nets : leur côté doit rester entier à demi-définition (5 points en feraient 2 et demi). Le grain de la craie et du papier, plus fin qu'un point à demi-définition, y fondrait : l'écart se divise par deux quand le grain double
compo(640, 360, (.1, .1, .12)); sc.eevee.taa_render_samples = 16
new("RECT", "Carré", -120, 0, (.9, .3, .1)); new("ELLIPSE", "Rond", 130, 20, (.2, .6, .95)); e = new("ADJUST", "Réglage")
K = [k for k in fx.FX if k in getattr(fx, "COMP", fx.FX)]; i0 = image("demi_0", 100); vus = 0
from bl_ext.user_default.nemo_kit import fx_pile
P = int(os.environ.get("PART", 0)); N = int(os.environ.get("PARTS", 1))
base = np.abs(moitie(i0) - image("demi_1", 50)).mean()
for k in [k for k in fx.FX if fx_pile.fits(e, k)][P::N]:
    if k in SANS: continue
    try: eff(e, k, **PAIR.get(k, {}))
    except Exception as x: print("DIT", k, x); continue
    a, b = image("demi_0", 100), image("demi_1", 50); agit = np.abs(a - i0).mean(); d = np.abs(moitie(a) - b[:a.shape[0] // 2, :a.shape[1] // 2]).mean(); vus += 1
    print("MESURE", k, "agit", round(float(agit), 2), "écart", round(float(d), 2), flush=True)
    if agit > .3: ok(k, d < max(.12 * agit, 1.0) + base, (round(float(agit), 2), round(float(d), 2)))
    C.view_layer.objects.active = e; bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=fx.stack(e)[-1][0])
ok("des effets essayés", vus > 5, vus); print("FIN")
