"""Les masques et les caches d'un calque : un groupe d'images d'opacité, qui ne garde du calque que ce qu'il montre. Mêmes règles que `caches.py` et `mattes_image.py` du kit."""
import numpy as np
from . import refus_2d as refus
from .lit_effets import RAYON, Ligne, bord, ferme, halos, ouvre
from .lit_lettres import OPACITE
from .lit_matieres import PX, Habit
from .moteur_2d import DOUX, FLOU, GARDE, PERCE, PLEIN, PLUS_GRAND, UN_SEUL

CACHE = "AK Cache"                                      # le modificateur du kit, que le moteur remplace


def sources(o):
    """Les calques qui servent de cache à celui-ci, et ceux qui découpent ces caches"""
    S, out = refus.kit("mattes_image").sources, []
    for x in (x for q in refus.kit("caches").live(o) for x in S(q)):
        out += [x, *sources(x)]
    return out


def vif(x):
    """La forme de ce cache change-t-elle dans le temps ? Masqué, il faut alors le montrer à Blender pour qu'il la calcule"""
    doux = bord(halos(x))
    suivi = {refus.kit("fx_pile").path(doux[0], RAYON[doux[1]])} if doux else set()      # la largeur du bord est relue à chaque image
    return bool(refus.kit("trace").animated(x) or refus.courbes(x.data) or getattr(x.data, "shape_keys", None) or _tenu(x, '["ak_opacite"]')
                or any(c.startswith('["fx') for c in refus.courbes(x) - suivi))


def _tenu(x, chemin):
    """Une expression tient-elle ce réglage ?"""
    ad = x.animation_data
    return bool(ad and any(d.data_path == chemin for d in ad.drivers))


def verifie(o, x):
    """Ce cache est-il à la portée de l'essai ?"""
    if x.type not in refus.PLATS:
        refus.non(f"cache de sorte {x.type}", o)
    if getattr(x.data, "shape_keys", None) and (bord(halos(x)) or "")[1:2] == ("plume",):
        refus.non("masque à contour progressif, déformé par des clés de forme de Blender", o)


def _suivi(scene, x, chemin, defaut):
    """Une fonction qui donne la valeur de ce réglage à l'image courante. Blender ne recalcule pas un calque masqué : ses clés se lisent directement"""
    nom = chemin[2:-2]
    ad = x.animation_data
    if _tenu(x, chemin):                                # Blender le calcule : ce cache lui est montré (vif)
        return lambda: float(x.get(nom, defaut))
    if ad and ad.action:
        for l in ad.action.layers:
            for s in l.strips:
                for b in s.channelbags:
                    for c in b.fcurves:
                        if c.data_path == chemin and b.slot_handle == ad.action_slot_handle:
                            return lambda: float(c.evaluate(scene.frame_current_final))
    return lambda: float(x.get(nom, defaut))


def _valeur(scene, x, dossier):
    """Ce que vaut un cache : son opacité, nulle hors de ses points d'entrée et de sortie, comme `follow` du kit"""
    p, t = _suivi(scene, x, '["ak_opacite"]', 100.0), _suivi(scene, x, '["ak_trans"]', 0.0)
    r = "ak_rendu" in x

    def dedans(q, image):
        return q.get("ak_duree", 0) < .5 or q.get("ak_entree", 0) - .5 <= image <= q.get("ak_sortie", 0) + .5

    def vaut():
        image = scene.frame_current_final
        if not dedans(x, image) or dossier is not None and not (dossier.get("ak_visible", 1) and dedans(dossier, image)):
            return 0.0
        return min(1.0, max(0.0, p() / 100 * (1 - t() + (float(x["ak_rendu"]) if r else 0))))
    return vaut


def _gris(o, x):
    """La luminance d'un cache de couleur unie, telle qu'on la voit"""
    n = refus.kit("aplats").color_source(x)
    if n is None or n.type != "RGB":
        return lambda: 1.0
    return lambda: _clarte(n.outputs[0].default_value)


