"""Ralentir une vidéo sans saccade : les images qui manquent sont fabriquées entre les vraies (image_entre.py) et rangées dans une suite, à côté du projet.
Le calque lit cette suite plus serrée à la place de sa vidéo. Son temps, ses clés et ses effets ne changent pas, et le rendu marche sans Nemo Kit."""
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
import bpy
import numpy as np
from . import flou_film, fx, image_entre, rangement, remap, son_ralenti, sound, temps_lecture
from .film import Echec, Film
from .fx_noeuds import image_node
from .pixels import png, safe
from .reperes import T
from .temps_video import BAS, DU_FICHIER, FABRIQUE, HAUT, RALENTI, TOURS, adopt, now, source
from .video_branche import bind, own

VRAI, VRAI_TEMPS = RALENTI[2:]
FLOU = "ak_flou_film"                                   # l'obturateur du flou de mouvement ajouté à ces images, en degrés
MARGE = .5                                              # secondes de vidéo fabriquées en plus à chaque bout, pour pouvoir reprendre la coupe
PLUS = 16                                               # images fabriquées pour une vraie, au plus
FIGE = .02                                              # une vitesse plus lente que cela est un arrêt : elle ne demande pas plus d'images


# ---------------------------------------------------------------- ce qu'il y a à faire
def vraie(o):
    """(image, première, longueur, cadence) de la vidéo d'origine"""
    if o.get(VRAI) is not None:
        un, n, k = o[VRAI_TEMPS]
        return o[VRAI], int(un), int(n), round(o["ak_fps"] / k, 9)      # sa cadence a pu être changée depuis
    return image_node(o).image, o["ak_first"], o["ak_n"], o["ak_fps"]


def vitesse(o):
    """La vitesse du calque, en pour cent"""
    return 100 * 100 / max(1, o.get("ak_stretch", 100))


def pas_lu(o, scene, v):
    """Images de la vidéo par image de la compo, là où elle passe le plus lentement"""
    par = scene.render.fps / scene.render.fps_base
    if "ak_remap" not in o:
        return v / 100 * vraie(o)[3] / par
    a, b = T().span_of(o, scene)
    d = np.abs(np.diff([now(o, scene, f) for f in range(a, b + 1)])) * par
    d = d[d > FIGE]
    return (float(d.min()) if len(d) else 1.0) * vraie(o)[3] / par


def prevoit(o, scene, v, flou=0):
    """Les images à fabriquer pour lire cette vidéo à v %, avec un flou de mouvement ou non → (cadence de la suite, première image utile, dernière, numéros lus dans la suite), ou None si les siennes suffisent.
    Remappée, elle va à la vitesse de ses clés, et seuls les numéros lus demandent une image neuve ; sinon tous (None)"""
    _img, _un, n, ips = vraie(o)
    a, b = T().span_of(o, scene)
    par = scene.render.fps / scene.render.fps_base
    tout = o.get(TOURS, 1) > 1 or temps_lecture.used(scene) and o in temps_lecture.sources(scene)      # en boucle, ou au temps d'un dossier : tout peut servir
    t = np.array([now(o, scene, f) for f in range(a, b + 1)] or [0.0])
    pas = pas_lu(o, scene, v)
    juste = abs(pas - round(pas)) < .005 and round(pas) >= 1
    if juste and not flou:
        return None
    cadence = ips if juste else min(ips / pas, ips * PLUS) if pas < 1 else ips * 2
    if tout:
        return cadence, 0, int(n) - 1, None
    lus = set(np.floor(t * cadence + .001).astype(int).tolist()) if "ak_remap" in o else None
    return cadence, max(0, int((t.min() - MARGE) * ips)), min(int(n) - 1, int((t.max() + MARGE) * ips) + 1), lus


def _bornes(n, ips, plan):
    """Numéros des images à écrire, comptés depuis le début de la vidéo : ceux qui tombent dans ce que lit la compo"""
    cadence, lo, hi = plan[:3]
    k = cadence / ips
    bas, haut = int(np.ceil(lo * k - 1e-6)), int(hi * k + 1e-6)
    return bas, max(haut, round(n * k) - 1) if hi == n - 1 else haut      # la dernière image reste à l'écran tout son temps


def combien(o, plan, flou=0):
    """Nombre d'images qui ne sont pas dans la vidéo ; avec un flou, toutes"""
    _img, _un, n, ips = vraie(o)
    bas, haut = _bornes(n, ips, plan)
    j = np.arange(bas, haut + 1)
    x = (j if plan[3] is None else j[np.isin(j, list(plan[3]))]) * ips / plan[0]
    return len(x) if flou else int(((abs(x - x.round()) > .001) & (x < n - 1)).sum())


def dossier(nom):
    """Un dossier neuf de ce nom où ranger des images : à côté du projet, sinon avec les réglages du kit"""
    repli = rangement.dossier("ralentis")
    for base in (os.path.dirname(bpy.data.filepath) or repli, repli):
        for i in range(1, 1000):
            d = os.path.join(base, nom + (f" {i}" if i > 1 else ""))
            try:
                os.makedirs(d)
                return d
            except FileExistsError:
                continue
            except OSError:                             # projet dans un dossier protégé
                break
    raise Echec("Impossible d'écrire les images à côté du projet")


