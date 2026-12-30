"""Les vingt-cinq effets de la 0.9 : chacun se voit sur chaque surface, s'efface à ses réglages nuls, et fait ce que dit son nom"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_table_090 as T
C, A = bpy.context, bpy.ops.nemo_kit
W_, H_, part = 320, 180, os.environ.get("PARTIE", "")
yy, xx = np.mgrid[0:H_, 0:W_]


def png(nom, rgb, alpha=1.0):
    a = np.ones((H_, W_, 4), np.float32); a[..., :3] = rgb; a[..., 3] = alpha
    i = bpy.data.images.new(nom, W_, H_, alpha=True); i.pixels.foreach_set(a.ravel()); i.filepath_raw = OUT + f"/{nom}.png"; i.file_format = "PNG"; i.save()


disque = lambda x, y, r: ((xx - x) ** 2 + (yy - y) ** 2 < r * r) * 1.
png("ef_tons", np.dstack([xx / W_ * .8 + .1, yy / H_ * .6 + .2, disque(160, 90, 40) * .6 + .2])); png("ef_rond", (.9, .4, .1), disque(160, 90, 55)); png("ef_deux", (1, 1, 1), np.maximum(disque(120, 90, 34), disque(200, 90, 34)))
png("ef_moitie", np.where((xx < 160)[..., None], (.8, .05, .05), (.05, .1, .8))); png("ef_points", disque(160, 90, 4)[..., None]); png("ef_vert", (.05, .8, .1)); png("ef_bandes", ((yy // 6) % 2)[..., None] * 1.)


def image(n):
    from bl_ext.user_default.nemo_kit.footage import add_image
    bpy.ops.object.select_all(action="DESELECT"); add_image(C, f"{OUT}/{n}.png"); return C.object


def forme(kind="ELLIPSE", color=(.7, .4, .1)):
    bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind=kind, color=color); o = C.object
    if kind == "TEXT": o.data.body = "Nemo"; o.scale = (.5,) * 3
    else: o.scale = (.35,) * 3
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
compo_ = lambda c=(.05, .06, .1): compo(W_, H_, c)


def essai(nom):
    def d(f):
        if part and nom not in part.split(","): return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d


NUL = {"lueur": dict(force=0), "verre": dict(force=0, flou=0, clair=0, reflet=0, ombre=0, arc=0), "objectif": dict(rayon=0), "progressif": dict(rayon=0), "pellicule": dict.fromkeys("grain halo teinte poussiere vignette tremble".split(), 0), "volutes": dict(opacite=0, fond=0),
       "papier": dict(marge=0, ombre=0, grain=0), "bord": dict(force=0, accord=0), "page": dict(fin=0), "encre": dict(fin=100, force=0, portee=900), "fuites": dict(force=0), "secousse": dict(quantite=0, rot=0, flou=0), "metal": dict(melange=100), "garde": dict(total=0), "holo": dict(melange=100),
       "loupe": dict(zoom=100, courbe=0, reflet=0, ombre=0, monture=0), "froisse": dict(quantite=0), "trie": dict(longueur=0), "poussiere": dict(fin=0), "niveaux": dict(opacite=0, fond=0)}
VOIT = {"objectif": dict(rayon=9), "verre": dict(largeur=180, hauteur=90, rond=40, epais=20), "progressif": dict(largeur=20, fondu=40), "encre": dict(portee=120, fin=40, taille=40), "liquide": dict(rayon=60, seuil=70), "neon": dict(rayon=30, epais=4), "lueur": dict(rayon=50, seuil=20), "sphere": dict(rayon=80), "loupe": dict(rayon=50), "poussiere": dict(distance=60, remous=40, dechire=30),
        "garde": dict(couleur=(.05, .1, 1, 1), tol=10), "trie": dict(longueur=90, seuil=10), "metal": dict(taille=60, relief=10), "page": dict(rayon=15)}
FAIRE = {"I": lambda k: image("ef_rond" if k in ("liquide", "neon", "metal", "eclaire", "bord", "papier") else "ef_tons"), "E": lambda k: forme(), "T": lambda k: forme("TEXT"), "A": lambda k: (image("ef_rond" if k in ("liquide", "neon", "metal", "eclaire", "papier") else "ef_tons"), reglage())[1]}
LOTS = [list(T.FX)[n::5] for n in range(5)]


def voit(s, lot):
    for kind in lot:
        if ("F" if s in "ET" else s) not in T.FX[kind][2]: continue
        compo_(); o = FAIRE[s](kind); ref = tout(f"ef{s}0"); i = pose(o, kind, **VOIT.get(kind, {})); p = tout(f"ef{s}_{kind}", 4)
        ok(f"{kind} sur {s} : il se voit", ecart(p, ref) > .25 and p.max() > 40, (ecart(p, ref), p.max())); ok(f"{kind} sur {s} : pas de couleur de panne", not ((p[..., 0] > 250) & (p[..., 1] < 4) & (p[..., 2] > 250)).any())
        if kind in NUL: regle(o, i, kind, **NUL[kind]); z = ecart(tout(f"ef{s}n_{kind}", 4), ref); ok(f"{kind} sur {s} : à ses réglages nuls, le calque d'origine", z < 1.1, z)


for s_ in "IETA":
    for n_, l_ in enumerate(LOTS): essai(f"voit_{s_}{n_}")(lambda s_=s_, l_=l_: voit(s_, l_))


@essai("pareil")
def _():      # une image et le calque d'effets posé dessus donnent le même dessin
    for kind in ("verre", "loupe", "sphere", "page", "garde", "volutes", "niveaux", "froisse", "encre", "fuites"):
        L = []
        for s in "IA": compo_(); o = FAIRE[s](kind); pose(o, kind, **VOIT.get(kind, {})); L.append(tout(f"ef_{kind}{s}", 4))
        ok(f"{kind} : pareil sur une image et sur un calque d'effets", ecart(*L) < 4, ecart(*L))


@essai("optique")
def _():
    compo_((0, 0, 0)); o = image("ef_points"); i = pose(o, "objectif", rayon=20, lames=0, lumiere=100, seuil=50); p = tout("ef_b0")[..., 0]
    ok("objectif : un point devient un disque", p[90, 145] > 6 and p[90, 175] > 6 and p[90, 190] < 3, (p[90, 145], p[90, 175], p[90, 190]))
    compo_(); o = image("ef_bandes"); i = pose(o, "progressif", largeur=40, fondu=20, rayon=20); p = tout("ef_b1")[..., 0]; net_, flou = np.ptp(p[80:100, 160]), np.ptp(p[10:30, 160])
    ok("progressif : net au milieu, flou en haut", net_ > 200 and flou < 90, (net_, flou)); regle(o, i, "progressif", sens=1); p = tout("ef_b2")[..., 0]; ok("progressif : retourné, flou au milieu", np.ptp(p[80:100, 160]) < 90 and np.ptp(p[10:30, 160]) > 200)
    compo_(); o = image("ef_moitie"); i = pose(o, "garde"); p = tout("ef_b3"); ok("garder une couleur : le rouge reste, le bleu devient gris", np.ptp(p[90, 60]) > 100 and np.ptp(p[90, 260]) < 6, (p[90, 60], p[90, 260]))
    compo_(); o = image("ef_rond"); i = pose(o, "loupe", rayon=80, zoom=140, courbe=0, monture=0, ombre=0, reflet=0); p = tout("ef_b4"); ok("loupe : le disque a grossi", p[90, 160 + 68][0] > 150 and p[90, 160 + 85][0] < 100, (p[90, 228], p[90, 245]))


@essai("matieres")
def _():
    for s in "IA":
        compo_((0, 0, 0)); o = image("ef_deux"); o = reglage() if s == "A" else o; i = pose(o, "liquide", rayon=30, seuil=30); p = tout(f"ef_c0{s}")[..., 0]
        ok(f"liquide sur {s} : deux ronds se soudent", p[90, 160] > 200 and p[40, 160] < 30, (p[90, 160], p[40, 160]))
        compo_((0, 0, 0)); o = image("ef_rond"); o = reglage() if s == "A" else o; i = pose(o, "neon", rayon=20, epais=5, scintille=0); p = tout(f"ef_c1{s}").max(2)
        ok(f"néon sur {s} : un tube sur le bord, rien au centre", p[90, 160] < 60 and p[90, 100:110].max() > 200, (p[90, 160], p[90, 100:110].max()))
        compo_((0, 0, 0)); o = image("ef_rond"); o = reglage() if s == "A" else o; i = pose(o, "papier", marge=12, dechire=0, ombre=0); p = tout(f"ef_c2{s}")
        ok(f"papier sur {s} : une marge claire autour", p[90, 160 + 60].min() > 120 and p[90, 160 + 80].max() < 20, (p[90, 220], p[90, 240]))
    compo_((0, 0, 0)); o = forme(); C.view_layer.update(); p0 = tout("ef_c3") .max(2) > 40; i = pose(o, "papier", marge=12, dechire=0, ombre=0); p1 = tout("ef_c4").max(2) > 40; ok("papier autour d'une forme : elle a grandi de sa marge (12 points, réduits à 35 %)", 3 <= (p1[90].sum() - p0[90].sum()) / 2 < 6, (p0[90].sum(), p1[90].sum()))
    compo_(); f = image("ef_vert"); o = image("ef_rond"); i = pose(o, "bord", force=200); a = tout("ef_c5")[90, 160 - 50]; regle(o, i, "bord", carte=f); b = tout("ef_c6"); ok("fondre avec le fond : le bord prend le vert du calque choisi", b[90, 110][0] < a[0] - 60 and b[90, 110][1] > b[90, 110][0] + 40 and b[90, 160][0] > 150, (a, b[90, 110]))


@essai("passages")
def _():
    for s in "IA":
        for kind, plus in (("page", {}), ("poussiere", dict(distance=60, remous=20, dechire=20)), ("encre", dict(sens=1, portee=120, taille=30))):
            compo_((0, 0, 0)); o = image("ef_vert"); o = reglage() if s == "A" else o; i = pose(o, kind, **plus); L = []
            for fin in (0, 30, 60, 100): regle(o, i, kind, fin=fin); L.append(float((tout(f"ef_d{fin}", 1)[..., 1] > 60).mean()))
            ok(f"{kind} sur {s} : tout, puis de moins en moins, puis rien", L[0] > .97 and L[0] >= L[1] > L[2] > L[3] and L[3] < .01, L)
    for s in "IEA":
        compo_((0, 0, 0)); o = FAIRE[s]("neon"); i = pose(o, "secousse", quantite=40, cadence=7); P = [tout(f"ef_e{s}{f}", f).max(2) > 60 for f in (1, 6, 11)]; X = [np.argwhere(p).mean(0) for p in P]
        ok(f"secousse sur {s} : le calque bouge", max(np.abs(X[0] - X[1]).max(), np.abs(X[1] - X[2]).max()) > 2, X); regle(o, i, "secousse", amorti=.3); a, b = tout("ef_e8", 30), tout("ef_e9", 40); ok(f"secousse sur {s} : après le choc, plus rien ne bouge", ecart(a, b) < .1, ecart(a, b))


@essai("vie")
def _():      # ce qui a une vitesse bouge, et s'arrête à zéro
    for kind in ("volutes", "fuites", "niveaux", "holo", "metal", "sphere"):
        compo_(); o = image("ef_rond" if kind == "metal" else "ef_tons"); i = pose(o, kind, **VOIT.get(kind, {}), **({"scintille": 0, "brouille": 0} if kind == "holo" else {})); regle(o, i, kind, vitesse=300); a = ecart(tout("ef_f0", 1), tout("ef_f1", 20)); regle(o, i, kind, vitesse=0); b = ecart(tout("ef_f2", 1), tout("ef_f3", 20)); ok(f"{kind} : il bouge, et s'arrête à vitesse nulle", a > .3 and b < .1, (a, b))


@essai("chaine")
def _():      # un effet de couleur posé avant se voit dans ce que lit l'effet
    compo_((0, 0, 0)); o = image("ef_vert"); pose(o, "fill", couleur=(1, 0, 0, 1), opacite=100); pose(o, "objectif", rayon=8); p = tout("ef_g0")[90, 160]; ok("un remplissage, puis un flou d'objectif : l'image reste rouge", p[0] > 240 and p[1] < 8, p)
    compo_((0, 0, 0)); o = image("ef_moitie"); pose(o, "key", couleur=(.05, .1, .8, 1), tol=40); pose(o, "neon", rayon=20, epais=5, scintille=0); p = tout("ef_g1").max(2); ok("une incrustation, puis un néon : le tube suit la découpe", p[90, 155:166].max() > 200 and p[90, 250] < 40, (p[90, 155:166].max(), p[90, 250]))
    compo_((0, 0, 0)); o = image("ef_rond"); pose(o, "liquide", rayon=10); pose(o, "eclaire"); pose(o, "lueur"); p = tout("ef_g2"); ok("trois effets de suite se rendent", p.max() > 60 and not ((p[..., 0] > 250) & (p[..., 1] < 4) & (p[..., 2] > 250)).any(), p.max())


print("FIN DU SCRIPT", flush=True)