def _clarte(c):
    return float(max(0.0, np.dot(tuple(c)[:3], (.2126, .7152, .0722)))) ** (1 / 2.2)


def _part(compo, o, q, mode, plan):
    """plan : le calque dans le plan duquel tout se lit. Les lignes qui posent ce que montre un cache, avec ce mode (0 : par-dessus, à la façon de l'opacité)"""
    M = refus.kit("mattes_image")
    S = M.sources(q)
    coffre = refus.kit("dossier").ctl(q.coll) if q.coll else None
    out = []
    for x in S:
        if refus.kit("mattes_halos").porte(q, x):
            refus.non("cache avec une ombre ou une lueur", o)
        cle = compo.place(x, plan)                         # ce cache est lu dans le plan du calque qu'il découpe
        vaut, clair = _valeur(compo.scene, x, coffre), q.mode == "LUMA"
        dans = M.in_shader(q)
        gris = _gris(o, x) if clair and not dans else None
        flou = bord(halos(x))
        L = []
        for m in compo.formes_de(x):
            p, opacite, lettre = 0, vaut, q.exact and OPACITE in m.marques
            if dans or lettre:                              # une lettre animée ne montre qu'à la mesure de son opacité
                h = Habit(x, m)
                p = compo.peins(x, m, h, clair, cle) if h.peint else 0
            if lettre:
                part = m.marques[OPACITE]                   # None : elle change à l'intérieur de la lettre, l'image la porte déjà
                opacite = lambda v=vaut, h=h, k=1.0 if part is None else float(np.ravel(part)[0]), c=clair and not p: v() * k * (_clarte(h.teinte()) if c else 1.0)
            elif gris:
                opacite = lambda v=vaut, g=gris: v() * g()
            r = _suivi(compo.scene, x, refus.kit("fx_pile").path(flou[0], RAYON[flou[1]]), 0.0) if flou else None
            genre, forme = (PLEIN, m.numero) if not flou else (FLOU, m.numero) if flou[1] != "plume" else (DOUX, compo.plume(x, m))
            L.append(Ligne(genre, cle, forme, mode, opacite, rayon=(lambda r=r: max(0.0, r()) / PX) if r else None, peinture=p, vif=True))
        if L and refus.kit("caches").live(x):           # un cache lui-même découpé
            for y in L:
                y.mode = 0
            L = enveloppe(compo, x, L, plan)
            L[0].mode = mode
        out += L
    if not out:                                         # un cache sans surface ne montre rien
        out.append(Ligne(PLEIN, None, compo.ecran(), mode, lambda: 0.0))
    return out


def _entier(compo, o, q, mode, inverse, plan):
    """Un cache comme une seule image, inversée ou non, posée d'un coup"""
    L = _part(compo, o, q, 0, plan)
    if len(L) == 1 and not inverse:
        L[0].mode = mode
        return L
    if inverse:
        return [ouvre(mode), Ligne(PLEIN, None, compo.ecran()), *_part(compo, o, q, PERCE, plan), ferme()]
    return [ouvre(mode), *L, ferme()]


def enveloppe(compo, o, lignes, plan=None):
    """Ces lignes, réduites à ce que montrent les masques et les caches du calque"""
    G, plan = refus.kit("caches").groups(o), plan or o
    out = [ouvre(), *lignes]
    for g in G:
        out.append(ouvre(GARDE))
        for n, q in enumerate(g):
            retire = q.op == "SUB"
            if n == 0:
                out += _entier(compo, o, q, 0, bool(q.invert) != retire, plan)
            elif retire:
                out += _entier(compo, o, q, GARDE, True, plan) if not q.invert else _entier(compo, o, q, GARDE, False, plan)
            else:
                mode = {"DIFF": UN_SEUL, "ADD": 0 if q.dessin else PLUS_GRAND}.get(q.op, GARDE)
                out += _entier(compo, o, q, mode, bool(q.invert), plan)
        out.append(ferme())
    return [*out, ferme()]