# ---------------------------------------------------------------- fabriquer
def _ecrit(p, a):
    """a : hauteur × largeur × 3 ou 4, de 0 à 255, première ligne en haut. Un JPEG très peu serré, ou un PNG s'il y a de la transparence"""
    a = np.ascontiguousarray(np.clip(a + .5, 0, 255).astype(np.uint8))
    if p.endswith(".png"):
        png(p, a)
        return
    import OpenImageIO as oiio
    s = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], "uint8")
    s.attribute("Compression", "jpeg:95")
    s.attribute("jpeg:subsampling", "4:4:4")
    f = oiio.ImageOutput.create(p)
    if f is None or not f.open(p, s) or not f.write_image(a) or not f.close():
        raise Echec("Image impossible à écrire : le disque est peut-être plein")


def _pareil(p, q):
    """La même image sous un autre numéro ; sans prendre deux fois sa place là où le disque sait le faire"""
    try:
        os.link(p, q)
    except OSError:
        shutil.copyfile(p, q)


def _clair(a):
    """Une vidéo sur plus de 8 bits arrive en lumière ; les images s'écrivent comme elles s'affichent"""
    c = np.clip(a[..., :3], 0, 1)
    a[..., :3] = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    return a


class Fabrique:
    """La suite en cours. Blender lit les vraies images une à une ; celles d'entre deux se calculent à côté, sur plusieurs cœurs"""

    def __init__(self, o, scene, plan, melange=False, flou=0, v=100):
        self.img, self.un, self.n, self.ips = vraie(o)
        self.cadence, self.lo, self.hi, self.lus = plan
        self.flou, self.ouvert = flou, flou_film.ouvert(flou, pas_lu(o, scene, v))
        self.melange, self.rang = melange, self.cadence / self.ips
        self.film, self.d, self.faits, self.ecarts, self.alpha = None, None, 0, {}, None
        self.bas, self.haut = _bornes(self.n, self.ips, plan)
        self.total = self.haut - self.bas + 1
        self.film = Film(self.img, 10 ** 6, int(self.un))
        coeurs = max(1, min((os.cpu_count() or 2) - 1, 8, int(2e7 / (self.film.w * self.film.h)) or 1))      # une image 4K tient beaucoup de place en mémoire
        self.coeurs, self.equipe = coeurs, ThreadPoolExecutor(coeurs)
        self.d = dossier(f"{safe(o.name, 'video')} - ralenti")

    def chemin(self, j):
        return os.path.join(self.d, f"r_{j + 1:06d}" + (".png" if self.alpha else ".jpg"))

    def lit(self, i):
        a = self.film.lit(i + (self.un if self.film.x.source == "MOVIE" else 1))[::-1]
        if self.film.x.is_float and self.film.x.colorspace_settings.name not in {"Non-Color", "Raw"}:
            a = _clair(a)
        if self.alpha is None:
            self.alpha = bool(a[..., 3].min() < .999)
        if self.alpha:
            a[..., :3] *= a[..., 3:]                    # la couleur d'un point invisible ne doit pas baver sur ses voisins
        return (a if self.alpha else a[..., :3]) * 255

    def ecart(self, i, P):
        """(est-ce un autre plan, à quel point) entre les images i et i + 1, ou None si elles sont pareilles ou hors de la vidéo. P : les petites images autour"""
        if i not in self.ecarts and i in P and i + 1 in P:
            e = image_entre.Entre(P[i], P[i + 1])
            self.ecarts[i] = None if e.pareil else (e.coupe, e.reste)
        return self.ecarts.get(i)

    def agite(self, i, P):
        """Ce changement de plan n'en est-il pas un ? Un dessin animé tient souvent chaque dessin deux images : la voisine peut être un cran plus loin"""
        return image_entre.meme_plan(self.ecart(i, P), self.ecart(i - 1, P) or self.ecart(i - 2, P), self.ecart(i + 1, P) or self.ecart(i + 2, P))

    def entre(self, a, b, L, i, P):
        """L : [(numéro, instant de 0 à 1)] entre les images a et b. Un numéro que la compo ne lit pas reprend l'image d'avant : la suite n'a pas de trou"""
        e, d = None, -1
        for j, t in L:
            if d >= 0 and self.lus is not None and j not in self.lus:
                _pareil(self.chemin(d), self.chemin(j))
                continue
            d = j
            if self.melange or t <= .001 or b is None:
                q = a if t <= .001 or b is None else a * (1 - t) + b * t
            else:
                if e is None:
                    e = image_entre.Entre(a, b)
                    self.ecarts[i] = None if e.pareil else (e.coupe, e.reste)
                    if e.coupe and self.agite(i, P):
                        e.emporte()
                q = e.a_l_instant(t)
            self.range(j, q)
        return len(L)

    def floues(self, V, L, i, P):
        """Comme entre, avec un flou de mouvement. V : les images i - 1 à i + 2, quand elles existent"""
        E = {}

        def entre(k):
            if k not in E:
                E[k] = image_entre.Entre(V[k], V[k + 1]) if k in V and k + 1 in V else None
                if E[k] and E[k].coupe:
                    self.ecarts[k] = True, E[k].reste
                    if self.agite(k, P):
                        E[k].emporte()
            return E[k]
        d = -1
        for j, t in L:
            if d >= 0 and self.lus is not None and j not in self.lus:
                _pareil(self.chemin(d), self.chemin(j))
                continue
            d, q = j, flou_film.moyenne(entre, i + t, self.ouvert)
            self.range(j, V[i] if q is None else q)
        return len(L)

    def range(self, j, q):
        if self.alpha:
            q = np.concatenate([q[..., :3] * 255 / np.maximum(q[..., 3:], 1), q[..., 3:]], -1)
        _ecrit(self.chemin(j), q)

    def etapes(self):
        """Avance d'un pas à chaque tour ; rend la part déjà faite, de 0 à 1"""
        L = {}
        for j in range(self.bas, self.haut + 1):
            x = min(j / self.rang, self.n - 1)
            i = min(int(x + 1e-6), self.hi)
            L.setdefault(i, []).append((j, max(0.0, x - i)))
        V, P, F = {}, {}, []                            # les images lues, les mêmes en petit, les calculs en route
        for i in range(self.lo, self.hi + 1):
            if i not in L:
                continue
            for k in range(max(0, i - 1) if self.flou else i, min(i + (1 if self.melange else 3), self.hi) + 1):
                if k not in V:
                    V[k] = self.lit(k)
                    P[k] = None if self.melange else image_entre.petite(V[k])
            V, P = {k: v for k, v in V.items() if k >= i - (self.flou > 0)}, {k: v for k, v in P.items() if k >= i - 2}
            F.append(self.equipe.submit(self.floues, V, L[i], i, P) if self.flou else self.equipe.submit(self.entre, V[i], V.get(i + 1), L[i], i, P))
            yield self.faits / self.total
            while len(F) > self.coeurs or F and F[0].done():      # pas trop d'images d'avance : la mémoire se remplirait
                if F[0].done():
                    self.faits += F.pop(0).result()
                yield self.faits / self.total
        while F:
            if F[0].done():
                self.faits += F.pop(0).result()
            yield self.faits / self.total

    def suite(self):
        """Ce que branche() attend"""
        return self.chemin(self.bas), self.cadence, self.bas, self.haut, round(self.n * self.rang)

    def ferme(self, garde=False):
        """garde : la suite est finie et va servir. Sinon ses images, écrites ici, s'en vont"""
        self.equipe.shutdown(wait=True, cancel_futures=True)
        self.film.ferme()
        if not garde:
            shutil.rmtree(self.d, ignore_errors=True)


# ---------------------------------------------------------------- poser
def rend(o, scene):
    """Remet la vidéo d'origine. Les images fabriquées restent sur le disque"""
    if o.get(VRAI) is None:
        return
    img, un, n, ips = vraie(o)
    if DU_FICHIER in o:
        o[DU_FICHIER] = round(o[DU_FICHIER] / o[VRAI_TEMPS][2], 9)
    image_node(o).image = img
    o["ak_first"], o["ak_n"], o["ak_fps"] = int(un), int(n), float(ips)
    for k in (*RALENTI, FLOU):
        if k in o:
            del o[k]
    bind(o, scene)
    if o.get("ak_fx") or o.get("ak_fxs"):
        fx.rebuild(o)


def branche(o, scene, q):
    """Le calque lit la suite q : (premier fichier, cadence, première image écrite, dernière, longueur)"""
    chemin, cadence, bas, haut, long = q
    rend(o, scene)
    img = bpy.data.images.load(chemin, check_existing=False)
    img.source, img[FABRIQUE] = "SEQUENCE", True
    was, k = image_node(o).image, cadence / o["ak_fps"]
    if not was.is_float:
        img.colorspace_settings.name = was.colorspace_settings.name
    own(o)
    if DU_FICHIER in o:
        o[DU_FICHIER] *= k
    o[VRAI], o[VRAI_TEMPS] = was, [float(o["ak_first"]), float(o["ak_n"]), k]
    image_node(o).image = img
    o["ak_first"], o["ak_n"], o["ak_fps"], o[BAS], o[HAUT] = 1, int(long), float(cadence), int(bas), int(haut)
    bind(o, scene)
    if o.get("ak_fx") or o.get("ak_fxs"):
        fx.rebuild(o)


def applique(context, o, v, son, q=None, flou=0):
    """Tout ce qui change dans la compo : la vitesse, les images, le son. son : 0 se tait, 1 garde la hauteur, 2 comme une bande"""
    s, src = context.scene, source(o)
    adopt(src, s)
    if src.get("ak_son"):
        src[son_ralenti.SUIT] = int(son)
    if "ak_remap" not in src and abs(vitesse(src) - v) > .01:
        remap.stretch(context, [o], vitesse(src) / v)
    if q:
        branche(src, s, q)
        if flou:
            src[FLOU] = float(flou)
    else:
        rend(src, s)
    sound.settle(s)
    s.frame_set(s.frame_current)
    T().redraw()
